# SPDX-FileCopyrightText: 2026 HouHackathon-CHP
# SPDX-License-Identifier: Apache-2.0

"""Check the shipped OpenCity package against real Keycloak, Flowable and archive APIs.

The source and AI fields are explicitly fixtures; AI inference is tested separately.
"""

import argparse
import json
from pathlib import Path
import sys
from uuid import uuid4


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", type=Path, default=Path(__file__).resolve().parents[2] / "dxos-core")
    args = parser.parse_args()
    sys.path.insert(0, str(args.core.resolve() / "scripts"))
    import smoke
    from packages import load_bundle
    smoke.GATEWAY = "http://localhost:18000"
    smoke.IDENTITY = "http://localhost:18081"
    values = dict(line.split("=", 1) for line in (args.core / ".env.example").read_text().splitlines()
                  if line and not line.startswith("#") and "=" in line)
    smoke.wait_for(smoke.GATEWAY + "/health")
    smoke.wait_for(smoke.IDENTITY + "/realms/dxos/.well-known/openid-configuration")
    master = smoke.admin_token(values["KEYCLOAK_ADMIN_PASSWORD"])
    smoke.ensure_tenant_mapper(master)
    smoke.ensure_tenant_profile(master)
    status, result = smoke.request("POST", smoke.IDENTITY + "/admin/realms/dxos/roles", token=master, data={"name": "air_quality_operator"})
    if status not in (201, 409):
        smoke.require(status, 201, result)
    password = values["DEMO_CITIZEN_PASSWORD"]
    smoke.ensure_user(master, "environment-creator", password, "air_quality_operator", "environment-check")
    smoke.ensure_user(master, "environment-reviewer", password, "admin", "environment-check")
    creator = smoke.token("environment-creator", password, "dxos-cli")
    reviewer = smoke.token("environment-reviewer", password, "dxos-cli")

    def call(method, path, who=reviewer, body=None, expected=200):
        code, result = smoke.request(method, smoke.GATEWAY + "/api/" + path, token=who, data=body)
        return smoke.require(code, expected, result)

    directory = Path(__file__).resolve().parents[1] / "integration/packages/opencity-environment"
    # Gateway can become ready before Flowable has finished its schema migration.
    import time
    for attempt in range(40):
        status, result = smoke.request("POST", smoke.GATEWAY + "/api/apps/packages", token=reviewer, data=load_bundle(directory))
        if status != 503:
            smoke.require(status, 201, result)
            break
        time.sleep(2)
    else:
        raise RuntimeError("Flowable did not become ready")
    payload = {"title": "Acceptance fixture · not a live observation", "station_code": "CI-FIXTURE", "reading_id": str(uuid4()),
               "recorded_at": "2026-12-09T08:00:00Z", "aqi": 120, "source_snapshot": json.dumps({"fixture": True}),
               "ai_assessment": json.dumps({"status": "fixture-not-inferred", "advisory": True}),
               "ai_request_id": "", "response_notes": "Validate human workflow, not inference quality"}
    created = call("POST", "apps/packages/opencity-environment/models/response/cases", creator, {"payload": payload}, 201)
    case = "apps/cases/" + created["id"]
    assert created["state"] == "submitted"
    call("POST", case + "/actions/approve", creator, expected=403)
    accepted = call("POST", case + "/actions/approve")
    assert accepted["state"] == "assigned", accepted
    assert call("POST", case + "/actions/finish", creator)["state"] == "verification"
    assert call("POST", case + "/actions/resolve")["state"] == "resolved"
    detail = call("GET", case)
    assert detail["bpmn"]["completed"] is True
    snapshot = call("POST", "analytics/exports", expected=201)
    assert call("GET", "analytics/exports/" + snapshot["id"] + "/verify")["valid"]
    rows = call("GET", "analytics/exports/" + snapshot["id"] + "/events?resource_id=" + created["id"])
    assert {"create", "approve", "finish", "resolve"}.issubset({row["action"] for row in rows})
    assert next(row for row in rows if row["action"] == "create")["details"]["payload"]["reading_id"] == payload["reading_id"]
    print("PASS: OpenCity package installation, four-eyes approval, Flowable lifecycle, signed archive and source drill-down")


if __name__ == "__main__":
    main()
