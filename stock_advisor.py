"""
Builds data.json for the stock dashboard. Runs automatically on GitHub Actions every weekday evening.
Rule-based analysis of public price and company data. Not SEBI-registered investment advice.

Run locally (optional):  pip install -r requirements.txt  then  python stock_advisor.py
"""
import json
import math
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import yfinance as yf

# ---- Edit this list to change the stocks you track (Yahoo tickers: NSE stocks end with .NS)
UNIVERSE = [
    "RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "ICICIBANK.NS",
    "HINDUNILVR.NS", "ITC.NS", "SBIN.NS", "BHARTIARTL.NS", "LT.NS",
    "KOTAKBANK.NS", "AXISBANK.NS", "ASIANPAINT.NS", "MARUTI.NS", "SUNPHARMA.NS",
]
DATA_FILE = "data.json"
TOP_N = 5


def rsi(close, period=14):
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    return 100 - (100 / (1 + gain / loss))


def fundamentals(symbol):
    try:
        info = yf.Ticker(symbol).info or {}
    except Exception:
        info = {}
    return {
        "name": info.get("shortName") or symbol,
        "sector": info.get("sector") or "n/a",
        "pe": info.get("trailingPE"),
        "roe": info.get("returnOnEquity"),
        "debt_equity": info.get("debtToEquity"),
        "profit_margin": info.get("profitMargins"),
        "market_cap": info.get("marketCap"),
    }


def recent_news(symbol):
    try:
        items = yf.Ticker(symbol).news or []
    except Exception:
        return []
    out = []
    for it in items[:3]:
        c = it.get("content", it) if isinstance(it, dict) else {}
        title = c.get("title") or it.get("title")
        url = ((c.get("canonicalUrl") or {}).get("url")) or it.get("link") or ""
        if title:
            out.append({"title": title, "url": url})
    return out


POS_WORDS = ["profit rises", "profit jumps", "record", "growth", "wins", "order win", "bags order", "beats",
             "upgrade", "buy rating", "dividend", "bonus", "acquisition", "approval", "strong", "surges", "rally", "raises"]
NEG_WORDS = ["loss", "falls", "fraud", "probe", "downgrade", "sell rating", "penalty", "default", "slump",
             "decline", "drops", "lawsuit", "shares fall", "weak", "misses", "tax demand", "debt concern"]


def label_news(title):
    t = title.lower()
    p = sum(w in t for w in POS_WORDS)
    n = sum(w in t for w in NEG_WORDS)
    if p > n:
        return "positive"
    if n > p:
        return "negative"
    return "neutral"


def build_analysis(r, sma50, sma200, last, fund, ret_1w, ret_1m, ret_6m, rsi14, news):
    pos, neg = [], []
    if last > sma50 > sma200:
        pos.append("Trend: price above 50-day and 200-day averages")
    elif last < sma200:
        neg.append("Trend: price below 200-day average")
    (pos if ret_1w > 0 else neg).append(f"Last week: {ret_1w:+.1f}%")
    (pos if ret_1m > 0 else neg).append(f"Last month: {ret_1m:+.1f}%")
    (pos if ret_6m > 0 else neg).append(f"Last 6 months: {ret_6m:+.1f}%")
    (pos if 40 <= rsi14 <= 70 else neg).append(f"RSI {rsi14:.0f}" + ("" if 40 <= rsi14 <= 70 else " (outside healthy 40-70 range)"))
    if fund["roe"] is not None:
        (pos if fund["roe"] > 0.15 else neg).append(f"Return on equity {fund['roe']:.0%}")
    if fund["debt_equity"] is not None:
        (pos if fund["debt_equity"] < 100 else neg).append(f"Debt to equity {fund['debt_equity']:.0f}%")
    if fund["pe"] is not None:
        (pos if 0 < fund["pe"] < 40 else neg).append(f"P/E {fund['pe']:.1f}")

    labelled = [{**n, "label": label_news(n["title"])} for n in news]
    news_net = sum(1 for n in labelled if n["label"] == "positive") - sum(1 for n in labelled if n["label"] == "negative")
    net = (len(pos) - len(neg)) + news_net
    if net >= 3:
        suggestion = "The data leans positive. A small starting position may be reasonable, with a stop-loss set before you buy."
    elif net <= -3:
        suggestion = "The data leans negative. Waiting is the data-based suggestion until the picture improves."
    else:
        suggestion = "The data is mixed. Wait for the next results, or invest only a small amount with a stop-loss."
    return {"positives": pos, "negatives": neg, "news": labelled, "net": net, "suggestion": suggestion}


