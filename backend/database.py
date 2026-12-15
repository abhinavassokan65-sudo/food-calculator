"""SQLite backend for persisting user profiles, meal logs, and daily progress check-ins."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "healthlens.db"


def resolve_db_path(db_path: str | Path | None = None) -> Path:
    """Resolve the SQLite database path from argument, environment, or project default."""
    if db_path is not None:
        return Path(db_path)
    env_path = os.environ.get("HEALTHLENS_DB_PATH")
    if env_path:
        return Path(env_path)
    return DEFAULT_DB_PATH


@contextmanager
def get_connection(db_path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    """Open a configured SQLite connection and ensure parent directories exist."""
    path = resolve_db_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def normalize_user_key(name: str) -> str:
    """Normalize a workspace/profile handle into a stable lookup key."""
    cleaned = "".join(ch.lower() if ch.isalnum() or ch in ("-", "_") else "-" for ch in name.strip())
    cleaned = "-".join(part for part in cleaned.split("-") if part)
    return cleaned or "default"


def init_db(db_path: str | Path | None = None) -> None:
    """Create database tables and indexes if they do not exist."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS profiles (
                user_key TEXT PRIMARY KEY,
                display_name TEXT NOT NULL,
                height_cm REAL NOT NULL,
                weight_kg REAL NOT NULL,
                age INTEGER NOT NULL DEFAULT 28,
                sex TEXT NOT NULL DEFAULT 'neutral',
                activity REAL NOT NULL DEFAULT 1.55,
                unit_system TEXT NOT NULL DEFAULT 'metric',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS meal_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_key TEXT NOT NULL,
                log_date TEXT NOT NULL,
                logged_time TEXT NOT NULL,
                meal_type TEXT NOT NULL DEFAULT 'Meal',
                title TEXT NOT NULL,
                summary_note TEXT NOT NULL DEFAULT '',
                calories_kcal REAL NOT NULL DEFAULT 0,
                carbs_g REAL NOT NULL DEFAULT 0,
                protein_g REAL NOT NULL DEFAULT 0,
                fat_g REAL NOT NULL DEFAULT 0,
                vitamin_richness_pct REAL NOT NULL DEFAULT 0,
                items_json TEXT NOT NULL DEFAULT '[]',
                vitamins_json TEXT NOT NULL DEFAULT '[]',
                source TEXT NOT NULL DEFAULT 'ai_scan',
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_meal_logs_user_date
                ON meal_logs (user_key, log_date DESC, id DESC);

            CREATE TABLE IF NOT EXISTS daily_checkins (
                user_key TEXT NOT NULL,
                log_date TEXT NOT NULL,
                weight_kg REAL,
                water_ml INTEGER NOT NULL DEFAULT 0,
                steps INTEGER NOT NULL DEFAULT 0,
                mood TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL,
                PRIMARY KEY (user_key, log_date)
            );
            """
        )


def list_profiles(db_path: str | Path | None = None) -> list[dict[str, Any]]:
    """Return all saved user profiles ordered by most recently updated."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM profiles ORDER BY updated_at DESC, display_name ASC"
        ).fetchall()
    return [dict(row) for row in rows]


def get_profile(user_key: str, db_path: str | Path | None = None) -> dict[str, Any] | None:
    """Fetch a single profile by normalized user_key."""
    key = normalize_user_key(user_key)
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM profiles WHERE user_key = ?", (key,)).fetchone()
    return dict(row) if row else None


