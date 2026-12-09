# SPDX-FileCopyrightText: 2026 HouHackathon-CHP
# SPDX-License-Identifier: Apache-2.0

"""Dispatcher-only AI suggestions and human review audit."""

import os
import asyncio
import sqlite3
from datetime import datetime, timedelta, timezone

os.environ["INTERNAL_GATEWAY_SECRET"] = "test-secret"

from fastapi import HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from app.core import config, core_client  # noqa: E402
from app.core.security import Caller  # noqa: E402
from app.main import app  # noqa: E402
from app.services import triage as triage_service  # noqa: E402


client = TestClient(app)
DISPATCHER = {"X-Internal-Secret": "test-secret", "X-DXOS-User": "dispatcher-1",
              "X-DXOS-Tenant": "tenant-1", "X-DXOS-Roles": "reports_dispatcher"}
CITIZEN = {**DISPATCHER, "X-DXOS-User": "citizen-1", "X-DXOS-Roles": "citizen"}
OUTSIDER = {**DISPATCHER, "X-DXOS-Tenant": "tenant-2"}


def test_review_references_and_legacy_abstention(monkeypatch, tmp_path):
    from app.repositories.reports import _display_urgency, reviewed_urgencies, save_urgency_review

    monkeypatch.setattr(config, "REPORT_DB_PATH", str(tmp_path / "reviews.sqlite3"))
    for tenant, level in [("a", "high"), ("b", "low")]:
        save_urgency_review(Caller("staff", tenant, frozenset()), "same-id", "v1", level)
    reviews = reviewed_urgencies("a", ["same-id"])
    assert reviews == {("same-id", "v1"): "high"}
    assert ("same-id", "v2") not in reviews
    assert _display_urgency("normal", [{"score": 0.3333}] * 3) == "unassessed"
    assert _display_urgency("normal", [{"score": 0.7}, {"score": 0.2}, {"score": 0.1}]) == "normal"


def test_human_urgency_label_is_tenant_scoped_and_matches_report_version(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "REPORT_DB_PATH", str(tmp_path / "routing.sqlite3"))
    record = {"id": "review-1", "kind": "field-report", "created_by": "citizen-1",
              "updated_at": "2026-11-01T10:00:00+00:00"}

    async def fake_core(base, path, identity):
        assert base == config.DATA_URL and path == "/records/review-1"
        if identity.tenant != "tenant-1":
            raise HTTPException(status_code=404)
        return record

    monkeypatch.setattr(core_client, "core_json", fake_core)
    url = "/reports/review-1/urgency-review"
    body = {"urgency": "high", "source_updated_at": record["updated_at"]}
    assert client.post(url, headers=CITIZEN, json=body).status_code == 403
    assert client.post(url, headers=OUTSIDER, json=body).status_code == 404
    assert client.post(url, headers=DISPATCHER, json={**body, "urgency": "urgent"}).status_code == 422
    assert client.get(url, headers=DISPATCHER).json() is None
    first = client.post(url, headers=DISPATCHER, json=body)
    assert first.status_code == 200
    assert first.json()["urgency"] == "high"
    assert first.json()["source_updated_at"] == body["source_updated_at"]
    updated = client.post(url, headers=DISPATCHER, json={**body, "urgency": "normal"})
    assert updated.status_code == 200
    assert client.get(url, headers=DISPATCHER).json() == updated.json()
    record["updated_at"] = "2026-11-02T10:00:00+00:00"
    assert client.post(url, headers=DISPATCHER, json=body).status_code == 409
    assert client.get(url, headers=DISPATCHER).json() is None


