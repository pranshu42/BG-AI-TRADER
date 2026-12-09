import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import requests

st.set_page_config(page_title="BG ORDERFLOW AI", page_icon="📊", layout="wide")
st.title("📊 BG ORDERFLOW AI")
st.caption("Live crypto market analysis • Order book • AI signals • Paper trading")
st.warning("PAPER TRADING ONLY. No real orders are sent. Order-book snapshots do not identify market makers. Footprint is an OHLCV estimate, not true trade-level order flow.")

BINANCE = "https://data-api.binance.vision"
KRAKEN = "https://api.kraken.com/0/public"
TIMEFRAMES = {"1m":1,"5m":5,"15m":15,"1h":60,"4h":240,"1d":1440}
KRAKEN_PAIRS = {"BTCUSDT":"XBTUSDT","ETHUSDT":"ETHUSDT","BNBUSDT":"BNBUSDT","SOLUSDT":"SOLUSDT","XRPUSDT":"XRPUSDT","DOGEUSDT":"DOGEUSDT"}

def get_json(url, params):
    response = requests.get(url, params=params, timeout=18, headers={"User-Agent":"BG-ORDERFLOW-AI/1.0"})
    response.raise_for_status()
    data=response.json()
    if isinstance(data,dict) and data.get("error"):
        raise RuntimeError(str(data["error"]))
    return data

def binance_klines(symbol, interval, limit):
    rows=get_json(f"{BINANCE}/api/v3/klines",{"symbol":symbol,"interval":interval,"limit":limit})
    cols=["open_time","open","high","low","close","volume","close_time","qv","trades","tb","tq","ignore"]
    d=pd.DataFrame(rows,columns=cols)
    d["time"]=pd.to_datetime(d.open_time,unit="ms")
    return d[["time","open","high","low","close","volume"]]

def kraken_klines(symbol, interval, limit):
    pair=KRAKEN_PAIRS.get(symbol,symbol)
    result=get_json(f"{KRAKEN}/OHLC",{"pair":pair,"interval":TIMEFRAMES[interval]})["result"]
    key=next(k for k in result if k!="last")
    rows=result[key][-limit:]
    d=pd.DataFrame(rows,columns=["time","open","high","low","close","vwap","volume","count"])
    d["time"]=pd.to_datetime(pd.to_numeric(d.time),unit="s")
    return d[["time","open","high","low","close","volume"]]

def binance_book(symbol):
    d=get_json(f"{BINANCE}/api/v3/depth",{"symbol":symbol,"limit":20})
    return ([[float(p),float(q)] for p,q in d["bids"]],[[float(p),float(q)] for p,q in d["asks"]])

def kraken_book(symbol):
    pair=KRAKEN_PAIRS.get(symbol,symbol)
    result=get_json(f"{KRAKEN}/Depth",{"pair":pair,"count":20})["result"]
    key=next(iter(result))
    return ([[float(x[0]),float(x[1])] for x in result[key]["bids"]],[[float(x[0]),float(x[1])] for x in result[key]["asks"]])

@st.cache_data(ttl=15)
def load_market(symbol, interval, limit):
    errors=[]
    for provider, candle_fn, book_fn in [
        ("Binance public data endpoint",binance_klines,binance_book),
        ("Kraken public data fallback",kraken_klines,kraken_book)
    ]:
        try:
            candles=candle_fn(symbol,interval,limit) if provider.startswith("Binance") else candle_fn(symbol,interval,limit)
            bids,asks=book_fn(symbol)
            for c in ["open","high","low","close","volume"]:
                candles[c]=pd.to_numeric(candles[c],errors="coerce")
            return candles.dropna(),bids,asks,provider
        except Exception as e:
            errors.append(f"{provider}: {e}")
    raise RuntimeError(" | ".join(errors))

def add_indicators(d):
    d=d.copy()
    d["ema9"]=d.close.ewm(span=9,adjust=False).mean()
    d["ema21"]=d.close.ewm(span=21,adjust=False).mean()
    delta=d.close.diff()
    gain=delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean()
    loss=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
    rs=gain/loss.replace(0,np.nan)
    d["rsi"]=(100-100/(1+rs)).fillna(50)
    return d

