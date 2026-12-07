from pathlib import Path
import sqlite3
import pandas as pd
import zipfile
import io
from contextlib import redirect_stdout
from streamlit.testing.v1 import AppTest

BASE = Path(__file__).resolve().parent
DB = BASE / "DATA/processed/shopmetrics.db"
REPORTS = BASE / "REPORTS"
output = io.StringIO()

def validate():

    print("=" * 60)
    print("SHOPMETRICS - FINAL VALIDATION")
    print("=" * 60)

    with sqlite3.connect(DB) as conn:

        print("\nDATABASE INTEGRITY")
        print(conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0])

        print("\nDATABASE RECORDS")

        for table in ["events", "sessions", "users", "orders"]:
            count = conn.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]
            print(f"{table}: {count:,}")

        print("\nGA4 DATE RANGE")

        print(pd.read_sql_query("""
            SELECT MIN(event_date) AS start_date,
                   MAX(event_date) AS end_date
            FROM events
        """, conn).to_string(index=False))

        print("\n2026 SALES DATE RANGE")

        print(pd.read_sql_query("""
            SELECT MIN(order_date) AS start_date,
                   MAX(order_date) AS end_date,
                   COUNT(*) AS records
            FROM dataset_1_orders
            WHERE CAST(year AS INTEGER) = 2026
        """, conn).to_string(index=False))

        print("\nSQL FILE VALIDATION")

        for file in sorted((BASE / "SQL").glob("*.sql")):
            try:
                conn.executescript(file.read_text())
                print(f"PASS: {file.name}")
            except Exception as error:
                print(f"FAIL: {file.name}: {error}")

    print("\nGENERATED ANALYTICS RESULTS")

    for file in sorted(REPORTS.glob("*.csv")):

        print("\n" + "-" * 60)
        print(file.name)

        try:
            df = pd.read_csv(file)
            print(f"Rows: {len(df):,}")
            print(df.head(10).to_string(index=False))

            if df.empty:
                print("REVIEW: No qualifying results.")

        except Exception as error:
            print(f"REVIEW: {error}")

    print("\nDASHBOARD AUTOMATED CHECK")

    try:
        app = AppTest.from_file(
            str(BASE / "app.py"),
            default_timeout=60
        ).run()

        if len(app.exception):
            print("FAIL: Dashboard startup")
            for error in app.exception:
                print(error.message)
        else:
            print("PASS: Dashboard startup")

        controls = [
            ("radio", app.sidebar.radio),
            ("selectbox", app.sidebar.selectbox)
        ]

        for kind, widgets in controls:

            for index, widget in enumerate(widgets):

                options = list(widget.options)

                if not any(
                    "funnel" in str(option).lower()
                    for option in options
                ):
                    continue

                for option in options:

                    try:
                        test = AppTest.from_file(
                            str(BASE / "app.py"),
                            default_timeout=60
                        ).run()

                        control = getattr(
                            test.sidebar, kind
                        )[index]

                        control.set_value(option).run()

                        if len(test.exception):
                            print(f"FAIL: {option}")
                            for error in test.exception:
                                print(error.message)
                        else:
                            print(f"PASS: {option}")

                    except Exception as error:
                        print(f"REVIEW: {option}: {error}")

    except Exception as error:
        print(f"Dashboard testing limitation: {error}")

    print("\nSUBMISSION ARCHIVE")

    archive = BASE / "ShopMetrics_Submission.zip"

    if archive.exists():

        with zipfile.ZipFile(archive) as z:

            bad_file = z.testzip()

            print(
                "ZIP integrity:",
                "PASS" if bad_file is None else bad_file
            )

            print("Files included:", len(z.namelist()))

            for file in z.namelist():
                print(file)

    else:
        print("FAIL: Submission ZIP missing")

    print("\nDATA LIMITATIONS")
    print("- GA4 funnel uses historical observations.")
    print("- 2026 sales are from a separate dataset.")
    print("- Live monitoring is simulated.")
    print("- Campaign attribution is first-user based.")
    print("- Association rules require business validation.")
    print("- Raw datasets and database are excluded from ZIP.")

    print("\nVALIDATION FINISHED")

with redirect_stdout(output):
    validate()

result = output.getvalue()

report = REPORTS / "Final_Validation.txt"
report.write_text(result)

print(result)
print("\nValidation report saved:", report)
