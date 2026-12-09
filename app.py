import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from src.market import get_klines, get_order_book, get_price
from src.engine import indicators, backtest, make_signal, simulate_trade, footprint
from src.storage import init_state, reset_paper

st.set_page_config(page_title="BG OrderFlow AI", page_icon="📊", layout="wide")
init_state()

st.markdown("""
<style>
.block-container {padding-top:1.2rem}
[data-testid="stMetric"] {background:#111827;padding:14px;border-radius:12px}
.small-muted {color:#9ca3af;font-size:0.85rem}
</style>
""", unsafe_allow_html=True)

st.title("📊 BG ORDERFLOW AI")
st.caption("Market dashboard • Order-book depth • Footprint estimate • AI signals • Paper trading")
st.warning("PAPER TRADING ONLY — this project does not place real orders. Order-book walls are not proof of market-maker activity. Footprint is an OHLCV-based estimate, not exchange trade-by-trade delta.")

with st.sidebar:
    st.header("Settings")
    symbol = st.selectbox("Crypto pair", ["BTCUSDT","ETHUSDT","BNBUSDT","SOLUSDT","XRPUSDT","DOGEUSDT"], index=0)
    interval = st.selectbox("Candle interval", ["1m","5m","15m","1h","4h","1d"], index=2)
    limit = st.slider("Candles", 100, 500, 250, 50)
    st.divider()
    st.subheader("Paper account")
    starting = st.number_input("Starting balance (USDT)", min_value=100.0, value=1000.0, step=100.0)
    risk_pct = st.slider("Risk per trade (%)", 0.25, 5.0, 1.0, 0.25)
    auto_paper = st.toggle("Auto paper-trading", value=False)
    st.caption("Auto mode simulates trades only when a fresh signal appears.")
    if st.button("Reset paper account", use_container_width=True):
        reset_paper(starting)
        st.rerun()

try:
    raw = get_klines(symbol, interval, limit)
    df = indicators(raw)
    price = float(df.close.iloc[-1])
    ob = get_order_book(symbol)
    bid, ask = ob["bids"], ob["asks"]
    signal = make_signal(df)
except Exception as e:
    st.error(f"Could not load live market data: {e}")
    st.info("Check internet access and try again. Binance public market data is used; no API key is required.")
    st.stop()

if "balance" not in st.session_state:
    st.session_state.balance = float(starting)
if "initial_balance" not in st.session_state:
    st.session_state.initial_balance = float(starting)
if "trades" not in st.session_state:
    st.session_state.trades = []
if "last_auto_signal" not in st.session_state:
    st.session_state.last_auto_signal = ""

c1,c2,c3,c4,c5 = st.columns(5)
c1.metric("Last price", f"${price:,.4f}")
c2.metric("24h change (selected candles)", f"{((price/float(df.close.iloc[-min(2,len(df))])-1)*100):+.2f}%")
c3.metric("AI signal", signal["action"])
c4.metric("Paper balance", f"${st.session_state.balance:,.2f}")
pnl = st.session_state.balance - st.session_state.initial_balance
c5.metric("Paper P&L", f"${pnl:,.2f}", f"{pnl/st.session_state.initial_balance*100:+.2f}%")

tab1,tab2,tab3,tab4,tab5 = st.tabs(["📈 Market chart","🧱 Order book","🕯️ Footprint estimate","🤖 AI & backtest","🧪 Paper trading"])

with tab1:
    fig = go.Figure(data=[go.Candlestick(x=df.time, open=df.open, high=df.high, low=df.low, close=df.close, name="Price")])
    fig.add_trace(go.Scatter(x=df.time,y=df.ema9,name="EMA 9",line=dict(width=1.5)))
    fig.add_trace(go.Scatter(x=df.time,y=df.ema21,name="EMA 21",line=dict(width=1.5)))
    fig.update_layout(height=560, xaxis_rangeslider_visible=False, template="plotly_dark", margin=dict(l=10,r=10,t=25,b=10))
    st.plotly_chart(fig,use_container_width=True)
    st.dataframe(df[["time","open","high","low","close","volume","rsi"]].tail(15),use_container_width=True,hide_index=True)

