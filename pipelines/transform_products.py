from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "data" / "processed" / "model"
SOURCE = ROOT / "data" / "raw" / "product" / "01_stg_product_events.csv"

PRODUCT_COLS = [
    "product_id",
    "product_name",
    "product_category",
    "product_brand"
]

JOIN_COLS = [
    "transaction_id",
    "purchase_timestamp_micros",
    "user_key",
    "session_key"
]

# 1. Read large product dataset in batches
activity_parts = []
purchase_parts = []
event_counts = {}

print("Processing product events in batches...")

for i, chunk in enumerate(
    pd.read_csv(
        SOURCE,
        chunksize=100_000,
        dtype={
            **{col: "string" for col in PRODUCT_COLS},
            "transaction_id": "string",
            "user_key": "string",
            "session_key": "string",
            "item_payload_key": "string",
            "event_timestamp": "Int64",
            "item_offset": "Int64"
        },
        keep_default_na=False,
        na_values=[""]
    ),
    start=1
):
    for event, count in chunk["event_name"].value_counts().items():
        event_counts[event] = event_counts.get(event, 0) + int(count)

    for col in PRODUCT_COLS:
        chunk[col] = (
            chunk[col]
            .fillna("Unknown")
            .str.strip()
            .replace("", "Unknown")
        )

    # Aggregate views and cart activity
    activity = chunk[
        chunk["event_name"].isin(["view_item", "add_to_cart"])
    ]

    if not activity.empty:
        grouped = (
            activity.groupby(
                ["event_date", *PRODUCT_COLS, "event_name"],
                dropna=False
            )
            .size()
            .reset_index(name="item_event_rows")
        )

        activity_parts.append(grouped)

    # Retain purchase records for reconciliation
    purchases = chunk[
        chunk["event_name"].eq("purchase")
    ].copy()

    if not purchases.empty:
        purchase_parts.append(purchases)

    print(f"Batch {i} processed")


# 2. Create daily product activity metrics
activity = (
    pd.concat(activity_parts, ignore_index=True)
    .groupby(
        ["event_date", *PRODUCT_COLS, "event_name"],
        as_index=False
    )["item_event_rows"]
    .sum()
    .pivot_table(
        index=["event_date", *PRODUCT_COLS],
        columns="event_name",
        values="item_event_rows",
        aggfunc="sum",
        fill_value=0
    )
    .reset_index()
)

activity.columns.name = None

for column in ["view_item", "add_to_cart"]:
    if column not in activity.columns:
        activity[column] = 0

activity = activity.rename(columns={
    "view_item": "view_item_rows",
    "add_to_cart": "cart_item_rows"
})

activity["date_key"] = (
    pd.to_datetime(activity["event_date"])
    .dt.strftime("%Y%m%d")
    .astype(int)
)

# 3. Read validated purchase transactions
orders = pd.read_csv(
    MODEL / "fact_purchases.csv",
    dtype={
        "transaction_id": "string",
        "purchase_timestamp_micros": "Int64",
        "user_key": "string",
        "session_key": "string"
    }
)

items = pd.concat(
    purchase_parts,
    ignore_index=True
).rename(columns={
    "event_timestamp": "purchase_timestamp_micros"
})

# Match only previously validated transactions
matched = items[
    items["transaction_id"].notna()
].merge(
    orders[
        JOIN_COLS + [
            "date_key",
            "device_key",
            "geo_key",
            "acquisition_key"
        ]
    ],
    on=JOIN_COLS,
    how="inner",
    validate="many_to_one"
)

# 4. Exclude ambiguous item payloads
payload_counts = (
    matched.groupby("transaction_id")["item_payload_key"]
    .nunique(dropna=False)
)

ambiguous_ids = payload_counts[
    payload_counts > 1
].index

missing_payload_ids = matched.loc[
    matched["item_payload_key"].isna(),
    "transaction_id"
].unique()

clean = matched[
    ~matched["transaction_id"].isin(ambiguous_ids)
    & ~matched["transaction_id"].isin(missing_payload_ids)
].copy()

before_dedup = len(clean)

clean = clean.drop_duplicates(
    subset=[
        "transaction_id",
        "item_payload_key",
        "item_offset"
    ]
)

duplicate_items_removed = before_dedup - len(clean)

assert len(clean) > 0, "No valid purchase items matched."


# 5. Validate item metrics
clean["quantity"] = pd.to_numeric(
    clean["quantity"], errors="coerce"
).replace([np.inf, -np.inf], np.nan)

clean["item_revenue_usd"] = pd.to_numeric(
    clean["item_revenue_usd"], errors="coerce"
).replace([np.inf, -np.inf], np.nan)

clean["quantity"] = clean["quantity"].where(
    clean["quantity"] > 0
)

clean["item_revenue_usd"] = clean[
    "item_revenue_usd"
].where(clean["item_revenue_usd"] >= 0)

clean["valid_quantity_flag"] = clean[
    "quantity"
].notna().astype(int)

clean["valid_revenue_flag"] = clean[
    "item_revenue_usd"
].notna().astype(int)


# 6. Build shared product dimension
dim_product = (
    pd.concat(
        [activity[PRODUCT_COLS], clean[PRODUCT_COLS]],
        ignore_index=True
    )
    .drop_duplicates()
    .sort_values(PRODUCT_COLS)
    .reset_index(drop=True)
)

dim_product.insert(
    0, "product_key", range(1, len(dim_product) + 1)
)

