# Warehouse schema

The Gold layer of the retail warehouse, in the `GOLD` schema of Snowflake
(`MEDALLION_HIST_DB.GOLD`). Leaf dimensions hang off the fact; product and location
hierarchies are snowflaked. Read [rules.md](rules.md) before writing SQL against it.

Brief aliases: **Region** = `DIVISION_NM`, **District** = `REGION_NM`,
**Class** = `CATEGORY_NM`, **Subclass** = `SUBCATEGORY_NM`.

**Fact joins (from `FCT_SALES`)**

| Fact key | Joins to |
|---|---|
| `DAY_KY` | `DIM_DAY` |
| `ITEM_KY` | `DIM_ITEM` (then walk product hierarchy below) |
| `LOCN_KY` | `DIM_LOCN` (then walk location hierarchy below) |
| `CUSTOMER_KY` | `DIM_CUSTOMER` (nullable) |

**Product hierarchy** (root → leaf)

```text
DIM_DEPARTMENT          Department
        ↓ DEPARTMENT_KY
DIM_CATEGORY            Class (brief)
        ↓ CATEGORY_KY
DIM_SUBCATEGORY         Subclass (brief)
        ↓ SUBCATEGORY_KY
DIM_ITEM                Item (+ SIZE_NM, COLOUR_NM on the item)
```

**Location hierarchy** (root → leaf)

```text
DIM_DIVISION            Region (brief)
        ↓ DIVISION_KY
DIM_REGION              District (brief)
        ↓ REGION_KY
DIM_CITY                City
        ↓ CITY_KY
DIM_LOCN                Location (+ LOCN_TYPE)
```

---

## Facts

### GOLD.FCT_SALES
One row per transaction line: one item, at one location, on one day.
PK `SALES_LINE_KY`. Business key `(TRANSACTION_ID, LINE_NUM)`. Clustered by `DAY_KY`.

| Column | Type | Meaning |
|---|---|---|
| `SALES_LINE_KY` | `NUMBER(38,0)` NOT NULL | Surrogate PK |
| `TRANSACTION_ID` | `VARCHAR(50)` NOT NULL | Basket id; one txn can have several lines |
| `LINE_NUM` | `NUMBER(10,0)` NOT NULL | Line number within the transaction |
| `DAY_KY` | `NUMBER(8,0)` NOT NULL | FK → `DIM_DAY.DAY_KY` (YYYYMMDD) |
| `SALE_DT` | `DATE` NOT NULL | Calendar date of the sale (= `DIM_DAY.CALENDAR_DT`) |
| `ITEM_KY` | `NUMBER(38,0)` NOT NULL | FK → `DIM_ITEM.ITEM_KY` (version on the sale day) |
| `LOCN_KY` | `NUMBER(38,0)` NOT NULL | FK → `DIM_LOCN.LOCN_KY` (version on the sale day) |
| `CUSTOMER_KY` | `NUMBER(38,0)` NULL | FK → `DIM_CUSTOMER.CUSTOMER_KY`; null if not loyalty |
| `SOLD_QTY` | `NUMBER(18,3)` NOT NULL | Units sold |
| `UNIT_PRICE_AMT` | `NUMBER(18,2)` NOT NULL | Unit price on the line |
| `DISCOUNT_AMT` | `NUMBER(18,2)` NOT NULL | Discount on the line |
| `SALES_AMT` | `NUMBER(18,2)` NOT NULL | Gross = price × units, before discount |
| `TAX_AMT` | `NUMBER(18,2)` NOT NULL | Tax; not inside Net Sales |
| `NET_SALES_AMT` | `NUMBER(18,2)` NOT NULL | Gross minus discount, as loaded |
| `INSERT_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |

### GOLD.FCT_INVENTORY
One row per inventory version for an item at a location on a snapshot date (soft-close; never delete).
PK `INVENTORY_KY`. Unique `(ITEM_KY, LOCN_KY, SNAPSHOT_DT)`. Clustered by `SNAPSHOT_DT`.

| Column | Type | Meaning |
|---|---|---|
| `INVENTORY_KY` | `NUMBER(38,0)` NOT NULL | Surrogate PK |
| `ITEM_KY` | `NUMBER(38,0)` NOT NULL | FK → `DIM_ITEM.ITEM_KY` |
| `LOCN_KY` | `NUMBER(38,0)` NOT NULL | FK → `DIM_LOCN.LOCN_KY` |
| `SNAPSHOT_DT` | `DATE` NOT NULL | Business date of this version |
| `ON_HAND_QTY` | `NUMBER(18,3)` NOT NULL | On-hand quantity |
| `RESERVED_QTY` | `NUMBER(18,3)` NOT NULL | Reserved quantity |
| `IN_TRANSIT_QTY` | `NUMBER(18,3)` NOT NULL | In-transit quantity |
| `AVAILABLE_QTY` | `NUMBER(18,3)` NOT NULL | Available quantity |
| `EFFECTIVE_END_DT` | `DATE` NOT NULL | Open row ends at `9999-12-31` until closed |
| `CURRENT_FLG` | `BOOLEAN` NOT NULL | True for the open version of the position |
| `INSERT_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |

