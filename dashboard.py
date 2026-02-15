import streamlit as st
import ccxt
import pandas as pd
import pandas_ta as ta
import plotly.graph_objects as go
import time
from datetime import datetime

st.set_page_config(page_title="MonsterBot Cloud", layout="wide", page_icon="🦁")
st.title("🚀 MonsterBot - Cloud Edition")

# --- Security: Load Keys from Secrets ---
# הבוט יחפש את המפתחות בכספת של השרת
try:
    API_KEY = st.secrets["API_KEY"]
    SECRET_KEY = st.secrets["SECRET_KEY"]
except:
    st.error("❌ מפתחות חסרים! נא להגדיר אותם ב-Streamlit Secrets.")
    st.stop()

@st.cache_resource
def init_exchange():
    exchange = ccxt.binanceusdm({
        'apiKey': API_KEY,
        'secret': SECRET_KEY,
        'enableRateLimit': True,
        'options': {'defaultType': 'future'}
    })
    # URL MAPPING FIX (Testnet)
    base_url = 'https://testnet.binancefuture.com/fapi'
    exchange.urls['api'] = {
        'fapiPublic': base_url + '/v1',
        'fapiPrivate': base_url + '/v1',
        'fapiPrivateV2': base_url + '/v2',
        'fapiPrivateV3': base_url + '/v2',
        'public': base_url + '/v1',
        'private': base_url + '/v1',
        'sapi': base_url + '/v1',
    }
    exchange.has['fetchCurrencies'] = False
    return exchange

exchange = init_exchange()

def get_market_data():
    try:
        bars = exchange.fetch_ohlcv('BTC/USDT', timeframe='1m', limit=50)
        df = pd.DataFrame(bars, columns=['time', 'open', 'high', 'low', 'close', 'volume'])
        df['time'] = pd.to_datetime(df['time'], unit='ms')
        df.ta.rsi(length=14, append=True)
        df.ta.bbands(length=20, std=2, append=True)
        return df
    except:
        return None

col1, col2, col3, col4 = st.columns(4)
metric_price = col1.empty()
metric_rsi = col2.empty()
metric_pos = col3.empty()
metric_pnl = col4.empty()
chart_placeholder = st.empty()
st.markdown("---")
log_placeholder = st.empty()

if st.button('START CLOUD BOT ☁️'):
    logs = []
    while True:
        df = get_market_data()
        if df is not None:
            last = df.iloc[-2]
            current_price = last['close']
            
            rsi_col = [c for c in df.columns if 'RSI' in c][0]
            upper_col = [c for c in df.columns if 'BBU' in c][0]
            lower_col = [c for c in df.columns if 'BBL' in c][0]
            
            rsi = last[rsi_col]
            upper = last[upper_col]
            lower = last[lower_col]
            
            metric_price.metric("Bitcoin Price", f"${current_price:.2f}")
            metric_rsi.metric("RSI Strength", f"{rsi:.2f}")
            
            status_text = "No Position"
            pnl_text = "0.00$"
            try:
                positions = exchange.fetch_positions(['BTC/USDT'])
                for p in positions:
                    if float(p['contracts']) > 0:
                        side = p['side'].upper()
                        pnl = float(p['unrealizedPnl'])
                        status_text = f"OPEN {side}"
                        pnl_text = f"{pnl:.2f}$"
            except: pass

            metric_pos.metric("Status", status_text)
            metric_pnl.metric("Unrealized PNL", pnl_text)

            fig = go.Figure(data=[go.Candlestick(x=df['time'], open=df['open'], high=df['high'], low=df['low'], close=df['close'], name='BTC')])
            fig.add_trace(go.Scatter(x=df['time'], y=df[upper_col], line=dict(color='blue', width=1), name='Upper BB'))
            fig.add_trace(go.Scatter(x=df['time'], y=df[lower_col], line=dict(color='blue', width=1), name='Lower BB'))
            fig.update_layout(height=500, margin=dict(l=0, r=0, t=0, b=0), template="plotly_dark")
            chart_placeholder.plotly_chart(fig, use_container_width=True, key=f"chart_{time.time()}")

            log_msg = f"{datetime.now().strftime('%H:%M:%S')} | RSI: {rsi:.2f} | Price: {current_price}"
            if rsi < 30 and current_price < lower:
                log_msg += " | 🚀 BUY LONG!"
                try: exchange.create_market_buy_order('BTC/USDT', 0.005)
                except: pass
            elif rsi > 70 and current_price > upper:
                log_msg += " | 📉 SELL SHORT!"
                try: exchange.create_market_sell_order('BTC/USDT', 0.005)
                except: pass
            
            logs.append(log_msg)
            if len(logs) > 5: logs.pop(0)
            log_text = ""
            for l in reversed(logs): log_text += f"> {l}  \n"
            log_placeholder.markdown(log_text)
        time.sleep(2)
