"""SQLite database manager for persisting Aura wellness data.

Provides :class:`DatabaseManager` with methods for logging posture events,
water intake, breaks, and sessions, as well as querying summaries and
exporting data to CSV.  All public methods are thread-safe (each call
opens its own connection).
"""

from __future__ import annotations

import csv
import logging
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional

from aura.core.exceptions import DatabaseError

logger = logging.getLogger(__name__)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS posture_events (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp       TEXT    NOT NULL,
    event_type      TEXT    NOT NULL CHECK(event_type IN ('good', 'bad', 'calibration')),
    forward_angle   REAL,
    shoulder_tilt   REAL,
    duration_seconds REAL
);

CREATE TABLE IF NOT EXISTS water_log (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp       TEXT    NOT NULL,
    glasses         INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS break_log (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp       TEXT    NOT NULL,
    break_type      TEXT    NOT NULL CHECK(break_type IN ('short', 'long')),
    status          TEXT    NOT NULL CHECK(status IN ('taken', 'skipped', 'snoozed')),
    duration_seconds REAL
);

CREATE TABLE IF NOT EXISTS sessions (
    id                          INTEGER PRIMARY KEY AUTOINCREMENT,
    start_time                  TEXT    NOT NULL,
    end_time                    TEXT,
    total_good_posture_seconds  REAL    DEFAULT 0,
    total_bad_posture_seconds   REAL    DEFAULT 0,
    glasses_drunk               INTEGER DEFAULT 0,
    breaks_taken                INTEGER DEFAULT 0,
    breaks_skipped              INTEGER DEFAULT 0,
    wellness_score              REAL    DEFAULT 0
);

CREATE TABLE IF NOT EXISTS fatigue_events (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp       TEXT    NOT NULL,
    event_type      TEXT    NOT NULL,
    ear_value       REAL,
    perclos_value   REAL,
    duration_seconds REAL
);

CREATE TABLE IF NOT EXISTS achievements (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    key             TEXT    UNIQUE NOT NULL,
    title           TEXT    NOT NULL,
    description     TEXT    NOT NULL,
    unlocked_at     TEXT    NOT NULL,
    icon            TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS user_streaks (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    streak_type     TEXT    UNIQUE NOT NULL,
    current_streak  INTEGER NOT NULL DEFAULT 0,
    max_streak      INTEGER NOT NULL DEFAULT 0,
    last_date       TEXT
);

CREATE TABLE IF NOT EXISTS adaptive_logs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp       TEXT    NOT NULL,
    action_chosen   TEXT    NOT NULL,
    reward          REAL    DEFAULT 0,
    tone            TEXT,
    context         TEXT
);
"""


class DatabaseManager:
    """Thread-safe SQLite persistence layer.

    Parameters:
        db_path: Path to the SQLite database file.  Created automatically
            (along with parent directories) if it does not exist.
    """

    def __init__(self, db_path: str | Path) -> None:
        self._db_path = Path(db_path)
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._create_tables()
        logger.info("Database initialised at %s", self._db_path)

    # ------------------------------------------------------------------
    # Connection helper
    # ------------------------------------------------------------------

    @contextmanager
    def _connect(self) -> Generator[sqlite3.Connection, None, None]:
        """Yield a new SQLite connection with WAL mode and row-factory.

        The connection is committed and closed automatically on exit,
        or rolled back if an exception occurs.
        """
        conn: Optional[sqlite3.Connection] = None
        try:
            conn = sqlite3.connect(str(self._db_path), timeout=10)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA foreign_keys=ON")
            yield conn
            conn.commit()
        except sqlite3.Error as exc:
            if conn is not None:
                conn.rollback()
            logger.exception("Database error: %s", exc)
            raise DatabaseError(f"Database operation failed: {exc}") from exc
        finally:
            if conn is not None:
                conn.close()

    def _create_tables(self) -> None:
        """Create all application tables if they do not exist."""
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    # ------------------------------------------------------------------
    # Posture
    # ------------------------------------------------------------------

    def log_posture_event(
        self,
        event_type: str,
        forward_angle: Optional[float] = None,
        shoulder_tilt: Optional[float] = None,
        duration_seconds: Optional[float] = None,
    ) -> int:
        """Record a posture event.

        Args:
            event_type: One of ``'good'``, ``'bad'``, or ``'calibration'``.
            forward_angle: Head forward-lean angle in degrees.
            shoulder_tilt: Shoulder asymmetry angle in degrees.
            duration_seconds: Duration the posture was held.

        Returns:
            The row ``id`` of the inserted record.
        """
        ts = datetime.now().isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO posture_events "
                "(timestamp, event_type, forward_angle, shoulder_tilt, duration_seconds) "
                "VALUES (?, ?, ?, ?, ?)",
                (ts, event_type, forward_angle, shoulder_tilt, duration_seconds),
            )
            return cur.lastrowid  # type: ignore[return-value]

    def get_posture_events(self, target_date: Optional[date] = None) -> List[Dict[str, Any]]:
        """Return posture events for *target_date* (defaults to today).

        Args:
            target_date: The calendar date to query.

        Returns:
            A list of dicts with event fields.
        """
        if target_date is None:
            target_date = date.today()
        start = datetime(target_date.year, target_date.month, target_date.day, 0, 0, 0).isoformat()
        end = datetime(target_date.year, target_date.month, target_date.day, 23, 59, 59, 999999).isoformat()
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM posture_events WHERE timestamp BETWEEN ? AND ? ORDER BY timestamp",
                (start, end),
            ).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Water
    # ------------------------------------------------------------------

    def log_water(self, glasses: int = 1) -> int:
        """Log water consumption.

        Args:
            glasses: Number of glasses consumed (default ``1``).

        Returns:
            The row ``id`` of the inserted record.
        """
        ts = datetime.now().isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO water_log (timestamp, glasses) VALUES (?, ?)",
                (ts, glasses),
            )
            return cur.lastrowid  # type: ignore[return-value]

    def get_water_log(self, target_date: Optional[date] = None) -> List[Dict[str, Any]]:
        """Return water-log entries for *target_date* (defaults to today)."""
        if target_date is None:
            target_date = date.today()
        start = datetime(target_date.year, target_date.month, target_date.day, 0, 0, 0).isoformat()
        end = datetime(target_date.year, target_date.month, target_date.day, 23, 59, 59, 999999).isoformat()
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM water_log WHERE timestamp BETWEEN ? AND ? ORDER BY timestamp",
                (start, end),
            ).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Breaks
    # ------------------------------------------------------------------

    def log_break(
        self,
        break_type: str,
        status: str,
        duration_seconds: Optional[float] = None,
    ) -> int:
        """Record a break event.

        Args:
            break_type: ``'short'`` or ``'long'``.
            status: ``'taken'``, ``'skipped'``, or ``'snoozed'``.
            duration_seconds: Actual break duration in seconds.

        Returns:
            The row ``id`` of the inserted record.
        """
        ts = datetime.now().isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO break_log (timestamp, break_type, status, duration_seconds) "
                "VALUES (?, ?, ?, ?)",
                (ts, break_type, status, duration_seconds),
            )
            return cur.lastrowid  # type: ignore[return-value]

    def get_break_log(self, target_date: Optional[date] = None) -> List[Dict[str, Any]]:
        """Return break-log entries for *target_date* (defaults to today)."""
        if target_date is None:
            target_date = date.today()
        start = datetime(target_date.year, target_date.month, target_date.day, 0, 0, 0).isoformat()
        end = datetime(target_date.year, target_date.month, target_date.day, 23, 59, 59, 999999).isoformat()
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM break_log WHERE timestamp BETWEEN ? AND ? ORDER BY timestamp",
                (start, end),
            ).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Sessions
    # ------------------------------------------------------------------

    def start_session(self) -> int:
        """Create a new session row and return its ``id``."""
        ts = datetime.now().isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO sessions (start_time) VALUES (?)", (ts,)
            )
            session_id = cur.lastrowid
            logger.info("Session %s started at %s", session_id, ts)
            return session_id  # type: ignore[return-value]

    def end_session(self, session_id: int) -> None:
        """Finalise *session_id* by aggregating today's data.

        Populates ``end_time``, posture totals, hydration, breaks, and
        the computed wellness score.
        """
        ts = datetime.now().isoformat()
        today = date.today()
        summary = self.get_today_summary()
        score = self.compute_wellness_score(today)

        with self._connect() as conn:
            conn.execute(
                "UPDATE sessions SET "
                "end_time = ?, total_good_posture_seconds = ?, "
                "total_bad_posture_seconds = ?, glasses_drunk = ?, "
                "breaks_taken = ?, breaks_skipped = ?, wellness_score = ? "
                "WHERE id = ?",
                (
                    ts,
                    summary.get("good_posture_seconds", 0.0),
                    summary.get("bad_posture_seconds", 0.0),
                    summary.get("glasses_drunk", 0),
                    summary.get("breaks_taken", 0),
                    summary.get("breaks_skipped", 0),
                    score,
                    session_id,
                ),
            )
        logger.info("Session %s ended — wellness score: %.1f", session_id, score)

    # ------------------------------------------------------------------
    # Summaries
    # ------------------------------------------------------------------

    def get_today_summary(self) -> Dict[str, Any]:
        """Return an aggregated summary of today's wellness data.

        Returns:
            Dictionary with keys: ``good_posture_seconds``,
            ``bad_posture_seconds``, ``glasses_drunk``, ``breaks_taken``,
            ``breaks_skipped``, ``breaks_snoozed``, ``wellness_score``.
        """
        today = date.today()
        start = datetime(today.year, today.month, today.day, 0, 0, 0).isoformat()
        end = datetime(today.year, today.month, today.day, 23, 59, 59, 999999).isoformat()

        with self._connect() as conn:
            # Posture
            row = conn.execute(
                "SELECT "
                "COALESCE(SUM(CASE WHEN event_type='good' THEN duration_seconds ELSE 0 END), 0) AS good, "
                "COALESCE(SUM(CASE WHEN event_type='bad' THEN duration_seconds ELSE 0 END), 0) AS bad "
                "FROM posture_events WHERE timestamp BETWEEN ? AND ?",
                (start, end),
            ).fetchone()
            good_sec = float(row["good"])
            bad_sec = float(row["bad"])

            # Water
            row = conn.execute(
                "SELECT COALESCE(SUM(glasses), 0) AS total "
                "FROM water_log WHERE timestamp BETWEEN ? AND ?",
                (start, end),
            ).fetchone()
            glasses = int(row["total"])

            # Breaks
            row = conn.execute(
                "SELECT "
                "COALESCE(SUM(CASE WHEN status='taken' THEN 1 ELSE 0 END), 0) AS taken, "
                "COALESCE(SUM(CASE WHEN status='skipped' THEN 1 ELSE 0 END), 0) AS skipped, "
                "COALESCE(SUM(CASE WHEN status='snoozed' THEN 1 ELSE 0 END), 0) AS snoozed "
                "FROM break_log WHERE timestamp BETWEEN ? AND ?",
                (start, end),
            ).fetchone()
            taken = int(row["taken"])
            skipped = int(row["skipped"])
            snoozed = int(row["snoozed"])

        return {
            "good_posture_seconds": good_sec,
            "bad_posture_seconds": bad_sec,
            "glasses_drunk": glasses,
            "breaks_taken": taken,
            "breaks_skipped": skipped,
            "breaks_snoozed": snoozed,
            "wellness_score": self.compute_wellness_score(today),
        }

    def get_weekly_summary(self) -> List[Dict[str, Any]]:
        """Return a per-day summary for the last 7 days (most recent first).

        Returns:
            List of dictionaries, each with ``date`` plus the same keys
            as :meth:`get_today_summary`.
        """
        result: List[Dict[str, Any]] = []
        today = date.today()
        for offset in range(7):
            d = today - timedelta(days=offset)
            start = datetime(d.year, d.month, d.day, 0, 0, 0).isoformat()
            end = datetime(d.year, d.month, d.day, 23, 59, 59, 999999).isoformat()

            with self._connect() as conn:
                pr = conn.execute(
                    "SELECT "
                    "COALESCE(SUM(CASE WHEN event_type='good' THEN duration_seconds ELSE 0 END), 0) AS good, "
                    "COALESCE(SUM(CASE WHEN event_type='bad' THEN duration_seconds ELSE 0 END), 0) AS bad "
                    "FROM posture_events WHERE timestamp BETWEEN ? AND ?",
                    (start, end),
                ).fetchone()

                wr = conn.execute(
                    "SELECT COALESCE(SUM(glasses), 0) AS total "
                    "FROM water_log WHERE timestamp BETWEEN ? AND ?",
                    (start, end),
                ).fetchone()

                br = conn.execute(
                    "SELECT "
                    "COALESCE(SUM(CASE WHEN status='taken' THEN 1 ELSE 0 END), 0) AS taken, "
                    "COALESCE(SUM(CASE WHEN status='skipped' THEN 1 ELSE 0 END), 0) AS skipped "
                    "FROM break_log WHERE timestamp BETWEEN ? AND ?",
                    (start, end),
                ).fetchone()

            result.append({
                "date": d.isoformat(),
                "good_posture_seconds": float(pr["good"]),
                "bad_posture_seconds": float(pr["bad"]),
                "glasses_drunk": int(wr["total"]),
                "breaks_taken": int(br["taken"]),
                "breaks_skipped": int(br["skipped"]),
                "wellness_score": self.compute_wellness_score(d),
            })
        return result

    # ------------------------------------------------------------------
    # Wellness score
    # ------------------------------------------------------------------

    def compute_wellness_score(self, target_date: Optional[date] = None) -> float:
        """Compute a 0–100 wellness score for *target_date*.

        Formula::

            score = (good_posture_ratio × 40)
                  + (hydration_ratio     × 30)
                  + (breaks_taken_ratio  × 30)

        Each ratio is clamped to [0, 1] before scaling.

        Args:
            target_date: Defaults to today.

        Returns:
            Wellness score between 0.0 and 100.0.
        """
        if target_date is None:
            target_date = date.today()

        start = datetime(target_date.year, target_date.month, target_date.day, 0, 0, 0).isoformat()
        end = datetime(target_date.year, target_date.month, target_date.day, 23, 59, 59, 999999).isoformat()

        with self._connect() as conn:
            # Posture ratio
            pr = conn.execute(
                "SELECT "
                "COALESCE(SUM(CASE WHEN event_type='good' THEN duration_seconds ELSE 0 END), 0) AS good, "
                "COALESCE(SUM(CASE WHEN event_type='bad' THEN duration_seconds ELSE 0 END), 0) AS bad "
                "FROM posture_events WHERE timestamp BETWEEN ? AND ?",
                (start, end),
            ).fetchone()
            good = float(pr["good"])
            bad = float(pr["bad"])
            total_posture = good + bad
            posture_ratio = (good / total_posture) if total_posture > 0 else 0.0

            # Hydration ratio (against daily goal of 8 by default)
            wr = conn.execute(
                "SELECT COALESCE(SUM(glasses), 0) AS total "
                "FROM water_log WHERE timestamp BETWEEN ? AND ?",
                (start, end),
            ).fetchone()
            glasses = int(wr["total"])
            # We use 8 as the default goal; in real use the config value is preferred.
            hydration_goal = 8
            hydration_ratio = min(glasses / hydration_goal, 1.0) if hydration_goal > 0 else 0.0

            # Breaks ratio
            br = conn.execute(
                "SELECT "
                "COALESCE(SUM(CASE WHEN status='taken' THEN 1 ELSE 0 END), 0) AS taken, "
                "COUNT(*) AS total "
                "FROM break_log WHERE timestamp BETWEEN ? AND ?",
                (start, end),
            ).fetchone()
            breaks_taken = int(br["taken"])
            breaks_total = int(br["total"])
            breaks_ratio = (breaks_taken / breaks_total) if breaks_total > 0 else 0.0

        posture_ratio = max(0.0, min(posture_ratio, 1.0))
        hydration_ratio = max(0.0, min(hydration_ratio, 1.0))
        breaks_ratio = max(0.0, min(breaks_ratio, 1.0))

        score = (posture_ratio * 40) + (hydration_ratio * 30) + (breaks_ratio * 30)
        return round(max(0.0, min(score, 100.0)), 1)

    def get_wellness_breakdown(self, target_date: Optional[date] = None) -> Dict[str, Any]:
        """Return explainable subscore breakdown for wellness score calculation."""
        if target_date is None:
            target_date = date.today()
        start = datetime.combine(target_date, datetime.min.time()).isoformat()
        end = datetime.combine(target_date, datetime.max.time()).isoformat()

        with self._connect() as conn:
            pe = conn.execute(
                "SELECT "
                "COALESCE(SUM(CASE WHEN event_type='good' THEN duration_seconds ELSE 0 END), 0) AS good_sec, "
                "COALESCE(SUM(CASE WHEN event_type='bad' THEN duration_seconds ELSE 0 END), 0) AS bad_sec "
                "FROM posture_events WHERE timestamp BETWEEN ? AND ?",
                (start, end),
            ).fetchone()
            good_sec = float(pe["good_sec"])
            bad_sec = float(pe["bad_sec"])
            total_sec = good_sec + bad_sec
            posture_ratio = (good_sec / total_sec) if total_sec > 0 else 0.0

            wl = conn.execute(
                "SELECT COALESCE(SUM(glasses), 0) AS total FROM water_log WHERE timestamp BETWEEN ? AND ?",
                (start, end),
            ).fetchone()
            glasses = int(wl["total"])
            hydration_ratio = min(glasses / 8.0, 1.0)

            br = conn.execute(
                "SELECT "
                "COALESCE(SUM(CASE WHEN status='taken' THEN 1 ELSE 0 END), 0) AS taken, "
                "COUNT(*) AS total "
                "FROM break_log WHERE timestamp BETWEEN ? AND ?",
                (start, end),
            ).fetchone()
            breaks_taken = int(br["taken"])
            breaks_total = int(br["total"])
            breaks_ratio = (breaks_taken / breaks_total) if breaks_total > 0 else 0.0

        posture_pts = round(posture_ratio * 40, 1)
        hydration_pts = round(hydration_ratio * 30, 1)
        breaks_pts = round(breaks_ratio * 30, 1)
        total_pts = round(posture_pts + hydration_pts + breaks_pts, 1)

        return {
            "date": target_date.isoformat(),
            "total_score": total_pts,
            "formula": "Wellness Score (0-100) = Posture (40%) + Hydration (30%) + Breaks (30%)",
            "posture": {"points": posture_pts, "max": 40, "ratio": round(posture_ratio, 2), "good_seconds": good_sec, "bad_seconds": bad_sec},
            "hydration": {"points": hydration_pts, "max": 30, "ratio": round(hydration_ratio, 2), "glasses": glasses, "goal": 8},
            "breaks": {"points": breaks_pts, "max": 30, "ratio": round(breaks_ratio, 2), "taken": breaks_taken, "total": breaks_total},
        }

    # ------------------------------------------------------------------
    # Fatigue, Gamification & Adaptive Persistence
    # ------------------------------------------------------------------

    def log_fatigue_event(self, event_type: str, ear_value: float, perclos_value: float, duration_seconds: float = 0.0) -> int:
        """Record an eye-strain or drowsiness event."""
        now = datetime.now().isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO fatigue_events (timestamp, event_type, ear_value, perclos_value, duration_seconds) "
                "VALUES (?, ?, ?, ?, ?)",
                (now, event_type, ear_value, perclos_value, duration_seconds),
            )
            return cur.lastrowid

    def unlock_achievement(self, key: str, title: str, description: str, icon: str = "trophy") -> bool:
        """Unlock an achievement if not already earned. Returns True if newly unlocked."""
        now = datetime.now().isoformat()
        with self._connect() as conn:
            existing = conn.execute("SELECT id FROM achievements WHERE key = ?", (key,)).fetchone()
            if existing:
                return False
            conn.execute(
                "INSERT INTO achievements (key, title, description, unlocked_at, icon) VALUES (?, ?, ?, ?, ?)",
                (key, title, description, now, icon),
            )
            return True

    def get_achievements(self) -> List[Dict[str, Any]]:
        """Return all unlocked achievements."""
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM achievements ORDER BY unlocked_at DESC").fetchall()
            return [dict(r) for r in rows]

    def update_streak(self, streak_type: str, target_date: Optional[date] = None) -> int:
        """Increment daily streak for streak_type. Returns current streak count."""
        if target_date is None:
            target_date = date.today()
        today_str = target_date.isoformat()
        yesterday_str = (target_date - timedelta(days=1)).isoformat()

        with self._connect() as conn:
            row = conn.execute("SELECT * FROM user_streaks WHERE streak_type = ?", (streak_type,)).fetchone()
            if not row:
                conn.execute(
                    "INSERT INTO user_streaks (streak_type, current_streak, max_streak, last_date) "
                    "VALUES (?, 1, 1, ?)",
                    (streak_type, today_str),
                )
                return 1

            last_date = row["last_date"]
            current = int(row["current_streak"])
            max_s = int(row["max_streak"])

            if last_date == today_str:
                return current
            elif last_date == yesterday_str:
                current += 1
                max_s = max(max_s, current)
            else:
                current = 1

            conn.execute(
                "UPDATE user_streaks SET current_streak = ?, max_streak = ?, last_date = ? WHERE streak_type = ?",
                (current, max_s, today_str, streak_type),
            )
            return current

    def get_streak(self, streak_type: str) -> Dict[str, Any]:
        """Return streak info for streak_type."""
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM user_streaks WHERE streak_type = ?", (streak_type,)).fetchone()
            if row:
                return dict(row)
            return {"streak_type": streak_type, "current_streak": 0, "max_streak": 0, "last_date": None}

    def log_adaptive(self, action_chosen: str, reward: float = 0.0, tone: str = "gentle", context: str = "") -> None:
        """Log bandit action and observed reward for adaptive reminder tuning."""
        now = datetime.now().isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO adaptive_logs (timestamp, action_chosen, reward, tone, context) "
                "VALUES (?, ?, ?, ?, ?)",
                (now, action_chosen, reward, tone, context),
            )

    def purge_all_user_data(self) -> None:
        """Privacy constraint: permanently delete all recorded user data."""
        with self._connect() as conn:
            conn.execute("DELETE FROM posture_events")
            conn.execute("DELETE FROM water_log")
            conn.execute("DELETE FROM break_log")
            conn.execute("DELETE FROM sessions")
            conn.execute("DELETE FROM fatigue_events")
            conn.execute("DELETE FROM achievements")
            conn.execute("DELETE FROM user_streaks")
            conn.execute("DELETE FROM adaptive_logs")
            logger.info("All user data purged successfully.")

    # ------------------------------------------------------------------
    # CSV Export
    # ------------------------------------------------------------------

    def export_csv(self, table: str, filepath: str | Path) -> int:
        """Export all rows from *table* to a CSV file.

        Args:
            table: Table name (``posture_events``, ``water_log``,
                ``break_log``, or ``sessions``).
            filepath: Destination path for the CSV file.

        Returns:
            Number of rows exported.

        Raises:
            DatabaseError: If the table name is invalid.
        """
        allowed = {"posture_events", "water_log", "break_log", "sessions"}
        if table not in allowed:
            raise DatabaseError(
                f"Cannot export unknown table {table!r}. "
                f"Allowed: {', '.join(sorted(allowed))}"
            )

        with self._connect() as conn:
            rows = conn.execute(f"SELECT * FROM {table}").fetchall()  # noqa: S608
            if not rows:
                logger.warning("No data to export from %s.", table)
                return 0
            headers = rows[0].keys()

        out_path = Path(filepath)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(headers)
            for row in rows:
                writer.writerow(tuple(row))

        logger.info("Exported %d rows from %s to %s", len(rows), table, filepath)
        return len(rows)
