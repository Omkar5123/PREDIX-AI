"""
Sentiment scoring for news headlines.

Backends
  vader   - fast, rule-based, no downloads. We extend its lexicon with finance
            words (bullish, plunge, downgrade ...). Default.
  finbert - ProsusAI/finbert transformer, trained on financial text. More
            accurate but needs `pip install transformers torch` and a
            ~400 MB model download on first use.

Every backend returns a score in [-1, 1]: negative = bearish, positive = bullish.
"""
from importlib import import_module

import numpy as np

FINANCE_LEXICON = {
    "bullish": 2.5, "bearish": -2.5, "surge": 2.0, "surges": 2.0, "soar": 2.3, "soars": 2.3,
    "rally": 2.0, "rallies": 2.0, "plunge": -2.5, "plunges": -2.5, "plunging": -2.5,
    "tumble": -2.2, "tumbles": -2.2, "slump": -2.0, "slumps": -2.0, "beat": 1.5, "beats": 1.5,
    "miss": -1.5, "misses": -1.5, "upgrade": 1.8, "upgrades": 1.8, "downgrade": -1.8,
    "downgrades": -1.8, "outperform": 2.0, "underperform": -2.0, "record": 1.2, "profit": 1.5,
    "profits": 1.5, "loss": -1.5, "losses": -1.5, "layoffs": -1.8, "recall": -1.8, "recalls": -1.8,
    "probe": -1.5, "lawsuit": -1.8, "fraud": -3.0, "bankruptcy": -3.0, "default": -2.0,
    "growth": 1.5, "buyback": 1.5, "dividend": 1.0, "strong": 1.5, "weak": -1.5,
    "cut": -1.0, "cuts": -1.0, "raises": 1.2, "guidance": 0.3, "soaring": 2.3, "sinks": -2.0,
    "jumps": 1.8, "falls": -1.5, "drops": -1.5, "gains": 1.5,
}


class SentimentScorer:
    def __init__(self, backend: str = "vader"):
        if backend not in ("vader", "finbert"):
            raise ValueError("backend must be 'vader' or 'finbert'")
        self.backend = backend
        self._vader = None
        self._finbert = None

    def _get_vader(self):
        if self._vader is None:
            from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

            sia = SentimentIntensityAnalyzer()
            sia.lexicon.update(FINANCE_LEXICON)
            self._vader = sia
        return self._vader

    def _get_finbert(self):
        if self._finbert is None:
            try:
                pipeline = import_module("transformers").pipeline
            except ModuleNotFoundError as exc:
                if exc.name != "transformers":
                    raise
                raise RuntimeError(
                    "FinBERT requires the optional packages transformers and torch. "
                    "Install them with: pip install transformers torch"
                ) from exc

            self._finbert = pipeline(
                "text-classification", model="ProsusAI/finbert", top_k=None, truncation=True
            )
        return self._finbert

    def score(self, texts) -> np.ndarray:
        texts = [str(t) for t in texts]
        if not texts:
            return np.array([], dtype=float)
        if self.backend == "finbert":
            results = self._get_finbert()(texts, batch_size=32)
            scores = []
            for res in results:
                probs = {r["label"].lower(): r["score"] for r in res}
                scores.append(probs.get("positive", 0.0) - probs.get("negative", 0.0))
            return np.array(scores, dtype=float)
        sia = self._get_vader()
        return np.array([sia.polarity_scores(t)["compound"] for t in texts], dtype=float)


def sentiment_label(score: float, threshold: float = 0.15) -> str:
    if score >= threshold:
        return "positive"
    if score <= -threshold:
        return "negative"
    return "neutral"
