"""Inference helpers used by the API: predict tomorrow's move and fetch chart history."""
from pathlib import Path

import joblib
import numpy as np

from data_collection import (
    PRICE_DATA_BASIS, clean_ticker, fetch_live_news, fetch_recent_prices, is_demo,
)
from features import build_feature_frame, score_news, sentiment_features
from sentiment import SentimentScorer, sentiment_label
from train import MODELS_DIR, model_path

_bundle_cache: dict[str, tuple[float, dict]] = {}


def load_bundle(ticker: str, models_dir: Path = MODELS_DIR) -> dict:
    path = model_path(ticker, models_dir)
    if not path.exists():
        raise FileNotFoundError(f"No trained model for {clean_ticker(ticker)}. Train one first.")
    mtime = path.stat().st_mtime
    cached = _bundle_cache.get(str(path))
    if cached and cached[0] == mtime:
        return cached[1]
    bundle = joblib.load(path)
    _bundle_cache[str(path)] = (mtime, bundle)
    return bundle


def _validate_price_source(bundle: dict, ticker: str) -> None:
    metrics = bundle.get("metrics", {})
    trained_source = metrics.get("data_source")
    if trained_source not in (
        "synthetic demo data",
        "yfinance + news CSV",
        "yfinance prices (price-only; no historical news)",
    ):
        raise ValueError(
            f"The saved {ticker} model does not identify its training data source. "
            "Retrain it from the Admin page before predicting."
        )

    trained_on_demo = trained_source == "synthetic demo data"
    if trained_on_demo != is_demo():
        if trained_on_demo:
            raise ValueError(
                f"The {ticker} model was trained with synthetic demo prices and cannot be used "
                "with Yahoo Finance data. Retrain this ticker from the Admin page with demo mode off."
            )
        trained = "synthetic demo prices" if trained_on_demo else "real Yahoo Finance prices"
        current = "synthetic demo prices" if is_demo() else "real Yahoo Finance prices"
        raise ValueError(
            f"The {ticker} model was trained with {trained}, but the app is currently using {current}. "
            "Switch data modes to match or retrain this ticker from the Admin page."
        )
    if not is_demo() and metrics.get("price_data_basis") != PRICE_DATA_BASIS:
        raise ValueError(
            f"The {ticker} model uses an outdated Yahoo Finance price basis. "
            "Retrain this ticker from the Admin page before predicting."
        )


def _scored_news(ticker: str, backend: str):
    news = fetch_live_news(ticker)
    return score_news(news, SentimentScorer(backend))


def predict_ticker(ticker: str) -> dict:
    ticker = clean_ticker(ticker)
    bundle = load_bundle(ticker)
    _validate_price_source(bundle, ticker)
    prices = fetch_recent_prices(ticker)
    news = _scored_news(ticker, bundle.get("backend", "vader"))
    frame = build_feature_frame(prices, news)

    feature_cols = bundle["feature_cols"]
    row = frame.dropna(subset=feature_cols).iloc[[-1]]
    X = row[feature_cols]
    clf, reg = bundle["clf"], bundle["reg"]

    prob_up = float(clf.predict_proba(X)[0, list(clf.classes_).index(1)])
    last_close = float(row["close"].iloc[0])
    return_forecast_enabled = bool(bundle.get("regressor_enabled", False))
    pred_ret = float(reg.predict(X)[0]) / 100.0 if return_forecast_enabled else 0.0

    sent_today = float(row["sent_mean"].iloc[0])
    sent_7d = float(row["sent_mean_7d"].iloc[0])
    headlines = []
    if len(news):
        for _, r in news.sort_values("date", ascending=False).head(15).iterrows():
            headlines.append({"title": r["headline"], "date": str(r["date"].date()),
                              "score": round(float(r["score"]), 3),
                              "label": sentiment_label(float(r["score"]))})

    return {
        "ticker": ticker,
        "as_of": str(row.index[0].date()),
        "last_close": round(last_close, 2),
        "direction": "UP" if prob_up >= 0.5 else "DOWN",
        "prob_up": round(prob_up, 4),
        "confidence": round(max(prob_up, 1 - prob_up), 4),
        "predicted_return_pct": round(pred_ret * 100, 3),
        "predicted_next_close": round(last_close * (1 + pred_ret), 2),
        "sentiment": {"today": round(sent_today, 3), "avg_7d": round(sent_7d, 3),
                      "label": sentiment_label(sent_today if sent_today else sent_7d),
                      "headline_count": int(len(news))},
        "headlines": headlines,
        "model": {"trained_at": bundle["metrics"]["trained_at"],
                  "test_accuracy": bundle["metrics"]["classifier"]["accuracy"],
                  "data_source": bundle["metrics"]["data_source"],
                  "return_forecast_enabled": return_forecast_enabled,
                  "return_forecast_status": (
                      "validated" if return_forecast_enabled
                      else "baseline" if "regressor_enabled" in bundle
                      else "retrain"
                  ),
                  "sentiment_used": bundle.get(
                      "sentiment_used", any(name.startswith("sent_") for name in feature_cols)
                  )},
        "disclaimer": "Educational project. Not financial advice.",
    }


def get_history(ticker: str, days: int = 120, backend: str = "vader") -> dict:
    ticker = clean_ticker(ticker)
    prices = fetch_recent_prices(ticker)
    news = _scored_news(ticker, backend)
    sent = sentiment_features(news, prices.index)["sent_mean"]
    tail = prices.tail(days)
    has_news = news["date"].dt.normalize().isin(tail.index) if len(news) else []
    return {
        "ticker": ticker,
        "dates": [str(d.date()) for d in tail.index],
        "close": [round(float(v), 2) for v in tail["Close"]],
        "sentiment": [round(float(v), 3) if np.isfinite(v) else 0.0 for v in sent.loc[tail.index]],
        "news_days_covered": int(np.sum(has_news)) if len(news) else 0,
    }