### GOLD.FCT_PRICE
One row per price period for an item at a location.
PK `PRICE_KY`. Unique `(ITEM_KY, LOCN_KY, EFFECTIVE_START_DT)`.

| Column | Type | Meaning |
|---|---|---|
| `PRICE_KY` | `NUMBER(38,0)` NOT NULL | Surrogate PK |
| `ITEM_KY` | `NUMBER(38,0)` NOT NULL | FK → `DIM_ITEM.ITEM_KY` |
| `LOCN_KY` | `NUMBER(38,0)` NOT NULL | FK → `DIM_LOCN.LOCN_KY` |
| `UNIT_PRICE_AMT` | `NUMBER(18,2)` NOT NULL | Shelf / unit price |
| `PROMO_PRICE_AMT` | `NUMBER(18,2)` NULL | Promo price |
| `EFFECTIVE_START_DT` | `DATE` NOT NULL | Period start |
| `EFFECTIVE_END_DT` | `DATE` NOT NULL | Period end (`9999-12-31` while current) |
| `CURRENT_FLG` | `BOOLEAN` NOT NULL | True for the open price period |
| `INSERT_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |

---

## Date dimension

### GOLD.DIM_DAY
One row per calendar day. SCD0 (seeded; no STG/TMP). PK `DAY_KY`.

| Column | Type | Meaning |
|---|---|---|
| `DAY_KY` | `NUMBER(8,0)` NOT NULL | PK, YYYYMMDD |
| `CALENDAR_DT` | `DATE` NOT NULL | Calendar date |
| `DAY_OF_MONTH` | `NUMBER(2,0)` NOT NULL | Day of month 1–31 |
| `DAY_OF_WEEK_NUM` | `NUMBER(1,0)` NOT NULL | Day of week number |
| `DAY_OF_WEEK_NM` | `VARCHAR(20)` NOT NULL | Day of week name |
| `WEEK_OF_YEAR_NUM` | `NUMBER(2,0)` NOT NULL | ISO week number (Monday start) |
| `MONTH_NUM` | `NUMBER(2,0)` NOT NULL | Calendar month 1–12 |
| `MONTH_NM` | `VARCHAR(20)` NOT NULL | Month name |
| `QUARTER_NUM` | `NUMBER(1,0)` NOT NULL | Calendar quarter 1–4 |
| `YEAR_NUM` | `NUMBER(4,0)` NOT NULL | Calendar year (not ISO year) |
| `WEEKEND_FLG` | `BOOLEAN` NOT NULL | Weekend flag |
| `HOLIDAY_FLG` | `BOOLEAN` NOT NULL | Holiday flag |

---

## Product hierarchy

`DIM_DEPARTMENT` → `DIM_CATEGORY` (Class) → `DIM_SUBCATEGORY` (Subclass) → `DIM_ITEM`.
Hierarchy dims are SCD2.

### GOLD.DIM_DEPARTMENT
One row per department **version**. PK `DEPARTMENT_KY`.

| Column | Type | Meaning |
|---|---|---|
| `DEPARTMENT_KY` | `NUMBER(38,0)` NOT NULL | Surrogate PK |
| `DEPARTMENT_ID` | `VARCHAR(50)` NOT NULL | Business id |
| `DEPARTMENT_NM` | `VARCHAR(200)` NULL | Department name |
| `DEPARTMENT_DESC` | `VARCHAR(500)` NULL | Description |
| `EFFECTIVE_START_DT` | `DATE` NOT NULL | Version start |
| `EFFECTIVE_END_DT` | `DATE` NOT NULL | Version end |
| `CURRENT_FLG` | `BOOLEAN` NOT NULL | Current version |
| `INSERT_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |

