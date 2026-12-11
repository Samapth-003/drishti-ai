"""Evaluate exact field matches and evidence on labeled, authored HTML fixtures."""

import json
from pathlib import Path
import re
from statistics import median
from time import perf_counter

from drishti import extract


DATASETS = Path(__file__).resolve().parents[1] / "datasets"
FIELDS = ["title", "summary", "publication_timestamp", "tables"]


def title_only(source):
    match = re.search(r"<title>([^<]+)</title>", source.read_text(encoding="utf-8"))
    return {"title": match[1]} if match else {}


def run(cases, method):
    returned = expected_count = correct = 0
    for case in cases:
        truth = case["expected"]
        predicted = method(DATASETS / case["file"])
        returned += len(predicted)
        expected_count += len(truth)
        correct += sum(key in truth and value == truth[key] for key, value in predicted.items())
    precision = correct / returned if returned else 0.0
    recall = correct / expected_count if expected_count else 0.0
    return {
        "fields_expected": expected_count,
        "fields_returned": returned,
        "fields_correct": correct,
        "precision": precision,
        "recall": recall,
        "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
    }


def main():
    cases = json.loads((DATASETS / "expected.json").read_text(encoding="utf-8"))
    timings, evidence_counts = [], []

    def drishti(source):
        start = perf_counter()
        result = extract(file=source, fields=FIELDS)
        timings.append((perf_counter() - start) * 1000)
        evidence_counts.append(len({item["field"] for item in result["evidence"]}))
        return result["data"]

    scores = run(cases, drishti)
    evidence_coverage = sum(evidence_counts) / scores["fields_returned"]
    for _ in range(50):
        for case in cases:
            drishti(DATASETS / case["file"])
    return {
        "fixtures": len(cases),
        "drishti": scores,
        "title_only": run(cases, title_only),
        "field_evidence_coverage": evidence_coverage,
        "median_ms": round(median(timings), 3),
        "timed_runs": len(timings),
    }


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
