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

"""Create local OpenCity demo roles and accounts in an existing Keycloak realm."""

import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from demo_accounts import ACCOUNTS, credentials


ROOT = Path(__file__).resolve().parents[2]
IDENTITY = "http://localhost:8081"


def request(method: str, url: str, *, token: str | None = None, body: dict | list | None = None):
    payload = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        with urlopen(Request(url, data=payload, headers=headers, method=method), timeout=20) as response:
            data = response.read()
            return response.status, json.loads(data) if data else None
    except HTTPError as error:
        data = error.read()
        try:
            detail = json.loads(data) if data else None
        except ValueError:
            detail = data.decode(errors="replace")
        return error.code, detail


def require(status: int, expected: int, detail: object) -> None:
    if status != expected:
        raise RuntimeError(f"Keycloak returned {status}, expected {expected}: {detail}")


def env_values() -> dict[str, str]:
    values = {}
    core_env = ROOT / "dxos-core-main" / ".env"
    if not core_env.exists():
        core_env = ROOT / "dxos-core" / ".env"
    for line in core_env.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            values[key] = value
    return values


def admin_token(password: str) -> str:
    form = urlencode({"grant_type": "password", "client_id": "admin-cli",
                      "username": "admin", "password": password}).encode()
    with urlopen(Request(f"{IDENTITY}/realms/master/protocol/openid-connect/token",
                         data=form, headers={"Content-Type": "application/x-www-form-urlencoded"}), timeout=20) as response:
        return json.load(response)["access_token"]


def provision() -> None:
    values = env_values()
    configured = {key: credentials(values, key) for key in ACCOUNTS
                  if key != "ADMIN" or values.get("DEMO_ADMIN_PASSWORD")}
    usernames = [username for username, _ in configured.values()]
    if len(usernames) != len(set(usernames)):
        raise ValueError("Demo account usernames must be unique")
    admin_password = values["KEYCLOAK_ADMIN_PASSWORD"]
    admin = admin_token(admin_password)

    def authorized(method: str, url: str, *, body: dict | list | None = None):
        nonlocal admin
        status, result = request(method, url, token=admin, body=body)
        if status == 401:
            admin = admin_token(admin_password)
            return request(method, url, token=admin, body=body)
        return status, result

    base = f"{IDENTITY}/admin/realms/dxos"
    status, profile = authorized("GET", f"{base}/users/profile")
    require(status, 200, profile)
    if not any(item["name"] == "unit_id" for item in profile["attributes"]):
        profile["attributes"].append({
            "name": "unit_id", "displayName": "Organizational unit",
            "permissions": {"view": ["admin", "user"], "edit": ["admin"]},
        })
        status, detail = authorized("PUT", f"{base}/users/profile", body=profile)
        require(status, 200, detail)
    for client_name in ("dxos-cli", "dxos-web", "dxos-mobile"):
        status, clients = authorized("GET", f"{base}/clients?clientId={client_name}")
        require(status, 200, clients)
        if len(clients) != 1:
            raise RuntimeError(f"Expected one {client_name} client")
        mapper_url = f"{base}/clients/{clients[0]['id']}/protocol-mappers/models"
        status, mappers = authorized("GET", mapper_url)
        require(status, 200, mappers)
        if not any(item["name"] == "dxos-unit-id" for item in mappers):
            status, detail = authorized("POST", mapper_url, body={
                "name": "dxos-unit-id", "protocol": "openid-connect",
                "protocolMapper": "oidc-usermodel-attribute-mapper", "consentRequired": False,
                "config": {
                    "user.attribute": "unit_id", "claim.name": "unit_id",
                    "jsonType.label": "String", "access.token.claim": "true",
                    "id.token.claim": "false", "userinfo.token.claim": "false",
                },
            })
            require(status, 201, detail)
    managed_roles = {definition[1] for definition in ACCOUNTS.values()} | {"operator"}
    for account, (username, password) in configured.items():
        _, role, unit = ACCOUNTS[account]
        status, existing = authorized("GET", f"{base}/roles/{role}")
        if status == 404:
            status, detail = authorized("POST", f"{base}/roles",
                                        body={"name": role, "description": "OpenCity feature management"})
            require(status, 201, detail)
        else:
            require(status, 200, existing)
        status, role_data = authorized("GET", f"{base}/roles/{role}")
        require(status, 200, role_data)
        url = f"{base}/users?{urlencode({'username': username, 'exact': 'true'})}"
        status, users = authorized("GET", url)
        require(status, 200, users)
        attributes = {"tenant_id": ["demo"]}
        if unit:
            attributes["unit_id"] = [unit]
        if not users:
            status, detail = authorized("POST", f"{base}/users", body={
                "username": username, "enabled": True, "firstName": "OpenCity",
                "lastName": role, "email": f"{username}@example.invalid", "emailVerified": True,
                "attributes": attributes,
            })
            require(status, 201, detail)
            status, users = authorized("GET", url)
            require(status, 200, users)
        user_id = users[0]["id"]
        # Staff accounts are created by the Admin API and must not retain the
        # default self-registration group or its citizen role.
        status, user_groups = authorized("GET", f"{base}/users/{user_id}/groups")
        require(status, 200, user_groups)
        for group in user_groups:
            if group["name"] == "citizens-demo":
                status, detail = authorized("DELETE", f"{base}/users/{user_id}/groups/{group['id']}")
                require(status, 204, detail)
        status, detail = authorized("PUT", f"{base}/users/{user_id}", body={
            "username": username, "enabled": True, "firstName": "OpenCity",
            "lastName": role, "email": f"{username}@example.invalid", "emailVerified": True,
            "requiredActions": [], "attributes": attributes,
        })
        require(status, 204, detail)
        status, detail = authorized("PUT", f"{base}/users/{user_id}/reset-password", body={
            "type": "password", "value": password, "temporary": False,
        })
        require(status, 204, detail)
        status, current_roles = authorized("GET", f"{base}/users/{user_id}/role-mappings/realm")
        require(status, 200, current_roles)
        stale = [item for item in current_roles if item["name"] in managed_roles and item["name"] != role]
        if stale:
            status, detail = authorized("DELETE", f"{base}/users/{user_id}/role-mappings/realm", body=stale)
            require(status, 204, detail)
        if role not in {item["name"] for item in current_roles}:
            status, detail = authorized("POST", f"{base}/users/{user_id}/role-mappings/realm", body=[role_data])
            require(status, 204, detail)
    print("OpenCity role accounts are ready: " + ", ".join(usernames))


if __name__ == "__main__":
    provision()
