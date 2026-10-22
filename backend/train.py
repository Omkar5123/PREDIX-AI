"""
Train the SVM models.

  * SVC (classifier)  -> will tomorrow's close be UP or DOWN? (+ probability)
  * SVR (regressor)   -> expected next-day return, converted to a price

Usage
  python train.py --ticker AAPL --news-csv ../data/news.csv
  python train.py --ticker AAPL --demo            # synthetic data, runs offline

Process
  1. download prices            4. chronological train/test split (no shuffling)
  2. load + score headlines     5. grid-search SVM hyper-parameters with
  3. build features + targets      TimeSeriesSplit cross-validation
                                6. evaluate on the untouched test period,
                                   compare against baselines + a price-only SVM
                                7. refit on all data and save a .joblib bundle
"""
import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.dummy import DummyRegressor
from sklearn.inspection import permutation_importance
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, confusion_matrix,
                             brier_score_loss, f1_score, mean_absolute_error, mean_squared_error,
                             precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC, SVR

sys.path.insert(0, str(Path(__file__).resolve().parent))
from data_collection import (  # noqa: E402
    PRICE_DATA_BASIS, clean_ticker, fetch_prices, get_training_news, is_demo,
)
from features import ALL_FEATURES, TECH_FEATURES, build_feature_frame, score_news  # noqa: E402
from sentiment import SentimentScorer  # noqa: E402

MODELS_DIR = Path(
    os.environ.get("MODELS_DIR", Path(__file__).resolve().parent.parent / "models")
)


def model_path(ticker: str, models_dir: Path = MODELS_DIR) -> Path:
    return Path(models_dir) / f"{clean_ticker(ticker)}_svm.joblib"


def _cls_metrics(y_true, y_pred, proba) -> dict:
    out = {
        "accuracy": accuracy_score(y_true, y_pred),
        "balanced_accuracy": balanced_accuracy_score(y_true, y_pred),
        "precision": precision_score(y_true, y_pred, zero_division=0),
        "recall": recall_score(y_true, y_pred, zero_division=0),
        "f1": f1_score(y_true, y_pred, zero_division=0),
        "brier_score": brier_score_loss(y_true, proba),
        "roc_auc": roc_auc_score(y_true, proba) if len(set(y_true)) > 1 else None,
    }
    return {k: (None if v is None else round(float(v), 4)) for k, v in out.items()}


