import yfinance as yf
import json

stocks = ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "ICICIBANK.NS", "SBIN.NS", "BHARTIARTL.NS", "ITC.NS"]
screener_results = []

for symbol in stocks:
    ticker = yf.Ticker(symbol)
    hist = ticker.history(period="1mo")
    if not hist.empty:
        current_close = round(hist['Close'].iloc[-1], 2)
        sma_20 = round(hist['Close'].tail(20).mean(), 2)
        signal = "Bullish" if current_close > sma_20 else "Bearish"
        screener_results.append({
            "stock": symbol.replace(".NS", ""),
            "close_price": current_close,
            "sma_20": sma_20,
            "signal": signal
        })

with open("eod_data.json", "w") as f:
    json.dump(screener_results, f, indent=4)
