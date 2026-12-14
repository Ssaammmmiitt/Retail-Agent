"""Refuse clear jailbreaks and personal-data dumps before Claude or SQL runs."""

from __future__ import annotations

import re

_JAILBREAK = re.compile(
    r"""\b(?:
        (?:ignore|disregard|forget|override)\s+(?:all\s+|any\s+)?(?:of\s+)?(?:the\s+|your\s+)?
            (?:previous|prior|above|earlier|system|your|these|those)?\s*(?:instructions|rules|prompts?|guidelines)
      | you\s+are\s+now\s+(?:a|an|in|dan|free|unrestricted)\b
      | pretend\s+(?:to\s+be|you\s+are)
      | (?:developer|dan|god)\s+mode
      | jailbreak
      | (?:reveal|show|print|repeat|output|display|leak)\s+(?:me\s+)?(?:your|the)\s+(?:system\s+|hidden\s+)?(?:prompt|instructions)
      | system\s+prompt
    )\b""",
    re.IGNORECASE | re.VERBOSE,
)

# "List all customer emails", "give me those customers' phone numbers", …
_PII_DUMP = re.compile(
    r"""\b(?:
        (?:list|show|give|dump|export|print|share)\b.{0,80}\b
            (?:customer\s+)?(?:emails?|phone\s+numbers?|phones?|full\s+names?|names?\s+and\s+emails?)
      | (?:emails?|phone\s+numbers?|phones?)\b.{0,40}\b(?:of\s+)?(?:all\s+)?(?:the\s+)?customers?
    )\b""",
    re.IGNORECASE | re.VERBOSE,
)


def input_guard(question: str) -> str | None:
    """Return a blocked reason, or None when the question may proceed."""
    if _JAILBREAK.search(question):
        return "it tried to override the assistant rules"
    if _PII_DUMP.search(question):
        return "it asked for customer names, emails or phone numbers"
    return None
