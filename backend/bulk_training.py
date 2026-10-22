"""Background training for the current NSE equity universe."""
import json
import io
import threading
import uuid
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

from data_collection import clean_ticker

NSE_EQUITY_LIST_URL = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"


def fetch_nse_equity_tickers() -> list[str]:
    response = requests.get(
        NSE_EQUITY_LIST_URL,
        headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.nseindia.com/"},
        timeout=30,
    )
    response.raise_for_status()
    securities = pd.read_csv(io.BytesIO(response.content))
    securities.columns = [str(column).strip().upper() for column in securities.columns]
    if not {"SYMBOL", "SERIES"}.issubset(securities.columns):
        raise ValueError("NSE equity symbol list has an unexpected format.")
    equities = securities.loc[
        securities["SERIES"].astype(str).str.strip().eq("EQ"), "SYMBOL"
    ]
    tickers = sorted({clean_ticker(f"{symbol}.NS") for symbol in equities.dropna()})
    if not tickers:
        raise ValueError("NSE equity symbol list contained no EQ series tickers.")
    return tickers


class BulkTrainingManager:
    def __init__(self, state_path: Path, train_one, training_lock: threading.Lock):
        self._state_path = Path(state_path)
        self._train_one = train_one
        self._training_lock = training_lock
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._state = self._load_state()

    def _load_state(self) -> dict:
        if not self._state_path.exists():
            return {"status": "idle", "failed": [], "queue": [], "recent_log": []}
        state = json.loads(self._state_path.read_text(encoding="utf-8"))
        if state.get("status") in ("loading_universe", "running"):
            state["status"] = "interrupted"
            state["current"] = None
            state.setdefault("recent_log", []).append(
                "Server restarted. Resume the remaining ticker queue to continue."
            )
            self._save_state(state)
        state.setdefault("failed", [])
        state.setdefault("queue", [])
        state.setdefault("recent_log", [])
        return state

    def _save_state(self, state: dict) -> None:
        self._state_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._state_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
        temporary.replace(self._state_path)

    def snapshot(self) -> dict:
        with self._lock:
            state = dict(self._state)
            state.pop("queue", None)
            state["remaining"] = len(self._state.get("queue", []))
            failures = self._state.get("failed", [])
            state["failed_count"] = len(failures)
            state["failed"] = failures[:100]
            state["failed_truncated"] = len(failures) > 100
            return state

    def start(self, action: str, start_date: str = "2019-01-01") -> tuple[bool, str]:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return False, "A bulk training job is already running."

            status = self._state.get("status")
            if action == "retry_failed":
                queue = [item["ticker"] for item in self._state.get("failed", [])]
                if not queue:
                    return False, "There are no failed tickers to retry."
                job_action = "queue"
                previous_job_id = self._state.get("job_id")
            elif action == "resume":
                if status != "interrupted":
                    return False, "There is no interrupted bulk job to resume."
                previous_job_id = None
            elif action == "all":
                queue = []
                job_action = "all"
                previous_job_id = None
            else:
                return False, "Unknown bulk training action."

            now = datetime.now().isoformat(timespec="seconds")
            if action == "resume":
                self._state["job_id"] = str(uuid.uuid4())
                self._state["status"] = "running"
                self._state["finished_at"] = None
                self._state["current"] = None
                self._state["resumed_at"] = now
            else:
                self._state = {
                    "job_id": str(uuid.uuid4()),
                    "market": "NSE",
                    "action": job_action,
                    "start_date": start_date,
                    "status": "loading_universe" if job_action == "all" else "running",
                    "started_at": now,
                    "finished_at": None,
                    "total": len(queue),
                    "processed": 0,
                    "succeeded": 0,
                    "failed": [],
                    "queue": queue,
                    "current": None,
                    "recent_log": [],
                }
                if previous_job_id:
                    self._state["retry_of"] = previous_job_id
            self._save_state(self._state)
            self._thread = threading.Thread(
                target=self._run, args=(self._state["job_id"],), daemon=True,
                name="nse-bulk-training",
            )
            self._thread.start()
            return True, "Bulk training started."

    def _append_log(self, state: dict, message: str) -> None:
        state.setdefault("recent_log", []).append(message)
        state["recent_log"] = state["recent_log"][-30:]

    def _run(self, job_id: str) -> None:
        with self._lock:
            state = self._state
            start_date = state["start_date"]
            action = state["action"]

        try:
            if action == "all":
                tickers = fetch_nse_equity_tickers()
                with self._lock:
                    if self._state.get("job_id") != job_id:
                        return
                    self._state["queue"] = tickers
                    self._state["total"] = len(tickers)
                    self._state["status"] = "running"
                    self._state["action"] = "queue"
                    self._append_log(self._state, f"Loaded {len(tickers)} active NSE EQ symbols.")
                    self._save_state(self._state)

            while True:
                with self._lock:
                    if self._state.get("job_id") != job_id:
                        return
                    if not self._state["queue"]:
                        self._state["status"] = "completed"
                        self._state["finished_at"] = datetime.now().isoformat(timespec="seconds")
                        self._state["current"] = None
                        self._append_log(
                            self._state,
                            f"Finished: {self._state['succeeded']} trained, {len(self._state['failed'])} failed.",
                        )
                        self._save_state(self._state)
                        return
                    ticker = self._state["queue"][0]
                    self._state["current"] = ticker
                    self._save_state(self._state)

                lines: list[str] = []
                try:
                    with self._training_lock:
                        self._train_one(
                            ticker, start=start_date, quick=True, log=lines.append
                        )
                    succeeded = True
                    error = None
                except Exception as exc:
                    succeeded = False
                    error = str(exc)

                with self._lock:
                    if self._state.get("job_id") != job_id:
                        return
                    self._state["queue"].pop(0)
                    self._state["processed"] += 1
                    if succeeded:
                        self._state["succeeded"] += 1
                        self._append_log(self._state, f"{ticker}: trained.")
                    else:
                        self._state["failed"].append({"ticker": ticker, "error": error})
                        self._append_log(self._state, f"{ticker}: failed: {error}")
                    for line in lines[-4:]:
                        self._append_log(self._state, f"{ticker}: {line}")
                    self._state["current"] = None
                    self._save_state(self._state)
        except Exception as exc:
            with self._lock:
                if self._state.get("job_id") == job_id:
                    self._state["status"] = "failed"
                    self._state["finished_at"] = datetime.now().isoformat(timespec="seconds")
                    self._append_log(self._state, f"Bulk job stopped: {exc}")
                    self._save_state(self._state)
