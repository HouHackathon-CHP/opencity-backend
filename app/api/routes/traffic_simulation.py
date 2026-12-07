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

"""Public, read-only endpoints for the SUMO traffic replay."""

from fastapi import APIRouter, Depends, Query

from app.core.security import Caller, caller
from app.schemas.traffic_simulation import TrafficSimulationFrame, TrafficSimulationSummary
from app.services import traffic_simulation as service

router = APIRouter(prefix="/traffic-simulation", tags=["traffic simulation"])


@router.get("/summary", response_model=TrafficSimulationSummary)
def get_summary(identity: Caller = Depends(caller)) -> dict:
    return service.get_summary()


@router.get("/segments")
def get_segments(identity: Caller = Depends(caller)) -> dict:
    return service.get_segments()


@router.get("/frame", response_model=TrafficSimulationFrame)
def get_frame(
    time_sec: int = Query(default=0, ge=0, description="Mốc thời gian mô phỏng, tính bằng giây"),
    identity: Caller = Depends(caller),
) -> dict:
    return service.get_frame(time_sec)
