"""Fit five one-vs-rest logistic classifiers and select a threshold on development data."""
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from drishti.html import FIELDS
from drishti.intent import features, scores


def train():
    train_path = ROOT / "datasets/intent_train.json"
    rows = json.loads(train_path.read_text(encoding="utf-8"))
    dev = json.loads((ROOT / "datasets/intent_dev.json").read_text(encoding="utf-8"))
    rng = random.Random(17)
    vectors = [(features(row["instruction"]), set(row["fields"])) for row in rows]
    params = {"version": 2, "training_sha256": hashlib.sha256(train_path.read_text(encoding="utf-8").encode("utf-8")).hexdigest(), "classes": {}}
    for label in FIELDS:
        bias, weights = -1.0, defaultdict(float)
        for epoch in range(60):
            rng.shuffle(vectors)
            step = 0.35 / (1.0 + 0.025 * epoch)
            for vector, labels in vectors:
                logit = bias + sum(x * weights[key] for key, x in vector.items())
                residual = (label in labels) - 1.0 / (1.0 + math.exp(-logit))
                bias += step * residual
                for key, x in vector.items():
                    weights[key] += step * (residual * x - 0.0005 * weights[key])
        params["classes"][label] = {"bias": round(bias, 8), "weights": {k:round(w, 8) for k,w in weights.items()}}
    observations = [(scores(params, row["instruction"]), set(row["fields"])) for row in dev]
    def objective(threshold):
        correct = predicted = expected = exact = 0
        for margins, truth in observations:
            selected = {label for label in FIELDS if margins[label] >= threshold}
            correct += len(selected & truth)
            predicted += len(selected)
            expected += len(truth)
            exact += selected == truth
        return (exact, 2*correct/(predicted+expected), -abs(threshold))
    params["threshold"] = max((i/10 for i in range(-35, 21)), key=objective)
    return params


if __name__ == "__main__":
    target = ROOT / "src/drishti/models/intent.json"
    target.write_text(json.dumps(train(), sort_keys=True, separators=(",", ":"))+"\n",encoding="utf-8")
    print(target.name)
