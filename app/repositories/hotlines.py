# Copyright 2026 HouHackathon-CHP
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Tenant-scoped contact directory persistence."""

import sqlite3
from pathlib import Path

from app.core import config


def hotline_db() -> sqlite3.Connection:
    path = Path(config.HOTLINES_DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.executescript("""
        CREATE TABLE IF NOT EXISTS hotlines (
            id TEXT PRIMARY KEY, tenant TEXT NOT NULL, name TEXT NOT NULL,
            unit TEXT NOT NULL, phone TEXT NOT NULL, area TEXT NOT NULL,
            hours TEXT NOT NULL, description TEXT NOT NULL,
            active INTEGER NOT NULL, created_by TEXT NOT NULL,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS hotlines_tenant_active_name
            ON hotlines(tenant, active, name);
    """)
    return connection


def hotline_for(connection: sqlite3.Connection, tenant: str, hotline_id: str) -> sqlite3.Row | None:
    return connection.execute(
        "SELECT * FROM hotlines WHERE tenant = ? AND id = ?", (tenant, hotline_id)
    ).fetchone()