with tab2:
    b1,b2 = st.columns(2)
    b1.subheader("Top bids")
    b2.subheader("Top asks")
    bids = pd.DataFrame(bid[:15],columns=["Price","Quantity"])
    asks = pd.DataFrame(ask[:15],columns=["Price","Quantity"])
    bids["Notional (USDT)"] = bids.Price*bids.Quantity
    asks["Notional (USDT)"] = asks.Price*asks.Quantity
    b1.dataframe(bids.style.format({"Price":"{:,.4f}","Quantity":"{:,.5f}","Notional (USDT)":"{:,.2f}"}),use_container_width=True,hide_index=True)
    b2.dataframe(asks.style.format({"Price":"{:,.4f}","Quantity":"{:,.5f}","Notional (USDT)":"{:,.2f}"}),use_container_width=True,hide_index=True)
    bid_total=sum(float(x[0])*float(x[1]) for x in bid[:20])
    ask_total=sum(float(x[0])*float(x[1]) for x in ask[:20])
    st.metric("Top-20 book imbalance", f"{(bid_total-ask_total)/(bid_total+ask_total)*100:+.1f}%", "Positive = more visible bid notional")
    st.caption("Order book is a snapshot and can change or be cancelled. It does not reveal the identity or intent of market participants.")

with tab3:
    st.subheader("Estimated candle footprint")
    fp = footprint(df.tail(35))
    fig2 = go.Figure()
    fig2.add_trace(go.Bar(x=fp.time,y=fp.buy_est,name="Estimated buy volume"))
    fig2.add_trace(go.Bar(x=fp.time,y=-fp.sell_est,name="Estimated sell volume"))
    fig2.update_layout(barmode="relative",height=430,template="plotly_dark",yaxis_title="Estimated volume",xaxis_title="Candle time")
    st.plotly_chart(fig2,use_container_width=True)
    st.dataframe(fp.tail(20),use_container_width=True,hide_index=True)
    st.caption("Approximation from candle direction and volume. Accurate bid/ask delta requires trade-level data with aggressor-side classification.")

with tab4:
    st.subheader("Signal logic")
    st.write(signal["reason"])
    st.write(f"RSI: **{df.rsi.iloc[-1]:.1f}** · EMA 9: **{df.ema9.iloc[-1]:,.4f}** · EMA 21: **{df.ema21.iloc[-1]:,.4f}**")
    st.caption("Educational rule-based signal: EMA 9/21 trend + RSI filter. Not a prediction or guaranteed profitable strategy.")
    bt = backtest(df)
    x1,x2,x3 = st.columns(3)
    x1.metric("Backtest trades", str(bt["trades"]))
    x2.metric("Win rate", f'{bt["win_rate"]:.1f}%')
    x3.metric("Strategy return", f'{bt["return_pct"]:+.2f}%')
    st.line_chart(bt["equity"])
    st.dataframe(bt["log"],use_container_width=True,hide_index=True)

with tab5:
    st.subheader("Paper execution controls")
    st.write(f"Current signal: **{signal['action']}** — {signal['reason']}")
    qty = st.number_input("Quantity (base asset)", min_value=0.000001, value=0.001, format="%.6f")
    a,b = st.columns(2)
    if a.button("Paper BUY",use_container_width=True):
        simulate_trade("BUY",price,qty)
        st.success("Paper BUY simulated.")
        st.rerun()
    if b.button("Paper SELL",use_container_width=True):
        simulate_trade("SELL",price,qty)
        st.success("Paper SELL simulated.")
        st.rerun()
    if auto_paper and signal["action"] in ("BUY","SELL") and st.session_state.last_auto_signal != f"{symbol}-{interval}-{signal['action']}-{df.time.iloc[-1]}":
        simulate_trade(signal["action"],price,qty)
        st.session_state.last_auto_signal = f"{symbol}-{interval}-{signal['action']}-{df.time.iloc[-1]}"
        st.info("One automatic paper trade simulated for this latest candle.")
    st.subheader("Trade history")
    if st.session_state.trades:
        st.dataframe(pd.DataFrame(st.session_state.trades),use_container_width=True,hide_index=True)
    else:
        st.info("No paper trades yet.")
    st.caption("Paper trading state is stored in the current Streamlit session. It may reset when the app restarts.")

st.divider()
st.markdown('<p class="small-muted">BG ORDERFLOW AI • Free starter build • Public market data • No real-money execution</p>',unsafe_allow_html=True)