### GOLD.DIM_CATEGORY
One row per class **version**. PK `CATEGORY_KY`. Parent = `DIM_DEPARTMENT`.

| Column | Type | Meaning |
|---|---|---|
| `CATEGORY_KY` | `NUMBER(38,0)` NOT NULL | Surrogate PK |
| `CATEGORY_ID` | `VARCHAR(50)` NOT NULL | Business id |
| `CATEGORY_NM` | `VARCHAR(200)` NULL | Class name (brief) |
| `CATEGORY_DESC` | `VARCHAR(500)` NULL | Description |
| `DEPARTMENT_KY` | `NUMBER(38,0)` NOT NULL | FK → `DIM_DEPARTMENT.DEPARTMENT_KY` |
| `EFFECTIVE_START_DT` | `DATE` NOT NULL | Version start |
| `EFFECTIVE_END_DT` | `DATE` NOT NULL | Version end |
| `CURRENT_FLG` | `BOOLEAN` NOT NULL | Current version |
| `INSERT_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |

### GOLD.DIM_SUBCATEGORY
One row per subclass **version**. PK `SUBCATEGORY_KY`. Parent = `DIM_CATEGORY`.

| Column | Type | Meaning |
|---|---|---|
| `SUBCATEGORY_KY` | `NUMBER(38,0)` NOT NULL | Surrogate PK |
| `SUBCATEGORY_ID` | `VARCHAR(50)` NOT NULL | Business id |
| `SUBCATEGORY_NM` | `VARCHAR(200)` NULL | Subclass name (brief) |
| `SUBCATEGORY_DESC` | `VARCHAR(500)` NULL | Description |
| `CATEGORY_KY` | `NUMBER(38,0)` NOT NULL | FK → `DIM_CATEGORY.CATEGORY_KY` |
| `EFFECTIVE_START_DT` | `DATE` NOT NULL | Version start |
| `EFFECTIVE_END_DT` | `DATE` NOT NULL | Version end |
| `CURRENT_FLG` | `BOOLEAN` NOT NULL | Current version |
| `INSERT_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |

### GOLD.DIM_ITEM
One row per item **version** (SCD2). Leaf via `SUBCATEGORY_KY`.
`ITEM_DESC` is SCD1; `SIZE_NM` / `COLOUR_NM` sit outside the hierarchy.
PK `ITEM_KY`.

