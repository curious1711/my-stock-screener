import json
from datetime import datetime
from zoneinfo import ZoneInfo

INDEX_NAMES = {"NIFTY", "NIFTY 50", "BANKNIFTY", "BANK NIFTY", "INDIAVIX", "FINNIFTY", "MIDCPNIFTY"}


def build_clean_eod_files(
    input_path: str = "eod_data.json",
    output_stocks_path: str = "eod_data_fixed.json",
    output_summary_path: str = "eod_summary.json",
    expected_latest_date: str | None = None,
) -> dict:
    """
    1. Indices (NIFTY, BANKNIFTY) ko stocks list se alag karta hai taaki mood/gainers me mix na hon.
    2. Daily % change ke hisab se accurate Market Mood (Bull/Bear) aur Technical Trend Mood alag-alag nikaalta hai.
    3. Stale date warning aur clean JSON files generate karta hai.
    """
    with open(input_path, "r", encoding="utf-8") as f:
        raw_items = json.load(f)

    indices = {}
    clean_stocks = []
    bull_daily_chg = 0
    bear_daily_chg = 0
    flat_daily_chg = 0
    bull_trend = 0
    bear_trend = 0
    latest_dates = set()

    for item in raw_items:
        symbol = str(item.get("stock", "")).strip()
        if not symbol:
            continue

        sector = str(item.get("sector", "")).strip()
        is_index = (sector.lower() == "index") or (symbol.upper() in INDEX_NAMES)

        c_d = item.get("c_d") or []
        last_candle = c_d[-1] if len(c_d) >= 1 else None
        prev_candle = c_d[-2] if len(c_d) >= 2 else None

        candle_date = last_candle[0] if last_candle and len(last_candle) > 0 else None
        if candle_date:
            latest_dates.add(candle_date)

        close_price = item.get("close_price")
        if close_price is None and last_candle and len(last_candle) > 4:
            close_price = last_candle[4]
        close_price = round(float(close_price), 2)

        if last_candle and prev_candle and len(last_candle) > 4 and len(prev_candle) > 4 and prev_candle[4]:
            calc_pct = round(((float(last_candle[4]) - float(prev_candle[4])) / float(prev_candle[4])) * 100, 2)
            orig_pct = round(float(item["change_pct"]), 2) if item.get("change_pct") is not None else calc_pct
            change_pct = orig_pct if abs(orig_pct - calc_pct) <= 0.15 else calc_pct
        else:
            change_pct = round(float(item.get("change_pct", 0.0)), 2)

        entry = {
            "stock": symbol,
            "sector": sector or ("Index" if is_index else "Unknown"),
            "date": candle_date,
            "close_price": close_price,
            "change_pct": change_pct,
            "daily_mood": "Bullish" if change_pct > 0 else ("Bearish" if change_pct < 0 else "Neutral"),
            "mcap_bn": item.get("mcap_bn"),
            "daily": item.get("daily"),
            "weekly": item.get("weekly"),
            "monthly": item.get("monthly"),
            "rsi": item.get("rsi"),
            "sma_50": item.get("sma_50"),
            "sma_200": item.get("sma_200"),
            "macd": item.get("macd"),
            "c_d": c_d,
            "c_w": item.get("c_w", []),
            "c_m": item.get("c_m", []),
        }

        if is_index:
            indices[symbol] = {
                "symbol": symbol,
                "date": candle_date,
                "close_price": close_price,
                "change_pct": change_pct,
            }
        else:
            clean_stocks.append(entry)
            if change_pct > 0:
                bull_daily_chg += 1
            elif change_pct < 0:
                bear_daily_chg += 1
            else:
                flat_daily_chg += 1

            if str(item.get("daily", "")).lower() == "bullish":
                bull_trend += 1
            elif str(item.get("daily", "")).lower() == "bearish":
                bear_trend += 1

    active_daily = bull_daily_chg + bear_daily_chg
    daily_bull_pct = round((bull_daily_chg / active_daily) * 100) if active_daily else 0

    active_trend = bull_trend + bear_trend
    trend_bull_pct = round((bull_trend / active_trend) * 100) if active_trend else 0

    sorted_by_pct = sorted(clean_stocks, key=lambda x: x["change_pct"], reverse=True)
    top_gainers = [
        {"stock": s["stock"], "sector": s["sector"], "close_price": s["close_price"], "change_pct": s["change_pct"]}
        for s in sorted_by_pct[:10]
    ]
    top_losers = [
        {"stock": s["stock"], "sector": s["sector"], "close_price": s["close_price"], "change_pct": s["change_pct"]}
        for s in sorted(clean_stocks, key=lambda x: x["change_pct"])[:10]
    ]

    dates_list = sorted(latest_dates)
    is_stale = bool(expected_latest_date and expected_latest_date not in latest_dates)

    summary_data = {
        "generated_at_ist": datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(),
        "data_as_of_dates": dates_list,
        "is_stale": is_stale,
        "stale_warning": (
            f"Alert: File me abhi tak '{dates_list}' ka hi data hai ('{expected_latest_date}' missing hai)."
            if is_stale else None
        ),
        "indices": indices,
        "market_mood": {
            "total_stocks": len(clean_stocks),
            "daily_change_mood": {
                "bull": bull_daily_chg,
                "bear": bear_daily_chg,
                "flat": flat_daily_chg,
                "bull_pct": daily_bull_pct,
                "bear_pct": 100 - daily_bull_pct if active_daily else 0,
            },
            "technical_trend_mood": {
                "bull": bull_trend,
                "bear": bear_trend,
                "bull_pct": trend_bull_pct,
                "bear_pct": 100 - trend_bull_pct if active_trend else 0,
            },
        },
        "top_gainers": top_gainers,
        "top_losers": top_losers,
    }

    with open(output_stocks_path, "w", encoding="utf-8") as f:
        json.dump(clean_stocks, f, indent=2)

    with open(output_summary_path, "w", encoding="utf-8") as f:
        json.dump(summary_data, f, indent=2)

    return summary_data


if __name__ == "__main__":
    summary = build_clean_eod_files(expected_latest_date="10 Dec")
    print(json.dumps(summary["market_mood"], indent=2))
    print("Indices:", summary["indices"])
    print("Top 3 Gainers:", summary["top_gainers"][:3])
    print("Top 3 Losers:", summary["top_losers"][:3])
