# StakeTrack demo

A Streamlit dashboard for a portfolio of fractional property investments.
**All data in this demo is made up.**
This is a personal project, not affiliated with GetStake.

**[▶ Open the live demo](https://staketrack-demo.streamlit.app/)**

![Overview page: key numbers, monthly dividends, late payments and top yields](screenshots/overview.png)

It answers three questions:

- **What do I really earn?** Yearly yield on the money actually invested, next to the advertised yield.
- **Which properties stopped paying?** Any property without a payment for more than 45 days is flagged.
- **How is my income changing?** Dividends per month or as a running total.

## Properties page

A sortable table with status and area filters, and a map.

![Properties page: table of properties and a map of Dubai](screenshots/properties.png)

<sub>Map data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors</sub>

## Run it

Use Python 3.11 or 3.12 (the pinned pandas has no ready-made Linux package for 3.13).

```
pip install -r requirements.txt
streamlit run dashboard.py
```

## How it works

| File | Role |
|---|---|
| `dashboard.py` | The two pages |
| `portfolio.py` | Calculations (yield, late payments, monthly totals) |
| `demo_data.py` | Generates the made-up portfolio |

In the private version, a weekly GitHub Actions job collects new transactions and
stores them in Supabase (Postgres). The dashboard reads from there.

Yield is the last 12 months of dividends divided by the average amount invested
during that time, so a recent purchase isn't penalised for months it wasn't held.
