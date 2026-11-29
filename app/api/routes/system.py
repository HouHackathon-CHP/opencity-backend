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

"""Health and current-caller capabilities endpoints."""

from fastapi import APIRouter, Depends

from app.core import config
from app.core.security import Caller, caller, can_dispatch, can_manage


router = APIRouter()


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "opencity-backend"}


@router.get("/me/capabilities")
def my_capabilities(identity: Caller = Depends(caller)) -> dict:
    return {
        "management": [feature for feature in config.MANAGEMENT_ROLES if can_manage(identity, feature)],
        "report_unit": identity.unit if can_manage(identity, "reports") and "admin" not in identity.roles else None,
        "report_dispatcher": can_dispatch(identity),
    }
