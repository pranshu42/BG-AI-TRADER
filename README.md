# BG ORDERFLOW AI — Simple GitHub Upload Version

This version keeps the entire app in one `app.py` file. Upload these three files directly to the root of your GitHub repository.

## Deploy
1. Upload `app.py`, `requirements.txt`, and `README.md` to the repository root.
2. Open https://share.streamlit.io/
3. Connect GitHub, select this repository and branch `main`.
4. Set Main file path to `app.py`, then Deploy.

## Features
- Binance public crypto candles and order book (no API key)
- Candlestick chart, EMA 9/21, RSI
- Order-book snapshot and imbalance
- Estimated candle footprint
- Rule-based signals and simplified backtest
- Manual and optional automatic paper trading

## Safety and limitations
Paper trades only. No real orders are sent. Order-book snapshots do not reveal market-maker identity or intent. Footprint is an OHLCV estimate, not actual trade-level bid/ask delta. Backtests are simplified and omit fees/slippage/funding and realistic fills. Session paper balances may reset when the app restarts.
