from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data" / "raw" / "model"
OUTPUT = ROOT / "data" / "processed" / "model"

OUTPUT.mkdir(parents=True, exist_ok=True)


def save_table(name, df):
    path = OUTPUT / f"{name}.csv"
    df.to_csv(path, index=False)
    print(f"{name}: {len(df):,} rows")


# 1. Load staging tables
sessions = pd.read_csv(
    INPUT / "01_stg_sessions.csv",
    dtype={"session_key": "string", "user_key": "string"},
    keep_default_na=False,
    na_values=[""]
)

purchases = pd.read_csv(
    INPUT / "02_stg_purchase_events.csv",
    dtype={
        "transaction_id": "string",
        "session_key": "string",
        "user_key": "string"
    },
    keep_default_na=False,
    na_values=[""]
)

# 2. Validate transaction data
purchases["transaction_id"] = (
    purchases["transaction_id"].str.strip()
)

invalid_ids = purchases["transaction_id"].str.lower().isin(
    ["", "(not set)", "<other>", "null"]
)

purchases.loc[invalid_ids, "transaction_id"] = pd.NA

purchases["revenue_usd"] = pd.to_numeric(
    purchases["revenue_usd"], errors="coerce"
).replace([np.inf, -np.inf], np.nan)

purchases["invalid_revenue"] = (
    purchases["revenue_usd"].isna()
    | purchases["revenue_usd"].lt(0)
)

checks = (
    purchases.dropna(subset=["transaction_id"])
    .groupby("transaction_id")
    .agg(
        revenue_values=("revenue_usd", "nunique"),
        user_count=("user_key", "nunique"),
        invalid_revenue=("invalid_revenue", "any")
    )
)

purchases["quality_status"] = "eligible"

purchases.loc[
    purchases["transaction_id"].isna(),
    "quality_status"
] = "missing_transaction_id"

rules = [
    (
        "invalid_revenue",
        checks.index[checks["invalid_revenue"]]
    ),
    (
        "conflicting_revenue",
        checks.index[checks["revenue_values"] > 1]
    ),
    (
        "multiple_users",
        checks.index[checks["user_count"] > 1]
    )
]

for status, transaction_ids in rules:
    mask = (
        purchases["quality_status"].eq("eligible")
        & purchases["transaction_id"].isin(transaction_ids)
    )
    purchases.loc[mask, "quality_status"] = status

# 3. Deduplicate eligible transactions
eligible = purchases[
    purchases["quality_status"].eq("eligible")
].sort_values(
    [
        "purchase_timestamp_micros",
        "user_key",
        "session_key",
        "device_category",
        "acquisition_medium",
        "acquisition_source",
        "country",
        "total_item_quantity"
    ],
    na_position="last"
)

accepted_indices = eligible.drop_duplicates(
    subset=["transaction_id"],
    keep="first"
).index

purchases.loc[
    eligible.index, "quality_status"
] = "duplicate_transaction"

purchases.loc[
    accepted_indices, "quality_status"
] = "accepted"

orders = purchases[
    purchases["quality_status"].eq("accepted")
].copy()

orders["zero_revenue_flag"] = (
    orders["revenue_usd"].eq(0).astype(int)
)

# 4. Create date dimension
sessions["session_date"] = pd.to_datetime(
    sessions["session_date"]
)

orders["purchase_date"] = pd.to_datetime(
    orders["purchase_date"]
)

all_dates = pd.concat([
    sessions["session_date"],
    orders["purchase_date"]
])

assert all_dates.notna().all(), "Missing dates detected."

dim_date = pd.DataFrame({
    "date": pd.date_range(
        all_dates.min(),
        all_dates.max(),
        freq="D"
    )
})

dim_date["date_key"] = (
    dim_date["date"].dt.strftime("%Y%m%d").astype(int)
)

dim_date["year"] = dim_date["date"].dt.year
dim_date["quarter"] = dim_date["date"].dt.quarter
dim_date["month"] = dim_date["date"].dt.month
dim_date["month_name"] = dim_date["date"].dt.month_name()
dim_date["year_month"] = dim_date["date"].dt.strftime("%Y-%m")
dim_date["day_name"] = dim_date["date"].dt.day_name()

# 5. Create shared dimensions
dimension_rules = [
    ("dim_device", "device_key", ["device_category"]),
    ("dim_geo", "geo_key", ["country"]),
    (
        "dim_acquisition",
        "acquisition_key",
        ["acquisition_source", "acquisition_medium"]
    )
]

dimensions = {}

