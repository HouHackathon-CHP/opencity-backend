# SPDX-FileCopyrightText: 2026 HouHackathon-CHP
# SPDX-License-Identifier: Apache-2.0

import sqlite3
import json
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.core import config
from app.core.security import Caller


def report_db() -> sqlite3.Connection:
    path = Path(config.REPORT_DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.executescript("""
        CREATE TABLE IF NOT EXISTS report_assignments (
            report_id TEXT PRIMARY KEY, tenant TEXT NOT NULL, unit_id TEXT NOT NULL,
            due_at TEXT NOT NULL, assigned_at TEXT NOT NULL, assigned_by TEXT NOT NULL,
            accepted_at TEXT, accepted_by TEXT, pending_unit TEXT,
            pending_reason TEXT, requested_at TEXT, requested_by TEXT
        );
        CREATE INDEX IF NOT EXISTS report_assignments_tenant_unit
            ON report_assignments(tenant, unit_id);
        CREATE TABLE IF NOT EXISTS report_events (
            id TEXT PRIMARY KEY, report_id TEXT NOT NULL, tenant TEXT NOT NULL,
            action TEXT NOT NULL, actor TEXT NOT NULL, from_unit TEXT,
            to_unit TEXT, note TEXT, created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS report_events_tenant_report
            ON report_events(tenant, report_id, created_at);
        CREATE TABLE IF NOT EXISTS notifications (
            id TEXT PRIMARY KEY, tenant TEXT NOT NULL, report_id TEXT NOT NULL,
            recipient_kind TEXT NOT NULL, recipient_id TEXT NOT NULL,
            kind TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL,
            created_at TEXT NOT NULL, dedupe_key TEXT UNIQUE
        );
        CREATE INDEX IF NOT EXISTS notifications_recipient
            ON notifications(tenant, recipient_kind, recipient_id, created_at DESC);
        CREATE TABLE IF NOT EXISTS notification_reads (
            notification_id TEXT NOT NULL REFERENCES notifications(id),
            user_id TEXT NOT NULL, read_at TEXT NOT NULL,
            PRIMARY KEY(notification_id, user_id)
        );
        CREATE TABLE IF NOT EXISTS triage_suggestions (
            id TEXT PRIMARY KEY, tenant TEXT NOT NULL, report_id TEXT NOT NULL,
            generated_by TEXT NOT NULL, created_at TEXT NOT NULL,
            source_updated_at TEXT NOT NULL, model_version TEXT NOT NULL,
            suggested_unit TEXT NOT NULL, ranked_labels TEXT NOT NULL,
            signals TEXT NOT NULL, similar TEXT NOT NULL,
            urgency TEXT NOT NULL, urgency_ranked TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS triage_suggestions_report
            ON triage_suggestions(tenant, report_id, created_at DESC);
        CREATE TABLE IF NOT EXISTS triage_reviews (
            suggestion_id TEXT PRIMARY KEY REFERENCES triage_suggestions(id),
            tenant TEXT NOT NULL, report_id TEXT NOT NULL,
            chosen_unit TEXT NOT NULL, matched INTEGER NOT NULL,
            reviewed_by TEXT NOT NULL, reviewed_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS triage_reviews_tenant ON triage_reviews(tenant);
        CREATE TABLE IF NOT EXISTS urgency_reviews (
            tenant TEXT NOT NULL, report_id TEXT NOT NULL, source_updated_at TEXT NOT NULL,
            urgency TEXT NOT NULL CHECK (urgency IN ('high', 'normal', 'low')),
            reviewed_by TEXT NOT NULL, reviewed_at TEXT NOT NULL,
            PRIMARY KEY (tenant, report_id, source_updated_at)
        );
        CREATE TABLE IF NOT EXISTS duplicate_reviews (
            id TEXT PRIMARY KEY, tenant TEXT NOT NULL, report_id TEXT NOT NULL,
            similar_report_id TEXT NOT NULL, is_duplicate INTEGER NOT NULL,
            reviewed_by TEXT NOT NULL, reviewed_at TEXT NOT NULL
        );
        CREATE UNIQUE INDEX IF NOT EXISTS duplicate_reviews_unique
            ON duplicate_reviews(tenant, report_id, similar_report_id);
        CREATE TABLE IF NOT EXISTS duplicate_training_reviews (
            tenant TEXT NOT NULL, report_id TEXT NOT NULL, similar_report_id TEXT NOT NULL,
            source_updated_at TEXT NOT NULL, similar_updated_at TEXT NOT NULL,
            is_duplicate INTEGER NOT NULL CHECK (is_duplicate IN (0, 1)),
            reviewed_by TEXT NOT NULL, reviewed_at TEXT NOT NULL,
            PRIMARY KEY (tenant, report_id, similar_report_id),
            CHECK (report_id < similar_report_id)
        );
    """)
    return connection


def save_triage_suggestion(identity: Caller, report_id: str, source_updated_at: str,
                           analysis: dict) -> dict:
    suggestion_id = str(uuid4())
    now = datetime.now(timezone.utc).isoformat()
    suggested_unit = analysis.get("suggested_unit", analysis["ranked_labels"][0]["label"])
    with closing(report_db()) as connection:
        with connection:
            connection.execute(
                """INSERT INTO triage_suggestions
                   (id, tenant, report_id, generated_by, created_at, source_updated_at,
                    model_version, suggested_unit, ranked_labels, signals, similar,
                    urgency, urgency_ranked)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (suggestion_id, identity.tenant, report_id, identity.user, now, source_updated_at,
                 analysis["model_version"], suggested_unit,
                 json.dumps(analysis["ranked_labels"]), json.dumps(analysis["signals"]),
                 json.dumps(analysis["similar"]), analysis["urgency"],
                 json.dumps(analysis["urgency_ranked"])),
            )
    return triage_suggestion_for(identity.tenant, report_id, suggestion_id)


def _display_urgency(urgency: str, ranking: list[dict]) -> str:
    # Older analyses stored a uniform distribution and "normal" on abstention.
    if urgency == "normal" and len(ranking) == 3 and len({item["score"] for item in ranking}) == 1:
        return "unassessed"
    return urgency


def _triage_view(row: sqlite3.Row) -> dict:
    result = dict(row)
    for field in ("ranked_labels", "signals", "similar", "urgency_ranked"):
        result[field] = json.loads(result[field])
    result["urgency"] = _display_urgency(result["urgency"], result["urgency_ranked"])
    result["reviewed_unit"] = result.pop("chosen_unit")
    result["matched"] = bool(result["matched"]) if result["matched"] is not None else None
    return result


def triage_suggestion_for(tenant: str, report_id: str, suggestion_id: str | None = None) -> dict | None:
    with closing(report_db()) as connection:
        if suggestion_id:
            condition = "s.tenant = ? AND s.report_id = ? AND s.id = ?"
            params = (tenant, report_id, suggestion_id)
        else:
            condition = "s.tenant = ? AND s.report_id = ?"
            params = (tenant, report_id)
        row = connection.execute(
            """SELECT s.*, r.chosen_unit, r.matched FROM triage_suggestions s
               LEFT JOIN triage_reviews r ON r.suggestion_id = s.id
               WHERE """ + condition + " ORDER BY s.created_at DESC, s.rowid DESC LIMIT 1", params,
        ).fetchone()
        if not row:
            return None
        rejs = connection.execute(
            """SELECT similar_report_id FROM duplicate_reviews
               WHERE tenant = ? AND report_id = ? AND is_duplicate = 0""",
            (tenant, report_id),
        ).fetchall()
        rejected_ids = {r["similar_report_id"] for r in rejs}

    view = _triage_view(row)
    if rejected_ids and view.get("similar"):
        view["similar"] = [item for item in view["similar"] if item["id"] not in rejected_ids]
    return view


def save_triage_review(connection: sqlite3.Connection, suggestion: dict,
                       chosen_unit: str, identity: Caller) -> None:
    connection.execute(
        """INSERT INTO triage_reviews
           (suggestion_id, tenant, report_id, chosen_unit, matched, reviewed_by, reviewed_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (suggestion["id"], identity.tenant, suggestion["report_id"], chosen_unit,
         int(chosen_unit == suggestion["suggested_unit"]), identity.user,
         datetime.now(timezone.utc).isoformat()),
    )


def triage_metrics(tenant: str) -> dict:
    with closing(report_db()) as connection:
        row = connection.execute("""
            SELECT
              (SELECT COUNT(*) FROM triage_suggestions WHERE tenant = ?) AS generated,
              COUNT(r.suggestion_id) AS reviewed,
              COALESCE(SUM(CASE WHEN r.matched = 1 THEN 1 ELSE 0 END), 0) AS accepted,
              COALESCE(SUM(CASE WHEN r.matched = 0 THEN 1 ELSE 0 END), 0) AS overridden
            FROM triage_reviews r WHERE r.tenant = ?
        """, (tenant, tenant)).fetchone()
    return dict(row)


def reviewed_urgencies(tenant: str, report_ids: list[str]) -> dict[tuple[str, str], str]:
    result = {}
    if report_ids:
        with closing(report_db()) as connection:
            for start in range(0, len(report_ids), 500):
                batch = report_ids[start:start + 500]
                placeholders = ",".join("?" for _ in batch)
                rows = connection.execute(
                    f"SELECT report_id, source_updated_at, urgency FROM urgency_reviews "
                    f"WHERE tenant = ? AND report_id IN ({placeholders})", (tenant, *batch),
                )
                result.update({(row["report_id"], row["source_updated_at"]): row["urgency"] for row in rows})
    return result


def get_urgency_review(tenant: str, report_id: str, source_updated_at: str) -> dict | None:
    with closing(report_db()) as connection:
        row = connection.execute(
            """SELECT report_id, source_updated_at, urgency, reviewed_at FROM urgency_reviews
               WHERE tenant = ? AND report_id = ? AND source_updated_at = ?""",
            (tenant, report_id, source_updated_at),
        ).fetchone()
    return dict(row) if row else None


def save_urgency_review(identity: Caller, report_id: str, source_updated_at: str, urgency: str) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    with closing(report_db()) as connection, connection:
        connection.execute(
            """INSERT INTO urgency_reviews
               (tenant, report_id, source_updated_at, urgency, reviewed_by, reviewed_at)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(tenant, report_id, source_updated_at) DO UPDATE SET
                 urgency = excluded.urgency, reviewed_by = excluded.reviewed_by, reviewed_at = excluded.reviewed_at""",
            (identity.tenant, report_id, source_updated_at, urgency, identity.user, now),
        )
    return {"report_id": report_id, "source_updated_at": source_updated_at, "urgency": urgency, "reviewed_at": now}


def routing_map(tenant: str) -> dict[str, dict]:
    with closing(report_db()) as connection:
        rows = connection.execute(
            "SELECT * FROM report_assignments WHERE tenant = ?", (tenant,)
        ).fetchall()
        events = connection.execute(
            "SELECT * FROM report_events WHERE tenant = ? ORDER BY created_at, rowid", (tenant,)
        ).fetchall()
    result = {row["report_id"]: {**dict(row), "events": []} for row in rows}
    for event in events:
        if event["report_id"] in result:
            result[event["report_id"]]["events"].append(dict(event))
    return result


def routing_for(report_id: str, tenant: str) -> dict | None:
    return routing_map(tenant).get(report_id)


def add_report_event(connection: sqlite3.Connection, report_id: str, identity: "Caller",
                     action: str, *, from_unit: str | None = None,
                     to_unit: str | None = None, note: str | None = None) -> None:
    connection.execute(
        """INSERT INTO report_events
           (id, report_id, tenant, action, actor, from_unit, to_unit, note, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (str(uuid4()), report_id, identity.tenant, action, identity.user,
         from_unit, to_unit, note, datetime.now(timezone.utc).isoformat()),
    )


def save_duplicate_review(tenant: str, report_id: str, similar_report_id: str,
                          is_duplicate: bool, user: str, *, versions: tuple[str, str] | None = None) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    review_id = str(uuid4())
    sym_review_id = str(uuid4())
    with closing(report_db()) as connection:
        with connection:
            connection.execute(
                """INSERT INTO duplicate_reviews
                   (id, tenant, report_id, similar_report_id, is_duplicate, reviewed_by, reviewed_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(tenant, report_id, similar_report_id) DO UPDATE SET
                     is_duplicate = excluded.is_duplicate,
                     reviewed_by = excluded.reviewed_by,
                     reviewed_at = excluded.reviewed_at""",
                (review_id, tenant, report_id, similar_report_id, int(is_duplicate), user, now),
            )
            # Symmetric update for the other report so both reflect the same review decision
            connection.execute(
                """INSERT INTO duplicate_reviews
                   (id, tenant, report_id, similar_report_id, is_duplicate, reviewed_by, reviewed_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(tenant, report_id, similar_report_id) DO UPDATE SET
                     is_duplicate = excluded.is_duplicate,
                     reviewed_by = excluded.reviewed_by,
                     reviewed_at = excluded.reviewed_at""",
                (sym_review_id, tenant, similar_report_id, report_id, int(is_duplicate), user, now),
            )
            first, second = sorted((report_id, similar_report_id))
            if versions is None:
                connection.execute(
                    "DELETE FROM duplicate_training_reviews WHERE tenant = ? AND report_id = ? AND similar_report_id = ?",
                    (tenant, first, second),
                )
            else:
                first_version, second_version = versions if report_id == first else versions[::-1]
                connection.execute(
                    """INSERT INTO duplicate_training_reviews
                       (tenant, report_id, similar_report_id, source_updated_at, similar_updated_at,
                        is_duplicate, reviewed_by, reviewed_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT(tenant, report_id, similar_report_id) DO UPDATE SET
                         source_updated_at = excluded.source_updated_at, similar_updated_at = excluded.similar_updated_at,
                         is_duplicate = excluded.is_duplicate, reviewed_by = excluded.reviewed_by,
                         reviewed_at = excluded.reviewed_at""",
                    (tenant, first, second, first_version, second_version, int(is_duplicate), user, now),
                )
    return {
        "id": review_id,
        "report_id": report_id,
        "similar_report_id": similar_report_id,
        "is_duplicate": is_duplicate,
        "reviewed_by": user,
        "reviewed_at": now,
    }


def get_duplicate_reviews(tenant: str, report_id: str) -> list[dict]:
    with closing(report_db()) as connection:
        rows = connection.execute(
            """SELECT * FROM duplicate_reviews WHERE tenant = ? AND report_id = ? ORDER BY reviewed_at DESC""",
            (tenant, report_id),
        ).fetchall()
    return [{"id": r["id"], "report_id": r["report_id"], "similar_report_id": r["similar_report_id"],
             "is_duplicate": bool(r["is_duplicate"]), "reviewed_by": r["reviewed_by"],
             "reviewed_at": r["reviewed_at"]} for r in rows]


def triage_summary_map(tenant: str) -> dict[str, dict]:
    with closing(report_db()) as connection:
        rows = connection.execute(
            """SELECT s.report_id, s.source_updated_at, s.urgency, s.urgency_ranked, s.suggested_unit, s.similar, s.model_version
               FROM triage_suggestions s
               WHERE s.tenant = ?
               ORDER BY s.created_at ASC, s.rowid ASC""",
            (tenant,),
        ).fetchall()
        reviews = connection.execute(
            """SELECT report_id, similar_report_id, is_duplicate FROM duplicate_reviews WHERE tenant = ?""",
            (tenant,),
        ).fetchall()

    confirmed_map: dict[str, dict[str, bool]] = {}
    for r in reviews:
        confirmed_map.setdefault(r["report_id"], {})[r["similar_report_id"]] = bool(r["is_duplicate"])

    result = {}
    for row in rows:
        sim_list = []
        if row["similar"]:
            try:
                sim_list = json.loads(row["similar"])
            except Exception:
                sim_list = []

        # Filter out candidates where is_duplicate is explicitly False
        active_sim_list = [
            c for c in sim_list
            if confirmed_map.get(row["report_id"], {}).get(c["id"]) is not False
        ]

        top_sim = active_sim_list[0]["similarity"] if active_sim_list else 0.0
        report_confirms = confirmed_map.get(row["report_id"], {})
        is_confirmed = any(v is True for k, v in report_confirms.items() if any(c["id"] == k for c in active_sim_list))
        result[row["report_id"]] = {
            "source_updated_at": row["source_updated_at"],
            "urgency": _display_urgency(row["urgency"], json.loads(row["urgency_ranked"])),
            "suggested_unit": row["suggested_unit"],
            "model_version": row["model_version"],
            "similar_count": len(active_sim_list),
            "top_similarity": top_sim,
            "has_duplicate": len(active_sim_list) > 0 and top_sim >= config.DUPLICATE_ALERT_SCORE,
            "duplicate_confirmed": is_confirmed,
            "duplicate_reviews": report_confirms,
        }
    return result

