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

"""Tenant-scoped ward service profiles."""

import sqlite3
from pathlib import Path

from app.core import config


def ward_db() -> sqlite3.Connection:
    path = Path(config.DIGITAL_WARD_DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("""
        CREATE TABLE IF NOT EXISTS digital_wards (
            id TEXT PRIMARY KEY, tenant TEXT NOT NULL, code TEXT NOT NULL,
            name TEXT NOT NULL, address TEXT NOT NULL, phone TEXT NOT NULL,
            office_hours TEXT NOT NULL, description TEXT NOT NULL,
            latitude REAL, longitude REAL, active INTEGER NOT NULL,
            updated_at TEXT NOT NULL, updated_by TEXT NOT NULL,
            UNIQUE(tenant, code)
        )
    """)
    connection.execute("CREATE INDEX IF NOT EXISTS digital_wards_scope ON digital_wards(tenant, name)")
    return connection
