# SPDX-FileCopyrightText: 2026 HouHackathon-CHP
# SPDX-License-Identifier: Apache-2.0

import httpx
from fastapi import HTTPException

from app.core import config
from app.core.security import Caller, can_manage


def core_headers(identity: Caller) -> dict[str, str]:
    # Only this business API may delegate report access to the generic core.
    # The gateway denies browser/mobile access to generic core routes.
    core_roles = set(identity.roles) - {"operator"}
    if can_manage(identity, "reports"):
        core_roles.add("operator")
    return {
        "X-Internal-Secret": config.INTERNAL_SECRET,
        "X-DXOS-User": identity.user,
        "X-DXOS-Tenant": identity.tenant,
        "X-DXOS-Roles": ",".join(sorted(core_roles)),
    }


async def core_response(
    base: str, path: str, identity: Caller, method: str = "GET", *,
    json_body: dict | None = None, files: dict | None = None, idempotency_key: str | None = None,
) -> httpx.Response:
    headers = core_headers(identity)
    if config.CONNECTION_TOKEN and base in {config.DATA_URL, config.WORKFLOW_URL, config.INTELLIGENCE_URL}:
        service = "data" if base == config.DATA_URL else "intelligence" if base == config.INTELLIGENCE_URL else "workflow"
        base = f"{config.CORE_GATEWAY_URL.rstrip('/')}/api/{service}"
        headers.pop("X-Internal-Secret", None)
        headers["Authorization"] = "Bearer " + config.CONNECTION_TOKEN
    if idempotency_key:
        headers["Idempotency-Key"] = idempotency_key
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.request(
                method, f"{base.rstrip('/')}{path}", headers=headers,
                json=json_body, files=files,
            )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="DX-OS core is unavailable") from exc
    if not response.is_success:
        try:
            detail = response.json().get("detail", "DX-OS core request failed")
        except (ValueError, AttributeError):
            detail = "DX-OS core request failed"
        raise HTTPException(status_code=response.status_code, detail=detail)
    return response


async def core_json(base: str, path: str, identity: Caller, method: str = "GET", **kwargs):
    return (await core_response(base, path, identity, method, **kwargs)).json()
