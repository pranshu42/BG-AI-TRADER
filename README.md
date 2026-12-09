# BG ORDERFLOW AI — Free Web Starter

A Streamlit crypto-market analysis and paper-trading dashboard inspired by the uploaded video.

## Included
- Live public crypto candles from Binance (no API key)
- Candlestick chart with EMA 9 / EMA 21 and RSI
- Current order-book snapshot and bid/ask notional imbalance
- Approximate candle footprint visualization
- Rule-based EMA crossover signal
- Simple historical backtest
- Manual and optional automatic **paper trading only**

## Important limitations
- This app does **not** place real trades and contains no real-money broker integration.
- Order-book snapshots do not identify market makers or prove their intentions.
- The footprint is an OHLCV approximation, not true trade-level bid/ask delta.
- Backtests are simplified and exclude slippage, spread, funding, and realistic order fills. Past performance does not predict future results.
- Paper account state is kept in the Streamlit session and may reset on restart.
- Binance public endpoints may be rate-limited or unavailable in some regions/networks.

## Run on your computer
1. Install Python 3.10 or newer.
2. Extract the ZIP.
3. Open a terminal in this folder.
4. Run:

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deploy free with Streamlit Community Cloud
1. Create a GitHub repository and upload all files/folders from this project.
2. Visit https://share.streamlit.io/ and sign in with GitHub.
3. Choose the repository, branch, and `app.py`.
4. Deploy.

## Suggested next development stages
1. Persist paper trades in SQLite/Supabase.
2. Add WebSocket streaming and real trade-level footprint.
3. Add configurable risk limits, stop-loss, take-profit, and alerting.
4. Only after extensive testing, consider a broker/exchange sandbox integration. Never expose API secret keys in frontend code or commit them to GitHub.
