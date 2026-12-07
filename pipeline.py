
import pandas as pd
import sqlite3
from pathlib import Path

# ==========================================
# SHOPMETRICS - E-COMMERCE ANALYTICS PIPELINE
# ==========================================

BASE = Path(__file__).resolve().parent
RAW = BASE / "DATA" / "raw"
PROCESSED = BASE / "DATA" / "processed"

PROCESSED.mkdir(parents=True, exist_ok=True)

DB = PROCESSED / "shopmetrics.db"

print("=" * 60)
print("SHOPMETRICS - DATA PIPELINE")
print("=" * 60)

# STEP 1: Validate input files

ga4_file = RAW / "ga4" / "ga4_events.csv"

if not ga4_file.exists():
    raise FileNotFoundError(f"Missing file: {ga4_file}")

expected_files = {
    "dataset_1": [
        "customers.csv",
        "orders.csv",
        "monthly_revenue.csv",
        "product_summary.csv"
    ],
    "dataset_2": [
        "customer_master.csv",
        "ecommerce_sales_customer_analytics_150k.csv",
        "order_items.csv",
        "product_catalog.csv",
        "dataset_statistics.csv"
    ]
}

for dataset, filenames in expected_files.items():
    for filename in filenames:
        path = RAW / dataset / filename

        if not path.exists():
            raise FileNotFoundError(f"Missing file: {path}")

print("All required CSV files found.")

# STEP 2: Load and validate GA4 data

events = pd.read_csv(
    ga4_file,
    dtype={
        "user_id": str,
        "session_id": str,
        "transaction_id": str
    }
)

expected = events["expected_total_rows"].unique()

if len(expected) != 1 or len(events) != expected[0]:
    raise ValueError("Incomplete GA4 CSV export")

print(f"GA4 records verified: {len(events):,}")

# STEP 3: Connect to SQLite database

conn = sqlite3.connect(DB)

# STEP 4: Import sales and basket datasets

for dataset, filenames in expected_files.items():

    for filename in filenames:

        file = RAW / dataset / filename

        df = pd.read_csv(file, low_memory=False)

        df.columns = (
            df.columns.str.strip()
            .str.lower()
            .str.replace(" ", "_")
        )

        table = f"{dataset}_{file.stem}"

        df.to_sql(
            table,
            conn,
            if_exists="replace",
            index=False
        )

        print(f"Imported {table}: {len(df):,} rows")

# STEP 5: Clean GA4 events

events = events.drop_duplicates()

events = events.dropna(
    subset=[
        "user_id",
        "session_id",
        "event_timestamp"
    ]
).copy()

events["event_date"] = pd.to_datetime(
    events["event_date"].astype(str),
    format="%Y%m%d"
).dt.strftime("%Y-%m-%d")

events["event_timestamp"] = pd.to_numeric(
    events["event_timestamp"],
    errors="raise"
)

events["event_time"] = pd.to_datetime(
    events["event_timestamp"],
    unit="us",
    utc=True
).astype(str)

events["session_key"] = (
    events["user_id"] + "_" + events["session_id"]
)

for col in [
    "device_type",
    "country",
    "city",
    "traffic_source",
    "traffic_medium",
    "campaign"
]:
    events[col] = events[col].fillna("Unknown")

events["revenue_usd"] = pd.to_numeric(
    events["revenue_usd"],
    errors="coerce"
)

events["data_source"] = "GA4 Historical Sample"

events = events.sort_values("event_timestamp")

events.to_sql(
    "events",
    conn,
    if_exists="replace",
    index=False
)

print(f"Clean GA4 events: {len(events):,}")

# STEP 6: Create session-level table

sessions = events.groupby("session_key").agg(
    user_id=("user_id", "first"),
    session_date=("event_date", "first"),
    start_time=("event_timestamp", "min"),
    end_time=("event_timestamp", "max"),
    device_type=("device_type", "first"),
    country=("country", "first"),
    city=("city", "first"),
    traffic_source=("traffic_source", "first"),
    traffic_medium=("traffic_medium", "first"),
    campaign=("campaign", "first"),
    total_events=("event_name", "count")
).reset_index()

sessions["duration_seconds"] = (
    sessions["end_time"] - sessions["start_time"]
) / 1000000

# Create customer journey event flags

event_types = [
    "session_start",
    "page_view",
    "view_item",
    "add_to_cart",
    "remove_from_cart",
    "begin_checkout",
    "add_shipping_info",
    "add_payment_info",
    "purchase"
]

flags = pd.crosstab(
    events["session_key"],
    events["event_name"]
).gt(0).astype(int)

flags = flags.reindex(
    columns=event_types,
    fill_value=0
)

flags = flags.add_prefix("has_").reset_index()

sessions = sessions.merge(
    flags,
    on="session_key",
    how="left"
)

sessions.to_sql(
    "sessions",
    conn,
    if_exists="replace",
    index=False
)

print(f"Unique sessions: {len(sessions):,}")

# STEP 7: Create user-level table

users = sessions.groupby("user_id").agg(
    total_sessions=("session_key", "nunique"),
    total_events=("total_events", "sum"),
    first_visit=("session_date", "min"),
    last_visit=("session_date", "max")
).reset_index()

users.to_sql(
    "users",
    conn,
    if_exists="replace",
    index=False
)

print(f"Unique users: {len(users):,}")

# STEP 8: Create purchase transactions table

orders = events[
    events["event_name"] == "purchase"
].copy()

orders = orders.dropna(
    subset=["transaction_id"]
)

orders = orders[
    ~orders["transaction_id"].isin(
        ["", "(not set)", "<Other>"]
    )
]

orders = orders.drop_duplicates(
    subset=["transaction_id"]
)

orders.to_sql(
    "orders",
    conn,
    if_exists="replace",
    index=False
)

print(f"Unique identified GA4 orders: {len(orders):,}")

# STEP 9: Create database indexes

conn.executescript("""
CREATE INDEX IF NOT EXISTS idx_events_session
ON events(session_key, event_timestamp);

CREATE INDEX IF NOT EXISTS idx_events_name
ON events(event_name);

CREATE INDEX IF NOT EXISTS idx_sessions_date
ON sessions(session_date);

CREATE INDEX IF NOT EXISTS idx_orders_transaction
ON orders(transaction_id);
""")

# STEP 10: Verify database tables

tables = pd.read_sql_query(
    """
    SELECT name
    FROM sqlite_master
    WHERE type = 'table'
    ORDER BY name
    """,
    conn
)

print("\nDATABASE TABLES:")

for table in tables["name"]:
    print(" -", table)

conn.commit()
conn.close()

print("\n" + "=" * 60)
print("PIPELINE COMPLETED SUCCESSFULLY")
print("Database:", DB)
print("=" * 60)
