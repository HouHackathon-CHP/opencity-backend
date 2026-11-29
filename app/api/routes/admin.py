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

"""Admin-only overview of tenant operations."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from app.core.security import Caller, caller
from app.services.admin import local_counts
from app.services.reports import report_dashboard, visible_report_views


router = APIRouter()


@router.get("/admin/overview")
async def overview(identity: Caller = Depends(caller)) -> dict:
    if "admin" not in identity.roles:
        raise HTTPException(status_code=403, detail="admin role required")
    now = datetime.now(timezone.utc)
    reports = report_dashboard(await visible_report_views(identity), now)["counts"]
    return {"generated_at": now.isoformat(), "reports": reports,
            **local_counts(identity.tenant)}
