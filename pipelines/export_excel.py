from pathlib import Path
import pandas as pd

from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "data/processed/model"
EXPLORATION = ROOT / "data/processed/exploration"
OUTPUT = ROOT / "reports/digital_commerce_report.xlsx"

sessions = pd.read_csv(MODEL / "fact_sessions.csv")
orders = pd.read_csv(MODEL / "fact_purchases.csv")
customers = pd.read_csv(MODEL / "customer_summary.csv")
activity = pd.read_csv(MODEL / "fact_product_activity.csv")
items = pd.read_csv(MODEL / "fact_purchase_items.csv")
products = pd.read_csv(MODEL / "dim_product.csv")

# Executive KPIs
overview = pd.DataFrame({
    "Metric": [
        "Observed Customers",
        "Total Sessions",
        "Purchase Sessions",
        "Session Conversion Rate (%)",
        "Validated Orders",
        "Validated Revenue (USD)",
        "Average Order Value (USD)",
        "Purchasing Customers",
        "Repeat Customers",
        "Repeat Customer Rate (%)"
    ],
    "Value": [
        len(customers),
        len(sessions),
        sessions["purchased"].sum(),
        round(sessions["purchased"].mean() * 100, 2),
        len(orders),
        round(orders["revenue_usd"].sum(), 2),
        round(orders["revenue_usd"].mean(), 2),
        customers["frequency"].gt(0).sum(),
        customers["frequency"].ge(2).sum(),
        round(
            customers["frequency"].ge(2).sum() /
            customers["frequency"].gt(0).sum() * 100,
            2
        )
    ]
})

# Daily performance
daily_sessions = (
    sessions.groupby("date_key")
    .agg(
        sessions=("session_key", "nunique"),
        purchase_sessions=("purchased", "sum")
    )
    .reset_index()
)

daily_orders = (
    orders.groupby("date_key")
    .agg(
        validated_orders=("transaction_id", "nunique"),
        revenue_usd=("revenue_usd", "sum")
    )
    .reset_index()
)

daily = daily_sessions.merge(
    daily_orders,
    on="date_key",
    how="outer"
).fillna(0)

daily["conversion_rate_pct"] = (
    daily["purchase_sessions"] /
    daily["sessions"].replace(0, float("nan")) * 100
).round(2)

daily["date"] = pd.to_datetime(
    daily["date_key"].astype(int).astype(str),
    format="%Y%m%d"
)

daily = daily.drop(columns="date_key")
daily = daily[["date"] + [
    col for col in daily.columns if col != "date"
]]

# Product performance
product_activity = (
    activity.groupby("product_key")
    .agg(
        product_view_rows=("view_item_rows", "sum"),
        cart_item_rows=("cart_item_rows", "sum")
    )
    .reset_index()
)

product_sales = (
    items.groupby("product_key")
    .agg(
        units_sold=("quantity", "sum"),
        item_revenue_usd=("item_revenue_usd", "sum"),
        orders=("transaction_id", "nunique")
    )
    .reset_index()
)

product_report = (
    products.merge(
        product_activity,
        on="product_key",
        how="left"
    )
    .merge(
        product_sales,
        on="product_key",
        how="left"
    )
)

numeric_columns = [
    "product_view_rows",
    "cart_item_rows",
    "units_sold",
    "item_revenue_usd",
    "orders"
]

product_report[numeric_columns] = (
    product_report[numeric_columns].fillna(0)
)

product_report = product_report.sort_values(
    "item_revenue_usd",
    ascending=False
)

# Report worksheets
sheets = {
    "Executive Summary": overview,
    "Daily Performance": daily,
    "Conversion Funnel": pd.read_csv(
        EXPLORATION / "04_sequential_funnel.csv"
    ),
    "Event Analysis": pd.read_csv(
        EXPLORATION / "02_event_analysis.csv"
    ),
    "Device and Channel": pd.read_csv(
        EXPLORATION / "06_segment_performance.csv"
    ),
    "Product Performance": product_report,
    "Customer Segments": pd.read_csv(
        MODEL / "customer_segments.csv"
    ),
    "Cohort Retention": pd.read_csv(
        MODEL / "customer_cohorts.csv"
    ),
    "Purchase Quality": pd.read_csv(
        MODEL / "quality_summary.csv"
    ),
    "Product Quality": pd.read_csv(
        MODEL / "product_quality_summary.csv"
    )
}

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:

    for index, (name, dataframe) in enumerate(sheets.items()):

        dataframe.to_excel(
            writer,
            sheet_name=name,
            index=False
        )

        ws = writer.sheets[name]

        ws.freeze_panes = "A2"
        ws.sheet_view.showGridLines = False

        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(
                "solid",
                fgColor="17365D"
            )
            cell.alignment = Alignment(
                vertical="center",
                wrap_text=True
            )

        ws.row_dimensions[1].height = 32

        for column in ws.columns:
            width = max(
                len(str(cell.value or ""))
                for cell in column
            )

            ws.column_dimensions[
                get_column_letter(column[0].column)
            ].width = min(max(width + 3, 15), 45)

        if len(dataframe) > 0:
            table = Table(
                displayName=f"ReportTable{index + 1}",
                ref=ws.dimensions
            )

            table.tableStyleInfo = TableStyleInfo(
                name="TableStyleMedium2",
                showRowStripes=True
            )

            ws.add_table(table)

        for col_idx, header in enumerate(
            dataframe.columns, start=1
        ):
            if "usd" in str(header).lower():
                for cell in ws.iter_cols(
                    min_col=col_idx,
                    max_col=col_idx,
                    min_row=2
                ):
                    for value in cell:
                        value.number_format = '$#,##0.00'

            elif str(header).endswith("_pct"):
                for cell in ws.iter_cols(
                    min_col=col_idx,
                    max_col=col_idx,
                    min_row=2
                ):
                    for value in cell:
                        value.number_format = '0.00"%"'

print("Excel report generated successfully.")
print("Worksheets:", len(sheets))
print("Output:", OUTPUT)