def upsert_profile(
    user_key: str,
    display_name: str,
    height_cm: float,
    weight_kg: float,
    age: int = 28,
    sex: str = "neutral",
    activity: float = 1.55,
    unit_system: str = "metric",
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    """Create or update a user's body profile."""
    key = normalize_user_key(user_key)
    now = _utc_now_iso()
    clean_name = display_name.strip() or key
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO profiles (
                user_key, display_name, height_cm, weight_kg, age, sex, activity, unit_system, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_key) DO UPDATE SET
                display_name = excluded.display_name,
                height_cm = excluded.height_cm,
                weight_kg = excluded.weight_kg,
                age = excluded.age,
                sex = excluded.sex,
                activity = excluded.activity,
                unit_system = excluded.unit_system,
                updated_at = excluded.updated_at
            """,
            (key, clean_name, float(height_cm), float(weight_kg), int(age), sex, float(activity), unit_system, now, now),
        )
        row = conn.execute("SELECT * FROM profiles WHERE user_key = ?", (key,)).fetchone()
    return dict(row)


def add_meal_log(
    user_key: str,
    log_date: str,
    logged_time: str,
    title: str,
    calories_kcal: float,
    carbs_g: float,
    protein_g: float,
    fat_g: float,
    meal_type: str = "Meal",
    summary_note: str = "",
    vitamin_richness_pct: float = 0.0,
    items: list[dict[str, Any]] | None = None,
    vitamins: list[dict[str, Any]] | None = None,
    source: str = "ai_scan",
    db_path: str | Path | None = None,
) -> int:
    """Insert a meal entry for the given user and date, returning its row ID."""
    key = normalize_user_key(user_key)
    now = _utc_now_iso()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO meal_logs (
                user_key, log_date, logged_time, meal_type, title, summary_note,
                calories_kcal, carbs_g, protein_g, fat_g, vitamin_richness_pct,
                items_json, vitamins_json, source, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                key,
                log_date,
                logged_time,
                meal_type,
                title.strip(),
                summary_note.strip(),
                float(calories_kcal),
                float(carbs_g),
                float(protein_g),
                float(fat_g),
                float(vitamin_richness_pct),
                json.dumps(items or []),
                json.dumps(vitamins or []),
                source,
                now,
            ),
        )
        return int(cur.lastrowid)


def get_meals_for_date(
    user_key: str,
    log_date: str,
    db_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    """Return all meals logged by a user on a specific ISO date."""
    key = normalize_user_key(user_key)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM meal_logs
            WHERE user_key = ? AND log_date = ?
            ORDER BY id DESC
            """,
            (key, log_date),
        ).fetchall()

    meals: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        item["items"] = json.loads(item.pop("items_json", "[]"))
        item["vitamins"] = json.loads(item.pop("vitamins_json", "[]"))
        meals.append(item)
    return meals


def delete_meal_log(meal_id: int, user_key: str, db_path: str | Path | None = None) -> bool:
    """Delete a single meal log entry owned by user_key."""
    key = normalize_user_key(user_key)
    with get_connection(db_path) as conn:
        cur = conn.execute(
            "DELETE FROM meal_logs WHERE id = ? AND user_key = ?",
            (int(meal_id), key),
        )
        return cur.rowcount > 0


def clear_meals_for_date(user_key: str, log_date: str, db_path: str | Path | None = None) -> int:
    """Delete all meal entries for a user on a specific date."""
    key = normalize_user_key(user_key)
    with get_connection(db_path) as conn:
        cur = conn.execute(
            "DELETE FROM meal_logs WHERE user_key = ? AND log_date = ?",
            (key, log_date),
        )
        return int(cur.rowcount)


def upsert_daily_checkin(
    user_key: str,
    log_date: str,
    weight_kg: float | None = None,
    water_ml: int = 0,
    steps: int = 0,
    mood: str = "",
    notes: str = "",
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    """Save or update a user's daily wellness check-in (weight, water, steps, mood, notes)."""
    key = normalize_user_key(user_key)
    now = _utc_now_iso()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO daily_checkins (
                user_key, log_date, weight_kg, water_ml, steps, mood, notes, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_key, log_date) DO UPDATE SET
                weight_kg = excluded.weight_kg,
                water_ml = excluded.water_ml,
                steps = excluded.steps,
                mood = excluded.mood,
                notes = excluded.notes,
                updated_at = excluded.updated_at
            """,
            (key, log_date, weight_kg, int(water_ml), int(steps), mood.strip(), notes.strip(), now),
        )
        row = conn.execute(
            "SELECT * FROM daily_checkins WHERE user_key = ? AND log_date = ?",
            (key, log_date),
        ).fetchone()
    return dict(row)


def get_daily_checkin(
    user_key: str,
    log_date: str,
    db_path: str | Path | None = None,
) -> dict[str, Any] | None:
    """Fetch a user's daily check-in for a specific date."""
    key = normalize_user_key(user_key)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM daily_checkins WHERE user_key = ? AND log_date = ?",
            (key, log_date),
        ).fetchone()
    return dict(row) if row else None