activity = activity.merge(
    dim_product,
    on=PRODUCT_COLS,
    how="left",
    validate="many_to_one"
)

clean = clean.merge(
    dim_product,
    on=PRODUCT_COLS,
    how="left",
    validate="many_to_one"
)


# 7. Create product fact tables
fact_product_activity = activity[[
    "date_key",
    "product_key",
    "view_item_rows",
    "cart_item_rows"
]].copy()

fact_purchase_items = clean[[
    "transaction_id",
    "item_offset",
    "user_key",
    "date_key",
    "device_key",
    "geo_key",
    "acquisition_key",
    "product_key",
    "quantity",
    "item_revenue_usd",
    "valid_quantity_flag",
    "valid_revenue_flag"
]].copy()


# 8. Reconcile product and transaction revenue
matched_order_ids = fact_purchase_items[
    "transaction_id"
].unique()

matched_order_revenue = orders.loc[
    orders["transaction_id"].isin(matched_order_ids),
    "revenue_usd"
].sum()

matched_item_revenue = fact_purchase_items[
    "item_revenue_usd"
].sum()

# Signed amounts can offset each other, so also measure absolute discrepancies.
item_totals = fact_purchase_items.groupby("transaction_id")["item_revenue_usd"].sum(min_count=1)
order_totals = orders.set_index("transaction_id")["revenue_usd"]
differences = (item_totals - order_totals.reindex(item_totals.index)).round(2)
viewed_keys = set(fact_product_activity.loc[
    fact_product_activity["view_item_rows"] > 0, "product_key"
])
sold_keys = set(fact_purchase_items["product_key"])

quality = pd.DataFrame([
    ("matched_orders_with_differences", int(differences.abs().ge(0.01).sum())),
    ("sum_absolute_order_differences_usd", round(differences.abs().sum(), 2)),
    ("viewed_and_sold_product_keys", len(viewed_keys & sold_keys)),
    ("source_product_event_rows", sum(event_counts.values())),
    ("source_purchase_item_rows", len(items)),
    ("matched_candidate_item_rows", len(matched)),
    ("ambiguous_purchase_transactions", len(ambiguous_ids)),
    ("duplicate_item_rows_removed", duplicate_items_removed),
    ("validated_purchase_item_rows", len(fact_purchase_items)),
    ("validated_orders", len(orders)),
    ("orders_with_matched_items", len(matched_order_ids)),
    ("orders_without_unambiguous_items", len(orders) - len(matched_order_ids)),
    ("invalid_item_revenue_rows", int((clean["valid_revenue_flag"] == 0).sum())),
    ("invalid_item_quantity_rows", int((clean["valid_quantity_flag"] == 0).sum())),
    ("matched_order_revenue_usd", round(matched_order_revenue, 2)),
    ("matched_item_revenue_usd", round(matched_item_revenue, 2)),
    (
        "item_minus_order_revenue_usd",
        round(matched_item_revenue - matched_order_revenue, 2)
    )
], columns=["metric", "value"])


# 9. Validate outputs
assert dim_product["product_key"].is_unique

assert not fact_purchase_items.duplicated(
    ["transaction_id", "item_offset"]
).any()

assert not fact_product_activity.duplicated(
    ["date_key", "product_key"]
).any()

assert set(
    fact_purchase_items["transaction_id"]
).issubset(set(orders["transaction_id"]))

assert fact_product_activity["view_item_rows"].sum() == (
    event_counts.get("view_item", 0)
)

assert fact_product_activity["cart_item_rows"].sum() == (
    event_counts.get("add_to_cart", 0)
)

for fact in [fact_product_activity, fact_purchase_items]:
    assert fact["product_key"].notna().all()
    assert set(fact["product_key"]).issubset(
        set(dim_product["product_key"])
    )


# Category reporting only. Keep raw IDs, paths and fact keys unchanged.
def reporting_category(path):
    parts = [x.strip() for x in str(path).split("/") if x.strip()]
    if len(parts) > 1 and parts[0] in {"Home", "Lifestyle"}:
        parts = parts[1:]
    return parts[0] if parts else "Unknown"


category_map = dim_product[["product_key", "product_category"]].copy()
category_map["reporting_category"] = category_map["product_category"].map(
    reporting_category
)


def summarize_categories(fact, metrics):
    linked = fact.merge(category_map, on="product_key", how="left", validate="many_to_one")
    if linked["reporting_category"].isna().any():
        raise ValueError("Unmapped product key")
    result = linked.groupby("reporting_category")[metrics].sum(min_count=1)
    for metric in metrics:
        if not np.isclose(result[metric].sum(), fact[metric].sum(), rtol=0, atol=0.01):
            raise ValueError(f"Category aggregation changed {metric}")
    return result


category_summary = summarize_categories(
    fact_product_activity, ["view_item_rows", "cart_item_rows"]
).join(
    summarize_categories(fact_purchase_items, ["quantity", "item_revenue_usd"]),
    how="outer", validate="one_to_one"
).reset_index()
# Leave absent observations blank. No SKU-level conversion is inferred.

# 10. Export tables
tables = {
    "dim_product": dim_product,
    "product_category_map": category_map,
    "category_summary": category_summary,
    "fact_product_activity": fact_product_activity,
    "fact_purchase_items": fact_purchase_items,
    "product_quality_summary": quality
}

for name, table in tables.items():
    table.to_csv(MODEL / f"{name}.csv", index=False)
    print(f"{name}: {len(table):,} rows")

print("\nProduct data validation completed.")
print(quality.to_string(index=False))