def test_duplicate_training_label_requires_two_distinct_current_reports(monkeypatch, tmp_path):
    database = tmp_path / "routing.sqlite3"
    monkeypatch.setattr(config, "REPORT_DB_PATH", str(database))
    reports = {
        rid: {"id": rid, "kind": "field-report", "created_by": "citizen-1", "updated_at": version}
        for rid, version in {"a": "2026-11-01T10:00:00+00:00", "b": "2026-11-02T10:00:00+00:00"}.items()
    }

    async def fake_core(base, path, identity):
        assert base == config.DATA_URL
        rid = path.rsplit("/", 1)[-1]
        if rid not in reports or identity.tenant != "tenant-1":
            raise HTTPException(status_code=404)
        return reports[rid]

    monkeypatch.setattr(core_client, "core_json", fake_core)
    url = "/reports/a/duplicate-reviews"
    body = {"similar_report_id": "b", "is_duplicate": True, "source_updated_at": reports["a"]["updated_at"],
            "similar_updated_at": reports["b"]["updated_at"]}
    assert client.get(url, headers=OUTSIDER).status_code == 404
    assert client.get("/reports/x/duplicate-reviews", headers=DISPATCHER).status_code == 404
    assert client.post(url, headers=OUTSIDER, json=body).status_code == 404
    assert client.post(url, headers=DISPATCHER, json={**body, "similar_report_id": "x"}).status_code == 404
    assert client.post(url, headers=DISPATCHER, json={**body, "similar_report_id": "a"}).status_code == 422
    assert client.post(url, headers=DISPATCHER, json={**body, "similar_updated_at": None}).status_code == 422
    assert client.post(url, headers=DISPATCHER, json={**body, "similar_updated_at": body["source_updated_at"]}).status_code == 409
    assert client.post(url, headers=DISPATCHER, json=body).status_code == 200
    reverse = {"similar_report_id": "a", "is_duplicate": False, "source_updated_at": body["similar_updated_at"],
               "similar_updated_at": body["source_updated_at"]}
    assert client.post("/reports/b/duplicate-reviews", headers=DISPATCHER, json=reverse).status_code == 200
    with sqlite3.connect(database) as db:
        rows = db.execute("""SELECT report_id, similar_report_id, source_updated_at, similar_updated_at, is_duplicate
                             FROM duplicate_training_reviews""").fetchall()
    assert rows == [("a", "b", body["source_updated_at"], body["similar_updated_at"], 0)]
    response = client.post(url, headers=DISPATCHER, json={"similar_report_id": "b", "is_duplicate": True})
    assert response.status_code == 200
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM duplicate_training_reviews").fetchone() == (0,)


def test_suggestion_is_scoped_and_dispatch_review_is_audited(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "REPORT_DB_PATH", str(tmp_path / "routing.sqlite3"))
    record = {
        "id": "report-1", "kind": "field-report", "created_by": "citizen-1",
        "created_at": "2026-11-01T00:00:00+00:00", "updated_at": "2026-11-01T00:00:00+00:00",
        "payload": {"title": "Đèn đường hỏng", "description": "Đèn đường đã tắt nhiều ngày",
                    "category": "Chiếu sáng", "address": "Phố thử nghiệm",
                    "latitude": 21.028, "longitude": 105.854},
    }
    other = {**record, "id": "report-2", "payload": {**record["payload"], "title": "Đèn đường không sáng"}}
    instance = {"id": "workflow-1", "definition_key": "report-handling",
                "reference_id": "report-1", "state": "submitted", "history": []}
    calls = []

    async def fake_core(base, path, identity, method="GET", **kwargs):
        calls.append((base, path, identity.tenant))
        if identity.tenant != "tenant-1":
            raise HTTPException(status_code=404, detail="Report not found")
        if base == config.DATA_URL and path == "/records/report-1":
            return record
        if base == config.DATA_URL and path == "/records":
            return [record, other]
        if base == config.WORKFLOW_URL and path == "/instances":
            return [instance]
        if base == config.WORKFLOW_URL and path.endswith("/actions/triage"):
            return {**instance, "state": "triaged"}
        if base == config.WORKFLOW_URL and path.endswith("/actions/assign"):
            return {**instance, "state": "assigned"}
        if base == config.AI_URL and path == "/analyze":
            payload = kwargs["json_body"]
            if payload["labels"] == ["high", "normal", "low"]:
                return {"ranked_labels": [{"label": "high", "score": 0.61},
                                          {"label": "normal", "score": 0.3},
                                          {"label": "low", "score": 0.09}]}
            assert payload["labels"] == sorted(config.VALID_UNITS)
            assert any(item["id"] == "report-2" for item in payload["candidates"])
            assert payload["latitude"] == 21.028
            assert payload["candidates"][0]["longitude"] == 105.854
            assert payload["created_at"] == record["created_at"]
            return {
                "model_version": "multinomial-nb-bow-v1",
                "ranked_labels": [{"label": "infrastructure", "score": 0.78},
                                  {"label": "environment", "score": 0.1}],
                "signals": ["đèn", "đường"],
                "similar": [{"id": "report-2", "similarity": 0.8}],
            }
        raise AssertionError(f"Unexpected core call: {base} {path}")

    monkeypatch.setattr(core_client, "core_json", fake_core)
    route = "/reports/report-1/triage-suggestion"
    assert client.post(route, headers=CITIZEN).status_code == 403
    assert client.get("/reports/triage-metrics", headers=CITIZEN).status_code == 403
    assert client.get(route, headers=DISPATCHER).status_code == 404
    created = client.post(route, headers=DISPATCHER)
    assert created.status_code == 201
    suggestion = created.json()
    assert suggestion["suggested_unit"] == "infrastructure"
    assert suggestion["urgency"] == "unassessed"
    assert suggestion["similar"][0]["id"] == "report-2"
    assert client.get(route, headers=OUTSIDER).status_code == 404
    assert client.get(route, headers=DISPATCHER).json()["stale"] is False
    assert client.get("/reports/triage-metrics", headers=DISPATCHER).json() == {
        "generated": 1, "reviewed": 0, "accepted": 0, "overridden": 0,
    }
    due = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    dispatch = {"unit_id": "environment", "due_at": due, "note": "Cán bộ chọn đơn vị môi trường",
                "suggestion_id": suggestion["id"]}
    assert client.post("/reports/report-1/dispatch", headers=OUTSIDER, json=dispatch).status_code == 404
    assert client.post("/reports/report-1/dispatch", headers=DISPATCHER,
                       json={**dispatch, "suggestion_id": "not-a-valid-suggestion-identifier"}).status_code == 422
    accepted = client.post("/reports/report-1/dispatch", headers=DISPATCHER, json=dispatch)
    assert accepted.status_code == 200
    assert accepted.json()["assigned_unit"] == "environment"
    assert client.get("/reports/triage-metrics", headers=DISPATCHER).json() == {
        "generated": 1, "reviewed": 1, "accepted": 0, "overridden": 1,
    }
    assert client.post("/reports/report-1/dispatch", headers=DISPATCHER, json=dispatch).status_code == 409
    assert any(base == config.AI_URL for base, _, _ in calls)


