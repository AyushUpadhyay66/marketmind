"""
Real data providers.

- Technicals: yfinance (no API key needed)
- News + Fundamentals: Alpha Vantage (needs ALPHAVANTAGE_API_KEY)

Each function falls back to the mock data generator (mock_data.py) if:
  - the relevant API key isn't set, OR
  - the live request fails / returns unusable data

This means the app keeps working out of the box even without any keys —
set ALPHAVANTAGE_API_KEY in a .env file (or environment variable) to switch
that part over to live data. yfinance has no key requirement, so technicals
go live automatically as long as the package is installed and you have
internet access.
"""
import os
import logging
from datetime import datetime

import requests

import mock_data

logger = logging.getLogger("marketmind.data")

ALPHAVANTAGE_API_KEY = os.getenv("ALPHAVANTAGE_API_KEY", "").strip()
ALPHAVANTAGE_BASE = "https://www.alphavantage.co/query"

try:
    import yfinance as yf
    YFINANCE_AVAILABLE = True
except ImportError:  # pragma: no cover
    YFINANCE_AVAILABLE = False


def _av_request(params: dict, timeout: int = 10):
    params["apikey"] = ALPHAVANTAGE_API_KEY
    resp = requests.get(ALPHAVANTAGE_BASE, params=params, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()
    if "Note" in data or "Information" in data:
        # rate limit / key issue message from Alpha Vantage
        raise RuntimeError(data.get("Note") or data.get("Information"))
    return data


# ---------------------------------------------------------------------------
# News
# ---------------------------------------------------------------------------
def get_news(symbol: str, log=lambda msg: None):
    if not ALPHAVANTAGE_API_KEY:
        log("No ALPHAVANTAGE_API_KEY set — using mock news.")
        return mock_data.get_mock_news(symbol)

    try:
        data = _av_request({"function": "NEWS_SENTIMENT", "tickers": symbol, "limit": 10})
        feed = data.get("feed", [])
        if not feed:
            log("Alpha Vantage returned no news items — using mock news.")
            return mock_data.get_mock_news(symbol)

        results = []
        for item in feed[:5]:
            ts = item.get("time_published", "")
            try:
                published = datetime.strptime(ts, "%Y%m%dT%H%M%S").isoformat()
            except ValueError:
                published = datetime.utcnow().isoformat()
            results.append({
                "headline": item.get("title", "")[:160],
                "source": item.get("source", "unknown"),
                "published": published,
                "sentiment": round(float(item.get("overall_sentiment_score", 0)), 2),
            })
        log(f"Live news fetched from Alpha Vantage ({len(results)} items).")
        return results
    except Exception as e:
        logger.warning(f"News fetch failed for {symbol}: {e}")
        log(f"Live news fetch failed ({e}) — falling back to mock news.")
        return mock_data.get_mock_news(symbol)


# ---------------------------------------------------------------------------
# Fundamentals
# ---------------------------------------------------------------------------
def _num(value, default=None):
    try:
        if value in (None, "", "None", "-"):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def get_fundamentals(symbol: str, log=lambda msg: None):
    if not ALPHAVANTAGE_API_KEY:
        log("No ALPHAVANTAGE_API_KEY set — using mock fundamentals.")
        return mock_data.get_mock_fundamentals(symbol)

    try:
        overview = _av_request({"function": "OVERVIEW", "symbol": symbol})
        if not overview or "MarketCapitalization" not in overview:
            log("Alpha Vantage returned no overview data — using mock fundamentals.")
            return mock_data.get_mock_fundamentals(symbol)

        market_cap_b = _num(overview.get("MarketCapitalization"))
        revenue_ttm_b = _num(overview.get("RevenueTTM"))
        net_margin_pct = _num(overview.get("ProfitMargin"))
        pe_ratio = _num(overview.get("PERatio"))
        revenue_growth_yoy_pct = _num(overview.get("QuarterlyRevenueGrowthYOY"))

        fundamentals = {
            "symbol": symbol,
            "market_cap_b": round(market_cap_b / 1e9, 1) if market_cap_b else None,
            "revenue_ttm_b": round(revenue_ttm_b / 1e9, 2) if revenue_ttm_b else None,
            "revenue_growth_yoy_pct": round(revenue_growth_yoy_pct * 100, 1) if revenue_growth_yoy_pct is not None else None,
            "net_margin_pct": round(net_margin_pct * 100, 1) if net_margin_pct is not None else None,
            "pe_ratio": pe_ratio,
            "debt_to_equity": None,   # not in OVERVIEW; would need BALANCE_SHEET endpoint
            "free_cash_flow_b": None,  # not in OVERVIEW; would need CASH_FLOW endpoint
        }

        # fill any missing fields from mock so the report never has blank cells
        mock = mock_data.get_mock_fundamentals(symbol)
        for k, v in fundamentals.items():
            if v is None:
                fundamentals[k] = mock.get(k)

        log("Live fundamentals fetched from Alpha Vantage OVERVIEW.")
        return fundamentals
    except Exception as e:
        logger.warning(f"Fundamentals fetch failed for {symbol}: {e}")
        log(f"Live fundamentals fetch failed ({e}) — falling back to mock fundamentals.")
        return mock_data.get_mock_fundamentals(symbol)


# ---------------------------------------------------------------------------
# Technicals (price series) — yfinance, no key needed
# ---------------------------------------------------------------------------
def get_price_series(symbol: str, days: int = 90, log=lambda msg: None):
    if not YFINANCE_AVAILABLE:
        log("yfinance not installed — using mock price series.")
        return mock_data.get_mock_price_series(symbol, days)

    try:
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period=f"{max(days, 60)}d")
        closes = hist["Close"].dropna().tolist()
        if len(closes) < 20:
            log("yfinance returned too little price history — using mock series.")
            return mock_data.get_mock_price_series(symbol, days)
        log(f"Live price history fetched from Yahoo Finance ({len(closes)} bars).")
        return [round(c, 2) for c in closes]
    except Exception as e:
        logger.warning(f"Price fetch failed for {symbol}: {e}")
        log(f"Live price fetch failed ({e}) — falling back to mock price series.")
        return mock_data.get_mock_price_series(symbol, days)


def using_live_data() -> dict:
    return {
        "news_and_fundamentals": bool(ALPHAVANTAGE_API_KEY),
        "technicals": YFINANCE_AVAILABLE,
    }
