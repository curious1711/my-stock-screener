import yfinance as yf
import pandas as pd
import json
import requests
import io

# 1. Nifty 500 की लिस्ट डाउनलोड करें
url = "https://niftyindices.com"
headers = {'User-Agent': 'Mozilla/5.0'}
try:
    response = requests.get(url, headers=headers, timeout=15)
    df = pd.read_csv(io.StringIO(response.text))
    symbols = [sym + ".NS" for sym in df['Symbol'].tolist()]
except Exception:
    # बैकअप लिस्ट अगर NSE सर्वर धीमा हो
    symbols = ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "ICICIBANK.NS", "SBIN.NS", "BHARTIARTL.NS", "ITC.NS", "LT.NS", "AXISBANK.NS"]

screener_results = []
MIN_MARKET_CAP = 99_000_000_000  # 99 Billion INR (₹9,900 Crore)

for symbol in symbols:
    try:
        ticker = yf.Ticker(symbol)
        # मार्केट कैप चेक करें
        mcap = ticker.fast_info.get('marketCap', 0)
        if not mcap or mcap < MIN_MARKET_CAP:
            continue

        # 2 साल का डेटा निकालें ताकि Monthly और Weekly SMA बन सके
        hist = ticker.history(period="2y")
        if len(hist) < 250:
            continue

        current_close = round(hist['Close'].iloc[-1], 2)

        # Daily Signal (20-Day SMA)
        daily_sma = hist['Close'].tail(20).mean()
        daily_sig = "Bullish" if current_close > daily_sma else "Bearish"

        # Weekly Signal (20-Week SMA)
        weekly_close = hist['Close'].resample('W').last()
        weekly_sma = weekly_close.tail(20).mean()
        weekly_sig = "Bullish" if current_close > weekly_sma else "Bearish"

        # Monthly Signal (12-Month SMA)
        monthly_close = hist['Close'].resample('ME').last()
        monthly_sma = monthly_close.tail(12).mean()
        monthly_sig = "Bullish" if current_close > monthly_sma else "Bearish"

        screener_results.append({
            "stock": symbol.replace(".NS", ""),
            "close_price": current_close,
            "mcap_bn": round(mcap / 1_000_000_000, 1),
            "daily": daily_sig,
            "weekly": weekly_sig,
            "monthly": monthly_sig
        })
    except Exception:
        continue

with open("eod_data.json", "w") as f:
    json.dump(screener_results, f, indent=4)
