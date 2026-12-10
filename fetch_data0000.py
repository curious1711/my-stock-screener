import yfinance as yf
import pandas as pd
import json
import math

sectors = {
    "RELIANCE.NS": "Energy", "ONGC.NS": "Energy", "NTPC.NS": "Energy", "POWERGRID.NS": "Energy", "COALINDIA.NS": "Energy",
    "IOC.NS": "Energy", "BPCL.NS": "Energy", "GAIL.NS": "Energy", "ADANIPOWER.NS": "Energy", "TATAPOWER.NS": "Energy",
    "TCS.NS": "IT", "INFY.NS": "IT", "HCLTECH.NS": "IT", "WIPRO.NS": "IT", "TECHM.NS": "IT",
    "HDFCBANK.NS": "Banking", "ICICIBANK.NS": "Banking", "SBIN.NS": "Banking", "KOTAKBANK.NS": "Banking", "AXISBANK.NS": "Banking",
    "BANKBARODA.NS": "Banking", "PNB.NS": "Banking", "UNIONBANK.NS": "Banking", "CANBK.NS": "Banking",
    "LICI.NS": "Finance", "BAJFINANCE.NS": "Finance", "BAJAJFINSV.NS": "Finance", "JIOFIN.NS": "Finance", "SBILIFE.NS": "Finance",
    "PFC.NS": "Finance", "HDFCLIFE.NS": "Finance", "RECLTD.NS": "Finance", "CHOLAFIN.NS": "Finance", "ICICIPRULI.NS": "Finance", "BAJAJHLDNG.NS": "Finance",
    "MARUTI.NS": "Auto", "TATAMOTORS.NS": "Auto", "BAJAJ-AUTO.NS": "Auto", "M&M.NS": "Auto", "EICHERMOT.NS": "Auto", "TVSMOTOR.NS": "Auto", "HEROMOTOCO.NS": "Auto", "MOTHERSON.NS": "Auto",
    "SUNPHARMA.NS": "Pharma", "CIPLA.NS": "Pharma", "DIVISLAB.NS": "Pharma", "DRREDDY.NS": "Pharma", "MANKIND.NS": "Pharma", "TORNTPHARM.NS": "Pharma", "APOLLOHOSP.NS": "Pharma", "ZYDUSLIFE.NS": "Pharma",
    "HINDUNILVR.NS": "FMCG", "ITC.NS": "FMCG", "NESTLEIND.NS": "FMCG", "VBL.NS": "FMCG", "GODREJCP.NS": "FMCG", "DABUR.NS": "FMCG", "DMART.NS": "Consumer", "TITAN.NS": "Consumer", "TRENT.NS": "Consumer", "ASIANPAINT.NS": "Consumer", "PIDILITIND.NS": "Consumer", "HAVELLS.NS": "Consumer",
    "TATASTEEL.NS": "Metal", "HINDZINC.NS": "Metal", "JSWSTEEL.NS": "Metal", "VEDL.NS": "Metal", "ADANIENT.NS": "Metal",
    "LT.NS": "Infra", "ADANIPORTS.NS": "Infra", "ULTRACEMCO.NS": "Infra", "DLF.NS": "Infra", "IRFC.NS": "Infra", "GRASIM.NS": "Infra", "AMBUJACEM.NS": "Infra", "SHREECEM.NS": "Infra",
    "SIEMENS.NS": "Capital Goods", "BEL.NS": "Capital Goods", "HAL.NS": "Capital Goods", "ABB.NS": "Capital Goods", "POLYCAB.NS": "Capital Goods", "CGPOWER.NS": "Capital Goods", "SUZLON.NS": "Capital Goods",
    "BHARTIARTL.NS": "Telecom", "IDEA.NS": "Telecom", "INDIGO.NS": "Services", "INDHOTEL.NS": "Services", "ZOMATO.NS": "Services"
}

symbols = list(sectors.keys()) + ["^NSEI", "^NSEBANK"]
data = yf.download(symbols, period="2y", group_by="ticker", threads=True, progress=False)
screener_results = []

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
            round(float(row['Close']), 1),
            int(row['Volume'])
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

        close = df['Close']
        current_close = round(float(close.iloc[-1]), 2)
        prev_close = float(close.iloc[-2])
        change_pct = round(((current_close - prev_close) / prev_close) * 100, 2)

        df_w = df.resample('W').agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last', 'Volume': 'sum'}).dropna()
        df_m = df.resample('ME').agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last', 'Volume': 'sum'}).dropna()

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
            "stock": "NIFTY" if symbol == "^NSEI" else ("BANKNIFTY" if symbol == "^NSEBANK" else symbol.replace(".NS", "")),
            "sector": "Index" if symbol in ["^NSEI", "^NSEBANK"] else sectors.get(symbol, "Other"),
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
            "c_d": make_candles(df.tail(90), '%d %b'),
            "c_w": make_candles(df_w.tail(90), '%d %b'),
            "c_m": make_candles(df_m.tail(24), '%b %y')
        })
    except Exception:
        continue

with open("eod_data.json", "w") as f:
    json.dump(screener_results, f)
