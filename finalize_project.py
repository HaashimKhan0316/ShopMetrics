from pathlib import Path
import sqlite3
import shutil
import subprocess
import sys
import pandas as pd

from analytics import (
    ordered_sessions,
    calculate_kpis,
    funnel_analysis,
    segmentation,
    acquisition_analysis,
    sales_2026
)

from basket_analysis import (
    basket_analysis,
    upsell_recommendations
)

BASE = Path(__file__).resolve().parent
DB = BASE / "DATA/processed/shopmetrics.db"
REPORTS = BASE / "REPORTS"
SQL = BASE / "SQL"
TESTS = BASE / "tests"

for folder in [REPORTS, SQL, TESTS]:
    folder.mkdir(exist_ok=True)

print("\nSHOPMETRICS - FINAL PROJECT BUILD")

# 1. Fix Streamlit warnings

app = BASE / "app.py"
code = app.read_text()

code = code.replace(
    "use_container_width=True",
    'width="stretch"'
)

app.write_text(code)

# 2. Professional dashboard theme

config = BASE / ".streamlit"
config.mkdir(exist_ok=True)

(config / "config.toml").write_text("""
[theme]
primaryColor = "#2563EB"
backgroundColor = "#0F172A"
secondaryBackgroundColor = "#1E293B"
textColor = "#F8FAFC"
font = "sans serif"
""")

# 3. Database validation

