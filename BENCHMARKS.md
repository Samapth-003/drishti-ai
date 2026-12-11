# Reproducible evaluation

## Held-out instruction planning and extraction

| Measure | Result |
|---|---:|
| Exact schema | 18/24 requests (75.0%) |
| Predicted labels, correct / returned | 22/28 (78.6% precision) |
| Gold labels recovered | 22/23 (95.7% recall) |
| Micro-F1 | 86.3% |
| Correct abstentions on unsupported requests | 2/5 |
| Static extraction with explicit field schemas | 14/14 exact field values over 12 pages |
| Independent source span coverage | 14/14 returned fields |
| Priority navigation | 6/6 tasks within two page fetches |
| Breadth-first and depth-first on the same tasks | 1/6 each |
| Duplicate F1 | 90.9% (5 true positives, 1 missed, 0 false positives, 6 true negatives) |

Field accuracy above measures the extractor with a supplied schema. Schema inference is scored independently. The older two-page smoke benchmark also ran, including its title-only baseline. The 12-page extraction fixtures exercise known metadata and table rules. One site with six labeled links makes the navigation score especially sensitive to anchor wording. All fixtures are authored. None of these samples is a representative measure of the public web.

The resource run executed 100 local extractions with no network or paid model calls. See `benchmarks/resource_results.json` for allocation, CPU and wall-time readings. This excludes hardware, power and hosting costs.

## Reproduction

Install the wheel or use the src directory on PYTHONPATH. Run `python benchmarks/model_eval.py`, `python benchmarks/resources.py` and `python benchmarks/workflows.py`. Full query-level outcomes and raw measurements are in the matching JSON files under `benchmarks/`. Training uses the training and development files only. Held-out results were recorded after parameter selection.
