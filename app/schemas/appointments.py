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

"""Requests for the local citizen reception appointment module."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class SlotInput(BaseModel):
    starts_at: datetime
    ends_at: datetime
    location: str = Field(min_length=3, max_length=200)
    capacity: int = Field(ge=1, le=20)


class AppointmentInput(BaseModel):
    slot_id: str
    reason: str = Field(min_length=10, max_length=1000)


class DecisionInput(BaseModel):
    decision: Literal["confirmed", "rejected"]
    note: str = Field(default="", max_length=500)