for name, key, columns in dimension_rules:
    for df in [sessions, orders]:
        for col in columns:
            df[col] = (
                df[col].astype("string")
                .fillna("Unknown")
                .str.strip()
                .replace("", "Unknown")
            )

    dimension = (
        pd.concat([
            sessions[columns],
            orders[columns]
        ], ignore_index=True)
        .drop_duplicates()
        .sort_values(columns)
        .reset_index(drop=True)
    )

    dimension.insert(0, key, range(1, len(dimension) + 1))

    dimensions[name] = dimension

    sessions = sessions.merge(
        dimension,
        on=columns,
        how="left",
        validate="many_to_one"
    )

    orders = orders.merge(
        dimension,
        on=columns,
        how="left",
        validate="many_to_one"
    )

# 6. Create fact tables
sessions["date_key"] = (
    sessions["session_date"]
    .dt.strftime("%Y%m%d")
    .astype(int)
)

orders["date_key"] = (
    orders["purchase_date"]
    .dt.strftime("%Y%m%d")
    .astype(int)
)

fact_sessions = sessions[[
    "session_key",
    "user_key",
    "date_key",
    "device_key",
    "geo_key",
    "acquisition_key",
    "event_count",
    "page_views",
    "purchase_events",
    "new_user_session",
    "added_to_cart",
    "began_checkout",
    "purchased",
    "funnel_view",
    "funnel_cart",
    "funnel_checkout",
    "funnel_purchase"
]].copy()

fact_purchases = orders[[
    "transaction_id",
    "user_key",
    "session_key",
    "purchase_timestamp_micros",
    "date_key",
    "device_key",
    "geo_key",
    "acquisition_key",
    "revenue_usd",
    "total_item_quantity",
    "zero_revenue_flag"
]].copy()

# 7. Data quality reconciliation
quality_reconciliation = (
    purchases.groupby("quality_status", as_index=False)
    .agg(
        purchase_events=("quality_status", "size"),
        event_revenue_usd=("revenue_usd", "sum")
    )
)

raw_revenue = purchases["revenue_usd"].sum()
validated_revenue = fact_purchases["revenue_usd"].sum()

quality_summary = pd.DataFrame([
    ("raw_purchase_events", len(purchases)),
    ("validated_orders", len(fact_purchases)),
    ("excluded_purchase_events", len(purchases) - len(fact_purchases)),
    ("raw_event_revenue_usd", round(raw_revenue, 2)),
    ("validated_revenue_usd", round(validated_revenue, 2)),
    ("excluded_event_revenue_usd", round(raw_revenue - validated_revenue, 2)),
    ("zero_revenue_orders", int(fact_purchases["zero_revenue_flag"].sum())),
    (
        "validated_average_order_value_usd",
        round(validated_revenue / len(fact_purchases), 2)
        if len(fact_purchases) else 0
    )
], columns=["metric", "value"])

# 8. Automated validation
assert fact_sessions["session_key"].notna().all()
assert fact_sessions["session_key"].is_unique
assert fact_purchases["transaction_id"].notna().all()
assert fact_purchases["transaction_id"].is_unique
assert fact_purchases["revenue_usd"].notna().all()
assert fact_purchases["revenue_usd"].ge(0).all()

for fact in [fact_sessions, fact_purchases]:
    assert fact[[
        "date_key", "device_key",
        "geo_key", "acquisition_key"
    ]].notna().all().all()

assert (
    fact_sessions["funnel_view"]
    >= fact_sessions["funnel_cart"]
).all()

assert (
    fact_sessions["funnel_cart"]
    >= fact_sessions["funnel_checkout"]
).all()

assert (
    fact_sessions["funnel_checkout"]
    >= fact_sessions["funnel_purchase"]
).all()

assert quality_reconciliation["purchase_events"].sum() == len(purchases)

assert np.isclose(
    quality_reconciliation["event_revenue_usd"].sum(),
    raw_revenue,
    atol=0.01,
    rtol=0
)

# 9. Export validated data model
save_table("dim_date", dim_date)

for name, dimension in dimensions.items():
    save_table(name, dimension)

save_table("fact_sessions", fact_sessions)
save_table("fact_purchases", fact_purchases)
save_table("quality_summary", quality_summary)
save_table("quality_reconciliation", quality_reconciliation)

save_table(
    "quarantined_purchase_events",
    purchases[purchases["quality_status"] != "accepted"]
)

print("\nAll transformation checks passed.")
print("\nBusiness KPI summary:")
print(quality_summary.to_string(index=False))
