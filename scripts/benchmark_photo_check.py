# SPDX-FileCopyrightText: 2026 HouHackathon-CHP
# SPDX-License-Identifier: Apache-2.0
"""Score a labelled local manifest with OpenCity's production VLM prompts."""

import argparse
import asyncio
import json
import math
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

import httpx

from app.services.photo_check import _infer, prepare_image

LABELS = ("supports", "mismatch", "insufficient")


async def evaluate(manifest: Path, model: str) -> dict:
    cases = json.loads(manifest.read_text(encoding="utf-8"))
    if {case["expected"] for case in cases} != set(LABELS):
        raise ValueError("Manifest must cover all three verdicts")
    prepared = {}
    outputs = []
    for case in cases:
        name = case["image"]
        if name not in prepared:
            path = (manifest.parent / name).resolve()
            if not path.is_relative_to(manifest.parent.resolve()):
                raise ValueError("Specify an image under the manifest directory")
            prepared[name] = prepare_image(path.read_bytes())
        started = time.perf_counter()
        try:
            verdict = await _infer(case["title"], case["description"], prepared[name])
            prediction, evidence = verdict.status, verdict.evidence
        except (ValueError, httpx.HTTPError, KeyError, IndexError, TypeError) as exc:
            prediction, evidence = "unavailable", type(exc).__name__
        latency = round(time.perf_counter() - started, 3)
        outputs.append({
            "id": case["id"], "expected": case["expected"], "predicted": prediction,
            "seconds": latency, "evidence": evidence,
        })
        print(f"{model} {case['id']}: {case['expected']} -> {prediction} ({latency:.3f}s)",
              file=sys.stderr, flush=True)

    confusion = Counter((row["expected"], row["predicted"]) for row in outputs)
    per_label = {}
    for label in LABELS:
        true_positives = confusion[label, label]
        actual = sum(count for (truth, _), count in confusion.items() if truth == label)
        guessed = sum(count for (_, guess), count in confusion.items() if guess == label)
        per_label[label] = {
            "correct": true_positives, "total": actual,
            "precision": true_positives / guessed if guessed else 0,
            "recall": true_positives / actual,
            "f1": 2 * true_positives / (actual + guessed),
        }
    latency = sorted(row["seconds"] for row in outputs)
    return {
        "model": model, "cases": len(outputs), "photos": len(prepared),
        "correct": sum(confusion[label, label] for label in LABELS),
        "macro_f1": statistics.mean(scores["f1"] for scores in per_label.values()),
        "false_mismatch_on_supports": confusion["supports", "mismatch"],
        "false_mismatch_on_insufficient": confusion["insufficient", "mismatch"],
        "unavailable": sum(count for (_, guess), count in confusion.items() if guess == "unavailable"),
        "latency_seconds": {"median": statistics.median(latency), "p95": latency[math.ceil(.95 * len(latency)) - 1]},
        "by_label": per_label, "rows": outputs,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--model", required=True)
    args = parser.parse_args()
    print(json.dumps(asyncio.run(evaluate(args.manifest, args.model)), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