def train_model(ticker: str, start: str = "2019-01-01", end: str | None = None,
                news_csv: str | None = None, backend: str = "vader", test_size: float = 0.2,
                models_dir: Path = MODELS_DIR, log=print, quick: bool = False) -> dict:
    ticker = clean_ticker(ticker)
    Path(models_dir).mkdir(parents=True, exist_ok=True)

    # 1-2. data ---------------------------------------------------------------
    log(f"[1/6] Downloading prices for {ticker} ...")
    prices = fetch_prices(ticker, start, end)
    if len(prices) < 300:
        raise ValueError(
            f"Yahoo Finance returned only {len(prices)} trading days for {ticker}; at least 300 are needed. "
            "Check that the ticker matches the selected exchange (.NS for NSE, .BO for BSE) "
            "and that Yahoo Finance has enough history."
        )
    log(f"      {len(prices)} trading days ({prices.index[0].date()} -> {prices.index[-1].date()})")

    log("[2/6] Loading and scoring headlines ...")
    if is_demo() or news_csv:
        news = get_training_news(ticker, start, end, news_csv)
        news = news[(news["date"] >= prices.index[0]) & (news["date"] <= prices.index[-1])]
        if len(news) < 100:
            raise ValueError(f"Only {len(news)} headlines overlap the price period; need at least 100.")
        news = score_news(news, SentimentScorer(backend))
        feature_cols = ALL_FEATURES
        log(f"      {len(news)} headlines scored with {backend} (mean score {news['score'].mean():+.3f})")
    else:
        news = pd.DataFrame(columns=["date", "headline", "score"])
        feature_cols = TECH_FEATURES
        log("      No historical news file supplied; training on real price/technical data only.")

    # 3. features -------------------------------------------------------------
    log("[3/6] Building features ...")
    frame = build_feature_frame(prices, news)
    data = frame.dropna(subset=feature_cols + ["y_dir", "y_ret"]).copy()
    split = int(len(data) * (1 - test_size))
    train, test = data.iloc[:split], data.iloc[split + 1:]  # 1-day gap between train and test
    X_tr, X_te = train[feature_cols], test[feature_cols]
    y_tr, y_te = train["y_dir"].astype(int), test["y_dir"].astype(int)
    log(f"      train={len(train)} rows, test={len(test)} rows, features={len(feature_cols)}")

    # 4. classifier -----------------------------------------------------------
    log("[4/6] Tuning SVM classifier (TimeSeriesSplit grid search) ...")
    cv = TimeSeriesSplit(n_splits=3 if quick else 5)
    pipe = Pipeline([("scaler", StandardScaler()), ("svc", SVC(class_weight="balanced"))])
    grid = ([{"svc__kernel": ["rbf"], "svc__C": [1], "svc__gamma": ["scale"]}]
            if quick else [
                {"svc__kernel": ["rbf"], "svc__C": [0.1, 1, 10, 100], "svc__gamma": ["scale", 0.001, 0.01, 0.1]},
                {"svc__kernel": ["linear"], "svc__C": [0.01, 0.1, 1]},
            ])
    gs = GridSearchCV(pipe, grid, cv=cv, scoring="balanced_accuracy", n_jobs=-1).fit(X_tr, y_tr)
    price_gs = gs
    if feature_cols == ALL_FEATURES:
        price_gs = GridSearchCV(
            pipe, grid, cv=cv, scoring="balanced_accuracy", n_jobs=-1
        ).fit(train[TECH_FEATURES], y_tr)
        full_scores = np.array([
            gs.cv_results_[f"split{i}_test_score"][gs.best_index_]
            for i in range(cv.get_n_splits())
        ])
        price_scores = np.array([
            price_gs.cv_results_[f"split{i}_test_score"][price_gs.best_index_]
            for i in range(cv.get_n_splits())
        ])
        sentiment_advantage = full_scores - price_scores
        sentiment_se = float(
            np.std(sentiment_advantage, ddof=1) / np.sqrt(len(sentiment_advantage))
        )
        if float(np.mean(sentiment_advantage)) <= sentiment_se:
            log(
                f"      sentiment did not improve balanced accuracy beyond one standard error "
                f"of chronological CV ({np.mean(sentiment_advantage):+.3f} +/- {sentiment_se:.3f}); "
                f"selecting price features"
            )
            feature_cols = TECH_FEATURES
            selected_gs = price_gs
        else:
            log(
                f"      chronological CV supports price + sentiment "
                f"({np.mean(sentiment_advantage):+.3f} +/- {sentiment_se:.3f} balanced accuracy "
                f"over price features)"
            )
            selected_gs = gs
    else:
        selected_gs = gs

    best = {k.split("__")[1]: v for k, v in selected_gs.best_params_.items()}
    X_tr, X_te = train[feature_cols], test[feature_cols]
    log(f"      selected params {best}  (cv balanced accuracy {selected_gs.best_score_:.3f})")

    def make_clf():
        estimator = Pipeline([
            ("scaler", StandardScaler()),
            ("svc", SVC(class_weight="balanced", random_state=42, **best)),
        ])
        return CalibratedClassifierCV(
            estimator,
            method="sigmoid",
            cv=TimeSeriesSplit(n_splits=3 if quick else 5),
            ensemble=True,
        )

    clf = make_clf().fit(X_tr, y_tr)
    proba = clf.predict_proba(X_te)[:, 1]
    pred = clf.predict(X_te)
    cls = _cls_metrics(y_te, pred, proba)
    cls["confusion_matrix"] = confusion_matrix(y_te, pred, labels=[0, 1]).tolist()  # [[TN, FP], [FN, TP]]
    majority = max(y_te.mean(), 1 - y_te.mean())
    cls["baseline_majority_accuracy"] = round(float(majority), 4)
    log(f"      test accuracy {cls['accuracy']:.3f} | balanced {cls['balanced_accuracy']:.3f} | "
        f"F1 {cls['f1']:.3f} | AUC {cls['roc_auc']} | majority baseline {majority:.3f}")

    if feature_cols == ALL_FEATURES:
        # Ablation: same SVM, price/technical features only.
        price_best = {k.split("__")[1]: v for k, v in price_gs.best_params_.items()}
        price_estimator = Pipeline([
            ("scaler", StandardScaler()),
            ("svc", SVC(class_weight="balanced", random_state=42, **price_best)),
        ])
        tech_clf = CalibratedClassifierCV(
            price_estimator,
            method="sigmoid",
            cv=TimeSeriesSplit(n_splits=3 if quick else 5),
            ensemble=True,
        ).fit(train[TECH_FEATURES], y_tr)
        tech_proba = tech_clf.predict_proba(test[TECH_FEATURES])[:, 1]
        price_only = _cls_metrics(y_te, tech_clf.predict(test[TECH_FEATURES]), tech_proba)
        log(f"      price-only SVM accuracy {price_only['accuracy']:.3f} (AUC {price_only['roc_auc']}) "
            f"-> sentiment adds {cls['accuracy'] - price_only['accuracy']:+.3f} accuracy")
    else:
        price_only = cls

    imp = permutation_importance(clf, X_te, y_te, scoring="balanced_accuracy",
                                 n_repeats=2 if quick else 10, random_state=42, n_jobs=-1)
    importance = sorted(
        ({"feature": f, "importance": round(float(m), 4), "group": "sentiment" if f not in TECH_FEATURES else "technical"}
         for f, m in zip(feature_cols, imp.importances_mean)),
        key=lambda d: d["importance"], reverse=True)

    # 5. regressor ------------------------------------------------------------
    log("[5/6] Tuning SVR for next-day price ...")
    rpipe = Pipeline([("scaler", StandardScaler()), ("svr", SVR(kernel="rbf"))])
    rgrid = ({"svr__C": [1], "svr__epsilon": [0.1], "svr__gamma": ["scale"]}
             if quick else
             {"svr__C": [0.1, 1, 10], "svr__epsilon": [0.05, 0.1, 0.5], "svr__gamma": ["scale", 0.01]})
    rgs = GridSearchCV(rpipe, rgrid, cv=cv, scoring="neg_mean_absolute_error", n_jobs=-1)
    rgs.fit(X_tr, train["y_ret"] * 100)  # percent returns -> epsilon is in "percent" units
    reg = rgs.best_estimator_
    return_cv_scores = cross_val_score(
        reg,
        X_tr,
        train["y_ret"] * 100,
        cv=cv,
        scoring="neg_mean_absolute_error",
        n_jobs=-1,
    )
    zero_return_cv_scores = cross_val_score(
        DummyRegressor(strategy="constant", constant=0.0),
        X_tr,
        train["y_ret"] * 100,
        cv=cv,
        scoring="neg_mean_absolute_error",
        n_jobs=-1,
    )
    return_advantage = return_cv_scores - zero_return_cv_scores
    return_se = float(np.std(return_advantage, ddof=1) / np.sqrt(len(return_advantage)))
    return_cv_score = float(np.mean(return_cv_scores))
    zero_return_cv_score = float(np.mean(zero_return_cv_scores))
    regressor_enabled = bool(float(np.mean(return_advantage)) > return_se)
    if regressor_enabled:
        log(
            f"      return model beats zero-return CV baseline by more than one standard error "
            f"({-rgs.best_score_:.3f}% vs {-zero_return_cv_score:.3f}% MAE)"
        )
    else:
        log(
            f"      return model does not beat zero-return CV baseline by more than one standard error "
            f"({-rgs.best_score_:.3f}% vs {-zero_return_cv_score:.3f}% MAE); "
            "using unchanged-close forecast"
        )
    pred_ret = reg.predict(X_te) / 100.0 if regressor_enabled else np.zeros(len(X_te))
    pred_close = test["close"].values * (1 + pred_ret)
    reg_metrics = {
        "mae": float(mean_absolute_error(test["next_close"], pred_close)),
        "rmse": float(np.sqrt(mean_squared_error(test["next_close"], pred_close))),
        "naive_mae": float(mean_absolute_error(test["next_close"], test["close"])),  # "tomorrow = today"
        "directional_accuracy": (
            float(np.mean(np.sign(pred_ret) == np.sign(test["y_ret"].values)))
            if regressor_enabled else None
        ),
        "cv_mae_pct": float(-return_cv_score),
        "zero_return_cv_mae_pct": float(-zero_return_cv_score),
        "cv_mae_improvement_se_pct": return_se,
        "enabled": regressor_enabled,
    }
    reg_metrics = {
        k: v if isinstance(v, (bool, type(None))) else round(v, 4)
        for k, v in reg_metrics.items()
    }
    directional_accuracy = reg_metrics["directional_accuracy"]
    directional_text = (
        f"{directional_accuracy:.3f}" if directional_accuracy is not None
        else "n/a (no-change forecast)"
    )
    log(f"      price MAE {reg_metrics['mae']:.3f} vs naive {reg_metrics['naive_mae']:.3f} | "
        f"directional acc {directional_text}")

    # simple long/cash backtest on the test period (no costs, no slippage)
    strat = np.where(pred == 1, test["y_ret"].values, 0.0)
    backtest_summary = {
        "strategy_return_pct": round(float((np.prod(1 + strat) - 1) * 100), 2),
        "buy_hold_return_pct": round(float((np.prod(1 + test["y_ret"].values) - 1) * 100), 2),
    }
    log(f"      long/cash backtest {backtest_summary['strategy_return_pct']}% vs buy&hold {backtest_summary['buy_hold_return_pct']}%")

    # 6. final fit on ALL data + save ----------------------------------------
    log("[6/6] Refitting on all data and saving ...")
    X_all = data[feature_cols]
    clf_final = clone(clf).fit(X_all, data["y_dir"].astype(int))
    reg_final = clone(reg).fit(X_all, data["y_ret"] * 100)

    tail = test.tail(150)
    tail_pred_close = pred_close[-len(tail):]
    metrics = {
        "ticker": ticker,
        "trained_at": datetime.now().isoformat(timespec="seconds"),
        "data_source": ("synthetic demo data" if is_demo() else
                        "yfinance + news CSV" if news_csv else "yfinance prices (price-only; no historical news)"),
        "price_data_basis": None if is_demo() else PRICE_DATA_BASIS,
        "sentiment_used": feature_cols == ALL_FEATURES,
        "sentiment_backend": backend,
        "period": {"start": str(prices.index[0].date()), "end": str(prices.index[-1].date())},
        "rows": {"train": len(train), "test": len(test), "features": len(feature_cols), "headlines": int(len(news))},
        "best_params": {k: (v if isinstance(v, (int, float, str)) else str(v)) for k, v in best.items()},
        "cv_balanced_accuracy": round(float(selected_gs.best_score_), 4),
        "classifier": cls,
        "price_only_classifier": price_only,
        "regressor": reg_metrics,
        "backtest_summary": backtest_summary,
        "feature_importance": importance,
        "backtest": [
            {"date": str(d.date()), "actual_next_close": round(float(a), 4), "predicted_next_close": round(float(p), 4)}
            for d, a, p in zip(tail.index, tail["next_close"], tail_pred_close)
        ],
    }
    bundle = {"clf": clf_final, "reg": reg_final, "feature_cols": feature_cols,
              "regressor_enabled": regressor_enabled,
              "sentiment_used": feature_cols == ALL_FEATURES,
              "ticker": ticker, "backend": backend, "metrics": metrics}
    joblib.dump(bundle, model_path(ticker, models_dir))
    (Path(models_dir) / f"{ticker}_metrics.json").write_text(json.dumps(metrics, indent=2))
    log(f"Saved {model_path(ticker, models_dir)}")
    return metrics


def main():
    ap = argparse.ArgumentParser(description="Train SVM stock models using price + news sentiment")
    ap.add_argument("--ticker", required=True)
    ap.add_argument("--start", default="2019-01-01")
    ap.add_argument("--end", default=None)
    ap.add_argument("--news-csv", default=None, help="historical headlines CSV")
    ap.add_argument("--backend", default="vader", choices=["vader", "finbert"])
    ap.add_argument("--test-size", type=float, default=0.2)
    ap.add_argument("--demo", action="store_true", help="use synthetic prices+news (offline test)")
    args = ap.parse_args()
    if args.demo:
        os.environ["DEMO_MODE"] = "1"
    train_model(args.ticker, args.start, args.end, args.news_csv, args.backend, args.test_size)


if __name__ == "__main__":
    main()
