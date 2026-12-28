import math
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone

import pandas as pd
import requests

from models import AstrosResponse, ISSResponse

DB_NAME = "iss_data.db"
ISS_URL = "http://api.open-notify.org/iss-now.json"
ASTROS_URL = "http://api.open-notify.org/astros.json"
MIN_SPEED_GAP_SEC = 8  # Skip very short gaps to avoid integer-second speed spikes
MAX_SPEED_GAP_SEC = 300  # Exclude fetch gaps > 5 min to prevent chord distortion


def get_conn(db_path: str = DB_NAME) -> sqlite3.Connection:
    return sqlite3.connect(db_path)


def init_db(db_path: str = DB_NAME) -> None:
    with closing(get_conn(db_path)) as conn:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS positions (
                    timestamp INTEGER UNIQUE,
                    utc_time TEXT NOT NULL,
                    lat REAL NOT NULL,
                    lon REAL NOT NULL
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_positions_timestamp
                ON positions (timestamp)
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS crew (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    craft TEXT NOT NULL,
                    total_in_space INTEGER NOT NULL,
                    fetched_at TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS crew_history (
                    fetched_at TEXT NOT NULL,
                    craft TEXT NOT NULL,
                    crew_count INTEGER NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS etl_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    iss_latency_ms REAL,
                    crew_latency_ms REAL,
                    pos_inserted INTEGER,
                    error_msg TEXT
                )
            """)
            # Safe migration if loading an older iss_data.db without fetched_at
            cols = [row[1] for row in conn.execute("PRAGMA table_info(crew)").fetchall()]
            if "fetched_at" not in cols:
                conn.execute("ALTER TABLE crew ADD COLUMN fetched_at TEXT")


def _log_run(
    status: str,
    iss_latency_ms: float | None,
    crew_latency_ms: float | None,
    pos_inserted: int,
    error_msg: str | None = None,
    db_path: str = DB_NAME,
) -> None:
    run_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    with closing(get_conn(db_path)) as conn:
        with conn:
            conn.execute(
                """
                INSERT INTO etl_runs (run_at, status, iss_latency_ms, crew_latency_ms, pos_inserted, error_msg)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (run_at, status, iss_latency_ms, crew_latency_ms, pos_inserted, error_msg),
            )


def fetch_json(url: str, timeout: int = 10, retries: int = 2) -> tuple[dict, float]:
    """Fetch JSON with HTTP status checks, retries, and latency measurement (ms)."""
    last_err = None
    for attempt in range(retries + 1):
        t0 = time.perf_counter()
        try:
            resp = requests.get(url, timeout=timeout)
            resp.raise_for_status()
            payload = resp.json()
            latency_ms = round((time.perf_counter() - t0) * 1000, 1)
            return payload, latency_ms
        except (requests.RequestException, ValueError) as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(1.2)
    raise RuntimeError(f"Failed to fetch {url}: {last_err}")


def fetch_and_store(include_crew: bool = True, db_path: str = DB_NAME) -> dict:
    """Run one full ETL cycle: Extract -> Validate (Pydantic) -> Transform (Pandas) -> Load (SQLite)."""
    init_db(db_path)
    fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    iss_latency_ms = None
    crew_latency_ms = None
    pos_inserted = 0

    try:
        # 1. Extract & Validate ISS position
        iss_payload, iss_latency_ms = fetch_json(ISS_URL)
        iss = ISSResponse.model_validate(iss_payload)
        utc_time = pd.to_datetime(iss.timestamp, unit="s", utc=True).strftime("%Y-%m-%d %H:%M:%S")

        # Load position (deduplicated via UNIQUE timestamp)
        with closing(get_conn(db_path)) as conn:
            with conn:
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO positions (timestamp, utc_time, lat, lon)
                    VALUES (?, ?, ?, ?)
                    """,
                    (iss.timestamp, utc_time, iss.iss_position.latitude, iss.iss_position.longitude),
                )
                pos_inserted = 1 if cur.rowcount == 1 else 0

        # 2. Extract, Validate & Transform Crew Manifest
        crew_count = None
        if include_crew:
            crew_payload, crew_latency_ms = fetch_json(ASTROS_URL)
            crew = AstrosResponse.model_validate(crew_payload)

            if crew.people:
                df_crew = pd.DataFrame(
                    [
                        {
                            "name": p.name,
                            "craft": p.craft,
                            "total_in_space": crew.number,
                            "fetched_at": fetched_at,
                        }
                        for p in crew.people
                    ]
                ).drop_duplicates(subset=["name", "craft"])
                crew_count = len(df_crew)
                hist_df = (
                    df_crew.groupby("craft", as_index=False)
                    .size()
                    .rename(columns={"size": "crew_count"})
                )
                hist_df["fetched_at"] = fetched_at
            else:
                df_crew = pd.DataFrame(columns=["name", "craft", "total_in_space", "fetched_at"])
                crew_count = 0
                hist_df = pd.DataFrame(columns=["fetched_at", "craft", "crew_count"])

            with closing(get_conn(db_path)) as conn:
                with conn:
                    conn.execute("DELETE FROM crew")
                    if not df_crew.empty:
                        df_crew.to_sql("crew", conn, if_exists="append", index=False)
                    if not hist_df.empty:
                        hist_df[["fetched_at", "craft", "crew_count"]].to_sql(
                            "crew_history", conn, if_exists="append", index=False
                        )

        _log_run("success", iss_latency_ms, crew_latency_ms, pos_inserted, None, db_path)
        return {
            "pos_inserted": bool(pos_inserted),
            "utc_time": utc_time,
            "crew_count": crew_count,
            "iss_latency_ms": iss_latency_ms,
            "crew_latency_ms": crew_latency_ms,
        }
    except Exception as exc:
        _log_run("error", iss_latency_ms, crew_latency_ms, pos_inserted, str(exc)[:300], db_path)
        raise


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle orbital arc distance at average ISS altitude (~408 km)."""
    radius_km = 6779.0  # Earth mean radius (6371 km) + avg ISS altitude (~408 km)
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * radius_km * math.asin(math.sqrt(min(1.0, a)))


def add_antimeridian_breaks(df: pd.DataFrame) -> pd.DataFrame:
    """Insert None separator rows when longitude wraps across ±180° to prevent map streaks."""
    if df.empty or len(df) == 1:
        return df.copy()
    records = df.to_dict("records")
    out = [records[0]]
    for prev, curr in zip(records, records[1:]):
        if (
            prev.get("lon") is not None
            and curr.get("lon") is not None
            and abs(curr["lon"] - prev["lon"]) > 180.0
        ):
            out.append({k: None for k in curr})
        out.append(curr)
    return pd.DataFrame(out)


def _classify_lat_band(lat: float) -> str:
    abs_lat = abs(lat)
    if abs_lat < 20.0:
        return "Equatorial (<20°)"
    if abs_lat < 40.0:
        return "Mid-Lat (20–40°)"
    return "High-Lat (40–52°)"


def get_eda_data(db_path: str = DB_NAME) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load persisted tables and enrich positions with Pandas EDA features."""
    init_db(db_path)
    with closing(get_conn(db_path)) as conn:
        df = pd.read_sql("SELECT * FROM positions ORDER BY timestamp ASC", conn)
        crew_df = pd.read_sql("SELECT * FROM crew ORDER BY craft ASC, name ASC", conn)
        crew_hist_df = pd.read_sql("SELECT * FROM crew_history ORDER BY fetched_at ASC", conn)
        runs_df = pd.read_sql("SELECT * FROM etl_runs ORDER BY id DESC LIMIT 100", conn)

    if not df.empty:
        dts = [float("nan")]
        dists = [float("nan")]
        speeds = [float("nan")]
        for i in range(1, len(df)):
            dt = df.loc[i, "timestamp"] - df.loc[i - 1, "timestamp"]
            dist = haversine_km(
                df.loc[i - 1, "lat"], df.loc[i - 1, "lon"],
                df.loc[i, "lat"], df.loc[i, "lon"],
            )
            dts.append(dt)
            dists.append(round(dist, 2))
            if MIN_SPEED_GAP_SEC <= dt <= MAX_SPEED_GAP_SEC:
                speeds.append(round((dist / dt) * 3600.0, 1))
            else:
                speeds.append(float("nan"))

        df["dt_sec"] = pd.to_numeric(dts, errors="coerce")
        df["distance_km"] = pd.to_numeric(dists, errors="coerce")
        df["speed_kmh"] = pd.to_numeric(speeds, errors="coerce")
        df["speed_ma3"] = df["speed_kmh"].rolling(3, min_periods=1).mean().round(1)
        df["lat_hemi"] = df["lat"].apply(lambda x: "North" if x >= 0 else "South")
        df["lon_hemi"] = df["lon"].apply(lambda x: "East" if x >= 0 else "West")
        df["lat_band"] = df["lat"].apply(_classify_lat_band)

    return df, crew_df, crew_hist_df, runs_df


def clear_positions(db_path: str = DB_NAME) -> None:
    """Clear stored ISS track points (handy for fresh demo recordings)."""
    init_db(db_path)
    with closing(get_conn(db_path)) as conn:
        with conn:
            conn.execute("DELETE FROM positions")