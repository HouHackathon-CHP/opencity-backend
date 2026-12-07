# SPDX-FileCopyrightText: 2026 HouHackathon-CHP
# SPDX-License-Identifier: Apache-2.0
import asyncio

from fastapi.testclient import TestClient
import httpx
import pytest

from app.core import config, core_client
from app.main import app
from app.services import report_quality


CITIZEN = {
    "X-Internal-Secret": "test-secret",
    "X-DXOS-User": "citizen-1",
    "X-DXOS-Tenant": "tenant-1",
    "X-DXOS-Roles": "citizen",
}


@pytest.mark.parametrize(("decision", "expected_status"), [
    ("not_a_report", 422),
    ("incident", 201),
    ("unclear", 201),
    ("timeout", 201),
    ("invalid_response", 201),
])
def test_content_check_runs_before_writing_a_report(monkeypatch, tmp_path, decision, expected_status):
    monkeypatch.setattr(config, "INTERNAL_SECRET", "test-secret")
    monkeypatch.setattr(config, "REPORT_DB_PATH", str(tmp_path / "routing.sqlite3"))
    monkeypatch.setattr(config, "AUTO_TRIAGE", False)
    monkeypatch.setattr(config, "VLM_URL", "http://vlm:8080")
    calls = []

    async def classify(_client, schema, messages):
        assert messages[0]["role"] == "system"
        assert "Hà Nội" not in messages[1]["content"]
        if decision == "timeout":
            raise httpx.ReadTimeout("timeout")
        return schema(decision=decision)

    async def core_call(base, path, identity, method="GET", **kwargs):
        calls.append((base, path, method))
        if path == "/instances":
            return {"id": "workflow-1", "state": "submitted"}
        return {
            "id": "report-1",
            "kind": "field-report",
            "created_by": identity.user,
            "created_at": "2026-12-06T08:00:00Z",
            "updated_at": "2026-12-06T08:00:00Z",
            "payload": kwargs["json_body"].get("payload", {}),
        }

    monkeypatch.setattr(report_quality, "structured", classify)
    monkeypatch.setattr(core_client, "core_json", core_call)
    response = TestClient(app).post("/reports", headers=CITIZEN, data={
        "title": "Test phản ánh" if decision == "not_a_report" else "Mat duong bi sut lun",
        "description": "nội dung thử hihihihi" if decision == "not_a_report" else "Duong nut truoc cong nha",
        "category": "Hạ tầng",
        "address": "Hà Nội",
    })
    assert response.status_code == expected_status
    if expected_status == 422:
        assert calls == []
        assert "mô tả" in response.json()["detail"]
        assert not (tmp_path / "routing.sqlite3").exists()
    else:
        assert calls[0] == (config.DATA_URL, "/records", "POST")


def test_report_is_accepted_while_model_is_busy(monkeypatch):
    monkeypatch.setattr(config, "VLM_URL", "http://vlm:8080")

    async def fail_if_called(*args):
        pytest.fail("A busy model should not delay report submission")

    monkeypatch.setattr(report_quality, "structured", fail_if_called)

    async def check():
        lock = asyncio.Lock()
        monkeypatch.setattr(report_quality, "INFERENCE_SLOT", lock)
        async with lock:
            assert not await report_quality.needs_rewrite("Cột điện đổ", "Cột điện đổ ngang lối đi")

    asyncio.run(check())
