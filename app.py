import streamlit as st, pandas as pd
from bgtrader.db import *
from bgtrader.market import fetch_gold_data, fetch_usdinr
from bgtrader.strategy import add_indicators, get_signal
from bgtrader.engine import process_completed_candle, mark_to_market, daily_realized_pnl
from bgtrader.backtest import run_backtest

st.set_page_config(page_title="BG AI TRADER PRO", page_icon="🟡", layout="wide")
init_db()
st.title("🟡 BG AI TRADER PRO")
st.caption("GOLD PAPER TRADING • No broker connection • No real orders")

with st.sidebar:
    st.header("Bot Control")
    state = get_state()
    if state["bot_running"]:
        st.success("Paper Bot RUNNING")
        if st.button("⏹ Stop bot", use_container_width=True): set_bot_running(False); st.rerun()
    else:
        st.warning("Paper Bot STOPPED")
        if st.button("▶ Start paper bot", type="primary", use_container_width=True): set_bot_running(True); st.rerun()
    if st.button("↻ Refresh market data", use_container_width=True): st.cache_data.clear(); st.rerun()

try:
    raw = fetch_gold_data()
    fx, fx_note = fetch_usdinr()
except Exception as e:
    st.error(f"Market data unavailable: {e}")
    st.info("Internet check karke refresh karein.")
    st.stop()

df = add_indicators(raw)
if len(df) < 40: st.warning("Indicators ke liye abhi sufficient candles nahi hain."); st.stop()
completed = df.iloc[:-1]
row = completed.iloc[-1]
price = float(row.Close)
cfg, state = get_config(), get_state()
message = process_completed_candle(completed, fx, cfg) if state["bot_running"] else "Bot stopped — display only."
state, pos = get_state(), get_open_trade()
open_pnl = mark_to_market(pos, price, fx) if pos else 0
c1,c2,c3,c4 = st.columns(4)
c1.metric("Paper Balance", f"₹{state['balance']:,.2f}")
c2.metric("Open P/L", f"₹{open_pnl:,.2f}")
c3.metric("Gold Futures Proxy", f"${price:,.2f}")
c4.metric("Today's Realized P/L", f"₹{daily_realized_pnl():,.2f}")
st.info(message)
st.caption(f"Data: Yahoo Finance GC=F (Gold Futures proxy, NOT spot XAUUSD) • USD/INR: {fx:.3f} ({fx_note}) • Candle: {completed.index[-1]}")
signal, explanation = get_signal(row, cfg)
a,b,c = st.columns(3)
a.metric("Strategy Signal", signal); b.metric("RSI 14", f"{row.RSI:.1f}"); c.metric("ATR 14", f"{row.ATR:.2f}")
st.caption(explanation)

t1,t2,t3,t4 = st.tabs(["📈 Dashboard","🧪 Backtest","⚙️ Settings","📜 Trade History"])
with t1:
    st.subheader("Gold chart")
    st.line_chart(completed[["Close","EMA9","EMA21"]].tail(150), height=320)
    st.subheader("Open position")
    if pos:
        st.write({k:pos[k] for k in ["side","entry_time","entry_price","quantity_oz","stop_loss","take_profit"]})
        st.write(f"Unrealized P/L: ₹{open_pnl:,.2f}")
        if st.button("Close paper position at latest completed price"):
            close_trade(price,fx,"Manual close"); st.rerun()
    else: st.info("No open paper trade.")
    st.dataframe(completed[["Open","High","Low","Close","EMA9","EMA21","RSI","ATR"]].tail(15).sort_index(ascending=False),use_container_width=True)
with t2:
    st.write("Historical simulation using the same strategy. Past simulation is not a forecast.")
    if st.button("Run backtest",type="primary"): st.session_state.bt=run_backtest(completed,fx,cfg)
    if "bt" in st.session_state:
        r=st.session_state.bt
        x,y,z,w=st.columns(4)
        x.metric("Ending Balance",f"₹{r['ending_balance']:,.2f}")
        y.metric("Closed Trades",r["trades"])
        z.metric("Win Rate",f"{r['win_rate']:.1f}%")
        w.metric("Net P/L",f"₹{r['net_pnl']:,.2f}")
        st.write(f"Maximum drawdown: ₹{r['max_drawdown']:,.2f}")
        if not r["history"].empty:
            st.line_chart(r["history"].set_index("time")["balance"])
            st.dataframe(r["history"],use_container_width=True)
with t3:
    st.subheader("Risk settings")
    with st.form("risk"):
        risk=st.number_input("Risk per trade (₹)",10.,250.,float(cfg["risk_per_trade"]),10.)
        daily=st.number_input("Daily loss stop (₹)",25.,1000.,float(cfg["daily_loss_limit"]),25.)
        qty=st.number_input("Maximum size (oz)",0.001,0.05,float(cfg["max_quantity_oz"]),0.001,format="%.3f")
        sl=st.number_input("Stop loss ATR multiplier",0.5,4.,float(cfg["sl_atr"]),0.25)
        rr=st.number_input("Reward/risk ratio",1.,4.,float(cfg["reward_risk"]),0.25)
        if st.form_submit_button("Save settings"):
            update_config(dict(risk_per_trade=risk,daily_loss_limit=daily,max_quantity_oz=qty,sl_atr=sl,reward_risk=rr)); st.success("Saved."); st.rerun()
    with st.expander("Reset paper account"):
        st.warning("All paper trades will be deleted and balance reset to ₹5,000.")
        ok=st.checkbox("I understand")
        if st.button("Reset account",disabled=not ok): reset_account(); st.rerun()
with t4:
    trades=get_trades()
    if trades.empty: st.info("No trades yet.")
    else:
        st.dataframe(trades,use_container_width=True)
        st.download_button("Download CSV",export_trades(), "bg_ai_trader_trades.csv","text/csv")

st.divider()
st.warning("Paper simulation only. No real orders. GC=F is Gold Futures, not XAUUSD spot. Data may be delayed/unavailable. No profit is guaranteed.")
if get_state()["bot_running"]:
    st.caption("Bot checks new completed candles only while this app stays open.")
    interval=st.selectbox("Auto-refresh seconds",[30,60,120],index=1)
    try:
        from streamlit_autorefresh import st_autorefresh
        st_autorefresh(interval=interval*1000,key="refresh")
    except Exception: st.caption("Auto-refresh package unavailable; refresh manually.")
