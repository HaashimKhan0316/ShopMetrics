
# Cloud database initialization
import gzip
import shutil
from pathlib import Path as CloudPath

_cloud_root = CloudPath(__file__).resolve().parent
_cloud_db = _cloud_root / "DATA/processed/shopmetrics.db"
_cloud_archive = _cloud_root / "shopmetrics.db.gz"

if not _cloud_db.exists() and _cloud_archive.exists():
    _cloud_db.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(_cloud_archive, "rb") as src:
        with open(_cloud_db, "wb") as dst:
            shutil.copyfileobj(src, dst)


import streamlit as st
import pandas as pd
import plotly.express as px

from analytics import (
    ordered_sessions,
    funnel_analysis,
    calculate_kpis,
    segmentation,
    acquisition_analysis,
    sales_2026,
    monthly_sales_2026
)

from basket_analysis import (
    basket_analysis,
    upsell_recommendations
)

from live_simulator import generate_session


st.set_page_config(
    page_title="ShopMetrics",
    page_icon="🛒",
    layout="wide"
)

st.markdown("""
<style>
[data-testid="stMetric"] {
    border: 1px solid #64748b55;
    padding: 18px;
    border-radius: 12px;
}
</style>
""", unsafe_allow_html=True)


@st.cache_data
def load_sessions():
    return ordered_sessions()


@st.cache_data
def load_rules():
    return basket_analysis()


@st.cache_data
def load_upsells():
    return upsell_recommendations()


st.sidebar.title("🛒 ShopMetrics")

st.sidebar.caption(
    "E-Commerce Funnel & Basket Analytics"
)

page = st.sidebar.radio(
    "Navigation",
    [
        "Overview",
        "Conversion Funnel",
        "Customer Segmentation",
        "Checkout Friction",
        "2026 Sales Analytics",
        "Campaign Analytics",
        "Basket Analytics",
        "Live Monitoring"
    ]
)

st.sidebar.divider()
st.sidebar.caption("Persevex Internship Project")
st.sidebar.caption("Developed by Haashim Khan")

sessions = load_sessions()

st.title(page)

if page == "Overview":

    st.caption(
        "Historical GA4 data: 1–3 January 2021"
    )

    kpis = calculate_kpis(sessions)

    columns = st.columns(4)

    for i, (name, value) in enumerate(kpis.items()):
        columns[i % 4].metric(name, f"{value:,}")

    funnel = funnel_analysis(sessions)

    fig = px.funnel(
        funnel,
        x="sessions",
        y="stage",
        title="Customer Conversion Journey"
    )

    st.plotly_chart(fig, width="stretch")

    st.info(
        "Historical funnel, 2026 sales and basket "
        "datasets are separate sources."
    )


elif page == "Conversion Funnel":

    st.caption("GA4 historical sample — January 2021")

    device = st.selectbox(
        "Device",
        ["All"] + sorted(
            sessions["device_type"].unique().tolist()
        )
    )

    filtered = sessions.copy()

    if device != "All":
        filtered = filtered[
            filtered["device_type"] == device
        ]

    funnel = funnel_analysis(filtered)

    st.plotly_chart(
        px.funnel(
            funnel,
            x="sessions",
            y="stage"
        ),
        width="stretch"
    )

    st.dataframe(
        funnel,
        width="stretch"
    )

    st.download_button(
        "Download Funnel Report",
        funnel.to_csv(index=False),
        "funnel_report.csv",
        "text/csv"
    )

    st.caption(
        "Stages require strictly increasing event "
        "timestamps within the same session."
    )


elif page == "Customer Segmentation":

    dimension = st.selectbox(
        "Segment by",
        [
            "device_type",
            "country",
            "city",
            "traffic_source",
            "traffic_medium"
        ]
    )

    result = segmentation(
        sessions, dimension
    )

    minimum = st.number_input(
        "Minimum sessions",
        min_value=1,
        value=20
    )

    result = result[
        result["sessions"] >= minimum
    ]

    st.plotly_chart(
        px.bar(
            result.head(15),
            x=dimension,
            y="conversion_pct",
            color="sessions",
            title="Conversion Rate by Segment"
        ),
        width="stretch"
    )

    st.dataframe(
        result,
        width="stretch"
    )


elif page == "Checkout Friction":

    funnel = funnel_analysis(sessions)

    friction = funnel.iloc[2:].copy()

    st.plotly_chart(
        px.bar(
            friction,
            x="stage",
            y="dropoff_pct",
            title="Stage-wise Drop-off Rate",
            color="dropoff_pct"
        ),
        width="stretch"
    )

    st.dataframe(
        friction,
        width="stretch"
    )

    st.subheader("Potential improvements")

    st.write(
        "• Simplify checkout forms.\n"
        "• Display shipping costs early.\n"
        "• Offer suitable payment options.\n"
        "• Investigate mobile checkout performance."
    )

    st.caption(
        "Drop-offs identify potential friction, "
        "not confirmed causes."
    )


