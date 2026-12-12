# Evaluation for 0.3.0

| Measure | v0.2.0 | v0.3.0 |
|---|---:|---:|
| Exact schemas on earlier requests | 18/24 | 24/24 |
| Correct abstentions on earlier unsupported requests | 2/5 | 5/5 |
| Exact schemas on new challenge requests | 30/35 | 32/35 |
| Correct abstentions on challenge unsupported requests | 8/10 | 10/10 |
| Duplicate F1 on the same 12 labeled pairs | 90.9% | 100% |

The challenge result corresponds to 29 correct labels, one extra label and two missed labels, giving 96.7% precision, 93.5% recall and 95.1% micro-F1. Exact-set accuracy is 91.4%. This is an authored test collection. The earlier mistakes informed development, so the 24 original requests are a regression suite.

For the separate static extraction task with an explicit schema, all 14 fields matched the gold values and their expected source spans on 12 HTML fixtures. The prioritized traversal completed 6/6 tasks in a two-page budget. Breadth-first and depth-first completed 1/6 each. Those tasks share a small synthetic website. Duplicate detection identified all six positive pairs with zero false positives. Real-world rates need independent sites and broader source diversity.

The 100-run resource test used a local HTML page and the field planner. The raw resource report includes Python allocations and CPU/wall time. The test uses zero paid inference calls and excludes electricity and hosting costs.

## Reproduction

After installing the project, run the following from its root.

```sh
python benchmarks/model_eval.py
python benchmarks/model_eval.py --split challenge
python benchmarks/resources.py
python benchmarks/workflows.py
```

For version comparisons, the same evaluator was run against the installed 0.2.0 and 0.3.0 wheels. The training scripts consume only training and development data. The raw JSON files in `benchmarks/` include the measured results, wheel comparisons and query errors. Timing measurements vary across runs.
