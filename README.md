# Trade & Treasury Risk Monitor

A zero-dependency Python project that turns monthly Indian trade data into a self-contained HTML dashboard. It compares merchandise and services exports/imports, calculates trade balances, charts monthly trends, and models a hypothetical USD/INR treasury sensitivity.

## Data source and integrity

Use the official Ministry of Commerce and Industry / Department of Commerce releases as the primary source for trade statistics:

- [Department of Commerce — Trade Statistics](https://commerce.gov.in/trade-statistics/)
- [Export Import Data Bank (TradeStat)](https://tradestat.commerce.gov.in/eidb/)

The bundled [`data/trade_demo.csv`](data/trade_demo.csv) is a **synthetic demonstration dataset**, not official data. Obtain the relevant official merchandise and services series, record the release/vintage, units and coverage, then map them to the input schema below. Do not present demo totals as reported Indian trade figures. Official tables may be revised; retain the source file and its retrieval date for reproducibility.

## Build the dashboard

Requires Python 3.9 or later; no packages need to be installed.

```bash
python src/trade_dashboard.py \
  --input data/trade_demo.csv \
  --output dashboard.html \
  --source-note "Source: [publisher/release], retrieved YYYY-MM-DD; USD million, monthly."
```

Open `dashboard.html` in a browser. The period selector switches between all, latest 12, or latest 6 months. The FX panel lets you vary base USD/INR and the assumed exposed shares of export receipts and import payments.

## CSV schema

One row per month and trade category. Amounts must be non-negative numbers in **USD million**. Each month must have exactly one observation for both categories; duplicate or incomplete months fail validation instead of being silently treated as zero.

| Column | Example | Meaning |
| --- | --- | --- |
| `period` | `2025-01` | Calendar month in `YYYY-MM` format |
| `trade_type` | `Merchandise` | `Merchandise` or `Services` |
| `exports_usd_m` | `36000` | Exports, USD million |
| `imports_usd_m` | `59000` | Imports, USD million |

Values should be on a consistent reporting basis across both trade categories (period, unit, currency, valuation and coverage). Preserve the original source files and reconcile them before combining series.

## Metrics and sensitivity assumptions

- **Trade balance** = exports − imports, reported separately for merchandise and services and in total.
- **Net exposed USD flow** = exports × exposed export share − imports × exposed import share.
- **Illustrative INR change** = net exposed USD flow × base USD/INR × FX shock percentage.

A positive shock means USD/INR rises (INR depreciation). Export receipts are treated as long USD exposure and import payments as short USD exposure. The default 83 USD/INR rate and 25%/40% exposure shares are illustrative inputs, not sourced market data or a hedge recommendation. The simple model excludes timing, hedges, options, taxes, natural offsets, and changes in trade volumes or pricing; its output is not actual P&L or a forecast.

## Tests

```bash
python -m unittest discover -s tests -v
```

## Resume positioning

**Headline:** MBA Applied Finance | Treasury & Trade Finance Analytics

**Project description:** Built a trade and treasury intelligence dashboard using official trade statistics and developed an illustrative foreign exchange sensitivity model for financial monitoring.

When presenting this project, replace the demo dataset, specify its official source and vintage, and describe FX exposure assumptions as hypothetical.
