# Metric definitions

The business's own definitions for this warehouse and the Module reports. Use these formulas exactly.
Each definition sits on one line. See [rules.md](rules.md) and [schema.md](schema.md).

## Base measures
- **Gross Sales**: sum of `SALES_AMT`.
- **Discount**: sum of `DISCOUNT_AMT`.
- **Net Sales**: Gross Sales − Discount = `SUM(SALES_AMT - DISCOUNT_AMT)` (not `NET_SALES_AMT` alone; see rules.md).
- **Tax**: sum of `TAX_AMT` (beside net; never inside Net Sales).
- **Units**: sum of `SOLD_QTY`.
- **Transaction Count**: count of distinct `TRANSACTION_ID`.
- **Active Locations**: count of distinct `LOCN_ID` with non-zero Net Sales in the period.
- **Items with Sales**: count of distinct `ITEM_ID` with Net Sales in the period.

## Derived measures
- **ABV** (Average Basket Value): Net Sales ÷ Transaction Count.
- **UPT** (Units per Transaction): Units ÷ Transaction Count.
- **ASP** (Average Selling Price): Net Sales ÷ Units.
- **Discount %**: Discount ÷ Gross Sales.
- **Sales per Location**: Net Sales ÷ Active Locations.
- **Running Total in Quarter**: cumulative Net Sales from the first day of the quarter (`YEAR_NUM` + `QUARTER_NUM`), ordered by `DAY_KY`.
- **Contribution %**: row Net Sales ÷ Net Sales of all rows at the total level.

## Prior year
- **PY**: same metric one year earlier via `CALENDAR_DT - 364` (keeps weekday / ISO week alignment). Do not use `YEAR_NUM - 1` + `WEEK_OF_YEAR_NUM` (no `iso_year` column).
- **YoY**: this year − PY.
- **YoY %**: YoY ÷ PY.
- **Like for Like**: for a period still in progress, compare only days loaded this year (cut PY at the same last `SALE_DT`).

## Item performance bands (Report 2)
- **Performance Band**: rank items by Net Sales (`ITEM_ID`), highest first; running share of positive total Net Sales. A = share of items above &lt; 80%; B = &lt; 95%; C = rest; D = Net Sales ≤ 0.
- **Band recalculation**: bands recalculate for the active filter scope (an item can be A for the chain and C in one district).
- **Dimension split**: rank once at page scope, then split by the dimension; the Total row is page-ranked, not the sum of split rows.
- **Sales Mix %**: band Net Sales ÷ Net Sales of all bands in the same group.
- **Units Mix %**: band Units ÷ Units of all bands in the same group.
- **Discount Penetration**: Net Sales on lines with `DISCOUNT_AMT > 0` ÷ Net Sales.
- **Items Mix %**: items in the band ÷ items in all bands.
- **Moved Band**: band differs between the selected quarter and three quarters earlier (same `ITEM_ID`, sales in both).

## Inventory and price (when asked)
- **On Hand / Available**: sum of `ON_HAND_QTY` / `AVAILABLE_QTY` on `FCT_INVENTORY` where `CURRENT_FLG` (unless a `SNAPSHOT_DT` is specified).
- **Unit / Promo Price**: `FCT_PRICE` period covering the date (`CURRENT_FLG` for the open period).