def analyse(symbol):
    df = yf.download(symbol, period="2y", interval="1d", auto_adjust=True, progress=False)
    if df is None or df.empty or len(df) < 260:
        return None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    close, volume = df["Close"], df["Volume"]
    last = float(close.iloc[-1])
    sma50 = float(close.rolling(50).mean().iloc[-1])
    sma200 = float(close.rolling(200).mean().iloc[-1])
    rsi14 = float(rsi(close).iloc[-1])
    ret_1m = float(close.iloc[-1] / close.iloc[-21] - 1)
    ret_6m = float(close.iloc[-1] / close.iloc[-126] - 1)
    ret_1y = float(close.iloc[-1] / close.iloc[-252] - 1)
    hi52 = float(close.tail(252).max())
    lo52 = float(close.tail(252).min())
    vol_ratio = float(volume.tail(20).mean() / volume.tail(100).mean())

    daily = close.pct_change().dropna()
    monthly_vol = float(daily.tail(252).std() * np.sqrt(21))
    fwd = (close.shift(-21) / close - 1).dropna()
    hist_win = float((fwd > 0).mean())
    hist_median = float(fwd.median())

    fund = fundamentals(symbol)
    ret_1w_v = float(close.iloc[-1] / close.iloc[-6] - 1) * 100
    score, reasons = 0, []

    if last > sma50 > sma200:
        score += 2
        reasons.append("Strong uptrend: price above 50-day and 200-day averages")
    elif last > sma200:
        score += 1
        reasons.append("Above 200-day average, but weak in the short term")
    else:
        reasons.append("Below 200-day average: long-term downtrend")

    if ret_6m > 0.05:
        score += 1
        reasons.append(f"6-month return {ret_6m:+.0%}")
    elif ret_6m < 0:
        reasons.append(f"6-month return negative ({ret_6m:+.0%})")

    if 40 <= rsi14 <= 70:
        score += 1
        reasons.append(f"RSI {rsi14:.0f}: healthy, not overbought")
    elif rsi14 > 70:
        reasons.append(f"RSI {rsi14:.0f}: overbought, pullback risk")
    else:
        reasons.append(f"RSI {rsi14:.0f}: weak momentum")

    if vol_ratio > 1.1 and last > sma50:
        score += 1
        reasons.append("Volume rising along with price")

    if fund["roe"] is not None and fund["roe"] > 0.15:
        score += 1
        reasons.append(f"Return on equity {fund['roe']:.0%}: good")
    if fund["debt_equity"] is not None and fund["debt_equity"] < 100:
        score += 1
        reasons.append(f"Debt to equity {fund['debt_equity']:.0f}%: manageable")
    elif fund["debt_equity"] is not None:
        reasons.append(f"Debt to equity {fund['debt_equity']:.0f}%: high debt")
    if fund["pe"] is not None and 0 < fund["pe"] < 40:
        score += 1
        reasons.append(f"P/E {fund['pe']:.1f}: not expensive")
    elif fund["pe"] is not None and fund["pe"] >= 40:
        reasons.append(f"P/E {fund['pe']:.1f}: expensive")

    if last < sma200:
        signal = "EXIT / AVOID"
    elif score >= 6:
        signal = "BUY candidate"
    elif score >= 4:
        signal = "HOLD / WATCH"
    else:
        signal = "AVOID"

    news = recent_news(symbol)
    analysis = build_analysis(None, sma50, sma200, last, fund, float(ret_1w_v), ret_1m, ret_6m, rsi14, news)

    return {
        "symbol": symbol,
        "analysis": analysis,
        **fund,
        "price": round(last, 2),
        "sma50": round(sma50, 2),
        "sma200": round(sma200, 2),
        "high_52w": round(hi52, 2),
        "low_52w": round(lo52, 2),
        "ret_1m": round(ret_1m * 100, 1),
        "ret_6m": round(ret_6m * 100, 1),
        "ret_1y": round(ret_1y * 100, 1),
        "ret_1w": round(float(close.iloc[-1] / close.iloc[-6] - 1) * 100, 1),
        "news": news,
        "week_from": str(df.index[-6].date()),
        "week_to": str(df.index[-1].date()),
        "rsi": round(rsi14, 1),
        "expected_move_pct": round(monthly_vol * 100, 1),
        "hist_win_rate_pct": round(hist_win * 100, 0),
        "hist_median_1m_pct": round(hist_median * 100, 1),
        "score": score,
        "max_score": 8,
        "signal": signal,
        "reasons": reasons,
    }


def clean(obj):
    """Replace NaN/inf with None so the JSON is valid in the browser."""
    if isinstance(obj, dict):
        return {k: clean(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [clean(v) for v in obj]
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    return obj


def main():
    stocks, skipped = [], []
    for s in UNIVERSE:
        try:
            r = analyse(s)
        except Exception as exc:
            print(f"Error on {s}: {exc}")
            r = None
        (stocks.append(r) if r else skipped.append(s))

    if not stocks:
        raise SystemExit("No data downloaded. Yahoo may be rate-limiting; try again later.")

    stocks.sort(key=lambda r: (r["score"], r["hist_win_rate_pct"]), reverse=True)
    picks = [r for r in stocks if r["signal"] != "EXIT / AVOID"][:TOP_N]  # top 5 by rule score, not already in a downtrend

    ist = timezone(timedelta(hours=5, minutes=30))
    may_up = sorted(
        [r for r in stocks if r["ret_1w"] > 0 and r["price"] > r["sma50"]],
        key=lambda r: r["ret_1w"], reverse=True)[:5]
    may_down = sorted(
        [r for r in stocks if r["ret_1w"] < 0 and r["price"] < r["sma50"]],
        key=lambda r: r["ret_1w"])[:5]

    data = {
        "generated": datetime.now(ist).strftime("%d %b %Y, %H:%M IST"),
        "disclaimer": "Rule-based analysis of public data. Past patterns do not guarantee future returns. "
                      "Check the company's latest filings before acting.",
        "week_from": stocks[0]["week_from"],
        "week_to": stocks[0]["week_to"],
        "picks": picks,
        "may_up": may_up,
        "may_down": may_down,
        "stocks": stocks,
        "skipped": skipped,
    }
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(clean(data), f, indent=2)
    print(f"Saved {DATA_FILE}: {len(picks)} picks, {len(stocks)} stocks, skipped {skipped}.")


if __name__ == "__main__":
    main()
