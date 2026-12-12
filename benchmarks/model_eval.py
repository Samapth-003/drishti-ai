"""Evaluate the installed planner and static extraction on disjoint, authored fixtures."""
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from drishti import extract
from drishti.intent import plan

DATA = Path(__file__).resolve().parents[1]/"datasets"


def run(split="test"):
    rows = json.loads((DATA/f"intent_{split}.json").read_text(encoding="utf-8"))
    train_dev = [r["instruction"] for split in ("train","dev") for r in
                 json.loads((DATA/f"intent_{split}.json").read_text(encoding="utf-8"))]
    assert set(train_dev).isdisjoint(r["instruction"] for r in rows)
    tp = fp = fn = exact = abstained = negatives = 0
    errors, latency = [], []
    for row in rows:
        start = perf_counter()
        actual = set(plan(row["instruction"]))
        latency.append((perf_counter()-start)*1000)
        truth = set(row["fields"])
        tp += len(actual & truth)
        fp += len(actual - truth)
        fn += len(truth - actual)
        exact += actual == truth
        negatives += not truth
        abstained += not actual and not truth
        if actual != truth:
            errors.append({"instruction":row["instruction"],"expected":sorted(truth),"predicted":sorted(actual)})
    field_tp = returned = expected = supported = 0
    html_cases = json.loads((DATA/"extraction_test.json").read_text(encoding="utf-8"))
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/"sample.html"
        for case in html_cases:
            path.write_text(case["html"],encoding="utf-8")
            result = extract(file=path,fields=case["fields"],query=case.get("query",""))
            values = result["data"]
            field_tp += sum(k in values and values[k]==v for k,v in case["expected"].items())
            expected += len(case["expected"])
            returned += len(values)
            # Independent gold annotation of source spans for each field, including table cells.
            for field in values:
                spans = [e["text"] for e in result["evidence"] if e["field"]==field and e["locator"]]
                supported += bool(spans) and spans==case["source_spans"].get(field)
    return {"instructions":len(rows),"exact_sets":exact,"correct_labels":tp,"false_positives":fp,
            "false_negatives":fn,"micro_f1":2*tp/(2*tp+fp+fn),"precision":tp/(tp+fp),"recall":tp/(tp+fn),
            "correct_abstentions":abstained,"unsupported":negatives,"median_plan_ms":round(median(latency),3),
            "errors":errors,"static":{"pages":len(html_cases),"expected":expected,"returned":returned,
            "correct":field_tp,"precision":field_tp/returned,"recall":field_tp/expected,
            "f1":2*field_tp/(returned+expected),"evidence_supported":supported,"coverage":supported/returned}}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=("test", "challenge"), default="test")
    print(json.dumps(run(parser.parse_args().split), indent=2))
