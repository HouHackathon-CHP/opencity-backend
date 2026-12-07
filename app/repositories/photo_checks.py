# SPDX-FileCopyrightText: 2026 HouHackathon-CHP
# SPDX-License-Identifier: Apache-2.0
import time
from contextlib import closing
from uuid import uuid4

from app.core.config import VLM_JOB_TIMEOUT
from app.repositories.reports import report_db

PENDING_SECONDS = VLM_JOB_TIMEOUT + 30


def _connection():
    connection = report_db()
    connection.execute("""
        CREATE TABLE IF NOT EXISTS report_photo_checks (
            tenant TEXT NOT NULL, report_id TEXT NOT NULL, input_key TEXT NOT NULL,
            attempt TEXT NOT NULL, status TEXT NOT NULL, evidence TEXT NOT NULL,
            started REAL NOT NULL,
            PRIMARY KEY (tenant, report_id)
        )
    """)
    return connection


def claim(tenant: str, report_id: str, input_key: str) -> str | None:
    attempt = uuid4().hex
    started = time.time()
    with closing(_connection()) as connection, connection:
        changed = connection.execute("""
            INSERT INTO report_photo_checks VALUES (?, ?, ?, ?, 'pending', '', ?)
            ON CONFLICT(tenant, report_id) DO UPDATE SET
                input_key=excluded.input_key, attempt=excluded.attempt, status='pending',
                evidence='', started=excluded.started
            WHERE input_key<>excluded.input_key OR status='unavailable'
                OR (status='pending' AND started<=?)
        """, (tenant, report_id, input_key, attempt, started, started - PENDING_SECONDS)).rowcount
    return attempt if changed else None


def read(tenant: str, report_id: str, input_key: str) -> dict | None:
    with closing(_connection()) as connection:
        row = connection.execute("""
            SELECT status, evidence, started FROM report_photo_checks
            WHERE tenant=? AND report_id=? AND input_key=?
        """, (tenant, report_id, input_key)).fetchone()
    if row is None:
        return None
    if row["status"] == "pending" and row["started"] <= time.time() - PENDING_SECONDS:
        return {"status": "unavailable", "evidence": ""}
    return {"status": row["status"], "evidence": row["evidence"]}


def finish(tenant: str, report_id: str, input_key: str, attempt: str,
           status: str, evidence: str) -> None:
    with closing(_connection()) as connection, connection:
        connection.execute("""
            UPDATE report_photo_checks SET status=?, evidence=?
            WHERE tenant=? AND report_id=? AND input_key=? AND attempt=? AND status='pending'
        """, (status, evidence, tenant, report_id, input_key, attempt))
