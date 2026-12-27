"""
Feature engineering: technical indicators (from price history) + sentiment
features (from news headlines), one row per trading day.

Row t describes everything known at the close of day t. The targets look ahead:
    y_dir  = 1 if close[t+1] > close[t] else 0
    y_ret  = close[t+1] / close[t] - 1
Nothing in the feature columns uses data from after day t (no leakage).
News published on a weekend/holiday is attached to the next trading day.
"""
import numpy as np
import pandas as pd

TECH_FEATURES = [
    "ret_1", "ret_2", "ret_5", "ret_10", "sma_ratio", "close_sma20",
    "volatility_10", "rsi_14", "macd_hist", "volume_chg", "hl_range",
]
SENT_FEATURES = [
    "sent_mean", "sent_max", "sent_min", "sent_std", "news_count",
    "sent_mean_3d", "sent_mean_7d", "sent_change",
]
ALL_FEATURES = TECH_FEATURES + SENT_FEATURES


def score_news(news: pd.DataFrame, scorer) -> pd.DataFrame:
    news = news.copy()
    news["score"] = scorer.score(news["headline"].tolist()) if len(news) else []
    return news


def _rsi(close: pd.Series, n: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).fillna(50)


def technical_features(prices: pd.DataFrame) -> pd.DataFrame:
    c = prices["Close"]
    r1 = c.pct_change()
    f = pd.DataFrame(index=prices.index)
    f["ret_1"] = r1
    f["ret_2"] = c.pct_change(2)
    f["ret_5"] = c.pct_change(5)
    f["ret_10"] = c.pct_change(10)
    sma5, sma20 = c.rolling(5).mean(), c.rolling(20).mean()
    f["sma_ratio"] = sma5 / sma20 - 1
    f["close_sma20"] = c / sma20 - 1
    f["volatility_10"] = r1.rolling(10).std()
    f["rsi_14"] = _rsi(c) / 100.0
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    f["macd_hist"] = (macd - macd.ewm(span=9, adjust=False).mean()) / c
    vol = prices["Volume"].astype(float)
    f["volume_chg"] = vol / vol.rolling(20).mean() - 1
    f["hl_range"] = (prices["High"] - prices["Low"]) / c
    return f.replace([np.inf, -np.inf], np.nan)


def sentiment_features(news: pd.DataFrame | None, index: pd.DatetimeIndex) -> pd.DataFrame:
    """Aggregate scored headlines (columns: date, score) onto trading days."""
    base_cols = ["sent_mean", "sent_max", "sent_min", "sent_std", "news_count"]
    f = pd.DataFrame(0.0, index=index, columns=base_cols)

    if news is not None and len(news):
        n = news.copy()
        n["date"] = pd.to_datetime(n["date"]).dt.normalize()
        n = n[n["date"] >= index[0]]
        if len(n):
            # first trading day on/after the news date; later news -> last row
            pos = np.minimum(index.searchsorted(n["date"].values, side="left"), len(index) - 1)
            n["pos"] = pos
            agg = n.groupby("pos")["score"].agg(["mean", "max", "min", "std", "count"])
            agg["std"] = agg["std"].fillna(0.0)
            for col, src in zip(base_cols, ["mean", "max", "min", "std", "count"]):
                f.iloc[agg.index.values, f.columns.get_loc(col)] = agg[src].values

    f["news_count"] = np.log1p(f["news_count"])
    f["sent_mean_3d"] = f["sent_mean"].rolling(3, min_periods=1).mean()
    f["sent_mean_7d"] = f["sent_mean"].rolling(7, min_periods=1).mean()
    f["sent_change"] = f["sent_mean"] - f["sent_mean_7d"]
    return f[SENT_FEATURES]


def build_feature_frame(prices: pd.DataFrame, news_scored: pd.DataFrame | None) -> pd.DataFrame:
    df = pd.concat(
        [technical_features(prices), sentiment_features(news_scored, prices.index)], axis=1
    )
    df["close"] = prices["Close"]
    df["next_close"] = prices["Close"].shift(-1)
    df["y_ret"] = df["next_close"] / df["close"] - 1
    df["y_dir"] = np.where(df["next_close"].isna(), np.nan, (df["next_close"] > df["close"]).astype(float))
    return df
