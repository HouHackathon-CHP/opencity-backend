# SPDX-FileCopyrightText: 2026 HouHackathon-CHP
# SPDX-License-Identifier: Apache-2.0
"""Join approved, redacted snapshots to human review labels for offline training."""

import argparse
import json
import os
import sqlite3
import tempfile
import unicodedata
from contextlib import closing
from pathlib import Path


SOURCE_FIELDS = ("id", "provenance_ref", "training_permission_ref", "privacy_review_ref")
REPORT_FIELDS = ("id", "source_id", "source_record_ref", "incident_id", "split", "text")
SPLITS = {"train", "validation", "test"}


def required_text(row, key):
    value = row.get(key)
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"Missing or invalid {key}")
    return value


def rows_for(approved, key):
    rows = approved.get(key)
    if not isinstance(rows, list) or not rows or not all(isinstance(row, dict) for row in rows):
        raise ValueError(f"Expected a nonempty {key} array of objects")
    return rows


def build_manifest(connection, tenant, approved):
    if not isinstance(approved, dict):
        raise ValueError("Expected an approved snapshots object")

    sources = [{key: required_text(row, key) for key in SOURCE_FIELDS} for row in rows_for(approved, "sources")]
    source_ids = {source["id"] for source in sources}
    if len(source_ids) != len(sources):
        raise ValueError("Source IDs must be unique")

    by_record = {}
    pseudonyms, source_records = set(), set()
    incident_splits, text_splits = {}, {}
    for approved_row in rows_for(approved, "reports"):
        row = {key: required_text(approved_row, key) for key in REPORT_FIELDS}
        record_id = required_text(approved_row, "record_id")
        version = required_text(approved_row, "source_updated_at")
        source_key = (row["source_id"], row["source_record_ref"])
        if record_id in by_record or row["id"] in pseudonyms or source_key in source_records:
            raise ValueError("Report IDs and source references must be unique")
        if record_id in (row["id"], row["source_record_ref"]):
            raise ValueError("Use pseudonyms for report IDs and source record references")
        if row["source_id"] not in source_ids or row["split"] not in SPLITS:
            raise ValueError("Unknown source or split")
        split = row["split"]
        normalized = " ".join(unicodedata.normalize("NFKC", row["text"]).casefold().split())
        if incident_splits.setdefault(row["incident_id"], split) != split or text_splits.setdefault(normalized, split) != split:
            raise ValueError("An incident or normalized text crosses splits")
        source_records.add(source_key)
        pseudonyms.add(row["id"])

        row["category"] = None
        if approved_row.get("category") is not None:
            row["category"] = required_text(approved_row, "category")
            row["category_review_ref"] = required_text(approved_row, "category_review_ref")
        row["urgency"] = None
        review = connection.execute(
            """SELECT urgency, reviewed_at FROM urgency_reviews
               WHERE tenant = ? AND report_id = ? AND source_updated_at = ?""",
            (tenant, record_id, version),
        ).fetchone()
        if review:
            row["urgency"], reviewed_at = review
            row["urgency_review_ref"] = f"opencity:urgency:{row['id']}:{reviewed_at}"
        by_record[record_id] = (version, row)

    pairs = []
    reviews = connection.execute(
        """SELECT report_id, similar_report_id, source_updated_at, similar_updated_at, is_duplicate, reviewed_at
           FROM duplicate_training_reviews WHERE tenant = ? ORDER BY report_id, similar_report_id""",
        (tenant,),
    )
    for left_id, right_id, left_version, right_version, verdict, reviewed_at in reviews:
        if left_id not in by_record or right_id not in by_record:
            continue
        left_snapshot, left = by_record[left_id]
        right_snapshot, right = by_record[right_id]
        if (left_version, right_version) != (left_snapshot, right_snapshot):
            continue
        if left["split"] != right["split"]:
            raise ValueError("A reviewed pair crosses splits")
        duplicate = bool(verdict)
        if duplicate != (left["incident_id"] == right["incident_id"]):
            raise ValueError("A reviewed pair conflicts with the approved incident IDs")
        pairs.append({
            "left_id": left["id"],
            "right_id": right["id"],
            "duplicate": duplicate,
            "review_ref": f"opencity:duplicate:{left['id']}:{right['id']}:{reviewed_at}",
        })

    return {
        "schema_version": 2,
        "sources": sources,
        "reports": [row for _, row in by_record.values()],
        "pairs": pairs,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True, help="Report routing SQLite database or consistent backup")
    parser.add_argument("--tenant", required=True, help="Tenant whose reviews may be exported")
    parser.add_argument("--approved", type=Path, required=True, help="Private JSON of reviewed, redacted source snapshots")
    parser.add_argument("--output", type=Path, required=True, help="New private manifest file")
    args = parser.parse_args()
    try:
        required_text(vars(args), "tenant")
        approved = json.loads(args.approved.read_text(encoding="utf-8"))
        uri = args.db.resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as connection:
            connection.execute("BEGIN")
            manifest = build_manifest(connection, args.tenant, approved)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=args.output.parent, delete=False) as output:
            temporary = Path(output.name)
        try:
            temporary.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            os.link(temporary, args.output)
        finally:
            temporary.unlink()
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(1, f"Export failed: {exc}\n")
    print(f"Exported {len(manifest['reports'])} approved reports and {len(manifest['pairs'])} reviewed pairs.")


if __name__ == "__main__":
    main()
