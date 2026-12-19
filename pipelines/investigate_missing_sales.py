from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "data" / "processed" / "model"

orders = pd.read_csv(MODEL / "fact_purchases.csv")
sessions = pd.read_csv(MODEL / "fact_sessions.csv")
rejected = pd.read_csv(MODEL / "quarantined_purchase_events.csv")

rejected["date_key"] = pd.to_datetime(
    rejected["purchase_date"]
).dt.strftime("%Y%m%d").astype(int)

missing_dates = sorted(
    set(sessions["date_key"]) - set(orders["date_key"])
)

print("\nDATES WITHOUT VALIDATED ORDERS")
print(missing_dates)

print("\nPURCHASE SESSIONS BY DATE")
print(
    sessions[sessions["date_key"].isin(missing_dates)]
    .groupby("date_key")["purchased"]
    .sum()
)

print("\nREJECTED PURCHASE ANALYSIS")

analysis = (
    rejected[rejected["date_key"].isin(missing_dates)]
    .groupby(["date_key", "quality_status"])
    .agg(
        rejected_events=("quality_status", "size"),
        rejected_revenue_usd=("revenue_usd", "sum")
    )
    .reset_index()
)

print(analysis.to_string(index=False))

analysis.to_csv(
    MODEL / "missing_sales_analysis.csv",
    index=False
)

print("\nOVERALL REJECTION SUMMARY")

print(
    rejected.groupby("quality_status")
    .agg(
        events=("quality_status", "size"),
        revenue_usd=("revenue_usd", "sum")
    )
    .to_string()
)