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

"""Response models for the SUMO traffic replay API."""

from pydantic import BaseModel


class TrafficSimulationSummary(BaseModel):
    available: bool
    source: str
    description: str
    record_count: int
    lane_count: int
    frame_count: int
    start_time_sec: int
    end_time_sec: int
    interval_sec: int
    frame_times: list[int]


class TrafficSimulationFrame(BaseModel):
    time_sec: int
    requested_time_sec: int
    feature_count: int
    features: list[dict]
