"""
Synthetic prices + headlines so the entire pipeline can run offline.

DEMO DATA IS FAKE. It only exists so you can test the code, the API and the
frontend without internet access or a news dataset. In the generator, the tone
of day-t headlines weakly influences the t -> t+1 return, so an SVM that uses
sentiment can find *some* signal. Real markets are far noisier than this.

Every day is generated from its own seeded RNG, so the series is identical no
matter which start/end dates you request.
"""
import zlib
from functools import lru_cache

import numpy as np
import pandas as pd

ORIGIN = "2015-01-01"

POSITIVE = [
    "{t} beats earnings expectations as profit surges",
    "Analysts upgrade {t} citing strong growth outlook",
    "{t} shares rally after record quarterly revenue",
    "{t} announces major buyback and raises dividend",
    "{t} wins big contract, outlook turns bullish",
    "Strong demand lifts {t} guidance above forecasts",
]
NEGATIVE = [
    "{t} misses revenue estimates as profit slumps",
    "Analysts downgrade {t} amid weak demand",
    "{t} shares tumble after lawsuit and regulatory probe",
    "{t} announces layoffs as losses widen",
    "{t} recalls products, outlook turns bearish",
    "Weak guidance sends {t} stock plunging",
]
NEUTRAL = [
    "{t} to hold annual shareholder meeting next month",
    "{t} appoints new regional director",
    "What investors should know about {t} this week",
    "{t} schedules earnings call for later this month",
    "{t} unveils updated website and branding",
]


def _day_rng(ticker: str, day: pd.Timestamp) -> np.random.Generator:
    return np.random.default_rng([zlib.crc32(ticker.encode()), day.toordinal()])


@lru_cache(maxsize=16)
def _build(ticker: str, end_str: str):
    dates = pd.bdate_range(ORIGIN, end_str)
    n = len(dates)
    tone = np.empty(n)
    noise = np.empty(n)
    o_noise = np.empty(n)
    h_noise = np.empty(n)
    l_noise = np.empty(n)
    vol_base = np.empty(n)
    news_rows = []

    for i, d in enumerate(dates):
        rng = _day_rng(ticker, d)
        s = float(np.clip(rng.normal(), -2.5, 2.5))
        tone[i] = s
        noise[i] = rng.normal(0, 0.011)
        o_noise[i] = rng.normal(0, 0.003)
        h_noise[i] = abs(rng.normal(0, 0.005))
        l_noise[i] = abs(rng.normal(0, 0.005))
        vol_base[i] = rng.integers(8_000_000, 30_000_000)

        p_pos = 1.0 / (1.0 + np.exp(-1.6 * s))
        for _ in range(int(rng.integers(2, 6))):
            if rng.random() < 0.25:
                pool = NEUTRAL
            elif rng.random() < p_pos:
                pool = POSITIVE
            else:
                pool = NEGATIVE
            news_rows.append((d, pool[int(rng.integers(len(pool)))].format(t=ticker)))

    # Tone of day t nudges the return from t to t+1.
    ret = np.zeros(n)
    ret[1:] = 0.0045 * tone[:-1] + noise[1:] + 0.0003
    close = 100.0 * np.exp(np.cumsum(ret))
    open_ = close * (1 + o_noise)
    high = np.maximum(open_, close) * (1 + h_noise)
    low = np.minimum(open_, close) * (1 - l_noise)
    volume = (vol_base * (1 + 0.3 * np.abs(tone))).astype(np.int64)

    prices = pd.DataFrame(
        {"Open": open_, "High": high, "Low": low, "Close": close, "Volume": volume},
        index=pd.DatetimeIndex(dates, name="Date"),
    )
    news = pd.DataFrame(news_rows, columns=["date", "headline"])
    return prices, news


def make_demo_dataset(ticker: str, start: str = "2019-01-01", end: str | None = None):
    """Return (prices, news) for [start, end]. Both are fresh copies."""
    end_ts = pd.Timestamp(end) if end else pd.Timestamp.today().normalize()
    prices, news = _build(ticker.upper(), end_ts.strftime("%Y-%m-%d"))
    start_ts = pd.Timestamp(start)
    p = prices.loc[start_ts:end_ts].copy()
    n = news[(news["date"] >= start_ts) & (news["date"] <= end_ts)].copy()
    return p, n.reset_index(drop=True)
