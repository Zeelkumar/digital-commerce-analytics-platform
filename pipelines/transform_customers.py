from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "data/processed/model"
AS_OF_DATE = pd.Timestamp("2021-02-01")

sessions = pd.read_csv(
    MODEL / "fact_sessions.csv",
    dtype={"user_key": "string"}
)

purchases = pd.read_csv(
    MODEL / "fact_purchases.csv",
    dtype={"user_key": "string", "transaction_id": "string"}
)

sessions["session_date"] = pd.to_datetime(
    sessions["date_key"].astype(str),
    format="%Y%m%d"
)

purchases["purchase_date"] = pd.to_datetime(
    purchases["date_key"].astype(str),
    format="%Y%m%d"
)

# Customer engagement
engagement = (
    sessions.groupby("user_key")
    .agg(
        first_session_date=("session_date", "min"),
        last_session_date=("session_date", "max"),
        total_sessions=("session_key", "nunique"),
        total_page_views=("page_views", "sum"),
        purchase_sessions=("purchased", "sum")
    )
    .reset_index()
)

# Validated purchase behaviour
purchase_summary = (
    purchases.groupby("user_key")
    .agg(
        frequency=("transaction_id", "nunique"),
        monetary_usd=("revenue_usd", "sum"),
        first_purchase_date=("purchase_date", "min"),
        last_purchase_date=("purchase_date", "max")
    )
    .reset_index()
)

customers = engagement.merge(
    purchase_summary,
    on="user_key",
    how="outer",
    validate="one_to_one"
)

for col in [
    "total_sessions",
    "total_page_views",
    "purchase_sessions",
    "frequency"
]:
    customers[col] = customers[col].fillna(0).astype(int)

customers["monetary_usd"] = (
    customers["monetary_usd"].fillna(0)
)

# RFM metrics
customers["recency_days"] = (
    AS_OF_DATE - customers["last_purchase_date"]
).dt.days

customers["average_order_value_usd"] = (
    customers["monetary_usd"]
    .div(customers["frequency"].replace(0, np.nan))
    .round(2)
)

# Customer segmentation
customers["customer_segment"] = np.select(
    [
        customers["frequency"].eq(0),
        customers["frequency"].eq(1),
        customers["frequency"].ge(2)
    ],
    [
        "No validated purchase",
        "One-time purchaser",
        "Repeat purchaser"
    ],
    default="Unknown"
)

customers["cohort_month"] = (
    customers["first_session_date"]
    .dt.to_period("M")
    .astype("string")
)

customers.to_csv(
    MODEL / "customer_summary.csv",
    index=False
)

# Customer segment performance
segments = (
    customers.groupby("customer_segment")
    .agg(
        customers=("user_key", "nunique"),
        sessions=("total_sessions", "sum"),
        validated_orders=("frequency", "sum"),
        revenue_usd=("monetary_usd", "sum")
    )
    .reset_index()
)

segments["revenue_per_customer_usd"] = (
    segments["revenue_usd"] / segments["customers"]
).round(2)

segments.to_csv(
    MODEL / "customer_segments.csv",
    index=False
)

# Monthly cohort retention
activity = sessions[
    ["user_key", "session_date"]
].dropna().copy()

activity["activity_month"] = (
    activity["session_date"].dt.to_period("M")
)

activity = activity[
    ["user_key", "activity_month"]
].drop_duplicates()

activity["cohort_month"] = (
    activity.groupby("user_key")["activity_month"]
    .transform("min")
)

activity["month_offset"] = (
    (activity["activity_month"].dt.year -
     activity["cohort_month"].dt.year) * 12
    + activity["activity_month"].dt.month
    - activity["cohort_month"].dt.month
)

cohorts = (
    activity.groupby(
        ["cohort_month", "activity_month", "month_offset"]
    )["user_key"]
    .nunique()
    .reset_index(name="active_users")
)

cohort_sizes = (
    activity.groupby("cohort_month")["user_key"]
    .nunique()
    .reset_index(name="cohort_size")
)

cohorts = cohorts.merge(
    cohort_sizes,
    on="cohort_month",
    validate="many_to_one"
)

cohorts["retention_rate_pct"] = (
    cohorts["active_users"] /
    cohorts["cohort_size"] * 100
).round(2)

cohorts.to_csv(
    MODEL / "customer_cohorts.csv",
    index=False
)

# Validation
assert customers["user_key"].is_unique

assert customers["total_sessions"].sum() == (
    sessions["user_key"].notna().sum()
)

assert customers["frequency"].sum() == (
    purchases.loc[
        purchases["user_key"].notna(),
        "transaction_id"
    ].nunique()
)

assert np.isclose(
    customers["monetary_usd"].sum(),
    purchases.loc[
        purchases["user_key"].notna(),
        "revenue_usd"
    ].sum()
)

assert cohorts["retention_rate_pct"].between(0, 100).all()

purchasers = customers["frequency"].gt(0).sum()
repeat_customers = customers["frequency"].ge(2).sum()

print("\nCUSTOMER ANALYTICS SUMMARY")
print("-" * 45)
print("Observed customers:", len(customers))
print("Validated purchasing customers:", purchasers)
print("Repeat purchasing customers:", repeat_customers)

if purchasers:
    print(
        "Repeat customer rate:",
        round(repeat_customers / purchasers * 100, 2),
        "%"
    )

print(
    "Customer-linked revenue (USD):",
    round(customers["monetary_usd"].sum(), 2)
)

print("\nCUSTOMER SEGMENTS")
print(segments.to_string(index=False))

print("\nCOHORT RETENTION")
print(cohorts.to_string(index=False))

print("\nAll customer validation checks passed.")
