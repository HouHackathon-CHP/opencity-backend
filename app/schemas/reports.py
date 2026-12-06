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

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class DispatchInput(BaseModel):
    unit_id: Literal["infrastructure", "environment", "transport", "intake"]
    due_at: datetime
    note: str = Field(min_length=3, max_length=500)
    suggestion_id: str | None = Field(default=None, min_length=36, max_length=36)


class TransferInput(BaseModel):
    unit_id: Literal["infrastructure", "environment", "transport", "intake"]
    reason: str = Field(min_length=5, max_length=500)


class NoteInput(BaseModel):
    note: str = Field(min_length=3, max_length=500)


class UrgencyReviewInput(BaseModel):
    urgency: Literal["high", "normal", "low"]
    source_updated_at: str = Field(min_length=1, max_length=64)


class UrgencyReview(UrgencyReviewInput):
    report_id: str
    reviewed_at: str
