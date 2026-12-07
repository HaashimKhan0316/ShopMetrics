
import sqlite3
import pandas as pd
from pathlib import Path

BASE = Path(__file__).resolve().parent
DB = BASE / "DATA/processed/shopmetrics.db"

STAGES = [
    "view_item",
    "add_to_cart",
    "begin_checkout",
    "add_payment_info",
    "purchase"
]

LABELS = [
    "Product View",
    "Add to Cart",
    "Checkout",
    "Payment",
    "Purchase"
]


def query(sql):
    with sqlite3.connect(DB) as conn:
        return pd.read_sql_query(sql, conn)


def percentage(a, b):
    return round(100 * a / b, 2) if b else 0


def ordered_sessions():

    events = query("""
        SELECT session_key, event_name, event_timestamp
        FROM events
        ORDER BY session_key, event_timestamp
    """)

    sessions = query("SELECT * FROM sessions")

    results = []

    for key, group in events.groupby("session_key"):

        stage = 0
        last_time = -1

        for event, timestamp in zip(
            group["event_name"],
            group["event_timestamp"]
        ):
            if stage == len(STAGES):
                break

            if (
                event == STAGES[stage]
                and timestamp > last_time
            ):
                stage += 1
                last_time = timestamp

        results.append({
            "session_key": key,
            "stage_reached": stage
        })

    progress = pd.DataFrame(results)

    return sessions.merge(
        progress,
        on="session_key",
        how="left"
    )


def funnel_analysis(sessions):

    counts = [len(sessions)]

    counts += [
        int((sessions["stage_reached"] >= i).sum())
        for i in range(1, 6)
    ]

    result = pd.DataFrame({
        "stage": ["All Sessions"] + LABELS,
        "sessions": counts
    })

    result["conversion_pct"] = [
        percentage(n, counts[0])
        for n in counts
    ]

    result["dropoff"] = [
        0 if i == 0 else counts[i-1] - n
        for i, n in enumerate(counts)
    ]

    result["dropoff_pct"] = [
        0 if i == 0 else percentage(
            counts[i-1] - n, counts[i-1]
        )
        for i, n in enumerate(counts)
    ]

    return result


def calculate_kpis(sessions):

    orders = query("SELECT * FROM orders")

    total_sessions = len(sessions)
    purchasers = int(sessions["has_purchase"].sum())

    cart_sessions = sessions[
        sessions["has_add_to_cart"] == 1
    ]

    abandoned = int(
        (cart_sessions["has_purchase"] == 0).sum()
    )

    revenue = orders["revenue_usd"].sum(min_count=1)

    return {
        "Sessions": total_sessions,
        "Users": sessions["user_id"].nunique(),
        "Orders": len(orders),
        "Conversion Rate (%)": percentage(
            purchasers, total_sessions
        ),
        "Cart Abandonment (%)": percentage(
            abandoned, len(cart_sessions)
        ),
        "Revenue (USD)": round(revenue, 2),
        "AOV (USD)": round(
            orders["revenue_usd"].mean(), 2
        )
    }


def segmentation(sessions, dimension):

    result = sessions.groupby(
        dimension, dropna=False
    ).agg(
        sessions=("session_key", "nunique"),
        purchasers=("has_purchase", "sum"),
        cart_sessions=("has_add_to_cart", "sum")
    ).reset_index()

    result["conversion_pct"] = (
        100 * result["purchasers"]
        / result["sessions"]
    ).round(2)

    return result.sort_values(
        "sessions", ascending=False
    )


def campaign_analysis():

    return query("""
        SELECT
            s.campaign,
            s.traffic_source,
            COUNT(DISTINCT s.session_key) AS sessions,
            SUM(s.has_purchase) AS purchasing_sessions,
            COUNT(DISTINCT o.transaction_id) AS orders,
            SUM(o.revenue_usd) AS revenue_usd
        FROM sessions s
        LEFT JOIN (
            SELECT session_key,
                   COUNT(*) AS order_count
            FROM orders
            GROUP BY session_key
        ) oc ON s.session_key = oc.session_key
        LEFT JOIN orders o
            ON s.session_key = o.session_key
        GROUP BY s.campaign, s.traffic_source
        ORDER BY revenue_usd DESC
    """)


def acquisition_analysis():

    sessions = query("SELECT * FROM sessions")
    orders = query("SELECT * FROM orders")

    result = sessions.groupby(
        ["campaign", "traffic_source"]
    ).agg(
        sessions=("session_key", "nunique"),
        purchasing_sessions=("has_purchase", "sum")
    ).reset_index()

    revenue = orders.groupby(
        ["campaign", "traffic_source"]
    ).agg(
        orders=("transaction_id", "nunique"),
        revenue_usd=("revenue_usd", "sum")
    ).reset_index()

    result = result.merge(
        revenue,
        on=["campaign", "traffic_source"],
        how="left"
    ).fillna(0)

    result["conversion_pct"] = (
        100 * result["purchasing_sessions"]
        / result["sessions"]
    ).round(2)

    return result.sort_values(
        "revenue_usd", ascending=False
    )


def sales_2026():

    return query("""
        SELECT *
        FROM dataset_1_orders
        WHERE CAST(year AS INTEGER) = 2026
    """)


def monthly_sales_2026():

    return query("""
        SELECT
            month,
            COUNT(DISTINCT order_id) AS orders,
            SUM(total_amount_usd) AS order_value_usd
        FROM dataset_1_orders
        WHERE CAST(year AS INTEGER) = 2026
        GROUP BY month
        ORDER BY month
    """)


if __name__ == "__main__":

    sessions = ordered_sessions()

    print("\nSHOPMETRICS - KPI SUMMARY")

    for key, value in calculate_kpis(sessions).items():
        print(f"{key}: {value}")

    print("\nORDERED CONVERSION FUNNEL")
    print(funnel_analysis(sessions).to_string(index=False))

    print("\n2026 MONTHLY ORDER VALUE")
    print(monthly_sales_2026().to_string(index=False))

    print("\nANALYTICS COMPLETED")
