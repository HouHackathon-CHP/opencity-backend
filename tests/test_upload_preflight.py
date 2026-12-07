# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 HouHackathon-CHP
import pytest
from fastapi import HTTPException
from test_api import client, CITIZEN, core_client


@pytest.mark.parametrize("status", [422, 503])
def test_photo_scan_rejection_precedes_record_creation(monkeypatch, status):
    paths = []
    async def core(base, path, identity, method="GET", **kwargs):
        paths.append(path)
        if path == "/objects/scan": raise HTTPException(status, detail="Scanner rejected upload")
        pytest.fail("No record should be created after failed preflight")
    monkeypatch.setattr(core_client, "core_json", core)
    response = client.post("/reports", headers=CITIZEN, data={"title": "Broken light on the street", "description": "The street light has not worked for several days.", "category": "Hạ tầng", "address": "Test street"},
                           files={"photo": ("photo.png", b"\x89PNG\r\n\x1a\nplaceholder", "image/png")})
    assert response.status_code == status
    assert paths == ["/objects/scan"]
