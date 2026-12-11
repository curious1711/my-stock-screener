import json
import math
import pandas as pd
import yfinance as yf
from eod_cleaner import build_clean_eod_files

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


def calc_rsi(series: pd.Series, period: int = 14) -> float:
    delta = series.diff()
    gain = delta.where(delta > 0, 0.0).ewm(alpha=1/period, min_periods=period, adjust=False).mean()
    loss = (-delta.where(delta < 0, 0.0)).ewm(alpha=1/period, min_periods=period, adjust=False).mean()
    rs = gain / loss.replace(0, float("nan"))
    val = (100.0 - (100.0 / (1.0 + rs))).iloc[-1]
    return round(float(val), 1) if pd.notna(val) and not math.isinf(val) else 50.0


def make_candles(df_sub: pd.DataFrame, fmt: str) -> list:
    out = []
    for idx, row in df_sub.dropna(subset=["Open", "High", "Low", "Close"]).iterrows():
        vol = row.get("Volume", 0)
        vol_int = int(vol) if pd.notna(vol) else 0
        out.append([
            idx.strftime(fmt),
            round(float(row["Open"]), 1),
            round(float(row["High"]), 1),
            round(float(row["Low"]), 1),
            round(float(row["Close"]), 1),
            vol_int,
        ])
    return out


def extract_symbol_df(download_data: pd.DataFrame, symbol: str) -> pd.DataFrame:
    if download_data is None or download_data.empty:
        return pd.DataFrame()

    if isinstance(download_data.columns, pd.MultiIndex):
        lvl0 = download_data.columns.get_level_values(0)
        lvl1 = download_data.columns.get_level_values(1)
        if symbol in lvl0:
            return download_data[symbol].copy()
        if symbol in lvl1:
            return download_data.xs(symbol, axis=1, level=1).copy()
        return pd.DataFrame()

    return download_data.copy()


def fetch_and_build(expected_latest_date: str | None = None) -> None:
    data = yf.download(
        symbols,
        period="2y",
        interval="1d",
        group_by="ticker",
        auto_adjust=False,
        threads=True,
        progress=False,
    )

    screener_results = []
    skipped = []
    latest_dates = set()

    for symbol in symbols:
        try:
            df = extract_symbol_df(data, symbol)
            if df.empty:
                skipped.append((symbol, "empty_df"))
                continue

            df = df.dropna(subset=["Close"])
            if len(df) < 200:
                skipped.append((symbol, f"short_history_{len(df)}"))
                continue

            close = df["Close"].astype(float)
            current_close = round(float(close.iloc[-1]), 2)
            prev_close = float(close.iloc[-2])
            if prev_close == 0:
                skipped.append((symbol, "zero_prev_close"))
                continue

            change_pct = round(((current_close - prev_close) / prev_close) * 100, 2)
            latest_dates.add(df.index[-1].strftime("%d %b"))

            mcap_bn = 150.0
            try:
                fi = yf.Ticker(symbol).fast_info
                mcap_val = fi.get("marketCap") if hasattr(fi, "get") else getattr(fi, "market_cap", None)
                if mcap_val:
                    mcap_bn = round(float(mcap_val) / 1_000_000_000, 1)
            except Exception:
                pass

            df_w = df.resample("W").agg({
                "Open": "first",
                "High": "max",
                "Low": "min",
                "Close": "last",
                "Volume": "sum",
            }).dropna(subset=["Open", "High", "Low", "Close"])

            df_m = df.resample("ME").agg({
                "Open": "first",
                "High": "max",
                "Low": "min",
                "Close": "last",
                "Volume": "sum",
            }).dropna(subset=["Open", "High", "Low", "Close"])

            daily_sig = "Bullish" if current_close > float(close.tail(20).mean()) else "Bearish"
            weekly_sig = "Bullish" if current_close > float(df_w["Close"].tail(20).mean()) else "Bearish"
            monthly_sig = "Bullish" if current_close > float(df_m["Close"].tail(12).mean()) else "Bearish"

            rsi_val = calc_rsi(close, 14)
            sma_50 = round(float(close.tail(50).mean()), 2)
            sma_200 = round(float(close.tail(200).mean()), 2)

            ema12 = close.ewm(span=12, adjust=False).mean()
            ema26 = close.ewm(span=26, adjust=False).mean()
            macd_line = ema12 - ema26
            signal_line = macd_line.ewm(span=9, adjust=False).mean()
            macd_sig = "Bullish" if float(macd_line.iloc[-1]) > float(signal_line.iloc[-1]) else "Bearish"

            is_index = symbol in ["^NSEI", "^NSEBANK"]
            stock_name = "NIFTY" if symbol == "^NSEI" else ("BANKNIFTY" if symbol == "^NSEBANK" else symbol.replace(".NS", ""))

            screener_results.append({
                "stock": stock_name,
                "sector": "Index" if is_index else sectors.get(symbol, "Other"),
                "close_price": current_close,
                "change_pct": change_pct,
                "mcap_bn": mcap_bn,
                "daily": daily_sig,
                "weekly": weekly_sig,
                "monthly": monthly_sig,
                "rsi": rsi_val,
                "sma_50": sma_50,
                "sma_200": sma_200,
                "macd": macd_sig,
                "c_d": make_candles(df.tail(90), "%d %b"),
                "c_w": make_candles(df_w.tail(90), "%d %b"),
                "c_m": make_candles(df_m.tail(24), "%b %y"),
            })
        except Exception as exc:
            skipped.append((symbol, str(exc)))

    if not screener_results:
        raise RuntimeError("Koi bhi stock data fetch nahi hua. eod_data.json overwrite nahi kiya gaya.")

    with open("eod_data.json", "w", encoding="utf-8") as f:
        json.dump(screener_results, f, indent=2, ensure_ascii=False)

    summary = build_clean_eod_files(
        input_path="eod_data.json",
        output_stocks_path="eod_data_fixed.json",
        output_summary_path="eod_summary.json",
        expected_latest_date=expected_latest_date,
    )

    print("Fetched items:", len(screener_results), "| Skipped:", len(skipped))
    print("Latest candle dates:", sorted(latest_dates))
    print("Market Mood:", json.dumps(summary.get("market_mood"), indent=2))
    if summary.get("is_stale"):
        print("STALE WARNING:", summary.get("stale_warning"))


if __name__ == "__main__":
    fetch_and_build(expected_latest_date="None")
