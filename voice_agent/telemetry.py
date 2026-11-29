import json
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from voice_agent.config import METRICS_LOG_PATH, TRACES_LOG_PATH


def log_metrics(record: Dict[str, Any]) -> None:
    payload = {"timestamp": datetime.now(timezone.utc).isoformat(), **record}
    with open(METRICS_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")


def log_trace(record: Dict[str, Any]) -> None:
    payload = {"timestamp": datetime.now(timezone.utc).isoformat(), **record}
    with open(TRACES_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")


def summarize_latencies(values: List[float]) -> Dict[str, Optional[float]]:
    if not values:
        return {"count": 0, "p50": None, "p90": None, "p95": None, "mean": None, "min": None, "max": None}
    s = sorted(values)
    n = len(s)

    def pct(p: float) -> float:
        idx = min(n - 1, max(0, int(round((p / 100.0) * (n - 1)))))
        return round(s[idx], 3)

    return {
        "count": n,
        "p50": pct(50),
        "p90": pct(90),
        "p95": pct(95),
        "mean": round(sum(s) / n, 3),
        "min": round(s[0], 3),
        "max": round(s[-1], 3),
    }


class TurnTracker:
    """Correlates T0-T14 monotonic timestamps per conversational turn."""

    def __init__(self, session_id: str) -> None:
        self.session_id = session_id
        self.turn_id: Optional[str] = None
        self.generation_id: int = 0
        self.marks: Dict[str, float] = {}

    def start_turn(self, turn_id: str) -> None:
        self.turn_id = turn_id
        self.generation_id += 1
        self.marks = {"T_vad_start": time.perf_counter()}

    def mark(self, name: str) -> float:
        now = time.perf_counter()
        self.marks[name] = now
        return now

    def elapsed(self, start_key: str, end_key: str) -> Optional[float]:
        if start_key in self.marks and end_key in self.marks:
            return round(self.marks[end_key] - self.marks[start_key], 3)
        return None

