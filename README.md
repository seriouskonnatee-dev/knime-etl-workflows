# KNIME Demand-Planning Reconciliation ETL

Documentation-first repo for a KNIME ETL workflow that reconciles a monthly
demand *forecast* export against monthly *actuals* to flag over/under-forecast
SKUs -- the kind of low-code Excel-Reader -> clean -> join -> aggregate ->
output pipeline commonly built in KNIME for demand planning.

**Design doc first:** see [`docs/design.md`](docs/design.md) for the problem
statement, the full node-by-node flow diagram, the data dictionary, and the
schema design decisions -- read that before anything else in this repo.

## Why this repo is documentation-first

This session does not have access to Don's actual KNIME Analytics Platform
desktop app, so the real KNIME canvas can't be captured or exported here.
Instead:

- `docs/design.md` and `diagrams/node_graph.mmd` document the exact node
  graph (Excel Reader -> Missing Value -> String Manipulation -> Joiner ->
  GroupBy -> Math Formula -> Rule Engine -> Excel Writer) node-by-node, so
  anyone reading the repo understands precisely what the KNIME workflow does
  and why, without needing KNIME installed.
- `src/reconcile.py` is a **pandas reference implementation of that exact
  same logic**, so the repo is still runnable and produces real, verifiable
  output rather than being purely descriptive.
- `knwf/` and `screenshots/` are placeholders -- **Don can drop in the real
  `.knwf` workflow export and KNIME canvas screenshots later** to make this
  repo fully authentic (see the `PLACEHOLDER.md` in each folder for exactly
  what to add and how to export it from KNIME).

## What this demonstrates

- Low-code ETL design (KNIME node graph) translated into clear written
  documentation and diagrams for a non-KNIME audience
- Data cleaning judgment: why a full outer join (not inner), why missing
  values are zero-filled instead of dropped, why join keys need normalization
- Variance/exception-flagging logic applied to a real demand-planning use case
- A runnable reference implementation with a pytest suite, so the described
  logic is verifiably correct

## Repo structure

```
knime-etl-workflows/
├── docs/
│   └── design.md                 # problem statement, node graph, data dictionary, schema
├── diagrams/
│   └── node_graph.mmd            # standalone Mermaid source for the node graph
├── src/
│   ├── generate_sample_data.py   # synthetic forecast + actuals generator
│   └── reconcile.py              # pandas reference implementation of the KNIME logic
├── sample_data/
│   ├── raw_forecast.csv
│   ├── raw_actuals.csv
│   └── reconciliation_output.csv # output of running reconcile.py
├── tests/
│   └── test_reconcile.py
├── knwf/
│   └── PLACEHOLDER.md            # drop the real .knwf export here later
├── screenshots/
│   └── PLACEHOLDER.md            # drop real KNIME canvas screenshots here later
├── requirements.txt
└── .gitignore
```

## How to run

```bash
pip install -r requirements.txt

# regenerate the synthetic source exports (optional -- sample_data/ is already committed)
python src/generate_sample_data.py

# run the reconciliation pipeline (mirrors the KNIME node graph step-by-step)
python src/reconcile.py

# run the test suite
pytest tests/ -v
```

## Node-by-node flow

See `docs/design.md` section (b) for the full explanation. Summary:

Excel Reader (x2) -> Missing Value -> String Manipulation -> Joiner (full outer)
-> GroupBy -> Math Formula (variance) -> Rule Engine (flag) -> Excel Writer,
with a lightweight pipeline-health summary node alongside the writer.

## Adding the real KNIME artifacts

To make this repo fully authentic once you're back at your KNIME desktop:

1. Build the workflow in KNIME Analytics Platform following the node graph
   in `docs/design.md`.
2. Export it: right-click in KNIME Explorer -> "Export KNIME Workflow..." ->
   save into `knwf/`.
3. Take screenshots of the full canvas and any interesting node
   configurations (Joiner, Rule Engine) -> save into `screenshots/`.
4. Link the screenshots from this README.

## Caveats

- All data is synthetic (`src/generate_sample_data.py`, seeded for reproducibility).
- The KNIME canvas itself is documented, not exported, pending the steps above.
