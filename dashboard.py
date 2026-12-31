"""
StakeTrack dashboard, demo version with made-up data
Run with: streamlit run dashboard.py
"""

from datetime import datetime, timezone

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import demo_data
import portfolio as pf

ACCENT = "#1D9E75"
GRID = "rgba(128,128,128,0.2)"

st.set_page_config(page_title="StakeTrack", page_icon="🏙️", layout="wide")


# ── Data ──────────────────────────────────────────────────────────────────────
@st.cache_data(ttl=3600)
def load_data():
    return demo_data.build(datetime.now(timezone.utc))


# ── Formatting ────────────────────────────────────────────────────────────────
def aed(value: float, decimals: int = 0) -> str:
    return f"AED {value:,.{decimals}f}"


def percent(value) -> str:
    return "–" if value is None or pd.isna(value) else f"{value:.1f}%"


def style(fig: go.Figure, height: int) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=0, r=0, t=8, b=0), bargap=0.35,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
    )
    return fig


def show(fig: go.Figure):
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


# ── Load ──────────────────────────────────────────────────────────────────────
raw_tx, raw_props, raw_investments, synced = load_data()
tx = pf.prepare_transactions(raw_tx)
lots = pf.get_lots(raw_investments, tx)
today = pd.Timestamp.now(tz="UTC").tz_localize(None)
last_sync = pd.Timestamp(synced)
as_of = min(today, last_sync + pd.Timedelta(days=1))

summary = pf.summarize(tx, lots, as_of)
table = pf.property_table(tx, lots, raw_props, as_of)
owned = table[table["state"] != "sold"]
late = table[table["state"] == "late"].sort_values("gap", ascending=False)

# ── Header ────────────────────────────────────────────────────────────────────
st.title("StakeTrack")
st.caption(f"{len(owned)} properties · last sync {last_sync:%d %b %Y}")
st.info("This is a demo. Every property, purchase and payment is made up.", icon="🧪")

overview_tab, properties_tab = st.tabs(["Overview", "Properties"])

# ── Overview ──────────────────────────────────────────────────────────────────
with overview_tab:
    k = st.columns(5)
    k[0].metric("Invested", aed(summary["invested"]),
                help="What you paid for the properties you still own.")
    k[1].metric("Dividends, all time", aed(summary["dividends"], 2))
    k[2].metric("Dividends, last 12 months", aed(summary["dividends_12m"], 2))
    k[3].metric("Your yearly yield", percent(summary["yield"]),
                help="Dividends of the last 12 months ÷ the average amount you had "
                     "invested during that time.")
    k[4].metric("Wallet", aed(summary["wallet"], 2))

    chart_col, attention_col = st.columns([2, 1], gap="large")

    with chart_col:
        st.subheader("Dividends")
        view = st.radio("Dividends view", ["Per month", "Running total"],
                        horizontal=True, label_visibility="collapsed")
        monthly = pf.monthly_dividends(tx, as_of)
        if view == "Per month":
            fig = go.Figure(go.Bar(
                x=monthly.index, y=monthly["amount"], marker_color=ACCENT,
                hovertemplate="%{x|%B %Y}<br><b>AED %{y:,.2f}</b><extra></extra>",
            ))
        else:
            fig = go.Figure(go.Scatter(
                x=monthly.index, y=monthly["total"], mode="lines",
                line=dict(color=ACCENT, width=2), fill="tozeroy",
                fillcolor="rgba(29,158,117,0.1)",
                hovertemplate="End of %{x|%B %Y}<br><b>AED %{y:,.2f}</b><extra></extra>",
            ))
            fig.update_layout(hovermode="x")
        fig.update_xaxes(showgrid=False, tickformat="%b\n%Y", dtick="M2")
        fig.update_yaxes(gridcolor=GRID, zeroline=False, tickprefix="AED ",
                         rangemode="tozero")
        show(style(fig, 320))

    with attention_col:
        st.subheader("Needs attention")
        if late.empty:
            st.success("Every property that should pay is paying.", icon="✅")
        for p in late.itertuples():
            paid = f"last paid {p.last_payment:%d %b %Y}" if pd.notna(p.last_payment) else "never paid"
            st.markdown(f"⚠️ **{p.name}**  \n{p.gap} days without a payment, {paid}")

    st.subheader("Top 10 by yearly yield")
    st.caption("Your yield over the last 12 months, for properties held at least "
               f"{pf.MIN_DAYS_FOR_YIELD} days.")
    top = owned.dropna(subset=["yield"]).nlargest(10, "yield").iloc[::-1]
    fig = go.Figure(go.Bar(
        x=top["yield"], y=top["name"], orientation="h", marker_color=ACCENT,
        text=[percent(v) for v in top["yield"]], textposition="outside",
        cliponaxis=False, customdata=top[["invested", "dividends", "advertised"]],
        hovertemplate="<b>%{y}</b><br>Your yield %{x:.1f}%<br>Advertised "
                      "%{customdata[2]:.1f}%<br>Invested AED %{customdata[0]:,.0f}<br>"
                      "Dividends AED %{customdata[1]:,.2f}<extra></extra>",
    ))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(automargin=True, ticksuffix="  ")
    show(style(fig, 360))