def get_daily_progress_history(
    user_key: str,
    days: int | None = 30,
    reference_date: str | None = None,
    db_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    """Aggregate daily meal totals and check-in metrics sorted chronologically."""
    key = normalize_user_key(user_key)
    min_date_filter = ""
    params_meals: list[Any] = [key]
    params_checkins: list[Any] = [key]

    if days is not None:
        end_dt = date.fromisoformat(reference_date) if reference_date else date.today()
        start_dt = end_dt - timedelta(days=max(0, days - 1))
        min_date_filter = " AND log_date >= ?"
        params_meals.append(start_dt.isoformat())
        params_checkins.append(start_dt.isoformat())

    with get_connection(db_path) as conn:
        meal_rows = conn.execute(
            f"""
            SELECT
                log_date,
                COUNT(*) AS meal_count,
                COALESCE(SUM(calories_kcal), 0) AS calories_kcal,
                COALESCE(SUM(carbs_g), 0) AS carbs_g,
                COALESCE(SUM(protein_g), 0) AS protein_g,
                COALESCE(SUM(fat_g), 0) AS fat_g,
                COALESCE(AVG(vitamin_richness_pct), 0) AS avg_vitamin_richness_pct
            FROM meal_logs
            WHERE user_key = ? {min_date_filter}
            GROUP BY log_date
            """,
            params_meals,
        ).fetchall()

        checkin_rows = conn.execute(
            f"""
            SELECT log_date, weight_kg, water_ml, steps, mood, notes
            FROM daily_checkins
            WHERE user_key = ? {min_date_filter}
            """,
            params_checkins,
        ).fetchall()

    by_date: dict[str, dict[str, Any]] = {}
    for r in meal_rows:
        d = r["log_date"]
        by_date[d] = {
            "log_date": d,
            "meal_count": int(r["meal_count"]),
            "calories_kcal": round(float(r["calories_kcal"]), 1),
            "carbs_g": round(float(r["carbs_g"]), 1),
            "protein_g": round(float(r["protein_g"]), 1),
            "fat_g": round(float(r["fat_g"]), 1),
            "avg_vitamin_richness_pct": round(float(r["avg_vitamin_richness_pct"]), 1),
            "weight_kg": None,
            "water_ml": 0,
            "steps": 0,
            "mood": "",
            "notes": "",
        }

    for c in checkin_rows:
        d = c["log_date"]
        entry = by_date.setdefault(
            d,
            {
                "log_date": d,
                "meal_count": 0,
                "calories_kcal": 0.0,
                "carbs_g": 0.0,
                "protein_g": 0.0,
                "fat_g": 0.0,
                "avg_vitamin_richness_pct": 0.0,
                "weight_kg": None,
                "water_ml": 0,
                "steps": 0,
                "mood": "",
                "notes": "",
            },
        )
        entry["weight_kg"] = c["weight_kg"]
        entry["water_ml"] = int(c["water_ml"] or 0)
        entry["steps"] = int(c["steps"] or 0)
        entry["mood"] = c["mood"] or ""
        entry["notes"] = c["notes"] or ""

    return [by_date[d] for d in sorted(by_date.keys())]


def get_streak_days(
    user_key: str,
    today_iso: str | None = None,
    db_path: str | Path | None = None,
) -> int:
    """Count consecutive days with recorded meals or check-ins ending today or yesterday."""
    history = get_daily_progress_history(user_key, days=None, db_path=db_path)
    active_dates = {
        row["log_date"]
        for row in history
        if row["meal_count"] > 0 or row["water_ml"] > 0 or row["steps"] > 0 or row["weight_kg"] is not None
    }
    if not active_dates:
        return 0

    cursor = date.fromisoformat(today_iso) if today_iso else date.today()
    if cursor.isoformat() not in active_dates:
        yesterday = cursor - timedelta(days=1)
        if yesterday.isoformat() not in active_dates:
            return 0
        cursor = yesterday

    streak = 0
    while cursor.isoformat() in active_dates:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def export_user_data(user_key: str, db_path: str | Path | None = None) -> dict[str, Any]:
    """Export profile, meal logs, and daily check-ins for backup or migration."""
    key = normalize_user_key(user_key)
    profile = get_profile(key, db_path=db_path)
    with get_connection(db_path) as conn:
        meals = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM meal_logs WHERE user_key = ? ORDER BY log_date ASC, id ASC",
                (key,),
            ).fetchall()
        ]
        checkins = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM daily_checkins WHERE user_key = ? ORDER BY log_date ASC",
                (key,),
            ).fetchall()
        ]

    for m in meals:
        m["items"] = json.loads(m.pop("items_json", "[]"))
        m["vitamins"] = json.loads(m.pop("vitamins_json", "[]"))

    return {
        "schema_version": 1,
        "exported_at": _utc_now_iso(),
        "user_key": key,
        "profile": profile,
        "meal_logs": meals,
        "daily_checkins": checkins,
    }


