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

"""Validated public support contact data."""

from pydantic import BaseModel, ConfigDict, Field


class HotlineInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=3, max_length=120)
    unit: str = Field(min_length=3, max_length=120)
    phone: str = Field(pattern=r"^\+?[0-9][0-9\s().-]{4,22}$")
    area: str = Field(default="", max_length=120)
    hours: str = Field(default="", max_length=120)
    description: str = Field(default="", max_length=500)
    active: bool = True
