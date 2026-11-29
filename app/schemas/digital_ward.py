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

from pydantic import BaseModel, Field


class WardInput(BaseModel):
    code: str = Field(pattern=r"^[A-Za-z0-9_-]{2,24}$")
    name: str = Field(min_length=3, max_length=120)
    address: str = Field(min_length=5, max_length=200)
    phone: str = Field(pattern=r"^\+?[0-9][0-9\s().-]{4,22}$")
    office_hours: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=20, max_length=2000)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    active: bool = True