def make_signal(d):
    a,b=d.iloc[-1],d.iloc[-2]
    if a.ema9>b.ema21 and b.ema9<=b.ema21 and a.rsi<72:
        return "BUY","EMA 9 crossed above EMA 21 and RSI filter passed."
    if a.ema9<b.ema21 and b.ema9>=b.ema21 and a.rsi>28:
        return "SELL","EMA 9 crossed below EMA 21 and RSI filter passed."
    return "WAIT","No fresh EMA crossover. Wait for confirmation."

def backtest(d):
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
    st.caption("Automatic mode simulates trades only; no real orders.")

try:
    raw,bids,asks,provider=load_market(symbol,interval,limit)
    df=add_indicators(raw)
except Exception as e:
    st.error(f"Market data unavailable from both providers: {e}")
    st.info("The app first tries Binance's public market-data domain, then Kraken. If both fail, check Streamlit logs or retry later.")
    st.stop()

price=float(df.close.iloc[-1])
signal,reason=make_signal(df)
bid_value=sum(p*q for p,q in bids)
ask_value=sum(p*q for p,q in asks)
imbalance=(bid_value-ask_value)/(bid_value+ask_value)*100 if bid_value+ask_value else 0

st.success(f"Market data source: {provider}")
m=st.columns(5)
m[0].metric("Last price",f"${price:,.4f}")
m[1].metric("RSI",f"{df.rsi.iloc[-1]:.1f}")
m[2].metric("AI signal",signal)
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
    bd=pd.DataFrame(bids,columns=["Price","Quantity"]); ad=pd.DataFrame(asks,columns=["Price","Quantity"])
    bd["Notional USDT"]=bd.Price*bd.Quantity; ad["Notional USDT"]=ad.Price*ad.Quantity
    c1.dataframe(bd,use_container_width=True,hide_index=True)
    c2.dataframe(ad,use_container_width=True,hide_index=True)
    st.metric("Top-20 order-book imbalance",f"{imbalance:+.1f}%")
    st.caption("A snapshot only. Visible orders can be changed or cancelled.")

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
    st.caption("OHLCV estimate only; not true trade-by-trade bid/ask delta.")

with t4:
    st.subheader("Paper trading")
    st.write(f"Current signal: **{signal}** — {reason}")
    qty=st.number_input("Quantity (base asset)",min_value=0.000001,value=0.001,format="%.6f")
    def execute_paper(side):
        value=price*qty; fee=value*0.001
        if side=="BUY":
            if st.session_state.balance<value+fee:
                st.error("Insufficient paper balance."); return
            st.session_state.balance-=value+fee
        else:
            st.session_state.balance+=value-fee
        st.session_state.trades.append({"Side":side,"Price":round(price,6),"Quantity":qty,"Value":round(value,4),"Fee":round(fee,4),"Time":pd.Timestamp.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")})
    a,b=st.columns(2)
    if a.button("Paper BUY",use_container_width=True):
        execute_paper("BUY"); st.rerun()
    if b.button("Paper SELL",use_container_width=True):
        execute_paper("SELL"); st.rerun()
    if auto and signal in ["BUY","SELL"]:
        key=f"{symbol}-{interval}-{signal}-{df.time.iloc[-1]}"
        if st.session_state.last_auto!=key:
            execute_paper(signal); st.session_state.last_auto=key
            st.info("One simulated paper trade was placed for the latest candle.")
    if st.session_state.trades:
        st.dataframe(pd.DataFrame(st.session_state.trades),use_container_width=True,hide_index=True)
    else:
        st.info("No paper trades yet.")

st.divider()
st.subheader("AI signal and simplified backtest")
st.write(f"**{signal}:** {reason}")
bt=backtest(df)
st.metric("Simplified EMA strategy return",f"{(bt.equity.iloc[-1]-1)*100:+.2f}%")
st.line_chart(bt.set_index("time").equity)
st.caption("Backtest omits fees, slippage, spread, funding and realistic fills. Past results do not predict future results.")
st.caption("BG ORDERFLOW AI • Free web starter • Public data • Paper trading only")
