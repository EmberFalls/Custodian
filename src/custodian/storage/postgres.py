"""Loopback-only PostgreSQL repository for the controlled pilot."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from threading import RLock

from custodian.core.schemas import AlertRecord, CaptureRecord, DetectorVerdict, FlowRecord

POSTGRES_MIGRATIONS = (
    """
    CREATE TABLE IF NOT EXISTS schema_migrations (
        version INTEGER PRIMARY KEY,
        applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS captures (
        capture_id TEXT PRIMARY KEY, display_name TEXT NOT NULL, sha256 TEXT,
        status TEXT NOT NULL, payload_json TEXT NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS flow_summaries (
        flow_id TEXT PRIMARY KEY, capture_id TEXT, payload_json TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS feature_window_references (
        window_id TEXT PRIMARY KEY, capture_id TEXT, feature_version TEXT NOT NULL,
        payload_json TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS detector_results (
        result_id TEXT PRIMARY KEY, capture_id TEXT, payload_json TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS alerts (
        alert_id TEXT PRIMARY KEY, capture_id TEXT, status TEXT NOT NULL DEFAULT 'open',
        payload_json TEXT NOT NULL, updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS evidence (
        evidence_id TEXT PRIMARY KEY, alert_id TEXT NOT NULL, payload_json TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS replay_checkpoints (
        checkpoint_id TEXT PRIMARY KEY, capture_id TEXT NOT NULL, position DOUBLE PRECISION NOT NULL,
        payload_json TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS model_registry (
        model_id TEXT PRIMARY KEY, trusted BOOLEAN NOT NULL DEFAULT FALSE, payload_json TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS application_events (
        event_id TEXT PRIMARY KEY, event_type TEXT NOT NULL, payload_json TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS users (
        user_id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, display_name TEXT NOT NULL,
        password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'Analyst',
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
)


class PostgreSQLRepository:
    """Same record contract as SQLite, backed by a local PostgreSQL database.

    The driver is imported only when this backend is selected, so the default demo
    remains usable without PostgreSQL or any outbound database connection.
    """

    def __init__(self, dsn: str) -> None:
        try:
            import psycopg
        except ImportError as exc:  # pragma: no cover - depends on optional extra
            raise RuntimeError(
                "PostgreSQL storage requires the 'pilot' dependency extra: pip install '.[pilot]'"
            ) from exc
        self._psycopg = psycopg
        self.dsn = dsn
        self._lock = RLock()

    def _connect(self):
        return self._psycopg.connect(self.dsn, autocommit=True)

    @staticmethod
    def _user(row: tuple) -> dict:
        created_at = row[5]
        return {
            "user_id": row[0],
            "username": row[1],
            "display_name": row[2],
            "password_hash": row[3],
            "role": row[4],
            "created_at": created_at.isoformat() if hasattr(created_at, "isoformat") else created_at,
        }

    def initialize(self) -> None:
        with self._lock, self._connect() as connection, connection.cursor() as cursor:
            for statement in POSTGRES_MIGRATIONS:
                cursor.execute(statement)
            cursor.execute("INSERT INTO schema_migrations(version) VALUES (%s) ON CONFLICT DO NOTHING", (1,))
            cursor.execute("INSERT INTO schema_migrations(version) VALUES (%s) ON CONFLICT DO NOTHING", (2,))

    def get_user_by_username(self, username: str) -> dict | None:
        with self._lock, self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                "SELECT user_id, username, display_name, password_hash, role, created_at "
                "FROM users WHERE LOWER(username) = LOWER(%s)",
                (username,),
            )
            row = cursor.fetchone()
        return None if row is None else self._user(row)

    def get_user_by_id(self, user_id: str) -> dict | None:
        with self._lock, self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                "SELECT user_id, username, display_name, password_hash, role, created_at "
                "FROM users WHERE user_id = %s",
                (user_id,),
            )
            row = cursor.fetchone()
        return None if row is None else self._user(row)

    def upsert_user(
        self, user_id: str, username: str, display_name: str, password_hash: str, role: str
    ) -> None:
        with self._lock, self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO users(user_id, username, display_name, password_hash, role)
                   VALUES (%s, %s, %s, %s, %s) ON CONFLICT(username) DO UPDATE SET
                   display_name=EXCLUDED.display_name, password_hash=EXCLUDED.password_hash,
                   role=EXCLUDED.role""",
                (user_id, username.lower(), display_name, password_hash, role),
            )

    def list_users(self) -> list[dict]:
        with self._lock, self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                "SELECT user_id, username, display_name, role, created_at FROM users ORDER BY username"
            )
            rows = cursor.fetchall()
        return [
            {
                "user_id": row[0],
                "username": row[1],
                "display_name": row[2],
                "role": row[3],
                "created_at": row[4].isoformat() if hasattr(row[4], "isoformat") else row[4],
            }
            for row in rows
        ]

    def upsert_capture(self, capture: CaptureRecord) -> None:
        with self._lock, self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO captures(capture_id, display_name, sha256, status, payload_json)
                   VALUES (%s, %s, %s, %s, %s) ON CONFLICT(capture_id) DO UPDATE SET
                   status=EXCLUDED.status, payload_json=EXCLUDED.payload_json, updated_at=CURRENT_TIMESTAMP""",
                (capture.capture_id, capture.display_name, capture.sha256, capture.status.value, capture.model_dump_json()),
            )

    def upsert_alert(self, alert: AlertRecord, *, capture_id: str | None = None) -> None:
        stored = alert.model_copy(update={"capture_id": capture_id or alert.capture_id})
        with self._lock, self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO alerts(alert_id, capture_id, status, payload_json)
                   VALUES (%s, %s, %s, %s) ON CONFLICT(alert_id) DO UPDATE SET
                   status=EXCLUDED.status, payload_json=EXCLUDED.payload_json, updated_at=CURRENT_TIMESTAMP""",
                (stored.alert_id, stored.capture_id, stored.status.value, stored.model_dump_json()),
            )

    def upsert_flow(self, flow: FlowRecord, *, capture_id: str | None = None) -> None:
        with self._lock, self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO flow_summaries(flow_id, capture_id, payload_json) VALUES (%s, %s, %s)
                   ON CONFLICT(flow_id) DO UPDATE SET payload_json=EXCLUDED.payload_json""",
                (flow.flow_id, capture_id, flow.model_dump_json()),
            )

    def upsert_verdict(
        self, result_id: str, verdict: DetectorVerdict, *, capture_id: str | None = None
    ) -> None:
        with self._lock, self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO detector_results(result_id, capture_id, payload_json) VALUES (%s, %s, %s)
                   ON CONFLICT(result_id) DO UPDATE SET payload_json=EXCLUDED.payload_json""",
                (result_id, capture_id, verdict.model_dump_json()),
            )

    def save_checkpoint(
        self, checkpoint_id: str, capture_id: str, position: float, payload: dict
    ) -> None:
        with self._lock, self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO replay_checkpoints(checkpoint_id, capture_id, position, payload_json)
                   VALUES (%s, %s, %s, %s) ON CONFLICT(checkpoint_id) DO UPDATE SET
                   position=EXCLUDED.position, payload_json=EXCLUDED.payload_json""",
                (checkpoint_id, capture_id, position, json.dumps(payload, sort_keys=True)),
            )

    def record_event(self, event_id: str, event_type: str, payload: dict) -> None:
        with self._lock, self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO application_events(event_id, event_type, payload_json, created_at)
                   VALUES (%s, %s, %s, %s) ON CONFLICT(event_id) DO UPDATE SET
                   event_type=EXCLUDED.event_type, payload_json=EXCLUDED.payload_json,
                   created_at=EXCLUDED.created_at""",
                (event_id, event_type, json.dumps(payload, sort_keys=True), datetime.now(UTC)),
            )

    def set_alert_status(self, alert_id: str, status: str) -> bool:
        if status not in {"open", "acknowledged", "closed"}:
            raise ValueError("invalid alert status")
        with self._lock, self._connect() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT payload_json FROM alerts WHERE alert_id=%s", (alert_id,))
            row = cursor.fetchone()
            if row is None:
                return False
            payload = json.loads(row[0])
            payload["status"] = status
            cursor.execute(
                "UPDATE alerts SET status=%s, payload_json=%s, updated_at=CURRENT_TIMESTAMP WHERE alert_id=%s",
                (status, json.dumps(payload, sort_keys=True), alert_id),
            )
            return cursor.rowcount == 1

    def acknowledge_alert(self, alert_id: str) -> bool:
        return self.set_alert_status(alert_id, "acknowledged")

    def alert_count(self) -> int:
        with self._lock, self._connect() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM alerts")
            return int(cursor.fetchone()[0])

    def list_alerts(self, *, limit: int = 100, offset: int = 0) -> list[dict]:
        if not 1 <= limit <= 500 or offset < 0:
            raise ValueError("invalid alert pagination")
        with self._lock, self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                "SELECT payload_json, status FROM alerts ORDER BY updated_at DESC, alert_id LIMIT %s OFFSET %s",
                (limit, offset),
            )
            rows = cursor.fetchall()
        return [{**json.loads(payload), "status": status} for payload, status in rows]

    def get_alert(self, alert_id: str) -> dict | None:
        with self._lock, self._connect() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT payload_json, status FROM alerts WHERE alert_id=%s", (alert_id,))
            row = cursor.fetchone()
        return None if row is None else {**json.loads(row[0]), "status": row[1]}

    def table_names(self) -> set[str]:
        with self._lock, self._connect() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname = current_schema()")
            return {str(row[0]) for row in cursor.fetchall()}

    def export_alerts(self) -> list[dict]:
        count = self.alert_count()
        records: list[dict] = []
        for offset in range(0, count, 500):
            records.extend(self.list_alerts(limit=min(500, count - offset), offset=offset))
        return records

    def apply_retention(self, *, retention_days: int, max_database_bytes: int) -> dict[str, int]:
        if retention_days <= 0 or max_database_bytes <= 0:
            raise ValueError("retention limits must be positive")
        with self._lock, self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM alerts WHERE updated_at < NOW() - (%s * INTERVAL '1 day')",
                (retention_days,),
            )
            removed_alerts = max(cursor.rowcount, 0)
            cursor.execute(
                "DELETE FROM application_events WHERE created_at < NOW() - (%s * INTERVAL '1 day')",
                (retention_days,),
            )
            removed_events = max(cursor.rowcount, 0)
            while True:
                cursor.execute("SELECT pg_database_size(current_database())")
                if int(cursor.fetchone()[0]) <= max_database_bytes:
                    break
                cursor.execute("SELECT alert_id FROM alerts ORDER BY updated_at LIMIT 1")
                row = cursor.fetchone()
                if row is None:
                    break
                cursor.execute("DELETE FROM alerts WHERE alert_id=%s", (row[0],))
                removed_alerts += 1
        return {"alerts": removed_alerts, "events": removed_events}
