# Design: KNIME Demand-Planning Reconciliation ETL

## a) Problem / Requirements

**Business question:** Demand planners export a monthly sales *forecast* (by
SKU / store / month) from the planning tool and monthly *actuals* from the
ERP/POS system as separate Excel exports. Someone has to join these, compute
forecast-vs-actual variance per SKU/store, flag SKUs that are significantly
over- or under-forecast, and hand the reconciled table to the category team —
every month, by hand, in Excel.

**Who this is for:** Demand planners and category managers who need a
recurring, low-code, auditable reconciliation pipeline rather than a fragile
set of manual VLOOKUPs rebuilt every month.

**Why KNIME:** this class of "read two Excel exports, clean, join, aggregate,
export" workflow is a canonical low-code ETL use case, and is documented here
as a KNIME node graph (this session has no access to Don's actual KNIME
desktop app, so the canvas itself can't be captured screenshot-for-screenshot —
see the note at the bottom of the README on adding real screenshots/.knwf
later). To keep the repo *runnable* rather than purely descriptive, `src/reconcile.py`
is a pandas reference implementation of the exact same node-by-node logic, so
a clone of this repo still produces real, verifiable output.

## b) Node Graph / Data Flow

```mermaid
flowchart TD
    A1["Excel Reader<br/>raw_forecast.xlsx"] --> B1["Missing Value<br/>fill 0 for no-forecast rows"]
    A2["Excel Reader<br/>raw_actuals.xlsx"] --> B2["Missing Value<br/>fill 0 for no-sale rows"]
    B1 --> C["String Manipulation<br/>normalize sku / store_id casing and trim"]
    B2 --> C
    C --> D["Joiner<br/>on sku + store_id + month<br/>full outer join"]
    D --> E["GroupBy<br/>sum forecast_qty, actual_qty<br/>by sku, store_id, month"]
    E --> F["Math Formula<br/>variance = actual - forecast<br/>variance_pct = variance / forecast"]
    F --> G["Rule Engine<br/>flag: OVER_FORECAST / UNDER_FORECAST / IN_RANGE<br/>based on variance_pct threshold"]
    G --> H["Excel Writer<br/>reconciliation_output.xlsx"]
    G --> I["Pipeline-health summary<br/>row counts in / out, null rate, threshold breaches"]
```

Node-by-node explanation:

1. **Excel Reader x2** — read `raw_forecast.xlsx` and `raw_actuals.xlsx`, each
   one row per SKU/store/month.
2. **Missing Value** — SKUs with no forecast (new item) or no actual sale
   (discontinued/out-of-stock) get `0` rather than being dropped, so the
   reconciliation still surfaces them.
3. **String Manipulation** — trims whitespace and normalizes case on `sku` and
   `store_id` since Excel exports from two different systems routinely differ
   in casing/padding, which silently breaks joins.
4. **Joiner (full outer)** — full outer join on `(sku, store_id, month)` so
   SKUs present in only one side are not dropped.
5. **GroupBy** — collapses to one row per `(sku, store_id, month)` in case
   either export has duplicate rows (e.g. multiple POS terminals per store).
6. **Math Formula** — computes `variance` and `variance_pct`.
7. **Rule Engine** — classifies each row as `OVER_FORECAST`, `UNDER_FORECAST`,
   or `IN_RANGE` using a configurable `variance_pct` threshold (default 20%).
8. **Excel Writer** — writes the final reconciliation table.
9. **Pipeline-health summary** — a lightweight observability node (row counts
   in vs. out, null rate after the join, count of threshold breaches) so a
   planner can sanity-check the run without opening the output file.

## c) Data Dictionary

**raw_forecast** (source: planning tool export, grain: one row per sku/store/month)

| Column | Type | Nullable | Description | Example |
|---|---|---|---|---|
| sku | string | No | Stock-keeping unit code | `SKU-10234` |
| store_id | string | No | Store identifier | `ST-004` |
| month | string (YYYY-MM) | No | Forecast month | `2026-07` |
| forecast_qty | int | No | Forecasted units | `120` |

**raw_actuals** (source: ERP/POS export, grain: one row per sku/store/month)

| Column | Type | Nullable | Description | Example |
|---|---|---|---|---|
| sku | string | No | Stock-keeping unit code | `SKU-10234` |
| store_id | string | No | Store identifier | `ST-004` |
| month | string (YYYY-MM) | No | Actuals month | `2026-07` |
| actual_qty | int | No | Units actually sold | `98` |

**reconciliation_output** (grain: one row per sku/store/month, output of the pipeline)

| Column | Type | Nullable | Description | Example |
|---|---|---|---|---|
| sku | string | No | Stock-keeping unit code | `SKU-10234` |
| store_id | string | No | Store identifier | `ST-004` |
| month | string (YYYY-MM) | No | Reconciled month | `2026-07` |
| forecast_qty | int | No (0 if missing) | Forecasted units, 0 if SKU had no forecast | `120` |
| actual_qty | int | No (0 if missing) | Actual units sold, 0 if no sales recorded | `98` |
| variance | int | No | `actual_qty - forecast_qty` | `-22` |
| variance_pct | float | Yes (null if forecast_qty = 0) | `variance / forecast_qty` | `-0.183` |
| flag | string | No | `OVER_FORECAST` / `UNDER_FORECAST` / `IN_RANGE` | `UNDER_FORECAST` |

## d) Schema Design

Reference-implementation dataclasses / dtypes (`src/reconcile.py`), mirroring
what the KNIME table specs would be at each node:

```python
RAW_FORECAST_SCHEMA = {"sku": "string", "store_id": "string", "month": "string", "forecast_qty": "int64"}
RAW_ACTUALS_SCHEMA  = {"sku": "string", "store_id": "string", "month": "string", "actual_qty": "int64"}

RECONCILIATION_OUTPUT_SCHEMA = {
    "sku": "string",
    "store_id": "string",
    "month": "string",
    "forecast_qty": "int64",
    "actual_qty": "int64",
    "variance": "int64",
    "variance_pct": "float64",
    "flag": "string",
}

VARIANCE_PCT_THRESHOLD = 0.20  # +/-20% triggers OVER_FORECAST / UNDER_FORECAST
```

**Design choices:**

- **Grain = sku/store/month** on both inputs and output — matches how both
  source systems naturally export data, and is the smallest grain a planner
  can act on ("this SKU at this store was over-forecast").
- **Full outer join, not inner join** — an inner join would silently drop new
  SKUs (no forecast yet) and discontinued SKUs (no more actuals), which are
  exactly the rows a planner most needs to see.
- **`variance_pct` nullable, not zero-filled** — dividing by a zero forecast
  is undefined, not "0% variance"; leaving it null and relying on `flag`
  (computed separately, see below) keeps the semantics honest.
- **`flag` as a separate categorical column** rather than only the numeric
  `variance_pct`, so downstream BI tools (Power BI / Tableau) can filter and
  color by flag without re-deriving the threshold logic in every dashboard.
