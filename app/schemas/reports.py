# SPDX-FileCopyrightText: 2026 HouHackathon-CHP
# SPDX-License-Identifier: Apache-2.0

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