# ── Properties ────────────────────────────────────────────────────────────────
with properties_tab:
    f1, f2 = st.columns(2)
    labels = {"late": "Needs attention", "paying": "Paying",
              "no_rent": "No rent expected", "sold": "Sold"}
    states = f1.multiselect("Status", list(labels), format_func=labels.get,
                            placeholder="All")
    areas = f2.multiselect("Area", sorted(table["area"].dropna().unique()),
                           placeholder="All")
    shown = table
    if states:
        shown = shown[shown["state"].isin(states)]
    if areas:
        shown = shown[shown["area"].isin(areas)]

    st.caption(f"{len(shown)} properties · {aed(shown['invested'].sum())} invested · "
               f"{aed(shown['dividends'].sum(), 2)} in dividends")
    number = st.column_config.NumberColumn
    st.dataframe(
        shown[["name", "status", "invested", "dividends", "yield", "advertised",
               "price_change", "last_payment", "area"]],
        hide_index=True, use_container_width=True,
        height=min(560, 35 * (len(shown) + 1) + 3),
        column_config={
            "name": st.column_config.TextColumn("Property", width="large"),
            "status": "Status",
            "invested": number("Invested", format="AED %.0f"),
            "dividends": number("Dividends", format="AED %.2f"),
            "yield": number("Your yield", format="%.1f%%",
                            help="Last 12 months of dividends ÷ average amount invested."),
            "advertised": number("Advertised", format="%.1f%%"),
            "price_change": number(
                "Price change", format="%.1f%%",
                help="Latest valuation compared with the original purchase price of "
                     "the property. Not your own gain if you bought in later."),
            "last_payment": st.column_config.DateColumn("Last payment", format="D MMM YYYY"),
            "area": "Area",
        },
    )

    st.subheader("Where they are")
    st.caption("Bigger circles mean more invested.")
    spots = shown.dropna(subset=["lat", "lon"])
    if len(spots):
        fig = go.Figure(go.Scattermapbox(
            lat=spots["lat"].astype(float), lon=spots["lon"].astype(float),
            mode="markers", text=spots["name"],
            customdata=spots[["invested", "status"]],
            marker=dict(size=spots["invested"].clip(lower=0) ** 0.5 / 1.6 + 8,
                        color=ACCENT, opacity=0.7),
            hovertemplate="<b>%{text}</b><br>AED %{customdata[0]:,.0f} invested<br>"
                          "%{customdata[1]}<extra></extra>",
        ))
        fig.update_layout(mapbox=dict(
            style="open-street-map", zoom=9.6,
            center=dict(lat=float(spots["lat"].astype(float).mean()),
                        lon=float(spots["lon"].astype(float).mean())),
        ))
        show(style(fig, 460))
    else:
        st.info("No properties match these filters.")
