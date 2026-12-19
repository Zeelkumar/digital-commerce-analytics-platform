from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "data" / "processed" / "model"
EXPLORE = ROOT / "data" / "processed" / "exploration"


def test_event_reconciliation():
    overview = pd.read_csv(
        EXPLORE / "01_dataset_overview.csv"
    ).iloc[0]

    events = pd.read_csv(
        EXPLORE / "02_event_analysis.csv"
    )

    assert events["total_events"].sum() == overview["total_events"]


def test_session_grain():
    sessions = pd.read_csv(MODEL / "fact_sessions.csv")

    source = pd.read_csv(
        EXPLORE / "03_session_analysis.csv"
    ).iloc[0]

    assert sessions["session_key"].notna().all()
    assert sessions["session_key"].is_unique
    assert len(sessions) == source["total_sessions"]
    assert sessions["purchased"].sum() == source["purchase_sessions"]


def test_sequential_funnel():
    sessions = pd.read_csv(MODEL / "fact_sessions.csv")

    source = pd.read_csv(
        EXPLORE / "04_sequential_funnel.csv"
    ).iloc[0]

    mapping = {
        "funnel_view": "viewed_product",
        "funnel_cart": "added_to_cart",
        "funnel_checkout": "began_checkout",
        "funnel_purchase": "completed_purchase"
    }

    for column, metric in mapping.items():
        assert sessions[column].isin([0, 1]).all()
        assert sessions[column].sum() == source[metric]

    assert (sessions["funnel_view"] >= sessions["funnel_cart"]).all()
    assert (sessions["funnel_cart"] >= sessions["funnel_checkout"]).all()
    assert (sessions["funnel_checkout"] >= sessions["funnel_purchase"]).all()


def test_transaction_grain():
    purchases = pd.read_csv(
        MODEL / "fact_purchases.csv",
        dtype={"transaction_id": "string"}
    )

    assert purchases["transaction_id"].notna().all()
    assert purchases["transaction_id"].is_unique
    assert purchases["revenue_usd"].notna().all()
    assert (purchases["revenue_usd"] >= 0).all()


def test_dimension_integrity():
    relationships = {
        "date_key": "dim_date",
        "device_key": "dim_device",
        "geo_key": "dim_geo",
        "acquisition_key": "dim_acquisition"
    }

    for fact_name in ["fact_sessions", "fact_purchases"]:
        fact = pd.read_csv(MODEL / f"{fact_name}.csv")

        for key, dimension_name in relationships.items():
            dimension = pd.read_csv(
                MODEL / f"{dimension_name}.csv"
            )

            assert dimension[key].is_unique
            assert dimension[key].notna().all()
            assert fact[key].notna().all()
            assert set(fact[key]).issubset(set(dimension[key]))


def test_purchase_reconciliation():
    source = pd.read_csv(
        EXPLORE / "05_purchase_quality.csv"
    ).iloc[0]

    accepted = pd.read_csv(MODEL / "fact_purchases.csv")

    rejected = pd.read_csv(
        MODEL / "quarantined_purchase_events.csv"
    )

    reconciliation = pd.read_csv(
        MODEL / "quality_reconciliation.csv"
    )

    assert len(accepted) + len(rejected) == source["purchase_events"]

    assert (
        reconciliation["purchase_events"].sum()
        == source["purchase_events"]
    )

    assert np.isclose(
        accepted["revenue_usd"].sum()
        + rejected["revenue_usd"].sum(),
        source["raw_event_revenue_usd"],
        atol=0.01,
        rtol=0
    )


def test_rejected_transactions():
    accepted = pd.read_csv(
        MODEL / "fact_purchases.csv",
        dtype={"transaction_id": "string"}
    )

    rejected = pd.read_csv(
        MODEL / "quarantined_purchase_events.csv",
        dtype={"transaction_id": "string"}
    )

    invalid_statuses = [
        "invalid_revenue",
        "conflicting_revenue",
        "multiple_users"
    ]

    invalid_ids = rejected.loc[
        rejected["quality_status"].isin(invalid_statuses),
        "transaction_id"
    ].dropna()

    assert set(accepted["transaction_id"]).isdisjoint(
        set(invalid_ids)
    )
