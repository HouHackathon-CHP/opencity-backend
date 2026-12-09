# SPDX-FileCopyrightText: 2026 HouHackathon-CHP
# SPDX-License-Identifier: Apache-2.0

"""Freeze one observed reading and its advisory AI result into a Core business case."""

from contextlib import closing
import hashlib
import json

from fastapi import HTTPException
from app.core import config
from app.core.core_client import core_json
from app.core.security import Caller, require_manager
from app.repositories.air_quality import air_quality_db
from app.services.air_quality import get_station_detail

PACKAGE = "opencity-environment"


async def create_response(code: str, note: str, identity: Caller):
    require_manager(identity, "air_quality")
    delegated = Caller(identity.user, identity.tenant, identity.roles | {"air_quality_operator"}, identity.unit)
    # Check that the separately installed package is available before inference.
    await core_json(config.WORKFLOW_URL, f"/apps/packages/{PACKAGE}/models/response/form", delegated)
    station = get_station_detail(code, identity)
    reading = station["latest_reading"]
    if station["status"] != "active" or not reading:
        raise HTTPException(409, detail="An active station with a real reading is required")
    key = hashlib.sha256(json.dumps([identity.tenant, identity.user, reading["id"]]).encode()).hexdigest()
    with closing(air_quality_db()) as db:
        db.execute("CREATE TABLE IF NOT EXISTS environment_drafts (tenant TEXT, id TEXT, payload TEXT NOT NULL, PRIMARY KEY (tenant, id))")
        saved = db.execute("SELECT payload FROM environment_drafts WHERE tenant=? AND id=?", (identity.tenant, key)).fetchone()
    if saved:
        payload = json.loads(saved["payload"])
    else:
        source = {"station": {k: station[k] for k in ("code", "name", "address", "latitude", "longitude")}, "reading": reading}
        text = f"{station['name']}. AQI {reading['aqi']}. {note}"[:4000]
        try:
            assessment = await core_json(config.INTELLIGENCE_URL, "/classify", delegated, "POST", json_body={
                "text": text, "labels": ["inspection", "monitor"], "examples": [
                    {"label": "inspection", "text": "Đề nghị kiểm tra nguồn phát thải và xác minh số đo ô nhiễm"},
                    {"label": "monitor", "text": "Tiếp tục theo dõi trạm và đối chiếu số đo trong các kỳ sau"}]})
        except HTTPException as exc:
            if exc.status_code not in {502, 503, 504}:
                raise
            assessment = {"status": "unavailable", "advisory": True, "requires_human_review": True}
        payload = {"title": f"Đánh giá AQI · {station['name']}"[:500], "station_code": code,
                   "reading_id": reading["id"], "recorded_at": reading["recorded_at"], "aqi": reading["aqi"],
                   "source_snapshot": json.dumps(source, ensure_ascii=False, sort_keys=True),
                   "ai_request_id": assessment.get("request_id", ""),
                   "ai_assessment": json.dumps(assessment, ensure_ascii=False, sort_keys=True), "response_notes": note}
        # Concurrent retries converge on the first frozen payload before Core's idempotent start.
        with closing(air_quality_db()) as db, db:
            db.execute("INSERT OR IGNORE INTO environment_drafts (tenant, id, payload) VALUES (?, ?, ?)",
                       (identity.tenant, key, json.dumps(payload, ensure_ascii=False)))
            payload = json.loads(db.execute("SELECT payload FROM environment_drafts WHERE tenant=? AND id=?", (identity.tenant, key)).fetchone()["payload"])
    case = await core_json(config.WORKFLOW_URL, f"/apps/packages/{PACKAGE}/models/response/cases", delegated, "POST",
                           json_body={"payload": payload}, idempotency_key=key)
    return {"id": case["id"], "package": PACKAGE, "state": case["state"], "ai_request_id": payload["ai_request_id"],
            "url": "/apps?case=" + case["id"]}
