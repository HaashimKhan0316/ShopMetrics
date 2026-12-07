
import random
from datetime import datetime


def generate_session():

    events = ["session_start", "page_view"]

    stages = [
        ("view_item", 0.80),
        ("add_to_cart", 0.35),
        ("begin_checkout", 0.60),
        ("add_payment_info", 0.65),
        ("purchase", 0.75)
    ]

    for event, probability in stages:

        if random.random() < probability:
            events.append(event)
        else:
            break

    purchased = "purchase" in events

    return {
        "timestamp": datetime.now().isoformat(
            timespec="seconds"
        ),
        "device": random.choice([
            "mobile", "desktop", "tablet"
        ]),
        "events": events,
        "cart": int("add_to_cart" in events),
        "purchase": int(purchased),
        "revenue_usd": round(
            random.uniform(15, 250), 2
        ) if purchased else 0,
        "data_source": "SIMULATED"
    }
