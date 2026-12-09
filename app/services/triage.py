# SPDX-FileCopyrightText: 2026 HouHackathon-CHP
# SPDX-License-Identifier: Apache-2.0

"""Prepare tenant-scoped report data for the separate OpenCity AI service."""

import logging
from fastapi import HTTPException

from app.core import config, core_client
from app.core.security import Caller
from app.repositories.reports import reviewed_urgencies, save_triage_suggestion, triage_suggestion_for
from app.services.reports import get_report_record, visible_report_views

logger = logging.getLogger("opencity.triage")


def report_text(report: dict) -> str:
    return " ".join(str(report.get(field) or "") for field in ("title", "description"))[:2000]


async def generate_suggestion(report_id: str, identity: Caller) -> dict:
    record = await get_report_record(report_id, identity)
    reports = await visible_report_views(identity)
    target = next((item for item in reports if item["id"] == report_id), None)
    if target is None:
        raise HTTPException(status_code=404, detail="Report not found")
    if target["state"] == "resolved":
        raise HTTPException(status_code=409, detail="Resolved reports need no triage")
    others = sorted((item for item in reports if item["id"] != report_id and len(report_text(item).strip()) >= 3),
                    key=lambda item: item.get("created_at") or "", reverse=True)
    examples = [{"label": item["assigned_unit"], "text": report_text(item)}
                for item in others if item["assigned_unit"] in config.VALID_UNITS]
    reviews = reviewed_urgencies(identity.tenant, [item["id"] for item in others])
    urgency_examples = [{"label": reviews[(item["id"], item["updated_at"])], "text": report_text(item)}
                        for item in others if (item["id"], item.get("updated_at")) in reviews]
    candidates = [
        {
            "id": item["id"],
            "text": report_text(item),
            "latitude": item.get("latitude"),
            "longitude": item.get("longitude"),
            "created_at": item.get("created_at"),
        }
        for item in others[:150]
    ]
    analysis = await core_client.core_json(
        config.AI_URL, "/analyze", identity, "POST",
        json_body={
            "text": report_text(target),
            "labels": sorted(config.VALID_UNITS),
            "examples": examples[:120],
            "candidates": candidates,
            "latitude": target.get("latitude"),
            "longitude": target.get("longitude"),
            "created_at": target.get("created_at"),
        },
    )
    ranked = analysis.get("ranked_labels")
    if (not isinstance(ranked, list) or not ranked or
            ranked[0].get("label") not in config.VALID_UNITS):
        raise HTTPException(status_code=502, detail="AI service returned an invalid unit")
    if not analysis.get("signals"):
        analysis["suggested_unit"] = "unassessed"
    urgency = await core_client.core_json(
        config.AI_URL, "/analyze", identity, "POST",
        json_body={
            "text": report_text(target),
            "labels": ["high", "normal", "low"],
            "examples": urgency_examples[:120],
        },
    )
    urgency_ranked = urgency.get("ranked_labels")
    if (not isinstance(urgency_ranked, list) or not urgency_ranked or
            urgency_ranked[0].get("label") not in {"high", "normal", "low"}):
        raise HTTPException(status_code=502, detail="AI service returned an invalid urgency")
    analysis["urgency"] = urgency_ranked[0]["label"] if urgency.get("signals") else "unassessed"
    analysis["urgency_ranked"] = urgency_ranked
    return save_triage_suggestion(identity, report_id, record["updated_at"], analysis)


async def latest_suggestion(report_id: str, identity: Caller) -> dict:
    record = await get_report_record(report_id, identity)
    suggestion = triage_suggestion_for(identity.tenant, report_id)
    if suggestion is None:
        raise HTTPException(status_code=404, detail="No triage suggestion yet")
    return {**suggestion, "stale": suggestion["source_updated_at"] != record["updated_at"]}


async def auto_triage_new_report(report_id: str, tenant: str, created_by: str) -> dict | None:
    """Triggered automatically when a citizen submits a new report.

    Uses dispatcher permissions to analyze the report with Multilingual E5 Small:
    - 4 municipal routing units
    - 3 urgency levels (high / normal / low)
    - Spatiotemporal deduplication against recent candidate reports
    """
    try:
        system_caller = Caller(
            user="ai-triage-daemon",
            tenant=tenant,
            roles=frozenset({"reports_dispatcher", "operator", "citizen"}),
        )
        return await generate_suggestion(report_id, system_caller)
    except Exception as exc:
        logger.warning("Automatic AI triage for report %s failed (non-blocking): %s", report_id, exc)
        return None

