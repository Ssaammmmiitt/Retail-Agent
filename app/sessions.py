"""Map app chat_id values to Claude Agent SDK sessions, with owner, cost, and timestamps."""

import json
import threading
from datetime import datetime, timezone
from pathlib import Path

SESSION_FILE = Path(__file__).resolve().parent.parent / "data" / "sessions.json"

# One uvicorn process shares this file; the lock keeps read-modify-write steps whole.
_LOCK = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _entry(value: object) -> dict:
    """Upgrade old `chat_id: session_id` string entries to the dict shape."""
    if isinstance(value, str):
        return {"session_id": value, "user": None, "cost_usd": 0.0, "created_at": None, "updated_at": None}
    return dict(value) if isinstance(value, dict) else {}


def load_sessions() -> dict[str, dict]:
    if not SESSION_FILE.exists():
        return {}
    data = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
    return {chat_id: _entry(value) for chat_id, value in data.items()}


def save_sessions(sessions: dict[str, dict]) -> None:
    SESSION_FILE.parent.mkdir(parents=True, exist_ok=True)
    # Atomic replace so a crash mid-write doesn't leave a half-written file.
    tmp = SESSION_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(sessions, indent=4) + "\n", encoding="utf-8")
    tmp.replace(SESSION_FILE)


def get_session(chat_id: str) -> str | None:
    with _LOCK:
        return load_sessions().get(chat_id, {}).get("session_id")


def get_session_cost(chat_id: str) -> float:
    with _LOCK:
        return float(load_sessions().get(chat_id, {}).get("cost_usd") or 0.0)


def session_access(chat_id: str, user: str) -> str | None:
    """Return a blocked reason when another user tries to open this chat."""
    with _LOCK:
        entry = load_sessions().get(chat_id)
        if not entry:
            return None
        owner = entry.get("user")
        if owner and user and owner != user:
            return "this chat belongs to another user"
        return None


def update_session(chat_id: str, session_id: str, user: str | None = None, cost_usd: float = 0.0) -> float:
    """Save the session for this chat, add this call's cost, and return the chat's total cost."""
    with _LOCK:
        sessions = load_sessions()
        entry = sessions.get(chat_id, {})
        now = _now()
        entry["session_id"] = session_id
        entry["user"] = user or entry.get("user")
        entry["cost_usd"] = round(float(entry.get("cost_usd") or 0.0) + cost_usd, 6)
        entry["created_at"] = entry.get("created_at") or now
        entry["updated_at"] = now
        sessions[chat_id] = entry
        save_sessions(sessions)
        return entry["cost_usd"]
