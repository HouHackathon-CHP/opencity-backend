# SPDX-FileCopyrightText: 2026 HouHackathon-CHP
# SPDX-License-Identifier: Apache-2.0

"""Connected mode delegates identity through the gateway without the core secret."""

import asyncio
import httpx

from app.core import config, core_client
from app.core.security import Caller


def test_connected_core_calls_use_scoped_token_and_ai_keeps_app_secret(monkeypatch):
    monkeypatch.setattr(config, "CONNECTION_TOKEN", "dxapp.test.credential")
    monkeypatch.setattr(config, "CORE_GATEWAY_URL", "http://gateway:8000")
    monkeypatch.setattr(config, "INTERNAL_SECRET", "application-only-secret")
    requests = []
    def send(request):
        requests.append(request)
        return httpx.Response(200, json={"ok": True})
    original = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: original(transport=httpx.MockTransport(send), **kwargs))
    identity = Caller("alice", "demo", frozenset({"citizen"}))
    asyncio.run(core_client.core_json(config.DATA_URL, "/records", identity))
    asyncio.run(core_client.core_json(config.WORKFLOW_URL, "/instances", identity))
    asyncio.run(core_client.core_json(config.AI_URL, "/analyze", identity, "POST", json_body={"text": "hello"}))
    assert [r.url.path for r in requests] == ["/api/data/records", "/api/workflow/instances", "/analyze"]
    for request in requests[:2]:
        assert request.headers["authorization"] == "Bearer dxapp.test.credential"
        assert "x-internal-secret" not in request.headers
        assert request.headers["x-dxos-user"] == "alice"
    assert requests[2].headers["x-internal-secret"] == "application-only-secret"
    assert "authorization" not in requests[2].headers


def test_business_admin_is_mapped_to_report_operator_before_gateway_role_capping(monkeypatch):
    monkeypatch.setattr(config, "INTERNAL_SECRET", "application-only-secret")
    identity = Caller("administrator", "demo", frozenset({"admin"}))
    assert "operator" in core_client.core_headers(identity)["X-DXOS-Roles"].split(",")


def test_registration_preserves_local_settings_without_logging_credentials(tmp_path, monkeypatch, capsys):
    import importlib.util
    import io
    import json
    from pathlib import Path
    import sys

    path = Path(__file__).resolve().parents[1] / "scripts/register_connection.py"
    specification = importlib.util.spec_from_file_location("register_connection_test", path)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    (tmp_path / "integration").mkdir()
    manifest = {"id": "opencity", "scopes": ["records.read"]}
    (tmp_path / "integration/manifest.json").write_text(json.dumps(manifest))
    (tmp_path / ".env").write_text("# Existing settings\nWAQI_API_TOKEN=keep-existing-value\n")
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["register_connection.py"])
    monkeypatch.setenv("DXOS_TOKEN", "administrator-token")
    def respond(request, **kwargs):
        assert request.headers["Authorization"] == "Bearer administrator-token"
        result = {"upstream_secret": "private-forward-key"} if request.full_url.endswith("applications") else {
            "id": "credential-1", "token": "private-app-token"}
        return io.StringIO(json.dumps(result))
    monkeypatch.setattr(module, "urlopen", respond)
    module.main()
    saved = (tmp_path / ".env").read_text()
    assert "WAQI_API_TOKEN=keep-existing-value" in saved
    assert "OPENCITY_GATEWAY_SECRET=private-forward-key" in saved
    assert "DXOS_CONNECTION_TOKEN=private-app-token" in saved
    output = capsys.readouterr().out
    assert "private-forward-key" not in output and "private-app-token" not in output
