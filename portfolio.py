"""Portfolio calculations. No Streamlit or database code here."""

import pandas as pd

from demo_data import SALE_TRANSACTION_ID, SOLD_ID

# The platform doesn't say which property a share sale belongs to.
# {transaction id: property id}
SALES = {SALE_TRANSACTION_ID: SOLD_ID}

LATE_AFTER_DAYS = 45    # no dividend for this long = needs attention
MIN_DAYS_FOR_YIELD = 60  # too early to show a yearly yield before this


def prepare_transactions(rows: list[dict]) -> pd.DataFrame:
    tx = pd.DataFrame(rows)
    tx = tx[tx["status"] == "approved"].copy()
    tx["date"] = pd.to_datetime(
        tx["transaction_date"], utc=True, format="ISO8601"
    ).dt.tz_localize(None)
    tx["amount_aed"] = tx["amount_aed"].astype(float)
    return tx


def get_lots(investments: list[dict], tx: pd.DataFrame) -> pd.DataFrame:
    """One row per purchase per property, with the sale date if it was sold."""
    lots = pd.DataFrame(investments, columns=["property_id", "invested_at", "amount_aed"])
    lots = pd.DataFrame({
        "property_id": lots["property_id"].astype(int),
        "bought": pd.to_datetime(
            lots["invested_at"], utc=True, format="ISO8601"
        ).dt.tz_localize(None),
        "amount": lots["amount_aed"].astype(float),
    })
    sales = tx[tx["type"] == "share_sell"]
    sold = {SALES[t.id]: t.date for t in sales.itertuples() if t.id in SALES}
    lots["sold"] = pd.to_datetime(lots["property_id"].map(sold))
    return lots


def get_dividends(tx: pd.DataFrame) -> pd.DataFrame:
    return tx[tx["type"] == "dividends_distribution"]


def average_capital(lots: pd.DataFrame, as_of: pd.Timestamp) -> float:
    """Average AED invested over the last 365 days, counting only days held."""
    start = as_of - pd.Timedelta(days=365)
    end = lots["sold"].fillna(as_of).clip(upper=as_of)
    held = (end - lots["bought"].clip(lower=start)).dt.total_seconds() / 86400
    return float((lots["amount"] * held.clip(lower=0) / 365).sum())


def yearly_yield(dividends: pd.DataFrame, lots: pd.DataFrame, as_of: pd.Timestamp):
    """Dividends of the last 12 months as a % of the money invested meanwhile."""
    if lots.empty or (as_of - lots["bought"].min()).days < MIN_DAYS_FOR_YIELD:
        return None
    capital = average_capital(lots, as_of)
    recent = dividends[dividends["date"] > as_of - pd.Timedelta(days=365)]
    return recent["amount_aed"].sum() / capital * 100 if capital else None


def summarize(tx: pd.DataFrame, lots: pd.DataFrame, as_of: pd.Timestamp) -> dict:
    div = get_dividends(tx)
    paid = tx.loc[tx["type"] == "investment", "amount_aed"].sum()
    recent = div[div["date"] > as_of - pd.Timedelta(days=365)]
    latest = tx.sort_values(["date", "id"]).iloc[-1]
    return {
        "invested": lots.loc[lots["sold"].isna(), "amount"].sum(),
        "dividends": div["amount_aed"].sum(),
        "dividends_12m": recent["amount_aed"].sum(),
        "yield": yearly_yield(div, lots, as_of),
        "wallet": float(latest["balance_cash_aed"] or 0),
        "missing_purchases": round(paid - lots["amount"].sum(), 2),
        "unmatched_sales": int(
            (~tx.loc[tx["type"] == "share_sell", "id"].isin(list(SALES))).sum()
        ),
    }


def monthly_dividends(tx: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    div = get_dividends(tx)
    monthly = div.groupby(div["date"].dt.to_period("M"))["amount_aed"].sum()
    months = pd.period_range(monthly.index.min(), as_of.to_period("M"), freq="M")
    out = monthly.reindex(months, fill_value=0).rename("amount").to_frame()
    out["total"] = out["amount"].cumsum()
    out.index = out.index.to_timestamp()
    return out


def property_table(
    tx: pd.DataFrame, lots: pd.DataFrame, properties: list[dict], as_of: pd.Timestamp
) -> pd.DataFrame:
    div = get_dividends(tx)
    rows = []
    for p in properties:
        my_lots = lots[lots["property_id"] == p["id"]]
        my_div = div[div["property_id"] == p["id"]]
        last = my_div["date"].max()
        sold = my_lots["sold"].notna().any()
        since = last if pd.notna(last) else my_lots["bought"].min()
        gap = (as_of - since).days if pd.notna(since) else None

        if sold:
            state, status = "sold", "Sold"
        elif my_div.empty and not p["net_yield_percentage"]:
            state, status = "no_rent", "No rent expected"
        elif gap is not None and gap > LATE_AFTER_DAYS:
            state, status = "late", f"⚠️ No payment for {gap} days"
        else:
            state, status = "paying", "✅ Paying"

        price, value = p["price_aed"], p["latest_valuation_aed"]
        rows.append({
            "id": p["id"],
            "name": p["name"],
            "area": p["area"],
            "state": state,
            "status": status,
            "invested": my_lots["amount"].sum(),
            "dividends": my_div["amount_aed"].sum(),
            "yield": None if sold else yearly_yield(my_div, my_lots, as_of),
            "advertised": p["net_yield_percentage"],
            "price_change": (value / price - 1) * 100 if price and value else None,
            "last_payment": last,
            "gap": gap,
            "lat": p["lat"],
            "lon": p["lon"],
        })
    table = pd.DataFrame(rows)
    table["yield"] = table["yield"].astype(float)
    order = {"late": 0, "paying": 1, "no_rent": 2, "sold": 3}
    return (
        table.assign(_o=table["state"].map(order))
        .sort_values(["_o", "yield"], ascending=[True, False])
        .drop(columns="_o")
        .reset_index(drop=True)
    )