def import_user_data(
    user_key: str,
    payload: dict[str, Any],
    db_path: str | Path | None = None,
) -> dict[str, int]:
    """Restore a JSON backup into the given user_key without overwriting newer unrelated profiles."""
    key = normalize_user_key(user_key)
    counts = {"meals_imported": 0, "checkins_imported": 0, "profile_restored": 0}

    profile = payload.get("profile")
    if isinstance(profile, dict) and "height_cm" in profile and "weight_kg" in profile:
        upsert_profile(
            user_key=key,
            display_name=profile.get("display_name") or key,
            height_cm=float(profile["height_cm"]),
            weight_kg=float(profile["weight_kg"]),
            age=int(profile.get("age", 28)),
            sex=str(profile.get("sex", "neutral")),
            activity=float(profile.get("activity", 1.55)),
            unit_system=str(profile.get("unit_system", "metric")),
            db_path=db_path,
        )
        counts["profile_restored"] = 1

    existing_meals = {
        (m["log_date"], m["logged_time"], m["title"], round(float(m["calories_kcal"]), 1))
        for m in _fetch_all_meals_raw(key, db_path=db_path)
    }

    for meal in payload.get("meal_logs", []):
        sig = (
            str(meal.get("log_date", "")),
            str(meal.get("logged_time", "12:00")),
            str(meal.get("title", "")).strip(),
            round(float(meal.get("calories_kcal", 0)), 1),
        )
        if not sig[0] or not sig[2] or sig in existing_meals:
            continue
        add_meal_log(
            user_key=key,
            log_date=sig[0],
            logged_time=sig[1],
            title=sig[2],
            calories_kcal=float(meal.get("calories_kcal", 0)),
            carbs_g=float(meal.get("carbs_g", 0)),
            protein_g=float(meal.get("protein_g", 0)),
            fat_g=float(meal.get("fat_g", 0)),
            meal_type=str(meal.get("meal_type", "Meal")),
            summary_note=str(meal.get("summary_note", "")),
            vitamin_richness_pct=float(meal.get("vitamin_richness_pct", 0)),
            items=meal.get("items", []),
            vitamins=meal.get("vitamins", []),
            source=str(meal.get("source", "backup")),
            db_path=db_path,
        )
        existing_meals.add(sig)
        counts["meals_imported"] += 1

    for checkin in payload.get("daily_checkins", []):
        log_date = checkin.get("log_date")
        if not log_date:
            continue
        upsert_daily_checkin(
            user_key=key,
            log_date=str(log_date),
            weight_kg=checkin.get("weight_kg"),
            water_ml=int(checkin.get("water_ml", 0) or 0),
            steps=int(checkin.get("steps", 0) or 0),
            mood=str(checkin.get("mood", "")),
            notes=str(checkin.get("notes", "")),
            db_path=db_path,
        )
        counts["checkins_imported"] += 1

    return counts


def _fetch_all_meals_raw(user_key: str, db_path: str | Path | None = None) -> list[dict[str, Any]]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT log_date, logged_time, title, calories_kcal FROM meal_logs WHERE user_key = ?",
            (user_key,),
        ).fetchall()
    return [dict(r) for r in rows]
