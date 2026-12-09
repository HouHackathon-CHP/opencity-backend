# SPDX-FileCopyrightText: 2026 HouHackathon-CHP
# SPDX-License-Identifier: Apache-2.0

"""Freeze source evidence, scope the workflow and make repeated starts converge."""

import copy
import json
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.main import app
from app.core import config
from app.services import environment_response as service

AUTH = {"X-Internal-Secret": "test-secret", "X-DXOS-User": "creator", "X-DXOS-Tenant": "demo",
        "X-DXOS-Roles": "air_quality_operator"}
STATION = {"code": "TEST", "name": "Test station", "address": "Hà Nội", "latitude": 21.0, "longitude": 105.0,
           "status": "active", "latest_reading": {"id": "reading-1", "recorded_at": "2026-12-09T08:00:00Z", "aqi": 151, "note": "test fixture"}}


@pytest.fixture()
def api(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "INTERNAL_SECRET", "test-secret")
    monkeypatch.setattr(config, "AIR_QUALITY_DB_PATH", str(tmp_path / "air.sqlite"))
    monkeypatch.setattr(service, "get_station_detail", lambda *args: copy.deepcopy(STATION))
    with TestClient(app) as client:
        yield client


def test_case_freezes_source_and_inference_and_retries_idempotently(api, monkeypatch):
    calls = []
    async def core(base, path, identity, method="GET", **kwargs):
        calls.append((base, path, identity, method, kwargs))
        if path == "/classify":
            return {"format": "dxos.ai.classification.v1", "advisory": True, "request_id": "inference-1", "model_version": "test-e5"}
        if method == "POST":
            return {"id": "case-1", "state": "submitted"}
        return {"fields": {}}
    monkeypatch.setattr(service, "core_json", core)
    path = "/air-quality/stations/TEST/response-case"
    first = api.post(path, headers=AUTH, json={"note": "Cần kiểm tra nguồn phát thải"})
    second = api.post(path, headers=AUTH, json={"note": "Retry this reading"})
    assert first.status_code == second.status_code == 201
    assert first.json() == second.json()
    starts = [c for c in calls if c[3] == "POST" and c[1] != "/classify"]
    assert starts[0][4] == starts[1][4]
    payload = starts[0][4]["json_body"]["payload"]
    assert payload["reading_id"] == "reading-1" and payload["ai_request_id"] == "inference-1"
    assert json.loads(payload["source_snapshot"])["reading"]["aqi"] == 151
    assert payload["response_notes"] == "Cần kiểm tra nguồn phát thải"
    assert len([c for c in calls if c[1] == "/classify"]) == 1
    assert all("air_quality_operator" in c[2].roles for c in calls)


def test_ai_outage_preserves_human_workflow_and_never_fakes_inference(api, monkeypatch):
    payloads = []
    async def core(base, path, identity, method="GET", **kwargs):
        if path == "/classify":
            raise HTTPException(503, detail="AI offline")
        if method == "POST":
            payloads.append(kwargs["json_body"]["payload"])
            return {"id": "case-2", "state": "submitted"}
        return {}
    monkeypatch.setattr(service, "core_json", core)
    result = api.post("/air-quality/stations/TEST/response-case", headers=AUTH, json={})
    assert result.status_code == 201
    assert payloads[0]["ai_request_id"] == ""
    assert json.loads(payloads[0]["ai_assessment"])["status"] == "unavailable"


def test_wrong_role_missing_package_and_unavailable_station_do_not_start_case(api, monkeypatch):
    path = "/air-quality/stations/TEST/response-case"
    assert api.post(path, headers={**AUTH, "X-DXOS-Roles": "citizen"}, json={}).status_code == 403
    async def missing(*args, **kwargs):
        raise HTTPException(404, detail="Install package first")
    monkeypatch.setattr(service, "core_json", missing)
    assert api.post(path, headers=AUTH, json={}).status_code == 404
    async def form(*args, **kwargs):
        return {}
    monkeypatch.setattr(service, "core_json", form)
    monkeypatch.setattr(service, "get_station_detail", lambda *args: {**STATION, "latest_reading": None})
    assert api.post(path, headers=AUTH, json={}).status_code == 409
