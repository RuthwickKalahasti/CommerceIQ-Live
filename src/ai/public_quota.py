"""Global single-instance budget; counts every provider HTTP attempt, including retries."""
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
import os

class QuotaExceeded(RuntimeError):
    pass

def reserve_attempt(path=None, now=None):
    if os.getenv("COMMERCEIQ_PUBLIC") != "1":
        return
    path = Path(path or Path(__file__).resolve().parents[2] / "logs/public_quota.sqlite")
    path.parent.mkdir(parents=True, exist_ok=True)
    now = time.time() if now is None else now
    day = datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d")
    # Hard ceilings: not configurable upward through public requests.
    with sqlite3.connect(path, timeout=5) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS attempts (ts REAL NOT NULL, day TEXT NOT NULL)")
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("DELETE FROM attempts WHERE ts < ?", (now - 172800,))
        minute = conn.execute("SELECT count(*) FROM attempts WHERE ts > ?", (now-60,)).fetchone()[0]
        daily = conn.execute("SELECT count(*) FROM attempts WHERE day = ?", (day,)).fetchone()[0]
        if minute >= 4 or daily >= 30:
            raise QuotaExceeded("Public AI request budget reached. Please try again later.")
        conn.execute("INSERT INTO attempts VALUES (?, ?)", (now, day))
