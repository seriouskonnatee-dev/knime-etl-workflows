"""
Pandas reference implementation of the KNIME demand-planning reconciliation
workflow documented node-by-node in docs/design.md.

This exists so the repo is *runnable*, not just descriptive: the actual KNIME
canvas can't be exported from this session (no access to Don's KNIME desktop
app), but the exact same eight-step logic -- read, clean, normalize, join,
aggregate, compute variance, flag, write -- is implemented here in pandas so
a clone of this repo produces real, verifiable reconciliation output.

Usage:
    python src/generate_sample_data.py
    python src/reconcile.py
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
SAMPLE_DATA_DIR = BASE_DIR / "sample_data"

VARIANCE_PCT_THRESHOLD = 0.20  # +/-20% triggers OVER_FORECAST / UNDER_FORECAST


def _normalize(df: pd.DataFrame, key_cols: list[str]) -> pd.DataFrame:
    """Node 3: String Manipulation -- trim + uppercase join keys."""
    df = df.copy()
    for col in key_cols:
        df[col] = df[col].astype(str).str.strip().str.upper()
    return df


def load_sources() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Node 1 (Excel Reader x2)."""
    forecast = pd.read_csv(SAMPLE_DATA_DIR / "raw_forecast.csv", dtype={"forecast_qty": "int64"})
    actuals = pd.read_csv(SAMPLE_DATA_DIR / "raw_actuals.csv", dtype={"actual_qty": "int64"})
    return forecast, actuals


def clean(forecast: pd.DataFrame, actuals: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Node 2 (Missing Value) + Node 3 (String Manipulation)."""
    forecast = forecast.dropna(subset=["sku", "store_id", "month"])
    actuals = actuals.dropna(subset=["sku", "store_id", "month"])
    forecast = _normalize(forecast, ["sku", "store_id", "month"])
    actuals = _normalize(actuals, ["sku", "store_id", "month"])
    return forecast, actuals


def join_and_aggregate(forecast: pd.DataFrame, actuals: pd.DataFrame) -> pd.DataFrame:
    """Node 4 (Joiner, full outer) + Node 5 (GroupBy)."""
    key_cols = ["sku", "store_id", "month"]
    forecast_agg = forecast.groupby(key_cols, as_index=False)["forecast_qty"].sum()
    actuals_agg = actuals.groupby(key_cols, as_index=False)["actual_qty"].sum()

    merged = forecast_agg.merge(actuals_agg, on=key_cols, how="outer")
    merged["forecast_qty"] = merged["forecast_qty"].fillna(0).astype("int64")
    merged["actual_qty"] = merged["actual_qty"].fillna(0).astype("int64")
    return merged


def compute_variance_and_flag(df: pd.DataFrame, threshold: float = VARIANCE_PCT_THRESHOLD) -> pd.DataFrame:
    """Node 6 (Math Formula) + Node 7 (Rule Engine)."""
    df = df.copy()
    df["variance"] = df["actual_qty"] - df["forecast_qty"]
    df["variance_pct"] = df.apply(
        lambda r: (r["variance"] / r["forecast_qty"]) if r["forecast_qty"] > 0 else pd.NA, axis=1
    )

    def flag(row) -> str:
        if pd.isna(row["variance_pct"]):
            return "NO_FORECAST" if row["forecast_qty"] == 0 else "IN_RANGE"
        if row["variance_pct"] > threshold:
            return "UNDER_FORECAST"  # actual exceeded forecast by more than threshold
        if row["variance_pct"] < -threshold:
            return "OVER_FORECAST"  # actual fell short of forecast by more than threshold
        return "IN_RANGE"

    df["flag"] = df.apply(flag, axis=1)
    return df


def pipeline_health_summary(raw_forecast_rows: int, raw_actuals_rows: int, output: pd.DataFrame) -> dict:
    """Node 9: lightweight pipeline-health / observability summary."""
    return {
        "raw_forecast_rows_in": raw_forecast_rows,
        "raw_actuals_rows_in": raw_actuals_rows,
        "reconciled_rows_out": len(output),
        "null_variance_pct_rows": int(output["variance_pct"].isna().sum()),
        "over_forecast_count": int((output["flag"] == "OVER_FORECAST").sum()),
        "under_forecast_count": int((output["flag"] == "UNDER_FORECAST").sum()),
        "in_range_count": int((output["flag"] == "IN_RANGE").sum()),
        "no_forecast_count": int((output["flag"] == "NO_FORECAST").sum()),
    }


def run() -> pd.DataFrame:
    forecast, actuals = load_sources()
    n_forecast_in, n_actuals_in = len(forecast), len(actuals)

    forecast, actuals = clean(forecast, actuals)
    merged = join_and_aggregate(forecast, actuals)
    output = compute_variance_and_flag(merged)

    health = pipeline_health_summary(n_forecast_in, n_actuals_in, output)
    print("Pipeline health summary:")
    for k, v in health.items():
        print(f"  {k}: {v}")

    out_path = SAMPLE_DATA_DIR / "reconciliation_output.csv"
    output.sort_values(["month", "store_id", "sku"]).to_csv(out_path, index=False)
    print(f"Wrote {out_path}")
    return output


if __name__ == "__main__":
    run()
