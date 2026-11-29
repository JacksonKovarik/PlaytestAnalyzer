"""
ApiGuard — safeguards against calling a paid LLM API too often.

Every real LLMProvider calls ApiGuard.check_and_record() before any request
is sent (the fake provider does not). It enforces:

  * a daily call cap          (API_MAX_CALLS_PER_DAY, default 20)
  * a cooldown between calls  (API_MIN_SECONDS_BETWEEN_CALLS, default 15)
  * an input size cap         (API_MAX_INPUT_CHARS, default 400000)
The older OPENAI_* names are still read if the API_* ones are unset.
  * one call at a time        (a process-wide lock)

Usage is recorded in .api_usage.json at the project root (git-ignored), so the
limits hold across Streamlit reruns, app restarts and test scripts.
A call is counted when it is attempted, not when it succeeds, because failed
requests can still be billed.
"""

import json
import os
import threading
import time
from datetime import date
from pathlib import Path


def _env(suffix: str, default: str) -> str:
    """API_<suffix> wins; OPENAI_<suffix> is still honoured from Phase 2 .env files."""
    return os.environ.get(f"API_{suffix}") or os.environ.get(f"OPENAI_{suffix}") or default


class ApiLimitError(RuntimeError):
    """Raised when a call is blocked by one of the safeguards."""


class ApiGuard:

    # API_USAGE_FILE lets several checkouts share one counter.
    USAGE_FILE = Path(os.environ.get(
        "API_USAGE_FILE",
        Path(__file__).resolve().parent.parent / ".api_usage.json",
    ))
    _lock = threading.Lock()

    def __init__(self):
        self.max_calls_per_day = int(_env("MAX_CALLS_PER_DAY", "20"))
        self.min_interval_sec  = float(_env("MIN_SECONDS_BETWEEN_CALLS", "15"))
        self.max_input_chars   = int(_env("MAX_INPUT_CHARS", "400000"))

    # ── Public API ────────────────────────────────────────────────────────────

    def check_and_record(self, input_chars: int) -> None:
        """Raise ApiLimitError if the call is not allowed; otherwise record it."""
        if input_chars > self.max_input_chars:
            raise ApiLimitError(
                f"Input is {input_chars:,} characters, over the {self.max_input_chars:,} "
                f"limit (API_MAX_INPUT_CHARS). Trim the datasets before analysing."
            )

        with self._lock:
            usage = self._load()
            today = date.today().isoformat()
            if usage.get("date") != today:
                usage = {"date": today, "calls": 0, "last_call": 0.0}

            if usage["calls"] >= self.max_calls_per_day:
                raise ApiLimitError(
                    f"Daily limit of {self.max_calls_per_day} API calls reached "
                    f"(API_MAX_CALLS_PER_DAY). Try again tomorrow or raise the limit in .env."
                )

            wait = self.min_interval_sec - (time.time() - usage["last_call"])
            if wait > 0:
                raise ApiLimitError(
                    f"Please wait {wait:.0f} more seconds before running another analysis "
                    f"(API_MIN_SECONDS_BETWEEN_CALLS)."
                )

            usage["calls"] += 1
            usage["last_call"] = time.time()
            self._save(usage)

    def remaining_today(self) -> int:
        usage = self._load()
        used = usage.get("calls", 0) if usage.get("date") == date.today().isoformat() else 0
        return max(0, self.max_calls_per_day - used)

    # ── Private helpers ───────────────────────────────────────────────────────

    def _load(self) -> dict:
        try:
            return json.loads(self.USAGE_FILE.read_text())
        except (FileNotFoundError, ValueError):
            return {}

    def _save(self, usage: dict) -> None:
        self.USAGE_FILE.write_text(json.dumps(usage))
