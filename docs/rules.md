# Rules for querying the warehouse

Each rule comes with the reason, so you can tell when it applies.
Gold tables are in `MEDALLION_HIST_DB.GOLD`. See [schema.md](schema.md) and [metrics.md](metrics.md).

1. **Use the transaction date.** Join `FCT_SALES.DAY_KY` to `DIM_DAY.DAY_KY` (or filter
   `FCT_SALES.SALE_DT`). The fact has no business load date for trading; report by the day the
   sale happened. `INSERT_TS` / `UPDATE_TS` are load audit only.
2. **Week numbers are ISO; years are calendar.** `WEEK_OF_YEAR_NUM` is an ISO week (Monday start;
   week 1 holds the year's first Thursday). `YEAR_NUM`, `QUARTER_NUM` and `MONTH_NUM` are calendar.
   There is **no** `iso_year` column — do not pair `WEEK_OF_YEAR_NUM` with `YEAR_NUM - 1` near
   New Year. For prior-year week compares use `CALENDAR_DT - 364` (same weekday).
3. **Pick the right version of an item or location.**
   - Joining on `ITEM_KY` / `LOCN_KY` gives the version true on the day of the sale ("what was
     sold as Menswear at the time").
   - To group by today's hierarchy (usual for a report), join the current row through the business
     id: `DIM_ITEM` on `ITEM_ID` with `CURRENT_FLG`, `DIM_LOCN` on `LOCN_ID` with `CURRENT_FLG`,
     then walk parent tables (prefer `CURRENT_FLG` for current names).
   - Never join `FCT_SALES` to every SCD2 version of an item or location: department / region
     totals then count some sales twice.
   - Count or band items by `ITEM_ID`, never `ITEM_KY`.
4. **Use the brief's names.** Region = `DIVISION_NM`, District = `REGION_NM`, Class =
   `CATEGORY_NM`, Subclass = `SUBCATEGORY_NM`. `LOCN_TYPE` is `BUSINESS` or `WAREHOUSE`.
5. **Gold has no return lines.** Gate G6 quarantines negative `SOLD_QTY`. Sum units and amounts as
   stored; do not invent returns unless the question is about quarantine.
6. **Compute Net Sales from gross and discount.** Use `SUM(SALES_AMT - DISCOUNT_AMT)` (see
   metrics.md). Do not subtract `TAX_AMT`. Use exact decimals; never floating point for money.
7. **Data runs up to the last load.** `AUDIT.C_LOAD_DATES.LAST_LOAD_DT` is the high-water mark;
   "today" means the day after the last loaded business date for that table.
8. **Gold is clean; rejects live in Audit.** Failed rows go to `AUDIT.C_REJ_TABLE`, not
   `FCT_SALES`. Day recon (G11) ties Gold **plus** quarantined net to the source file.
9. **Prefer the daily aggregate when line grain is not needed.** `AGG_DAILY_ITEM_LOCN_SALES`
   matches `FCT_SALES` at `(DAY_KY, ITEM_KY, LOCN_KY)`. Use `FCT_SALES` for baskets, line
   discount, or customer grain.
10. **Personal data stays out of answers.** Do not list `CUSTOMER_NM`, `EMAIL_TXT` or
    `PHONE_NUM`; answer with totals, or `CUSTOMER_ID` if a list is truly needed.
