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

"""Read-only service layer for replaying the authored SUMO dataset."""

from fastapi import HTTPException

from app.repositories import traffic_simulation as repository


def get_summary() -> dict:
    summary = repository.get_summary()
    if summary is None:
        raise HTTPException(
            status_code=503,
            detail=(
                "Chưa nạp bộ dữ liệu SUMO. Hãy chạy scripts/import_traffic_simulation.py "
                "trong container opencity-backend."
            ),
        )
    return summary


def get_segments() -> dict:
    segments = repository.get_segments()
    if segments is None:
        raise HTTPException(status_code=503, detail="Chưa nạp hình học các đoạn đường SUMO.")
    return segments


def get_frame(time_sec: int) -> dict:
    summary = get_summary()
    frame = repository.get_frame(time_sec, summary["frame_times"])
    if frame is None:
        raise HTTPException(status_code=503, detail="Không đọc được dữ liệu mô phỏng giao thông.")
    return frame
