
from collections import Counter
from itertools import combinations
import pandas as pd

from analytics import query


def basket_analysis(
    min_support=0.0005,
    min_confidence=0.01,
    min_lift=1.0
):

    items = query("""
        SELECT DISTINCT order_id, product_id
        FROM dataset_2_order_items
        WHERE order_id IS NOT NULL
          AND product_id IS NOT NULL
    """)

    catalog = query("""
        SELECT product_id, product_name,
               product_category,
               product_subcategory,
               unit_price
        FROM dataset_2_product_catalog
    """)

    baskets = items.groupby(
        "order_id"
    )["product_id"].apply(list)

    total = len(baskets)

    singles = Counter()
    pairs = Counter()

    for basket in baskets:

        products = sorted(set(basket))

        singles.update(products)

        pairs.update(
            combinations(products, 2)
        )

    rules = []

    for (a, b), count in pairs.items():

        support = count / total

        if support < min_support:
            continue

        for first, second in [(a, b), (b, a)]:

            confidence = count / singles[first]

            lift = confidence / (
                singles[second] / total
            )

            if (
                confidence >= min_confidence
                and lift > min_lift
            ):

                rules.append({
                    "product_a": first,
                    "product_b": second,
                    "orders_together": count,
                    "support": support,
                    "confidence": confidence,
                    "lift": lift
                })

    columns = [
        "product_a", "product_b",
        "orders_together", "support",
        "confidence", "lift"
    ]

    result = pd.DataFrame(
        rules, columns=columns
    )

    names = catalog.set_index(
        "product_id"
    )["product_name"]

    result["buy_product"] = result[
        "product_a"
    ].map(names)

    result["recommend_product"] = result[
        "product_b"
    ].map(names)

    return result.sort_values(
        ["lift", "orders_together"],
        ascending=False
    ).reset_index(drop=True)


def upsell_recommendations():

    catalog = query("""
        SELECT product_id, product_name,
               product_category,
               product_subcategory,
               unit_price
        FROM dataset_2_product_catalog
        WHERE unit_price > 0
    """)

    recommendations = []

    for _, product in catalog.iterrows():

        price = product["unit_price"]

        alternatives = catalog[
            (
                catalog["product_category"]
                == product["product_category"]
            )
            & (
                catalog["product_subcategory"]
                == product["product_subcategory"]
            )
            & (catalog["unit_price"] > price)
            & (catalog["unit_price"] <= price * 1.5)
        ].sort_values("unit_price")

        if alternatives.empty:
            continue

        upgrade = alternatives.iloc[0]

        recommendations.append({
            "current_product": product["product_name"],
            "suggested_upgrade": upgrade["product_name"],
            "current_price": price,
            "upgrade_price": upgrade["unit_price"],
            "price_increase_pct": round(
                100 * (
                    upgrade["unit_price"] - price
                ) / price, 2
            )
        })

    return pd.DataFrame(recommendations)


if __name__ == "__main__":

    rules = basket_analysis()

    print("\nBASKET ASSOCIATION RULES")
    print(rules.head(15).to_string(index=False))

    print("\nUPSELL CANDIDATES")
    print(
        upsell_recommendations()
        .head(10).to_string(index=False)
    )
