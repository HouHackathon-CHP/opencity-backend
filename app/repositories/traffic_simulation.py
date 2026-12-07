# SPDX-License-Identifier: Apache-2.0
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

"""SQLite read access to the imported SUMO traffic replay."""

import json
from pathlib import Path
import sqlite3
from typing import Any

from app.core import config


def _connect() -> sqlite3.Connection | None:
    path = Path(config.TRAFFIC_SIMULATION_DB_PATH)
    if not path.is_file() or path.stat().st_size == 0:
        return None
    connection = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=5)
    connection.row_factory = sqlite3.Row
    return connection


def get_summary() -> dict[str, Any] | None:
    connection = _connect()
    if connection is None:
        return None
    try:
        rows = connection.execute("SELECT key, value FROM simulation_meta").fetchall()
        metadata = {row["key"]: row["value"] for row in rows}
        if metadata.get("complete") != "1":
            return None
        return {
            "available": True,
            "source": metadata["source"],
            "description": metadata["description"],
            "record_count": int(metadata["record_count"]),
            "lane_count": int(metadata["lane_count"]),
            "frame_count": int(metadata["frame_count"]),
            "start_time_sec": int(metadata["start_time_sec"]),
            "end_time_sec": int(metadata["end_time_sec"]),
            "interval_sec": int(metadata["interval_sec"]),
            "frame_times": json.loads(metadata["frame_times"]),
        }
    except (sqlite3.Error, KeyError, ValueError, TypeError, json.JSONDecodeError):
        return None
    finally:
        connection.close()


def get_segments() -> dict[str, Any] | None:
    connection = _connect()
    if connection is None:
        return None
    try:
        rows = connection.execute(
            "SELECT lane_id, coordinates_json FROM traffic_simulation_segments ORDER BY lane_id"
        ).fetchall()
        metadata = dict(connection.execute("SELECT key, value FROM simulation_meta").fetchall())
        if metadata.get("complete") != "1":
            return None
        features = []
        for row in rows:
            try:
                coordinates = json.loads(row["coordinates_json"])
            except (TypeError, json.JSONDecodeError):
                continue
            features.append(
                {
                    "type": "Feature",
                    "id": row["lane_id"],
                    "geometry": {"type": "LineString", "coordinates": coordinates},
                    "properties": {"lane_id": row["lane_id"]},
                }
            )
        return {"type": "FeatureCollection", "feature_count": len(features), "features": features}
    except sqlite3.Error:
        return None
    finally:
        connection.close()


def get_frame(time_sec: int, frame_times: list[int]) -> dict[str, Any] | None:
    if not frame_times:
        return None
    actual_time = min(frame_times, key=lambda value: (abs(value - time_sec), value))
    connection = _connect()
    if connection is None:
        return None
    try:
        rows = connection.execute(
            """
            SELECT f.lane_id, f.speed_sum, f.sample_count, f.congested_count
            FROM traffic_simulation_frames AS f
            INNER JOIN traffic_simulation_segments AS s ON s.lane_id = f.lane_id
            WHERE f.time_sec = ?
            ORDER BY f.lane_id
            """,
            (actual_time,),
        ).fetchall()
    except sqlite3.Error:
        return None
    finally:
        connection.close()

    features = []
    for row in rows:
        count = int(row["sample_count"])
        if count <= 0:
            continue
        speed = float(row["speed_sum"]) / count
        congested_ratio = int(row["congested_count"]) / count
        level = "congested" if congested_ratio >= 0.5 or speed < 5 else "slow" if speed < 20 else "free"
        features.append(
            {
                "lane_id": row["lane_id"],
                "speed_kmh": round(speed, 1),
                "sample_count": count,
                "congested_ratio": round(congested_ratio, 2),
                "traffic_level": level,
                "color": {"congested": "#ef4444", "slow": "#f59e0b", "free": "#10b981"}[level],
            }
        )
    return {
        "time_sec": actual_time,
        "requested_time_sec": time_sec,
        "feature_count": len(features),
        "features": features,
    }
