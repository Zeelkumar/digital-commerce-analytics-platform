from pathlib import Path
import pandas as pd

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.worksheet.table import Table, TableColumn
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "data/processed/model"
OUTPUT = MODEL / "powerbi_semantic_model.xlsx"

table_names = [
    "dim_date",
    "dim_device",
    "dim_geo",
    "dim_acquisition",
    "dim_product",
    "fact_sessions",
    "fact_purchases",
    "fact_product_activity",
    "fact_purchase_items",
    "customer_summary",
    "customer_cohorts"
]

tables = {}

for name in table_names:
    tables[name] = pd.read_csv(
        MODEL / f"{name}.csv",
        keep_default_na=False,
        na_values=[""],
        dtype={
            "user_key": "string",
            "transaction_id": "string",
            "product_id": "string"
        }
    )

    print(f"Loaded {name}: {len(tables[name]):,} rows")

# Replace hashed user identifiers with numeric surrogate keys.
customer_ids = tables["customer_summary"]["user_key"]

customer_lookup = {
    value: index
    for index, value in enumerate(customer_ids, start=1)
}

for name in [
    "customer_summary",
    "fact_sessions",
    "fact_purchases",
    "fact_purchase_items"
]:
    df = tables[name]

    df["customer_key"] = (
        df["user_key"]
        .map(customer_lookup)
        .astype("Int64")
    )

    df.drop(columns="user_key", inplace=True)

# Replace original transaction identifiers.
order_ids = tables["fact_purchases"]["transaction_id"]

order_lookup = {
    value: index
    for index, value in enumerate(order_ids, start=1)
}

for name in ["fact_purchases", "fact_purchase_items"]:
    df = tables[name]

    df["order_key"] = (
        df["transaction_id"]
        .map(order_lookup)
        .astype("Int64")
    )

    assert df["order_key"].notna().all()

    df.drop(columns="transaction_id", inplace=True)

# Session grain is preserved without uploading hashed session IDs.
tables["fact_sessions"]["session_id"] = range(
    1, len(tables["fact_sessions"]) + 1
)

for df in tables.values():
    df.drop(
        columns=["session_key", "purchase_timestamp_micros"],
        errors="ignore",
        inplace=True
    )

# Ensure session indicators are numeric for DAX.
for col in [
    "purchased",
    "added_to_cart",
    "began_checkout",
    "funnel_view",
    "funnel_cart",
    "funnel_checkout",
    "funnel_purchase"
]:
    tables["fact_sessions"][col] = (
        tables["fact_sessions"][col].astype(int)
    )

tables["dim_date"]["date"] = pd.to_datetime(
    tables["dim_date"]["date"]
)

# Write efficiently to Excel using streaming mode.
wb = Workbook(write_only=True)

for name, df in tables.items():

    ws = wb.create_sheet(name)
    headers = list(df.columns)

    ws.append(headers)

    for row in df.itertuples(index=False, name=None):

        values = []

        for value in row:
            if pd.isna(value):
                values.append(None)

            elif isinstance(value, str):
                cell = WriteOnlyCell(ws, value=value)
                cell.data_type = "s"
                values.append(cell)

            else:
                values.append(value)

        ws.append(values)

    last_column = get_column_letter(len(headers))

    table = Table(
        displayName=name,
        ref=f"A1:{last_column}{len(df) + 1}"
    )

    table.tableColumns = [
        TableColumn(id=i, name=header)
        for i, header in enumerate(headers, start=1)
    ]

    ws.add_table(table)

    print(f"Exported {name}")

wb.save(OUTPUT)

print("\nPower BI import workbook created.")
print("Tables:", len(tables))
print("File:", OUTPUT)
print("Size (MB):", round(OUTPUT.stat().st_size / 1024**2, 2))