elif page == "2026 Sales Analytics":

    sales = sales_2026()

    st.caption(
        "Kaggle Dataset 1 — available 2026 period"
    )

    st.write(
        "Available dates:",
        sales["order_date"].min(),
        "to",
        sales["order_date"].max()
    )

    statuses = st.multiselect(
        "Order status",
        sales["order_status"].dropna().unique(),
        default=sales[
            "order_status"
        ].dropna().unique().tolist()
    )

    sales = sales[
        sales["order_status"].isin(statuses)
    ].copy()

    sales["total_amount_usd"] = pd.to_numeric(
        sales["total_amount_usd"],
        errors="coerce"
    )

    a, b, c = st.columns(3)

    a.metric(
        "Orders",
        f'{sales["order_id"].nunique():,}'
    )

    b.metric(
        "Recorded Order Value",
        f'${sales["total_amount_usd"].sum():,.2f}'
    )

    c.metric(
        "Customers",
        f'{sales["customer_id"].nunique():,}'
    )

    monthly = sales.groupby(
        "month", as_index=False
    )["total_amount_usd"].sum()

    st.plotly_chart(
        px.line(
            monthly,
            x="month",
            y="total_amount_usd",
            markers=True,
            title="2026 Monthly Order Value"
        ),
        width="stretch"
    )

    categories = sales.groupby(
        "category", as_index=False
    )["total_amount_usd"].sum()

    st.plotly_chart(
        px.bar(
            categories,
            x="category",
            y="total_amount_usd",
            title="Category Performance"
        ),
        width="stretch"
    )

    st.caption(
        "Recorded order value is not necessarily "
        "recognized revenue. Status and returns matter."
    )


elif page == "Campaign Analytics":

    campaigns = acquisition_analysis()

    st.warning(
        "GA4 first-user acquisition attribution. "
        "Not session-level or causal attribution."
    )

    st.plotly_chart(
        px.bar(
            campaigns.head(15),
            x="campaign",
            y="revenue_usd",
            color="traffic_source",
            title="Revenue by Acquisition Campaign"
        ),
        width="stretch"
    )

    st.dataframe(
        campaigns,
        width="stretch"
    )


elif page == "Basket Analytics":

    st.caption("Kaggle Dataset 2 — 2021–2025")

    rules = load_rules()

    st.subheader("Cross-selling and Product Bundles")

    st.metric(
        "Association Rules Found",
        len(rules)
    )

    if rules.empty:
        st.warning(
            "No rules met the current thresholds."
        )
    else:
        st.dataframe(
            rules.head(100),
            width="stretch"
        )

        st.plotly_chart(
            px.scatter(
                rules.head(500),
                x="support",
                y="confidence",
                color="lift",
                hover_data=[
                    "buy_product",
                    "recommend_product"
                ],
                title="Product Association Rules"
            ),
            width="stretch"
        )

    st.download_button(
        "Download Basket Report",
        rules.to_csv(index=False),
        "basket_report.csv",
        "text/csv"
    )

    st.subheader("Potential Upselling Candidates")

    st.dataframe(
        load_upsells(),
        width="stretch"
    )

    st.caption(
        "Upsells are price-based alternatives, "
        "not proven customer preferences."
    )


elif page == "Live Monitoring":

    st.warning(
        "SIMULATED DATA — Not actual live customers"
    )

    auto = st.toggle("Enable live simulation")

    if "live_sessions" not in st.session_state:
        st.session_state.live_sessions = []

    @st.fragment(run_every=2 if auto else None)
    def live_board():

        if auto:
            st.session_state.live_sessions.append(
                generate_session()
            )

        if st.button("Generate 20 Sessions"):
            st.session_state.live_sessions.extend(
                generate_session()
                for _ in range(20)
            )

        if st.button("Reset Simulation"):
            st.session_state.live_sessions = []

        df = pd.DataFrame(
            st.session_state.live_sessions
        )

        if df.empty:
            st.info("Start the simulation.")
            return

        a, b, c, d = st.columns(4)

        a.metric("Sessions", len(df))
        b.metric("Purchases", int(df["purchase"].sum()))
        c.metric(
            "Conversion",
            f'{100 * df["purchase"].mean():.2f}%'
        )
        d.metric(
            "Simulated Revenue",
            f'${df["revenue_usd"].sum():,.2f}'
        )

        df["cumulative_revenue"] = (
            df["revenue_usd"].cumsum()
        )

        st.line_chart(
            df["cumulative_revenue"]
        )

        st.dataframe(
            df.tail(20),
            width="stretch"
        )

    live_board()


st.divider()

st.caption(
    "ShopMetrics | E-Commerce Analytics | "
    "Persevex Internship Project"
)
