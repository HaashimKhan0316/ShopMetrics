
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
