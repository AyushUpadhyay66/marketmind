"""
Mock financial data generator.
Replace these functions with real API calls (e.g. NewsAPI, Alpha Vantage,
Polygon.io, SEC EDGAR) when you're ready to go live.
"""
import random
from datetime import datetime, timedelta


def get_mock_news(symbol: str):
    templates = [
        "{symbol} beats quarterly revenue expectations amid strong demand",
        "Analysts raise price target on {symbol} citing margin expansion",
        "{symbol} announces new product line, shares react positively",
        "Regulatory scrutiny grows around {symbol}'s core market segment",
        "{symbol} CEO discusses supply chain resilience in investor call",
        "Institutional investors increase holdings in {symbol}",
        "{symbol} faces headwinds from rising input costs",
    ]
    random.shuffle(templates)
    now = datetime.utcnow()
    return [
        {
            "headline": t.format(symbol=symbol),
            "source": random.choice(["Reuters", "Bloomberg", "CNBC", "MarketWatch"]),
            "published": (now - timedelta(hours=random.randint(1, 72))).isoformat(),
            "sentiment": round(random.uniform(-1, 1), 2),
        }
        for t in templates[:5]
    ]


def get_mock_fundamentals(symbol: str):
    revenue = round(random.uniform(2, 80), 2)
    return {
        "symbol": symbol,
        "market_cap_b": round(random.uniform(5, 900), 1),
        "revenue_ttm_b": revenue,
        "revenue_growth_yoy_pct": round(random.uniform(-5, 35), 1),
        "net_margin_pct": round(random.uniform(2, 30), 1),
        "pe_ratio": round(random.uniform(8, 60), 1),
        "debt_to_equity": round(random.uniform(0.1, 2.5), 2),
        "free_cash_flow_b": round(revenue * random.uniform(0.05, 0.25), 2),
    }


def get_mock_price_series(symbol: str, days: int = 90):
    price = random.uniform(40, 400)
    series = []
    for i in range(days):
        price += random.uniform(-0.04, 0.045) * price
        series.append(round(price, 2))
    return series


def compute_technical_indicators(prices):
    def sma(window):
        if len(prices) < window:
            return None
        return round(sum(prices[-window:]) / window, 2)

    # simple RSI(14)
    gains, losses = [], []
    for i in range(1, min(15, len(prices))):
        diff = prices[-i] - prices[-i - 1]
        (gains if diff > 0 else losses).append(abs(diff))
    avg_gain = sum(gains) / 14 if gains else 0.0001
    avg_loss = sum(losses) / 14 if losses else 0.0001
    rs = avg_gain / avg_loss
    rsi = round(100 - (100 / (1 + rs)), 1)

    last = prices[-1]
    sma20, sma50 = sma(20), sma(50)
    trend = "bullish" if sma20 and sma50 and sma20 > sma50 else "bearish"

    return {
        "last_price": last,
        "sma_20": sma20,
        "sma_50": sma50,
        "rsi_14": rsi,
        "trend": trend,
        "volatility_pct": round(
            (max(prices[-20:]) - min(prices[-20:])) / last * 100, 1
        ),
    }
