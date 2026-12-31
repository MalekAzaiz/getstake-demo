"""Made-up portfolio for the public demo. No real people, purchases or buildings."""

import random
from datetime import datetime, time, timedelta, timezone

# name, area, lat, lon, price, valuation, advertised yield %,
# invested AED, bought (days ago), real yield %, last payment (days ago, None = still paying)
PROPERTIES = [
    ("1 Bed in Copper Heron Tower (1204)", "Dubai Marina", 25.080, 55.142, 1_350_000, 1_462_000, 5.8, 2500, 540, 5.6, None),
    ("Studio in Saffron Loop (311)", "Jumeirah Village Circle", 25.060, 55.209, 720_000, 754_000, 6.4, 1800, 510, 6.1, None),
    ("2 Bed in Quiet Falcon House (702)", "Downtown Dubai", 25.193, 55.276, 2_900_000, 3_132_000, 5.1, 3000, 480, 4.4, None),
    ("1 Bed in Lantern Quay (908)", "Business Bay", 25.185, 55.266, 1_480_000, 1_421_000, 5.7, 1500, 450, 3.9, 96),
    ("3 Bed Townhouse in Juniper Mews (18)", "Dubai Hills", 25.109, 55.246, 3_600_000, 4_176_000, 4.9, 4000, 420, 4.7, None),
    ("Studio in Paper Kite Residences (520)", "Dubai Studio City", 25.041, 55.250, 610_000, 628_000, 6.8, 1200, 420, 6.5, None),
    ("1 Bed in Blue Pebble Court (415)", "MBR City", 25.158, 55.300, 1_240_000, 1_203_000, 5.6, 2000, 360, 5.0, None),
    ("2 Bed in Marble Fox Tower (2106)", "Dubai Marina", 25.076, 55.137, 2_150_000, 2_322_000, 5.4, 1600, 330, 2.8, None),
    ("1 Bed in Willow Wharf (603)", "Town Square", 25.009, 55.290, 890_000, 952_000, 6.0, 1400, 270, 5.3, 58),
    ("4 Bed Villa in Amber Orchard (7)", "Tilal Al Ghaf", 25.021, 55.215, 6_800_000, 6_820_000, 0.0, 2200, 240, 0.0, None),
    ("Studio in Tin Whistle Place (222)", "Jumeirah Village Circle", 25.056, 55.204, 680_000, 707_000, 6.5, 1000, 180, 5.9, None),
    ("1 Bed in Silver Otter Heights (1410)", "Business Bay", 25.182, 55.270, 1_390_000, 1_446_000, 5.5, 1700, 120, 4.8, None),
]
BOUGHT_TOGETHER = {5, 6}   # one payment covering two properties
SOLD_ID, SOLD_DAYS_AGO, SOLD_FOR = 8, 75, 1712.0
SALE_TRANSACTION_ID = 900_001


def build(today: datetime):
    """Same tables as the real database: transactions, properties, investments, last sync."""
    rng = random.Random(7)

    def at(days_ago: int, hour: int) -> datetime:
        day = (today - timedelta(days=days_ago)).date()
        return datetime.combine(day, time(hour), tzinfo=timezone.utc)

    events, properties, investments = [], [], []
    for pid, p in enumerate(PROPERTIES, start=1):
        name, area, lat, lon, price, value, advertised, amount, bought, real, stopped = p
        properties.append({
            "id": pid, "name": name, "area": area, "lat": lat, "lon": lon,
            "price_aed": price, "latest_valuation_aed": value,
            "net_yield_percentage": advertised,
        })
        investments.append({
            "id": 500 + pid, "property_id": pid, "amount_aed": amount,
            "invested_at": at(bought, 10).isoformat(),
        })
        if pid not in BOUGHT_TOGETHER or pid == min(BOUGHT_TOGETHER):
            paid = amount if pid not in BOUGHT_TOGETHER else sum(
                PROPERTIES[i - 1][7] for i in BOUGHT_TOGETHER)
            events.append((at(bought, 9), "deposit", paid + 50, None, None))
            events.append((at(bought, 10), "investment", paid, pid, None))

        last = SOLD_DAYS_AGO + 1 if pid == SOLD_ID else (stopped or 0)
        for days_ago in range(bought - 30, last - 1, -1):
            when = at(days_ago, 11)
            if real and when.weekday() == 4:  # paid on Fridays
                week = amount * real / 100 / 52
                events.append((when, "dividends_distribution",
                               round(week * rng.uniform(0.6, 1.4), 2), pid, None))
    events.append((at(SOLD_DAYS_AGO, 14), "share_sell", SOLD_FOR, None, SALE_TRANSACTION_ID))

    # Weekly sync on Saturdays: nothing newer than the last one is known yet
    synced = (today - timedelta(days=(today.weekday() - 5) % 7)).date()
    events = sorted((e for e in events if e[0].date() <= synced), key=lambda e: e[0])
    transactions, balance = [], 0.0
    for i, (when, kind, amount, pid, fixed_id) in enumerate(events, start=1):
        balance += -amount if kind == "investment" else amount
        transactions.append({
            "id": fixed_id or i, "type": kind, "status": "approved",
            "amount_aed": amount, "balance_cash_aed": round(balance, 2),
            "property_id": pid, "transaction_date": when.isoformat(),
        })
    return transactions, properties, investments, synced.isoformat()