def test_unknown_text_requests_manual_review(monkeypatch):
    record = {"id": "report-unknown", "updated_at": "2026-11-01T00:00:00+00:00"}
    visible = {"id": "report-unknown", "title": "xyzzy plugh qwerty",
               "description": "xyzzy plugh qwerty", "address": "", "state": "submitted",
               "assigned_unit": None}

    async def get_record(*_):
        return record

    async def get_visible(*_):
        return [visible]

    async def fake_ai(_base, _path, _identity, _method, *, json_body):
        labels = json_body["labels"]
        return {"ranked_labels": [{"label": label, "score": round(1 / len(labels), 4)}
                                  for label in labels], "signals": [], "similar": [],
                "model_version": "multinomial-nb-bow-v1"}

    monkeypatch.setattr(triage_service, "get_report_record", get_record)
    monkeypatch.setattr(triage_service, "visible_report_views", get_visible)
    monkeypatch.setattr(core_client, "core_json", fake_ai)
    monkeypatch.setattr(triage_service, "save_triage_suggestion",
                        lambda _identity, _report_id, _updated, analysis: analysis)
    result = asyncio.run(triage_service.generate_suggestion(
        "report-unknown", Caller("dispatcher-1", "tenant-1", frozenset({"reports_dispatcher"}))))
    assert result["suggested_unit"] == "unassessed"
    assert result["urgency"] == "unassessed"


