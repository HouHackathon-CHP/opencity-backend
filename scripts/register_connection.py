# SPDX-FileCopyrightText: 2026 HouHackathon-CHP
# SPDX-License-Identifier: Apache-2.0

"""Install the OpenCity connection and keep its credentials in an ignored local file."""

import argparse
import json
import os
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gateway", default="http://localhost:8000")
    parser.add_argument("--rotate", action="store_true", help="Replace and revoke the saved application credential")
    args = parser.parse_args()
    admin_token = os.getenv("DXOS_TOKEN", "")
    if not admin_token:
        parser.error("Set DXOS_TOKEN to a tenant administrator's Keycloak access token")

    def call(path, body):
        request = Request(args.gateway.rstrip("/") + "/api/connections/applications" + path,
            data=json.dumps(body).encode(), method="POST",
            headers={"Authorization": "Bearer " + admin_token, "Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=20) as response:
                return json.load(response)
        except HTTPError as exc:
            raise SystemExit(f"Connection request failed (HTTP {exc.code}): " + exc.read().decode()) from exc

    manifest = json.loads((ROOT / "integration/manifest.json").read_text(encoding="utf-8"))
    output = ROOT / ".env"
    saved = {}
    original_lines = []
    if output.exists():
        original_lines = output.read_text(encoding="utf-8").splitlines()
        for line in original_lines:
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                saved[key] = value
    installed = call("", manifest)
    upstream_secret = installed.get("upstream_secret") or saved.get("OPENCITY_GATEWAY_SECRET")
    if not upstream_secret:
        raise SystemExit("The application already exists. Recover its OPENCITY_GATEWAY_SECRET from your protected backup before reconnecting.")
    if saved.get("DXOS_CONNECTION_TOKEN") and not args.rotate:
        print("Manifest installed. Existing local credential retained; use --rotate to replace it.")
        return
    credential = call("/opencity/credentials", {"scopes": manifest["scopes"]})
    temporary = ROOT / ".env.tmp"
    values = {"OPENCITY_GATEWAY_SECRET": upstream_secret, "DXOS_CONNECTION_TOKEN": credential["token"],
              "DXOS_CONNECTION_CREDENTIAL_ID": credential["id"]}
    lines = [line for line in original_lines if line.split("=", 1)[0] not in values]
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as target:
        target.write("\n".join(lines) + "\n# Local OpenCity connection credentials. Do not commit or share.\n")
        target.write("\n".join(key + "=" + value for key, value in values.items()) + "\n")
    temporary.replace(output)
    old_id = saved.get("DXOS_CONNECTION_CREDENTIAL_ID")
    if old_id:
        call("/opencity/credentials/" + old_id + "/revoke", {})
    print("OpenCity connection installed. Credentials saved to " + str(output))
    print("Apply them: docker compose up -d --no-build --no-deps opencity-backend opencity-ai")


if __name__ == "__main__":
    main()
