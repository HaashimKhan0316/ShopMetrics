
import sys
from pathlib import Path
import sqlite3

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1])
)

from analytics import (
    DB,
    ordered_sessions,
    funnel_analysis,
    calculate_kpis,
    sales_2026
)

from basket_analysis import basket_analysis
from live_simulator import generate_session


def test_database_integrity():

    with sqlite3.connect(DB) as conn:
        assert conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0] == "ok"


def test_session_uniqueness():

    sessions = ordered_sessions()

    assert sessions["session_key"].is_unique
    assert len(sessions) > 0


def test_funnel_order():

    funnel = funnel_analysis(
        ordered_sessions()
    )

    assert funnel["sessions"].is_monotonic_decreasing


def test_sql_python_funnel_agreement():

    sql = (
        DB.parents[2] / "SQL/03_ordered_funnel.sql"
    ).read_text()

    with sqlite3.connect(DB) as conn:
        counts = [
            row[1]
            for row in conn.execute(sql).fetchall()
        ]

    expected = funnel_analysis(
        ordered_sessions()
    )["sessions"].tolist()

    assert counts == expected


def test_kpi_ranges():

    kpis = calculate_kpis(
        ordered_sessions()
    )

    assert 0 <= kpis["Conversion Rate (%)"] <= 100
    assert 0 <= kpis["Cart Abandonment (%)"] <= 100


def test_sales_year():

    sales = sales_2026()

    assert len(sales) > 0
    assert (sales["year"].astype(int) == 2026).all()


def test_basket_metrics():

    rules = basket_analysis()

    assert rules["support"].between(0, 1).all()
    assert rules["confidence"].between(0, 1).all()
    assert (rules["lift"] > 1).all()


def test_simulation():

    for _ in range(100):

        session = generate_session()

        assert session["data_source"] == "SIMULATED"

        if session["purchase"]:
            assert session["cart"] == 1
            assert session["revenue_usd"] > 0
        else:
            assert session["revenue_usd"] == 0