def test_create_report_triggers_automatic_ai_triage(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "REPORT_DB_PATH", str(tmp_path / "routing.sqlite3"))
    monkeypatch.setattr(config, "AUTO_TRIAGE", True)

    created_record = {
        "id": "report-auto-1",
        "kind": "field-report",
        "created_by": "citizen-1",
        "created_at": "2026-11-01T10:00:00+00:00",
        "updated_at": "2026-11-01T10:00:00+00:00",
        "payload": {
            "title": "Cột điện gãy đổ khẩn cấp",
            "description": "Cột điện hạ thế bị gãy chắn ngang đường rất nguy hiểm chết người",
            "category": "Chiếu sáng",
            "address": "123 Đường Láng, Đống Đa, Hà Nội",
            "latitude": 21.0123,
            "longitude": 105.8123,
        },
    }
    existing_duplicate = {
        "id": "report-dup-99",
        "kind": "field-report",
        "created_by": "citizen-2",
        "created_at": "2026-11-01T09:40:00+00:00",
        "updated_at": "2026-11-01T09:40:00+00:00",
        "payload": {
            "title": "Gãy cột điện nguy hiểm",
            "description": "Cột điện bị đổ chắn lối đi",
            "category": "Chiếu sáng",
            "address": "125 Đường Láng",
            "latitude": 21.0125,
            "longitude": 105.8125,
        },
    }
    instance = {
        "id": "wf-auto-1",
        "definition_key": "report-handling",
        "reference_id": "report-auto-1",
        "state": "submitted",
    }
    dup_instance = {
        "id": "wf-dup-99",
        "definition_key": "report-handling",
        "reference_id": "report-dup-99",
        "state": "submitted",
    }

    insight_called = []

    async def fake_core(base, path, identity, method="GET", **kwargs):
        if base == config.DATA_URL and path == "/records":
            if method == "POST":
                return created_record
            return [created_record, existing_duplicate]
        if base == config.DATA_URL and path.startswith("/records/"):
            return created_record
        if base == config.WORKFLOW_URL and path == "/instances":
            if method == "POST":
                return instance
            return [instance, dup_instance]
        if base == config.AI_URL and path == "/analyze":
            payload = kwargs["json_body"]
            insight_called.append(payload)
            if payload["labels"] == ["high", "normal", "low"]:
                return {
                    "ranked_labels": [
                        {"label": "high", "score": 0.94},
                        {"label": "normal", "score": 0.05},
                        {"label": "low", "score": 0.01},
                    ],
                    "signals": ["nguy", "hiểm", "gãy"],
                }
            return {
                "model_version": "multilingual-e5-small-614241f-v1",
                "ranked_labels": [
                    {"label": "infrastructure", "score": 0.98},
                    {"label": "transport", "score": 0.01},
                ],
                "signals": ["cột", "điện"],
                "similar": [
                    {"id": "report-dup-99", "similarity": 0.92},
                ],
            }
        raise AssertionError(f"Unexpected core call: {base} {path}")

    monkeypatch.setattr(core_client, "core_json", fake_core)

    res = client.post("/reports", headers=CITIZEN, data={
        "title": "Cột điện gãy đổ khẩn cấp",
        "description": "Cột điện hạ thế bị gãy chắn ngang đường rất nguy hiểm chết người",
        "category": "Chiếu sáng",
        "address": "123 Đường Láng, Đống Đa, Hà Nội",
        "latitude": 21.0123,
        "longitude": 105.8123,
    })
    assert res.status_code == 201

    assert len(insight_called) == 2
    assert insight_called[0]["latitude"] == 21.0123
    assert insight_called[0]["longitude"] == 105.8123
    assert any(c["id"] == "report-dup-99" for c in insight_called[0]["candidates"])

    sug = client.get("/reports/report-auto-1/triage-suggestion", headers=DISPATCHER)
    assert sug.status_code == 200
    data = sug.json()
    assert data["suggested_unit"] == "infrastructure"
    assert data["urgency"] == "high"
    assert data["similar"][0]["id"] == "report-dup-99"
    assert data["similar"][0]["similarity"] == 0.92

    notifications = client.get("/notifications", headers=DISPATCHER).json()
    triage_notifs = [n for n in notifications if n["kind"] == "triage_ready"]
    assert len(triage_notifs) == 1
    assert "CẢNH BÁO TRÙNG #report-d (92%)" in triage_notifs[0]["body"]

    # Verify duplicate review API
    assert client.get("/reports/report-auto-1/duplicate-reviews", headers=CITIZEN).status_code == 403
    reviews = client.get("/reports/report-auto-1/duplicate-reviews", headers=DISPATCHER)
    assert reviews.status_code == 200
    assert reviews.json() == []

    post_rev = client.post(
        "/reports/report-auto-1/duplicate-reviews",
        headers=DISPATCHER,
        json={"similar_report_id": "report-dup-99", "is_duplicate": True},
    )
    assert post_rev.status_code == 200
    assert post_rev.json()["is_duplicate"] is True
    assert post_rev.json()["similar_report_id"] == "report-dup-99"

    reviews_after = client.get("/reports/report-auto-1/duplicate-reviews", headers=DISPATCHER).json()
    assert len(reviews_after) == 1
    assert reviews_after[0]["is_duplicate"] is True


def test_voice_transcribe_endpoint(monkeypatch):
    async def fake_voice(base, path, identity, method="GET", **kwargs):
        assert base == config.AI_URL
        assert path == "/transcribe"
        assert method == "POST"
        assert "files" in kwargs
        return {
            "text": "Đèn tín hiệu ngã tư bị hỏng",
            "suggested_title": "Đèn tín hiệu ngã tư bị hỏng",
            "suggested_category": "Giao thông",
            "suggested_unit": "transport",
            "urgency": "high",
            "duration_seconds": 2.5,
            "model_version": "phowhisper-tiny-cc51d32",
        }

    path = "/api/opencity/reports/voice-transcribe"
    assert client.post(path).status_code == 403

    monkeypatch.setattr(core_client, "core_json", fake_voice)
    resp = client.post(path, headers=CITIZEN, files={"audio": ("test.wav", b"RIFF0000WAVE", "audio/wav")})
    assert resp.status_code == 200
    data = resp.json()
    assert data["text"] == "Đèn tín hiệu ngã tư bị hỏng"
    assert data["suggested_category"] == "Giao thông"
    assert data["urgency"] == "high"
