import yfinance as yf
import pandas as pd
import json
import requests
import io

# यह मिरर लिंक कभी ब्लॉक नहीं होता और सीधे NSE के प्रमुख स्टॉक्स देता है
url = "https://githubusercontent.com"
try:
    res = requests.get(url, timeout=15)
    df = pd.read_csv(io.StringIO(res.text))
    symbols = [sym.strip() + ".NS" for sym in df['Symbol'].dropna().tolist()]
except Exception:
    symbols = ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "ICICIBANK.NS"]

screener_results = []
MIN_MARKET_CAP = 50_000_000_000  # 50 Bn INR से ऊपर के सभी स्टॉक्स

def calc_rsi(series, period=14):
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    return round(100 - (100 / (1 + rs)).iloc[-1], 1)

for symbol in symbols:
    try:
        ticker = yf.Ticker(symbol)
        mcap = ticker.fast_info.get('marketCap', 0)
        if not mcap or mcap < MIN_MARKET_CAP:
            continue

        hist = ticker.history(period="2y")
        if len(hist) < 250:
            continue

        close = hist['Close']
        current_close = round(close.iloc[-1], 2)
        prev_close = close.iloc[-2]
        change_pct = round(((current_close - prev_close) / prev_close) * 100, 2)

        # Multi-Timeframe Trends
        daily_sig = "Bullish" if current_close > close.tail(20).mean() else "Bearish"
        weekly_sig = "Bullish" if current_close > close.resample('W').last().tail(20).mean() else "Bearish"
        monthly_sig = "Bullish" if current_close > close.resample('ME').last().tail(12).mean() else "Bearish"

        # Multiple Indicators: RSI, 50-DMA, 200-DMA, MACD
        rsi_val = calc_rsi(close, 14)
        sma_50 = round(close.tail(50).mean(), 2)
        sma_200 = round(close.tail(200).mean(), 2)
        
        ema12 = close.ewm(span=12, adjust=False).mean()
        ema26 = close.ewm(span=26, adjust=False).mean()
        macd_line = ema12 - ema26
        signal_line = macd_line.ewm(span=9, adjust=False).mean()
        macd_sig = "Bullish" if macd_line.iloc[-1] > signal_line.iloc[-1] else "Bearish"

        screener_results.append({
            "stock": symbol.replace(".NS", ""),
            "close_price": current_close,
            "change_pct": change_pct,
            "mcap_bn": round(mcap / 1_000_000_000, 1),
            "daily": daily_sig,
            "weekly": weekly_sig,
            "monthly": monthly_sig,
            "rsi": rsi_val,
            "sma_50": sma_50,
            "sma_200": sma_200,
            "macd": macd_sig
        })
    except Exception:
        continue

with open("eod_data.json", "w") as f:
    json.dump(screener_results, f, indent=4)
