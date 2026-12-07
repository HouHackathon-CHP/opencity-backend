# SPDX-FileCopyrightText: 2026 HouHackathon-CHP
# SPDX-License-Identifier: Apache-2.0
"""Keep tenant, version and privacy boundaries when exporting training labels."""

import json
from contextlib import closing

import pytest

from scripts.export_triage_training import build_manifest


@pytest.fixture
def reviews(monkeypatch, tmp_path):
    from app.core import config
    from app.repositories import reports

    monkeypatch.setattr(config, "REPORT_DB_PATH", str(tmp_path / "routing.sqlite3"))
    return reports


def approved_records():
    source = {
        "id": "municipal",
        "provenance_ref": "batch-1",
        "training_permission_ref": "permission-1",
        "privacy_review_ref": "privacy-1",
        "operator_email": "privacy-office@example.org",
    }
    records = [
        {
            "record_id": f"live-record-{n}",
            "source_updated_at": "v2",
            "id": f"example-{n}",
            "source_id": "municipal",
            "source_record_ref": f"record-ref-{n}",
            "incident_id": f"incident-{min(n, 2)}",
            "split": "train",
            "text": f"Road damaged, inspection note {n}",
            "category": "road_maintenance" if n == 1 else None,
            "category_review_ref": "category-review-1",
            "contact": "resident@example.org",
        }
        for n in range(1, 4)
    ]
    return {"sources": [source], "reports": records}


def test_manifest_only_exports_reviewed_versions_and_allowed_fields(reviews):
    from app.core.security import Caller

    dispatcher = Caller(user="dispatcher-user", tenant="a", roles=frozenset({"reports_dispatcher"}))
    outsider = Caller(user="outside-reviewer", tenant="b", roles=frozenset({"reports_dispatcher"}))
    reviews.save_urgency_review(dispatcher, "live-record-1", "v2", "high")
    reviews.save_urgency_review(dispatcher, "live-record-2", "v1", "low")
    reviews.save_urgency_review(outsider, "live-record-3", "v2", "normal")
    reviews.save_duplicate_review("a", "live-record-1", "live-record-2", False, dispatcher.user, versions=("v2", "v2"))
    reviews.save_duplicate_review("a", "live-record-1", "live-record-3", False, dispatcher.user, versions=("v1", "v2"))
    reviews.save_duplicate_review("b", "live-record-2", "live-record-3", True, outsider.user, versions=("v2", "v2"))

    with closing(reviews.report_db()) as connection:
        manifest = build_manifest(connection, "a", approved_records())

    assert manifest["schema_version"] == 2
    first, second, third = manifest["reports"]
    assert (first["category"], first["category_review_ref"]) == ("road_maintenance", "category-review-1")
    assert (first["urgency"], second["urgency"], third["urgency"]) == ("high", None, None)
    assert first["urgency_review_ref"]
    assert "urgency_review_ref" not in second
    assert "category_review_ref" not in third
    assert len(manifest["pairs"]) == 1
    pair = manifest["pairs"][0]
    assert (pair["left_id"], pair["right_id"], pair["duplicate"]) == ("example-1", "example-2", False)
    assert pair["review_ref"]
    assert not any(value in json.dumps(manifest) for value in (
        "example.org", "live-record-", "dispatcher-user", "outside-reviewer", "source_updated_at",
    ))


@pytest.mark.parametrize(("split", "duplicate", "message"), [
    ("train", True, "incident"),
    ("test", False, "split"),
])
def test_manifest_rejects_inconsistent_pairs(reviews, split, duplicate, message):
    reviews.save_duplicate_review("a", "live-record-1", "live-record-2", duplicate, "dispatcher", versions=("v2", "v2"))
    approved = approved_records()
    approved["reports"][1]["split"] = split
    approved["reports"][2]["split"] = split
    with closing(reviews.report_db()) as connection, pytest.raises(ValueError, match=message):
        build_manifest(connection, "a", approved)
