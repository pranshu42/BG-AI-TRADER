import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import requests

st.set_page_config(page_title="BG ORDERFLOW AI", page_icon="📊", layout="wide")
st.title("📊 BG ORDERFLOW AI")
st.caption("Live crypto market analysis • Order book • AI signals • Paper trading")
st.warning("PAPER TRADING ONLY. No real orders are sent. Order-book snapshots do not identify market makers. Footprint is an OHLCV estimate, not true trade-level order flow.")

BASE = "https://api.binance.com"

@st.cache_data(ttl=20)
def load_klines(symbol, interval, limit):
    r = requests.get(f"{BASE}/api/v3/klines", params={"symbol":symbol,"interval":interval,"limit":limit}, timeout=15)
    r.raise_for_status()
    cols=["open_time","open","high","low","close","volume","close_time","qv","trades","tb","tq","ignore"]
    d=pd.DataFrame(r.json(),columns=cols)
    for c in ["open","high","low","close","volume"]:
        d[c]=pd.to_numeric(d[c])
    d["time"]=pd.to_datetime(d.open_time,unit="ms")
    d["ema9"]=d.close.ewm(span=9,adjust=False).mean()
    d["ema21"]=d.close.ewm(span=21,adjust=False).mean()
    delta=d.close.diff()
    gain=delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean()
    loss=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
    rs=gain/loss.replace(0,np.nan)
    d["rsi"]=(100-100/(1+rs)).fillna(50)
    return d

@st.cache_data(ttl=5)
def load_book(symbol):
    r=requests.get(f"{BASE}/api/v3/depth",params={"symbol":symbol,"limit":20},timeout=15)
    r.raise_for_status()
    x=r.json()
    return ([[float(a),float(b)] for a,b in x["bids"]],[[float(a),float(b)] for a,b in x["asks"]])

def signal_for(d):
    a,b=d.iloc[-1],d.iloc[-2]
    if a.ema9>b.ema21 and b.ema9<=b.ema21 and a.rsi<72:
        return "BUY","EMA 9 crossed above EMA 21; RSI filter passed."
    if a.ema9<b.ema21 and b.ema9>=b.ema21 and a.rsi>28:
        return "SELL","EMA 9 crossed below EMA 21; RSI filter passed."
    return "WAIT","No fresh EMA crossover. Wait for a clearer setup."

def run_backtest(d):
    x=d.copy()
    x["position"]=(x.ema9>x.ema21).astype(int)
    x["strategy_return"]=x.position.shift(1).fillna(0)*x.close.pct_change().fillna(0)
    x["equity"]=(1+x.strategy_return).cumprod()
    return x

with st.sidebar:
    st.header("Market settings")
    symbol=st.selectbox("Crypto pair",["BTCUSDT","ETHUSDT","BNBUSDT","SOLUSDT","XRPUSDT","DOGEUSDT"])
    interval=st.selectbox("Candle interval",["1m","5m","15m","1h","4h","1d"],index=2)
    limit=st.slider("Candles",100,500,250,50)
    st.divider()
    st.subheader("Paper account")
    starting=st.number_input("Starting balance (USDT)",min_value=100.0,value=1000.0,step=100.0)
    if "initial_balance" not in st.session_state:
        st.session_state.initial_balance=float(starting)
        st.session_state.balance=float(starting)
        st.session_state.trades=[]
        st.session_state.last_auto=""
    if st.button("Reset paper account"):
        st.session_state.initial_balance=float(starting)
        st.session_state.balance=float(starting)
        st.session_state.trades=[]
        st.session_state.last_auto=""
        st.rerun()
    auto=st.toggle("Auto paper-trading",False)
    st.caption("Auto mode simulates trades only; it never sends real orders.")

try:
    df=load_klines(symbol,interval,limit)
    bids,asks=load_book(symbol)
except Exception as e:
    st.error(f"Market data unavailable: {e}")
    st.info("Check internet access and retry. This app uses Binance public market-data endpoints; no API key is required.")
    st.stop()

price=float(df.close.iloc[-1])
signal,reason=signal_for(df)
bid_value=sum(p*q for p,q in bids)
ask_value=sum(p*q for p,q in asks)
imbalance=(bid_value-ask_value)/(bid_value+ask_value)*100 if bid_value+ask_value else 0

m=st.columns(5)
m[0].metric("Last price",f"${price:,.4f}")
m[1].metric("RSI",f"{df.rsi.iloc[-1]:.1f}")
m[2].metric("Signal",signal)
m[3].metric("Paper balance",f"${st.session_state.balance:,.2f}")
pnl=st.session_state.balance-st.session_state.initial_balance
m[4].metric("Paper P&L",f"${pnl:,.2f}",f"{pnl/st.session_state.initial_balance*100:+.2f}%")

