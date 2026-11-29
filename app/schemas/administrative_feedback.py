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

"""Requests for local administrative-procedure feedback."""

from typing import Literal

from pydantic import BaseModel, Field


class FeedbackInput(BaseModel):
    title: str = Field(min_length=5, max_length=120)
    procedure: str = Field(min_length=3, max_length=120)
    agency: str = Field(min_length=3, max_length=120)
    issue_type: Literal["delay", "instructions", "conduct", "other"]
    description: str = Field(min_length=20, max_length=2000)


class FeedbackNote(BaseModel):
    note: str = Field(min_length=10, max_length=2000)
