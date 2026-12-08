import yfinance as yf
import pandas as pd
import json
import math

symbols = [
    "RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "BHARTIARTL.NS", "ICICIBANK.NS", "INFY.NS", "SBIN.NS", "LICI.NS",
    "HINDUNILVR.NS", "ITC.NS", "LT.NS", "BAJFINANCE.NS", "HCLTECH.NS", "MARUTI.NS", "SUNPHARMA.NS", "ADANIENT.NS",
    "KOTAKBANK.NS", "TITAN.NS", "ONGC.NS", "TATAMOTORS.NS", "NTPC.NS", "AXISBANK.NS", "ADANIPORTS.NS", "DMART.NS",
    "ULTRACEMCO.NS", "ASIANPAINT.NS", "COALINDIA.NS", "BAJAJFINSV.NS", "BAJAJ-AUTO.NS", "POWERGRID.NS", "WIPRO.NS",
    "M&M.NS", "NESTLEIND.NS", "IOC.NS", "JIOFIN.NS", "HAL.NS", "DLF.NS", "IRFC.NS", "VBL.NS", "TATASTEEL.NS",
    "SIEMENS.NS", "SBILIFE.NS", "GRASIM.NS", "PIDILITIND.NS", "BEL.NS", "HINDZINC.NS", "PFC.NS", "INDIGO.NS",
    "TECHM.NS", "HDFCLIFE.NS", "RECLTD.NS", "ADANIPOWER.NS", "TRENT.NS", "GAIL.NS", "BANKBARODA.NS", "GODREJCP.NS",
    "EICHERMOT.NS", "CIPLA.NS", "ABB.NS", "BPCL.NS", "TVSMOTOR.NS", "TATAPOWER.NS", "DIVISLAB.NS", "JSWSTEEL.NS",
    "VEDL.NS", "PNB.NS", "AMBUJACEM.NS", "INDHOTEL.NS", "CHOLAFIN.NS", "ZOMATO.NS", "UNIONBANK.NS", "CANBK.NS",
    "HAVELLS.NS", "DABUR.NS", "DRREDDY.NS", "SHREECEM.NS", "POLYCAB.NS", "MANKIND.NS", "BAJAJHLDNG.NS", "HEROMOTOCO.NS"
]

data = yf.download(symbols, period="2y", group_by="ticker", threads=True, progress=False)
screener_results = []
MIN_MARKET_CAP = 50_000_000_000

def calc_rsi(series, period=14):
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    val = (100 - (100 / (1 + rs))).iloc[-1]
    return round(float(val), 1) if pd.notna(val) and not math.isinf(val) else 50.0

def make_candles(df_sub, fmt):
    out = []
    for idx, row in df_sub.dropna().iterrows():
        out.append([
            idx.strftime(fmt),
            round(float(row['Open']), 1),
            round(float(row['High']), 1),
            round(float(row['Low']), 1),
            round(float(row['Close']), 1)
        ])
    return out

for symbol in symbols:
    try:
        if symbol not in data or data[symbol].empty:
            continue
        df = data[symbol].dropna(subset=['Close'])
        if len(df) < 200:
            continue

        mcap = 150_000_000_000
        try:
            fi = yf.Ticker(symbol).fast_info
            mcap = getattr(fi, 'market_cap', 0) or fi['marketCap'] or 150_000_000_000
        except Exception:
            pass

        if mcap < MIN_MARKET_CAP:
            continue

        close = df['Close']
        current_close = round(float(close.iloc[-1]), 2)
        prev_close = float(close.iloc[-2])
        change_pct = round(((current_close - prev_close) / prev_close) * 100, 2)

        # Weekly & Monthly OHLC डेटा बनाएं
        df_w = df.resample('W').agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last'}).dropna()
        df_m = df.resample('ME').agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last'}).dropna()

        daily_sig = "Bullish" if current_close > float(close.tail(20).mean()) else "Bearish"
        weekly_sig = "Bullish" if current_close > float(df_w['Close'].tail(20).mean()) else "Bearish"
        monthly_sig = "Bullish" if current_close > float(df_m['Close'].tail(12).mean()) else "Bearish"

        rsi_val = calc_rsi(close, 14)
        sma_50 = round(float(close.tail(50).mean()), 2)
        sma_200 = round(float(close.tail(200).mean()), 2)

        ema12 = close.ewm(span=12, adjust=False).mean()
        ema26 = close.ewm(span=26, adjust=False).mean()
        macd_line = ema12 - ema26
        signal_line = macd_line.ewm(span=9, adjust=False).mean()
        macd_sig = "Bullish" if float(macd_line.iloc[-1]) > float(signal_line.iloc[-1]) else "Bearish"

        screener_results.append({
            "stock": symbol.replace(".NS", ""),
            "close_price": current_close,
            "change_pct": change_pct,
            "mcap_bn": round(float(mcap) / 1_000_000_000, 1),
            "daily": daily_sig,
            "weekly": weekly_sig,
            "monthly": monthly_sig,
            "rsi": rsi_val,
            "sma_50": sma_50,
            "sma_200": sma_200,
            "macd": macd_sig,
            "c_d": make_candles(df.tail(45), '%d %b'),
            "c_w": make_candles(df_w.tail(45), '%d %b'),
            "c_m": make_candles(df_m.tail(24), '%b %y')
        })
    except Exception:
        continue

with open("eod_data.json", "w") as f:
    json.dump(screener_results, f)