t1,t2,t3,t4=st.tabs(["📈 Chart","🧱 Order book","🕯️ Footprint estimate","🧪 Paper trading"])
with t1:
    fig=go.Figure([go.Candlestick(x=df.time,open=df.open,high=df.high,low=df.low,close=df.close,name="Price")])
    fig.add_trace(go.Scatter(x=df.time,y=df.ema9,name="EMA 9"))
    fig.add_trace(go.Scatter(x=df.time,y=df.ema21,name="EMA 21"))
    fig.update_layout(template="plotly_dark",height=540,xaxis_rangeslider_visible=False)
    st.plotly_chart(fig,use_container_width=True)
    st.dataframe(df[["time","open","high","low","close","volume","rsi"]].tail(15),use_container_width=True,hide_index=True)

with t2:
    c1,c2=st.columns(2)
    c1.subheader("Top bids")
    c2.subheader("Top asks")
    bd=pd.DataFrame(bids,columns=["Price","Quantity"])
    ad=pd.DataFrame(asks,columns=["Price","Quantity"])
    bd["Notional USDT"]=bd.Price*bd.Quantity
    ad["Notional USDT"]=ad.Price*ad.Quantity
    c1.dataframe(bd,use_container_width=True,hide_index=True)
    c2.dataframe(ad,use_container_width=True,hide_index=True)
    st.metric("Top-20 order-book imbalance",f"{imbalance:+.1f}%")
    st.caption("Positive means more visible bid notional in this snapshot. Orders can be changed or cancelled.")

with t3:
    fp=df.tail(35).copy()
    spread=(fp.high-fp.low).replace(0,np.nan)
    buy_ratio=((fp.close-fp.low)/spread).clip(0,1).fillna(.5)
    fp["Estimated buy volume"]=fp.volume*buy_ratio
    fp["Estimated sell volume"]=fp.volume-fp["Estimated buy volume"]
    fp["Estimated delta"]=fp["Estimated buy volume"]-fp["Estimated sell volume"]
    fig2=go.Figure()
    fig2.add_trace(go.Bar(x=fp.time,y=fp["Estimated buy volume"],name="Estimated buys"))
    fig2.add_trace(go.Bar(x=fp.time,y=-fp["Estimated sell volume"],name="Estimated sells"))
    fig2.update_layout(template="plotly_dark",barmode="relative",height=420)
    st.plotly_chart(fig2,use_container_width=True)
    st.dataframe(fp[["time","Estimated buy volume","Estimated sell volume","Estimated delta"]].tail(20),use_container_width=True,hide_index=True)
    st.caption("This is only an estimate derived from candle position and total volume. It is not true bid/ask trade delta.")

with t4:
    st.subheader("Paper trading")
    st.write(f"Current signal: **{signal}** — {reason}")
    qty=st.number_input("Quantity (base asset)",min_value=0.000001,value=0.001,format="%.6f")
    def trade(side):
        value=price*qty
        fee=value*0.001
        if side=="BUY":
            if st.session_state.balance<value+fee:
                st.error("Insufficient paper balance.")
                return
            st.session_state.balance-=value+fee
        else:
            st.session_state.balance+=value-fee
        st.session_state.trades.append({"Side":side,"Price":round(price,6),"Quantity":qty,"Value":round(value,4),"Fee":round(fee,4),"Time":pd.Timestamp.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")})
    a,b=st.columns(2)
    if a.button("Paper BUY",use_container_width=True):
        trade("BUY"); st.rerun()
    if b.button("Paper SELL",use_container_width=True):
        trade("SELL"); st.rerun()
    if auto and signal in ["BUY","SELL"]:
        key=f"{symbol}-{interval}-{signal}-{df.time.iloc[-1]}"
        if st.session_state.last_auto!=key:
            trade(signal)
            st.session_state.last_auto=key
            st.info("One simulated trade was placed for this latest candle.")
    if st.session_state.trades:
        st.dataframe(pd.DataFrame(st.session_state.trades),use_container_width=True,hide_index=True)
    else:
        st.info("No paper trades yet.")

st.divider()
st.subheader("AI signal and simple backtest")
st.write(f"**{signal}:** {reason}")
bt=run_backtest(df)
trades=int((bt.position.diff().fillna(0)!=0).sum())
st.metric("Simplified EMA strategy return",f"{(bt.equity.iloc[-1]-1)*100:+.2f}%")
st.line_chart(bt.set_index("time").equity)
st.caption(f"Position changes counted: {trades}. Simplified historical calculation; excludes fees, slippage, spread, funding and realistic fills. Past results do not predict future results.")
st.caption("BG ORDERFLOW AI • Free starter • Public market data • Paper trading only")
