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

"""Stream the team's SUMO JSON files into the backend's SQLite data volume."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
from typing import Iterator

from app.core.config import TRAFFIC_SIMULATION_DB_PATH

CHUNK_SIZE = 64 * 1024
BATCH_SIZE = 2_000


def iter_json_array(path: Path) -> Iterator[dict]:
    """Yield objects from a top-level JSON array without loading the whole file."""
    decoder = json.JSONDecoder()
    with path.open("r", encoding="utf-8") as source:
        buffer = source.read(CHUNK_SIZE)
        if buffer.startswith("\ufeff"):
            buffer = buffer[1:]
        position = 0
        opened = False
        while True:
            while position < len(buffer) and buffer[position].isspace():
                position += 1
            if position == len(buffer):
                more = source.read(CHUNK_SIZE)
                if not more:
                    break
                buffer = buffer[position:] + more
                position = 0
                continue
            if not opened:
                if buffer[position] != "[":
                    raise ValueError(f"{path.name} must contain a top-level JSON array")
                opened = True
                position += 1
                continue
            if buffer[position] == "]":
                break
            if buffer[position] == ",":
                position += 1
                continue
            try:
                item, end = decoder.raw_decode(buffer, position)
            except json.JSONDecodeError as error:
                more = source.read(CHUNK_SIZE)
                if not more:
                    raise ValueError(f"Invalid or incomplete JSON in {path.name}: {error}") from error
                buffer = buffer[position:] + more
                position = 0
                continue
            if not isinstance(item, dict):
                raise ValueError(f"Expected object records in {path.name}")
            yield item
            position = end
            if position >= CHUNK_SIZE:
                buffer = buffer[position:]
                position = 0
        if not opened:
            raise ValueError(f"{path.name} is empty")


def import_files(source_dir: Path, database_path: Path) -> tuple[int, int, int]:
    files = sorted(source_dir.glob("simulation_data_part*.json"))
    if not files:
        raise FileNotFoundError(f"No simulation_data_part*.json files found in {source_dir}")
    database_path.parent.mkdir(parents=True, exist_ok=True)
    record_count = 0
    lanes: set[str] = set()
    times: set[int] = set()
    batch: list[tuple[int, str, float, float, float, int]] = []
    geometry_batch: list[tuple[str, float, float]] = []

    with sqlite3.connect(database_path, timeout=60) as connection:
        connection.execute("PRAGMA synchronous = NORMAL")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS traffic_simulation_frames (
                time_sec INTEGER NOT NULL,
                lane_id TEXT NOT NULL,
                lat_sum REAL NOT NULL,
                lon_sum REAL NOT NULL,
                speed_sum REAL NOT NULL,
                sample_count INTEGER NOT NULL,
                congested_count INTEGER NOT NULL,
                PRIMARY KEY (time_sec, lane_id)
            )
            """
        )
        connection.execute("CREATE INDEX IF NOT EXISTS idx_traffic_sim_time ON traffic_simulation_frames(time_sec)")
        connection.execute("CREATE TABLE IF NOT EXISTS simulation_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS traffic_simulation_segments (
                lane_id TEXT PRIMARY KEY,
                coordinates_json TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TEMP TABLE IF NOT EXISTS lane_geometry_points (
                lane_id TEXT NOT NULL,
                lon REAL NOT NULL,
                lat REAL NOT NULL,
                PRIMARY KEY (lane_id, lon, lat)
            ) WITHOUT ROWID
            """
        )
        connection.execute("DELETE FROM traffic_simulation_frames")
        connection.execute("DELETE FROM traffic_simulation_segments")
        connection.execute("DELETE FROM lane_geometry_points")
        connection.execute("DELETE FROM simulation_meta")

        def flush() -> None:
            if not batch:
                return
            connection.executemany(
                """
                INSERT INTO traffic_simulation_frames
                    (time_sec, lane_id, lat_sum, lon_sum, speed_sum, sample_count, congested_count)
                VALUES (?, ?, ?, ?, ?, 1, ?)
                ON CONFLICT(time_sec, lane_id) DO UPDATE SET
                    lat_sum = lat_sum + excluded.lat_sum,
                    lon_sum = lon_sum + excluded.lon_sum,
                    speed_sum = speed_sum + excluded.speed_sum,
                    sample_count = sample_count + 1,
                    congested_count = congested_count + excluded.congested_count
                """,
                batch,
            )
            batch.clear()
            if geometry_batch:
                connection.executemany(
                    "INSERT OR IGNORE INTO lane_geometry_points(lane_id, lon, lat) VALUES (?, ?, ?)",
                    geometry_batch,
                )
                geometry_batch.clear()

        for file_path in files:
            for row in iter_json_array(file_path):
                try:
                    time_sec = int(row["time_sec"])
                    lane_id = str(row["lane_id"])
                    lat = float(row["lat"])
                    lon = float(row["lon"])
                    speed = float(row["speed"])
                except (KeyError, TypeError, ValueError) as error:
                    raise ValueError(f"Invalid record in {file_path.name}: {row!r}") from error
                if not lane_id or not (-90 <= lat <= 90) or not (-180 <= lon <= 180) or speed < 0:
                    continue
                record_count += 1
                times.add(time_sec)
                # SUMO's internal junction connectors are not displayable road segments.
                if lane_id.startswith(":"):
                    continue
                batch.append((time_sec, lane_id, lat, lon, speed, int(bool(row.get("congested", False)))))
                geometry_batch.append((lane_id, lon, lat))
                lanes.add(lane_id)
                if len(batch) >= BATCH_SIZE:
                    flush()
            flush()

        if not times:
            raise ValueError("No valid traffic samples were found in the source files")
        segment_count = 0
        for lane_id in sorted(lanes):
            points = connection.execute(
                "SELECT lon, lat FROM lane_geometry_points WHERE lane_id = ? ORDER BY lon, lat",
                (lane_id,),
            ).fetchall()
            if len(points) < 2:
                continue
            coordinates = [[float(point[0]), float(point[1])] for point in points]
            connection.execute(
                "INSERT INTO traffic_simulation_segments(lane_id, coordinates_json) VALUES (?, ?)",
                (lane_id, json.dumps(coordinates, separators=(",", ":"))),
            )
            segment_count += 1
        if segment_count == 0:
            raise ValueError("No SUMO lanes with at least two unique positions were found")

        frame_times = sorted(times)
        deltas = [right - left for left, right in zip(frame_times, frame_times[1:]) if right > left]
        interval = min(deltas) if deltas else 0
        metadata = {
            "complete": "1",
            "source": "SUMO · dữ liệu mô phỏng do đội HouHackathon-CHP tạo",
            "description": "Dữ liệu giao thông mô phỏng, không phải dữ liệu thời gian thực.",
            "record_count": str(record_count),
            "lane_count": str(segment_count),
            "frame_count": str(len(frame_times)),
            "start_time_sec": str(frame_times[0]),
            "end_time_sec": str(frame_times[-1]),
            "interval_sec": str(interval),
            "frame_times": json.dumps(frame_times, separators=(",", ":")),
            "imported_at": datetime.now(timezone.utc).isoformat(),
            "source_files": json.dumps([path.name for path in files]),
        }
        connection.executemany("INSERT INTO simulation_meta(key, value) VALUES (?, ?)", metadata.items())

    return record_count, segment_count, len(times)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=Path(os.getenv("TRAFFIC_SIMULATION_SOURCE_DIR", "/traffic-simulation-source")),
    )
    parser.add_argument("--database-path", type=Path, default=Path(TRAFFIC_SIMULATION_DB_PATH))
    args = parser.parse_args()
    records, lanes, frames = import_files(args.source_dir, args.database_path)
    print(f"Imported {records:,} samples across {lanes:,} lanes and {frames:,} time frames.")
    print(f"Database: {args.database_path}")


if __name__ == "__main__":
    main()
