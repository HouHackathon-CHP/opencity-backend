# SPDX-FileCopyrightText: 2026 HouHackathon-CHP
# SPDX-License-Identifier: Apache-2.0
from io import BytesIO
import asyncio

import pytest
import httpx
from fastapi.testclient import TestClient
from PIL import Image

from app import main
from app.core import config, core_client
from app.repositories import photo_checks as storage
from app.services import photo_check


def test_photo_check_is_tenant_scoped_and_only_starts_once(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "REPORT_DB_PATH", str(tmp_path / "reports.db"))
    attempt = storage.claim("tenant-a", "report", "input")
    assert attempt
    assert storage.claim("tenant-a", "report", "input") is None
    assert storage.read("tenant-a", "report", "input") == {"status": "pending", "evidence": ""}
    assert storage.read("tenant-b", "report", "input") is None
    storage.finish("tenant-a", "report", "input", "stale", "mismatch", "wrong attempt")
    assert storage.read("tenant-a", "report", "input")["status"] == "pending"
    storage.finish("tenant-a", "report", "input", attempt, "supports", "Observed evidence")
    assert storage.read("tenant-a", "report", "input") == {
        "status": "supports", "evidence": "Observed evidence",
    }
    assert storage.claim("tenant-a", "report", "input") is None
    assert storage.read("tenant-a", "report", "changed-input") is None


def test_photo_for_inference_is_decoded_resized_and_reencoded():
    original = BytesIO()
    Image.new("RGBA", (1600, 800), "white").save(original, "PNG")
    with Image.open(BytesIO(photo_check.prepare_image(original.getvalue()))) as prepared:
        assert prepared.format == "JPEG"
        assert prepared.size == (1024, 512)
        assert not prepared.getexif()
    with pytest.raises(OSError):
        photo_check.prepare_image(b"\x89PNG\r\n\x1a\ninvalid")


@pytest.mark.parametrize("content", [
    '{"status":"pending","evidence":"ignored"}',
    '{"status":"supports","evidence":""}',
    '{"status":"supports","evidence":"observed","unexpected":true}',
])
def test_model_cannot_set_application_state_or_add_fields(content):
    with pytest.raises(ValueError):
        photo_check.PhotoVerdict.model_validate_json(content)


def test_observer_never_receives_the_report_and_verdict_uses_observation(monkeypatch):
    observed = "Trong ảnh là một cột đèn đang sáng."

    async def fake_response(client, schema, messages):
        if schema is photo_check.PhotoObservation:
            assert "chập chờn" not in str(messages)
            assert "data:image/jpeg;base64," in str(messages)
            return schema(observation=observed)
        assert observed in str(messages)
        assert "data:image/jpeg" not in str(messages)
        return schema(answer="B")

    monkeypatch.setattr(photo_check, "_structured", fake_response)
    result = asyncio.run(photo_check._infer("Đèn chập chờn", "Đèn bật tắt nhiều lần.", b"image"))
    assert result.model_dump() == {"status": "insufficient", "evidence": observed}


@pytest.mark.parametrize("retry_text", ["Xe máy nằm trên đường.", "Xe máy 道路"])
def test_mixed_script_observation_is_retried_before_classification(monkeypatch, retry_text):
    observations = iter(["Xe máy 车辆", retry_text])

    async def fake_response(client, schema, messages):
        if schema is photo_check.PhotoObservation:
            return schema(observation=next(observations))
        assert retry_text == "Xe máy nằm trên đường."
        assert retry_text in str(messages)
        return schema(answer="A")

    monkeypatch.setattr(photo_check, "_structured", fake_response)
    inference = photo_check._infer("Tai nạn", "Va chạm", b"image")
    if retry_text.endswith("道路"):
        with pytest.raises(ValueError, match="Han characters"):
            asyncio.run(inference)
    else:
        assert asyncio.run(inference).evidence == retry_text


def test_switching_weight_revision_invalidates_previous_verdict(monkeypatch):
    record = {"payload": {"title": "Ổ gà", "description": "Đường hỏng",
                          "attachment_ids": ["photo-a"]}}
    monkeypatch.setattr(config, "VLM_MODEL_REVISION", "revision-one")
    first = photo_check._input(record)
    monkeypatch.setattr(config, "VLM_MODEL_REVISION", "revision-two")
    second = photo_check._input(record)
    assert first[:3] == second[:3]
    assert first[3] != second[3]


def test_report_photo_check_uses_owned_attachment_and_persists_result(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "REPORT_DB_PATH", str(tmp_path / "reports.db"))
    monkeypatch.setattr(config, "INTERNAL_SECRET", "test-secret")
    monkeypatch.setattr(config, "VLM_URL", "http://vlm:8080")
    identity = {
        "X-Internal-Secret": "test-secret", "X-DXOS-User": "owner",
        "X-DXOS-Tenant": "tenant-a", "X-DXOS-Roles": "citizen",
    }
    record = {
        "id": "report-a", "kind": "field-report", "created_by": "owner",
        "created_at": "2026-12-06T00:00:00Z", "updated_at": "2026-12-06T00:00:00Z",
        "payload": {"title": "Ổ gà", "description": "Mặt đường có ổ gà.",
                    "attachment_ids": ["photo-a"]},
    }
    image = BytesIO()
    Image.new("RGB", (12, 12)).save(image, "JPEG")

    async def mocked_json(base, path, caller):
        if path == "/records/report-a" and caller.tenant == "tenant-a":
            return record
        if path == "/instances":
            return []
        raise AssertionError(path)

    fetched = []

    async def mocked_attachment(base, path, caller):
        assert path == "/objects/photo-a" and caller.tenant == "tenant-a"
        fetched.append(path)
        return httpx.Response(200, content=image.getvalue())

    async def mocked_infer(title, description, content):
        assert title == "Ổ gà" and description == "Mặt đường có ổ gà."
        return photo_check.PhotoVerdict(status="supports", evidence="Thấy chỗ lõm trên đường.")

    monkeypatch.setattr(core_client, "core_json", mocked_json)
    monkeypatch.setattr(core_client, "core_response", mocked_attachment)
    monkeypatch.setattr(photo_check, "_infer", mocked_infer)
    client = TestClient(main.app)
    assert client.get("/reports/report-a", headers=identity).json()["photo_check"] is None
    stranger = {**identity, "X-DXOS-User": "other-user"}
    assert client.post("/reports/report-a/photo-check", headers=stranger).status_code == 404
    result = client.post("/reports/report-a/photo-check", headers=identity)
    assert result.status_code == 202
    assert result.json()["status"] == "pending"
    detail = client.get("/reports/report-a", headers=identity).json()
    assert detail["photo_check"] == {"status": "supports", "evidence": "Thấy chỗ lõm trên đường."}
    assert client.post("/reports/report-a/photo-check", headers=identity).json() == detail["photo_check"]
    assert fetched == ["/objects/photo-a"]