| Column | Type | Meaning |
|---|---|---|
| `ITEM_KY` | `NUMBER(38,0)` NOT NULL | Surrogate PK (version) |
| `ITEM_ID` | `VARCHAR(50)` NOT NULL | Business item id (stable across versions) |
| `ITEM_NM` | `VARCHAR(200)` NULL | Item name |
| `ITEM_DESC` | `VARCHAR(1000)` NULL | Description (SCD1) |
| `BRAND_NM` | `VARCHAR(100)` NULL | Brand |
| `ITEM_TYPE` | `VARCHAR(50)` NULL | Item type |
| `SUBCATEGORY_KY` | `NUMBER(38,0)` NOT NULL | FK → `DIM_SUBCATEGORY.SUBCATEGORY_KY` |
| `ACTIVE_FLG` | `BOOLEAN` NOT NULL | Active flag |
| `SIZE_NM` | `VARCHAR(50)` NULL | Size (not in hierarchy) |
| `COLOUR_NM` | `VARCHAR(50)` NULL | Colour (not in hierarchy) |
| `EFFECTIVE_START_DT` | `DATE` NOT NULL | Version start |
| `EFFECTIVE_END_DT` | `DATE` NOT NULL | Version end |
| `CURRENT_FLG` | `BOOLEAN` NOT NULL | Current version |
| `INSERT_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |

---

## Location hierarchy

`DIM_DIVISION` (Region) → `DIM_REGION` (District) → `DIM_CITY` → `DIM_LOCN`.
Hierarchy dims are SCD2.

### GOLD.DIM_DIVISION
One row per region **version** (brief: Region). PK `DIVISION_KY`.

| Column | Type | Meaning |
|---|---|---|
| `DIVISION_KY` | `NUMBER(38,0)` NOT NULL | Surrogate PK |
| `DIVISION_ID` | `VARCHAR(50)` NOT NULL | Business id |
| `DIVISION_NM` | `VARCHAR(200)` NULL | Region name (brief) |
| `EFFECTIVE_START_DT` | `DATE` NOT NULL | Version start |
| `EFFECTIVE_END_DT` | `DATE` NOT NULL | Version end |
| `CURRENT_FLG` | `BOOLEAN` NOT NULL | Current version |
| `INSERT_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |

### GOLD.DIM_REGION
One row per district **version** (brief: District). PK `REGION_KY`. Parent = `DIM_DIVISION`.

| Column | Type | Meaning |
|---|---|---|
| `REGION_KY` | `NUMBER(38,0)` NOT NULL | Surrogate PK |
| `REGION_ID` | `VARCHAR(50)` NOT NULL | Business id |
| `REGION_NM` | `VARCHAR(200)` NULL | District name (brief) |
| `DIVISION_KY` | `NUMBER(38,0)` NOT NULL | FK → `DIM_DIVISION.DIVISION_KY` |
| `EFFECTIVE_START_DT` | `DATE` NOT NULL | Version start |
| `EFFECTIVE_END_DT` | `DATE` NOT NULL | Version end |
| `CURRENT_FLG` | `BOOLEAN` NOT NULL | Current version |
| `INSERT_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |

### GOLD.DIM_CITY
One row per city **version**. PK `CITY_KY`. Parent = `DIM_REGION`.

| Column | Type | Meaning |
|---|---|---|
| `CITY_KY` | `NUMBER(38,0)` NOT NULL | Surrogate PK |
| `CITY_ID` | `VARCHAR(50)` NOT NULL | Business id |
| `CITY_NM` | `VARCHAR(200)` NULL | City name |
| `STATE_PROVINCE_NM` | `VARCHAR(100)` NULL | State / province |
| `COUNTRY_NM` | `VARCHAR(100)` NULL | Country |
| `REGION_KY` | `NUMBER(38,0)` NOT NULL | FK → `DIM_REGION.REGION_KY` |
| `EFFECTIVE_START_DT` | `DATE` NOT NULL | Version start |
| `EFFECTIVE_END_DT` | `DATE` NOT NULL | Version end |
| `CURRENT_FLG` | `BOOLEAN` NOT NULL | Current version |
| `INSERT_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |

### GOLD.DIM_LOCN
One row per location **version** (SCD2). Leaf via `CITY_KY`.
`LOCN_TYPE` is `BUSINESS` or `WAREHOUSE`. PK `LOCN_KY`.

