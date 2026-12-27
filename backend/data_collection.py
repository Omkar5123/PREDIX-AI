"""
Data collection: stock prices (yfinance) and news headlines.

Historical prices are downloaded from Yahoo Finance for training and
prediction. Historical news is optional; recent headlines are fetched for
dashboard sentiment context.
"""
import os
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote_plus

import pandas as pd
import requests

from demo_data import make_demo_dataset

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
TICKER_RE = re.compile(r"^[A-Z0-9.&\-^=]{1,16}$")
PRICE_DATA_BASIS = "yahoo_regular_close"


def is_demo() -> bool:
    return os.environ.get("DEMO_MODE", "0") == "1"


def clean_ticker(ticker: str) -> str:
    t = (ticker or "").strip().upper()
    if not TICKER_RE.match(t):
        raise ValueError(f"Invalid ticker symbol: {ticker!r}")
    return t


# --------------------------------------------------------------------------- #
# Prices
# --------------------------------------------------------------------------- #
_PRICE_COLUMNS = ("Open", "High", "Low", "Close", "Volume")


def _normalize_prices(df: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """Return validated OHLCV data regardless of Yahoo's column layout."""
    if isinstance(df.columns, pd.MultiIndex):
        expected = {name.casefold() for name in _PRICE_COLUMNS}
        levels = [
            (sum(str(value).strip().casefold() in expected for value in df.columns.get_level_values(i)), i)
            for i in range(df.columns.nlevels)
        ]
        matches, level = max(levels)
        if matches < len(_PRICE_COLUMNS):
            raise ValueError(f"Yahoo Finance returned unexpected price columns for '{ticker}'.")
        df = df.copy()
        df.columns = df.columns.get_level_values(level)

    columns = {str(column).strip().casefold(): column for column in df.columns}
    missing = [name for name in _PRICE_COLUMNS if name.casefold() not in columns]
    if missing:
        raise ValueError(
            f"Yahoo Finance response for '{ticker}' is missing price columns: {', '.join(missing)}."
        )

    df = df[[columns[name.casefold()] for name in _PRICE_COLUMNS]].copy()
    df.columns = list(_PRICE_COLUMNS)
    df = df.apply(pd.to_numeric, errors="coerce")
    dates = pd.DatetimeIndex(pd.to_datetime(df.index, errors="coerce"))
    if dates.tz is not None:
        dates = dates.tz_localize(None)
    df.index = dates.normalize()
    df.index.name = "Date"
    df = df.loc[~df.index.isna()].dropna(subset=list(_PRICE_COLUMNS))
    df = df[~df.index.duplicated(keep="last")].sort_index()
    if df.empty:
        raise ValueError(f"Yahoo Finance returned no usable OHLCV rows for '{ticker}'.")
    return df


def fetch_prices(ticker: str, start: str = "2019-01-01", end: str | None = None) -> pd.DataFrame:
    """Daily OHLCV with a naive, normalized DatetimeIndex named 'Date'."""
    ticker = clean_ticker(ticker)
    if is_demo():
        return make_demo_dataset(ticker, start, end)[0]

    import yfinance as yf

    df = yf.download(
        ticker, start=start, end=end, auto_adjust=False, progress=False,
        threads=False, timeout=30,
    )
    if df is None or df.empty:
        raise ValueError(f"No price data found for '{ticker}'")
    return _normalize_prices(df, ticker)


def fetch_recent_prices(ticker: str, days: int = 400) -> pd.DataFrame:
    start = (datetime.today() - timedelta(days=days)).strftime("%Y-%m-%d")
    return fetch_prices(ticker, start=start)


# --------------------------------------------------------------------------- #
# Historical news (training)
# --------------------------------------------------------------------------- #
_DATE_COLS = ["date", "datetime", "published", "published_at", "time", "timestamp"]
_TEXT_COLS = ["headline", "title", "text", "news", "summary", "description"]
_TICKER_COLS = ["ticker", "stock", "symbol"]


def load_news_csv(path: str | Path, ticker: str | None = None) -> pd.DataFrame:
    """
    Load a headline CSV and return columns [date, headline].

    Supported layouts (auto-detected, case-insensitive):
      1. Long:  date, headline|title|text [, ticker|stock|symbol]
      2. Wide:  Date, Top1, Top2, ... Top25   (Kaggle "Daily News for Stock
                Market Prediction" style) - melted into long format.
    If a ticker column exists and `ticker` is given, only that ticker is kept.
    """
    df = pd.read_csv(path)
    lower = {c.lower(): c for c in df.columns}

    date_col = next((lower[c] for c in _DATE_COLS if c in lower), None)
    if date_col is None:
        raise ValueError(f"No date column found. Columns: {list(df.columns)}")

    top_cols = [c for c in df.columns if re.fullmatch(r"top\d+", c, flags=re.I)]
    if top_cols:  # wide layout
        long = df.melt(id_vars=[date_col], value_vars=top_cols, value_name="headline")
        long = long.rename(columns={date_col: "date"})[["date", "headline"]]
    else:
        text_col = next((lower[c] for c in _TEXT_COLS if c in lower), None)
        if text_col is None:
            raise ValueError(f"No headline/title/text column found. Columns: {list(df.columns)}")
        tick_col = next((lower[c] for c in _TICKER_COLS if c in lower), None)
        if tick_col is not None and ticker:
            df = df[df[tick_col].astype(str).str.upper() == ticker.upper()]
        long = df.rename(columns={date_col: "date", text_col: "headline"})[["date", "headline"]]

    long = long.dropna(subset=["date", "headline"]).copy()
    long["headline"] = (
        long["headline"].astype(str).str.replace(r"^b['\"]", "", regex=True).str.strip("'\" ")
    )
    long["date"] = pd.to_datetime(long["date"], errors="coerce", utc=True)
    long = long.dropna(subset=["date"])
    long["date"] = long["date"].dt.tz_localize(None).dt.normalize()
    long = long[long["headline"].str.len() > 5]
    if long.empty:
        raise ValueError("The news file produced no usable headlines" + (f" for {ticker}" if ticker else ""))
    return long.reset_index(drop=True)


def get_training_news(ticker: str, start: str, end: str | None, news_csv: str | Path | None) -> pd.DataFrame:
    if is_demo():
        return make_demo_dataset(ticker, start, end)[1]
    if not news_csv:
        raise ValueError(
            "Training needs historical headlines. Pass a news CSV "
            "(see README: 'Getting real news data'), or run in demo mode."
        )
    return load_news_csv(news_csv, ticker)


# --------------------------------------------------------------------------- #
# Live news (inference)
# --------------------------------------------------------------------------- #
def _to_naive_date(ts) -> pd.Timestamp:
    t = pd.Timestamp(ts)
    if t.tzinfo is not None:
        t = t.tz_convert("UTC").tz_localize(None)
    return t.normalize()


def _yahoo_news(ticker: str) -> list[dict]:
    import yfinance as yf

    out = []
    for item in (yf.Ticker(ticker).news or []):
        content = item.get("content") or item  # newer yfinance nests under 'content'
        title = content.get("title")
        when = content.get("pubDate") or content.get("displayTime")
        if when is None and item.get("providerPublishTime"):
            when = datetime.fromtimestamp(item["providerPublishTime"], tz=timezone.utc)
        if title and when is not None:
            out.append({"date": _to_naive_date(when), "headline": title})
    return out


def _google_news(ticker: str, limit: int) -> list[dict]:
    url = f"https://news.google.com/rss/search?q={quote_plus(ticker + ' stock')}&hl=en-US&gl=US&ceid=US:en"
    r = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    out = []
    for item in ET.fromstring(r.content).iter("item"):
        title = item.findtext("title")
        pub = item.findtext("pubDate")
        if title and pub:
            out.append({"date": _to_naive_date(parsedate_to_datetime(pub)), "headline": title})
        if len(out) >= limit:
            break
    return out


def _newsapi(ticker: str, limit: int) -> list[dict]:
    key = os.environ.get("NEWSAPI_KEY")
    if not key:
        return []
    frm = (datetime.now(timezone.utc) - timedelta(days=28)).strftime("%Y-%m-%d")
    r = requests.get(
        "https://newsapi.org/v2/everything",
        params={"q": f'"{ticker}" AND stock', "from": frm, "language": "en", "sortBy": "publishedAt",
                "pageSize": min(limit, 100), "apiKey": key},
        timeout=15,
    )
    r.raise_for_status()
    return [
        {"date": _to_naive_date(a["publishedAt"]), "headline": a["title"]}
        for a in r.json().get("articles", []) if a.get("title")
    ]


def fetch_live_news(ticker: str, limit: int = 60) -> pd.DataFrame:
    """Recent headlines from NewsAPI (if key set), Yahoo Finance and Google News RSS."""
    ticker = clean_ticker(ticker)
    if is_demo():
        _, news = make_demo_dataset(ticker, start=(datetime.today() - timedelta(days=21)).strftime("%Y-%m-%d"))
        return news

    rows: list[dict] = []
    for fn in (lambda: _newsapi(ticker, limit), lambda: _yahoo_news(ticker), lambda: _google_news(ticker, limit)):
        try:
            rows += fn()
        except Exception as exc:  # a failing source should not break prediction
            print(f"[news] source failed: {exc}")
    if not rows:
        return pd.DataFrame(columns=["date", "headline"])
    df = pd.DataFrame(rows).drop_duplicates(subset="headline")
    return df.sort_values("date").reset_index(drop=True)