with sqlite3.connect(DB) as conn:

    integrity = conn.execute(
        "PRAGMA integrity_check"
    ).fetchone()[0]

    assert integrity == "ok"

    tables = pd.read_sql_query("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
        ORDER BY name
    """, conn)

print("Database integrity: PASSED")

# 4. Generate analytics reports

sessions = ordered_sessions()
kpis = calculate_kpis(sessions)
funnel = funnel_analysis(sessions)

pd.DataFrame(
    list(kpis.items()),
    columns=["Metric", "Value"]
).to_csv(
    REPORTS / "KPI_Summary.csv",
    index=False
)

funnel.to_csv(
    REPORTS / "Conversion_Funnel.csv",
    index=False
)

funnel.iloc[2:].to_csv(
    REPORTS / "Checkout_Friction.csv",
    index=False
)

for dimension in [
    "device_type",
    "country",
    "city",
    "traffic_source",
    "traffic_medium"
]:

    segmentation(
        sessions, dimension
    ).to_csv(
        REPORTS / f"Segment_{dimension}.csv",
        index=False
    )

campaigns = acquisition_analysis()

campaigns.to_csv(
    REPORTS / "Campaign_Analytics.csv",
    index=False
)

sales = sales_2026()

sales.to_csv(
    REPORTS / "Sales_2026.csv",
    index=False
)

print("Analytics reports generated.")

# 5. Basket and merchandise reports

rules = basket_analysis()
upsells = upsell_recommendations()

rules.to_csv(
    REPORTS / "Basket_Association_Rules.csv",
    index=False
)

upsells.to_csv(
    REPORTS / "Upsell_Recommendations.csv",
    index=False
)

# Exploratory fallback for sparse baskets

exploratory = False

if rules.empty:

    rules = basket_analysis(
        min_support=0.00003,
        min_confidence=0.005,
        min_lift=1.0
    )

    rules = rules[
        rules["orders_together"] >= 5
    ]

    rules.to_csv(
        REPORTS / "Exploratory_Basket_Rules.csv",
        index=False
    )

    exploratory = True

print("Basket reports generated.")

# 6. SQL deliverable files

(SQL / "01_database_validation.sql").write_text("""
PRAGMA integrity_check;

SELECT name
FROM sqlite_master
WHERE type = 'table';

SELECT COUNT(*) AS total_events
FROM events;

SELECT COUNT(*) AS total_sessions
FROM sessions;

SELECT COUNT(*) AS total_users
FROM users;
""")

(SQL / "02_kpi_analysis.sql").write_text("""
SELECT
    COUNT(*) AS sessions,
    COUNT(DISTINCT user_id) AS users,
    ROUND(
        100.0 * SUM(has_purchase)
        / NULLIF(COUNT(*), 0), 2
    ) AS conversion_rate,
    ROUND(
        100.0 * SUM(
            CASE
                WHEN has_add_to_cart = 1
                AND has_purchase = 0
                THEN 1 ELSE 0
            END
        ) / NULLIF(SUM(has_add_to_cart), 0),
        2
    ) AS cart_abandonment_rate
FROM sessions;

SELECT
    COUNT(*) AS identified_orders,
    SUM(revenue_usd) AS recorded_revenue,
    AVG(revenue_usd) AS average_order_value
FROM orders;
""")

(SQL / "03_ordered_funnel.sql").write_text("""
WITH product_view AS (
    SELECT session_key,
           MIN(event_timestamp) AS t1
    FROM events
    WHERE event_name = 'view_item'
    GROUP BY session_key
),
cart AS (
    SELECT e.session_key,
           MIN(e.event_timestamp) AS t2
    FROM events e
    JOIN product_view v
        ON e.session_key = v.session_key
    WHERE e.event_name = 'add_to_cart'
      AND e.event_timestamp > v.t1
    GROUP BY e.session_key
),
checkout AS (
    SELECT e.session_key,
           MIN(e.event_timestamp) AS t3
    FROM events e
    JOIN cart c
        ON e.session_key = c.session_key
    WHERE e.event_name = 'begin_checkout'
      AND e.event_timestamp > c.t2
    GROUP BY e.session_key
),
payment AS (
    SELECT e.session_key,
           MIN(e.event_timestamp) AS t4
    FROM events e
    JOIN checkout c
        ON e.session_key = c.session_key
    WHERE e.event_name = 'add_payment_info'
      AND e.event_timestamp > c.t3
    GROUP BY e.session_key
),
purchase AS (
    SELECT e.session_key
    FROM events e
    JOIN payment p
        ON e.session_key = p.session_key
    WHERE e.event_name = 'purchase'
      AND e.event_timestamp > p.t4
    GROUP BY e.session_key
)
SELECT 'All Sessions' AS stage,
       COUNT(*) AS sessions
FROM sessions
UNION ALL
SELECT 'Product View', COUNT(*) FROM product_view
UNION ALL
SELECT 'Add to Cart', COUNT(*) FROM cart
UNION ALL
SELECT 'Checkout', COUNT(*) FROM checkout
UNION ALL
SELECT 'Payment', COUNT(*) FROM payment
UNION ALL
SELECT 'Purchase', COUNT(*) FROM purchase;
""")

(SQL / "04_segmentation.sql").write_text("""
SELECT
    device_type,
    COUNT(*) AS sessions,
    SUM(has_purchase) AS purchasing_sessions,
    ROUND(
        100.0 * SUM(has_purchase)
        / NULLIF(COUNT(*), 0), 2
    ) AS conversion_rate
FROM sessions
GROUP BY device_type;

SELECT
    country,
    COUNT(*) AS sessions,
    SUM(has_purchase) AS purchasing_sessions
FROM sessions
GROUP BY country
ORDER BY sessions DESC;

SELECT
    traffic_source,
    COUNT(*) AS sessions,
    SUM(has_purchase) AS purchasing_sessions
FROM sessions
GROUP BY traffic_source;
""")

(SQL / "05_sales_2026.sql").write_text("""
SELECT
    month,
    COUNT(DISTINCT order_id) AS orders,
    SUM(total_amount_usd) AS recorded_order_value
FROM dataset_1_orders
WHERE CAST(year AS INTEGER) = 2026
GROUP BY month
ORDER BY month;

SELECT
    category,
    COUNT(DISTINCT order_id) AS orders,
    SUM(total_amount_usd) AS recorded_order_value
FROM dataset_1_orders
WHERE CAST(year AS INTEGER) = 2026
GROUP BY category
ORDER BY recorded_order_value DESC;
""")

(SQL / "06_campaign_attribution.sql").write_text("""
WITH session_metrics AS (
    SELECT
        campaign,
        traffic_source,
        COUNT(*) AS sessions,
        SUM(has_purchase) AS purchasing_sessions
    FROM sessions
    GROUP BY campaign, traffic_source
),
order_metrics AS (
    SELECT
        campaign,
        traffic_source,
        COUNT(*) AS orders,
        SUM(revenue_usd) AS revenue_usd
    FROM orders
    GROUP BY campaign, traffic_source
)
SELECT
    s.*,
    COALESCE(o.orders, 0) AS orders,
    o.revenue_usd,
    ROUND(
        100.0 * s.purchasing_sessions
        / NULLIF(s.sessions, 0), 2
    ) AS conversion_rate
FROM session_metrics s
LEFT JOIN order_metrics o
ON s.campaign = o.campaign
AND s.traffic_source = o.traffic_source;
""")

(SQL / "07_basket_analysis.sql").write_text("""
WITH items AS (
    SELECT DISTINCT order_id, product_id
    FROM dataset_2_order_items
    WHERE order_id IS NOT NULL
      AND product_id IS NOT NULL
),
pairs AS (
    SELECT
        a.product_id AS product_a,
        b.product_id AS product_b,
        COUNT(*) AS pair_count
    FROM items a
    JOIN items b
      ON a.order_id = b.order_id
     AND a.product_id < b.product_id
    GROUP BY a.product_id, b.product_id
),
singles AS (
    SELECT product_id, COUNT(*) AS frequency
    FROM items
    GROUP BY product_id
),
totals AS (
    SELECT COUNT(DISTINCT order_id) AS baskets
    FROM items
)
SELECT
    p.product_a,
    p.product_b,
    p.pair_count,
    1.0 * p.pair_count / t.baskets AS support,
    1.0 * p.pair_count / a.frequency AS confidence,
    1.0 * p.pair_count * t.baskets
        / a.frequency / b.frequency AS lift
FROM pairs p
JOIN singles a ON p.product_a = a.product_id
JOIN singles b ON p.product_b = b.product_id
CROSS JOIN totals t
WHERE p.pair_count >= 5
ORDER BY lift DESC;
""")

print("Seven SQL deliverable files generated.")

# 7. Merchandise optimization report

friction = funnel.iloc[2:].sort_values(
    "dropoff_pct",
    ascending=False
)

report = [
    "# SHOPMETRICS",
    "## Merchandise Optimization Report",
    "",
    "### Executive Summary",
    "",
    "Historical funnel: 1-3 January 2021.",
    "Sales analysis: available 2026 records.",
    "Basket analysis: Dataset 2, 2021-2025.",
    "",
    "### Key Performance Indicators",
    ""
]

for key, value in kpis.items():
    report.append(f"- {key}: {value}")

report.extend([
    "",
    "### Checkout Friction",
    ""
])

for _, row in friction.iterrows():

    report.append(
        f"- Transition into {row['stage']}: "
        f"{row['dropoff_pct']}% drop-off."
    )

report.extend([
    "",
    "### Cross-selling Recommendations",
    ""
])

if exploratory:

    report.append(
        "Default thresholds produced no rules. "
        "The following are exploratory candidates "
        "requiring validation."
    )

if rules.empty:

    report.append(
        "No qualifying association rules found. "
        "Do not claim statistically supported bundles."
    )

else:

    for _, row in rules.head(10).iterrows():

        report.append(
            f"- Recommend {row['recommend_product']} "
            f"with {row['buy_product']}. "
            f"Support: {row['support']:.4%}; "
            f"Confidence: {row['confidence']:.2%}; "
            f"Lift: {row['lift']:.2f}; "
            f"Co-occurrences: {row['orders_together']}."
        )

report.extend([
    "",
    "### Upselling Recommendations",
    ""
])

for _, row in upsells.head(10).iterrows():

    report.append(
        f"- Offer {row['suggested_upgrade']} "
        f"as an alternative to "
        f"{row['current_product']}. "
        f"Price increase: "
        f"{row['price_increase_pct']}%."
    )

report.extend([
    "",
    "### Business Action Plan",
    "",
    "1. Investigate the largest checkout drop-off.",
    "2. Test simpler checkout forms.",
    "3. Validate bundles through controlled A/B tests.",
    "4. Test price-based upsell recommendations.",
    "5. Monitor conversion, AOV and return rates.",
    "",
    "### Limitations",
    "",
    "- Datasets represent separate populations.",
    "- GA4 funnel data is historical, not 2026.",
    "- Sessions may cross observation boundaries.",
    "- Timestamp ties have uncertain event order.",
    "- Campaign attribution is first-user acquisition.",
    "- Live monitoring uses simulated data.",
    "- Associations do not establish causality.",
    "- Basket rules include recorded orders without "
    "a completed-order status restriction.",
    "- Kaggle dataset provenance is not independently "
    "verified.",
    "- Upsells are price-based candidates.",
    "- Recorded order value is not recognized revenue."
])

(REPORTS / "Merchandise_Optimization_Report.md").write_text(
    "\n".join(report)
)

# 8. Automated tests

(TESTS / "test_shopmetrics.py").write_text("""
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
""")

# 9. Project documentation

(BASE / "README.md").write_text("""
# ShopMetrics

## E-Commerce Funnel and Basket Analytics

Developed by Haashim Khan
Persevex Internship Project

## Features

- CSV to SQLite data pipeline
- Ordered session conversion funnel
- Conversion and cart abandonment KPIs
- Customer and traffic segmentation
- Checkout friction diagnostics
- 2026 sales analytics
- Acquisition campaign analytics
- Product association rules
- Cross-selling and upselling candidates
- Simulated live monitoring

## Technology Stack

Python, Pandas, SQLite, SQL, Streamlit,
Plotly and Pytest.

## Run Locally

Create a Python virtual environment and install
dependencies from requirements.txt.

Run:

    python pipeline.py
    python finalize_project.py
    python -m streamlit run app.py

## Data Sources

1. Google BigQuery GA4 obfuscated sample:

https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset

2. Kaggle E-Commerce Customer Behavior and Sales:

https://www.kaggle.com/datasets/meruvakodandasuraj/e-commerce-customer-behavior-and-sales-20202026

3. Kaggle E-Commerce Sales and Customer Analytics:

https://www.kaggle.com/datasets/datascikhan/e-commerce-sales-and-customer-analytics

## Data Periods

GA4: 1-3 January 2021.
Dataset 1: 2020-March 2026.
Dataset 2: 2021-2025.

These datasets are not joined across sources.

## Deliverables

- Data pipeline: pipeline.py and SQL/
- Cart and conversion dashboard: app.py
- Basket analysis: basket_analysis.py and REPORTS/

## Testing

    python -m pytest tests -v

## Limitations

Historical observation boundaries may affect
session outcomes. Campaign metrics use first-user
acquisition attribution. Live data is simulated.
Association rules and upsells require validation.
Recorded order value is not necessarily revenue.
Dataset provenance is not independently verified.

Raw datasets and the database are excluded from
the distribution archive. Obtain source data and
place the CSV files in the documented DATA/raw
subfolders before rebuilding the database.
""")

# 10. Git ignore

(BASE / ".gitignore").write_text("""
.venv/
__pycache__/
.pytest_cache/
.DS_Store
DATA/raw/
DATA/processed/
*.zip
.streamlit/secrets.toml
""")

# 11. Validate Python files

for filename in [
    "pipeline.py",
    "analytics.py",
    "basket_analysis.py",
    "live_simulator.py",
    "app.py"
]:

    subprocess.run(
        [sys.executable, "-m", "py_compile", filename],
        check=True
    )

print("Python syntax validation passed.")

# 12. Run automated tests

result = subprocess.run(
    [sys.executable, "-m", "pytest", "tests", "-v"],
    capture_output=True,
    text=True
)

test_output = result.stdout + result.stderr

(REPORTS / "Test_Results.txt").write_text(
    test_output
)

print(test_output)

if result.returncode != 0:
    raise SystemExit(
        "Tests failed. Review REPORTS/Test_Results.txt"
    )

# 13. Create distribution archive

import zipfile

archive = BASE / "ShopMetrics_Submission.zip"

with zipfile.ZipFile(
    archive,
    "w",
    zipfile.ZIP_DEFLATED
) as z:

    for filename in [
        "pipeline.py",
        "analytics.py",
        "basket_analysis.py",
        "live_simulator.py",
        "app.py",
        "finalize_project.py",
        "README.md",
        "requirements.txt",
        ".gitignore"
    ]:

        path = BASE / filename

        if path.exists():
            z.write(path, filename)

    for folder in [
        "SQL",
        "REPORTS",
        "tests",
        ".streamlit",
        "Dashboard_Screenshots"
    ]:

        for path in (BASE / folder).rglob("*"):

            if (
                path.is_file()
                and "__pycache__" not in path.parts
                and path.name != ".DS_Store"
                and path.name != "secrets.toml"
            ):

                z.write(
                    path,
                    path.relative_to(BASE)
                )

print("\n" + "=" * 60)
print("SHOPMETRICS FINAL BUILD SUCCESSFUL")
print("Reports:", REPORTS)
print("SQL files:", SQL)
print("Submission archive:", archive)
print("=" * 60)
