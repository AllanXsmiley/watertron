import sqlite3
from pathlib import Path

DB_PATH = Path("watertron.db")


def get_connection(db_path: Path | str | None = None) -> sqlite3.Connection:
    target = Path(DB_PATH if db_path is None else db_path)
    if target.parent != Path("."):
        target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path | str | None = None) -> None:
    with get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS telemetry_events (
                event_key TEXT PRIMARY KEY,
                device_id TEXT NOT NULL,
                profile TEXT NOT NULL,
                source_type TEXT NOT NULL,
                recorded_at TEXT NOT NULL,
                liters_delta REAL NOT NULL,
                flow_lpm REAL,
                event_id TEXT
            )
            """
        )
        conn.commit()


def record_telemetry_if_new(
    *,
    event_key: str,
    device_id: str,
    profile: str,
    source_type: str,
    recorded_at_iso: str,
    liters_delta: float,
    flow_lpm: float | None,
    event_id: str | None,
    db_path: Path | str | None = None,
) -> str:
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT OR IGNORE INTO telemetry_events (
                event_key, device_id, profile, source_type,
                recorded_at, liters_delta, flow_lpm, event_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event_key,
                device_id,
                profile,
                source_type,
                recorded_at_iso,
                liters_delta,
                flow_lpm,
                event_id,
            ),
        )
        conn.commit()
        return "accepted" if cursor.rowcount == 1 else "duplicate"


def list_telemetry_events(limit: int = 50, device_id: str | None = None) -> list[dict]:
    with get_connection() as conn:
        if device_id:
            rows = conn.execute(
                """
                SELECT event_key, device_id, profile, source_type, recorded_at,
                       liters_delta, flow_lpm, event_id
                FROM telemetry_events
                WHERE device_id = ?
                ORDER BY device_id, event_key DESC
                LIMIT ?
                """,
                (device_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT event_key, device_id, profile, source_type, recorded_at,
                       liters_delta, flow_lpm, event_id
                FROM telemetry_events
                ORDER BY device_id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
    return [dict(row) for row in rows]

def check_db_health() -> bool:
    with get_connection() as conn:
        row = conn.execute("SELECT 1").fetchone()
    return row is not None

def get_telemetry_summary(device_id :str | None = None) -> dict:
    with get_connection() as conn:
        if device_id:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS event_count,
                    COALESCE(SUM(liters_delta), 0.0) AS total_liters
                FROM telemetry_events
                WHERE device_id = ?
                """,
                (device_id,),
            ).fetchone()
        else:
            row = conn.execute(
                """
                SELECT
                COUNT(*) AS event_count,
                COALESCE(SUM(liters_delta), 0.0) AS total_liters
                FROM telemetry_events
                """,
                ).fetchone()

        return {
            "device_id": device_id,
            "event_count": row["event_count"],
            "total_liters": row["total_liters"],
        }
        