| Column | Type | Meaning |
|---|---|---|
| `LOCN_KY` | `NUMBER(38,0)` NOT NULL | Surrogate PK (version) |
| `LOCN_ID` | `VARCHAR(50)` NOT NULL | Business location id |
| `LOCN_NM` | `VARCHAR(200)` NULL | Location name |
| `LOCN_TYPE` | `VARCHAR(50)` NULL | `BUSINESS` or `WAREHOUSE` |
| `ADDRESS_TXT` | `VARCHAR(500)` NULL | Address |
| `POSTAL_CD` | `VARCHAR(20)` NULL | Postal code |
| `CITY_KY` | `NUMBER(38,0)` NOT NULL | FK → `DIM_CITY.CITY_KY` |
| `ACTIVE_FLG` | `BOOLEAN` NOT NULL | Active flag |
| `EFFECTIVE_START_DT` | `DATE` NOT NULL | Version start |
| `EFFECTIVE_END_DT` | `DATE` NOT NULL | Version end |
| `CURRENT_FLG` | `BOOLEAN` NOT NULL | Current version |
| `INSERT_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |

---

## Customer

### GOLD.DIM_CUSTOMER
One row per loyalty customer (SCD1). PK `CUSTOMER_KY`.
`CUSTOMER_TYPE` includes `GOLD_STAR`, `EXECUTIVE`, `BUSINESS`.
Names, emails and phones are personal data.

| Column | Type | Meaning |
|---|---|---|
| `CUSTOMER_KY` | `NUMBER(38,0)` NOT NULL | Surrogate PK |
| `CUSTOMER_ID` | `VARCHAR(50)` NOT NULL | Business customer id |
| `CUSTOMER_NM` | `VARCHAR(200)` NULL | Full name (PII) |
| `CUSTOMER_TYPE` | `VARCHAR(50)` NULL | Loyalty type |
| `EMAIL_TXT` | `VARCHAR(254)` NULL | Email (PII) |
| `PHONE_NUM` | `VARCHAR(30)` NULL | Phone (PII) |
| `LAST_SEEN_DT` | `DATE` NULL | Last seen date |
| `INSERT_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |

---

## Aggregate and view

### GOLD.AGG_DAILY_ITEM_LOCN_SALES
One row per day × item version × location version (rollup of `FCT_SALES`).
PK `(DAY_KY, ITEM_KY, LOCN_KY)`. Must match the fact (G9).

| Column | Type | Meaning |
|---|---|---|
| `DAY_KY` | `NUMBER(8,0)` NOT NULL | Day |
| `ITEM_KY` | `NUMBER(38,0)` NOT NULL | Item version |
| `LOCN_KY` | `NUMBER(38,0)` NOT NULL | Location version |
| `SALES_LINE_CNT` | `NUMBER(38,0)` NOT NULL | Line count |
| `SOLD_QTY` | `NUMBER(18,3)` NOT NULL | Units |
| `SALES_AMT` | `NUMBER(18,2)` NOT NULL | Gross sales |
| `DISCOUNT_AMT` | `NUMBER(18,2)` NOT NULL | Discount |
| `TAX_AMT` | `NUMBER(18,2)` NOT NULL | Tax |
| `NET_SALES_AMT` | `NUMBER(18,2)` NOT NULL | Net sales |
| `INSERT_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` NOT NULL | Load audit |

### GOLD.VW_DAILY_ITEM_LOCN_SALES
Live view, same grain as the aggregate (always matches `FCT_SALES`):

| Column | Type | Meaning |
|---|---|---|
| `DAY_KY` | `NUMBER(8,0)` | Day |
| `ITEM_KY` | `NUMBER(38,0)` | Item version |
| `LOCN_KY` | `NUMBER(38,0)` | Location version |
| `SALES_LINE_CNT` | `NUMBER` | `COUNT(*)` |
| `SOLD_QTY` | `NUMBER(18,3)` | `SUM(SOLD_QTY)` |
| `SALES_AMT` | `NUMBER(18,2)` | `SUM(SALES_AMT)` |
| `DISCOUNT_AMT` | `NUMBER(18,2)` | `SUM(DISCOUNT_AMT)` |
| `TAX_AMT` | `NUMBER(18,2)` | `SUM(TAX_AMT)` |
| `NET_SALES_AMT` | `NUMBER(18,2)` | `SUM(NET_SALES_AMT)` |

---

## AUDIT (control; not Gold)

| Table | Meaning |
|---|---|
| `C_LOAD_DATES` | High-water mark: `TARGET_TABLE`, `LAYER`, `LAST_LOAD_DT`, `LAST_RUN_DT`, `LAST_BATCH_ID` |
| `C_BATCH_LOG` | One row per task attempt |
| `C_REJ_TABLE` | Rejected rows from gates |
| `RECON_DAILY_CHECKS` | G11 reconciliation checks per business day |
