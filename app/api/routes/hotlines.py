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

"""Hotline directory endpoints."""

from fastapi import APIRouter, Depends

from app.core.security import Caller, caller
from app.schemas.hotlines import HotlineInput
from app.services import hotlines


router = APIRouter()


@router.get("/hotlines")
def list_hotlines(identity: Caller = Depends(caller)) -> list[dict]:
    return hotlines.list_hotlines(identity)


@router.post("/hotlines", status_code=201)
def create_hotline(body: HotlineInput, identity: Caller = Depends(caller)) -> dict:
    return hotlines.save_hotline(body, identity)


@router.put("/hotlines/{hotline_id}")
def update_hotline(hotline_id: str, body: HotlineInput, identity: Caller = Depends(caller)) -> dict:
    return hotlines.save_hotline(body, identity, hotline_id)
