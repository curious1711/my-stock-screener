import yfinance as yf
import pandas as pd
import json
import requests
import io

urls = [
    "https://nseindia.com",
    "https://niftyindices.com"
]
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/csv,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
}

symbols = []
for url in urls:
    try:
        res = requests.get(url, headers=headers, timeout=15)
        if res.status_code == 200 and "Symbol" in res.text:
            df = pd.read_csv(io.StringIO(res.text))
            symbols = [sym.strip() + ".NS" for sym in df['Symbol'].dropna().tolist()]
            break
    except Exception:
        continue

screener_results = []
MIN_MARKET_CAP = 50_000_000_000  # 50 Billion से ऊपर का डेटा सेव करेंगे ताकि आप ऐप में 99 या कोई भी कस्टम लिमिट डाल सकें

for symbol in symbols:
    try:
        ticker = yf.Ticker(symbol)
        mcap = ticker.fast_info.get('marketCap', 0)
        if not mcap or mcap < MIN_MARKET_CAP:
            continue

        hist = ticker.history(period="2y")
        if len(hist) < 250:
            continue

        current_close = round(hist['Close'].iloc[-1], 2)

        # Daily (20-Day SMA)
        daily_sig = "Bullish" if current_close > hist['Close'].tail(20).mean() else "Bearish"

        # Weekly (20-Week SMA)
        weekly_sma = hist['Close'].resample('W').last().tail(20).mean()
        weekly_sig = "Bullish" if current_close > weekly_sma else "Bearish"

        # Monthly (12-Month SMA)
        monthly_sma = hist['Close'].resample('ME').last().tail(12).mean()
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
