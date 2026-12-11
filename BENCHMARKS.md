# Fixture benchmark

Install this package, then run `python benchmarks/evaluate.py`. The script
compares exact field values on two bundled HTML pages with five labeled fields.
F1 is the harmonic mean of field precision and recall. Evidence coverage is
the fraction of returned fields with at least one evidence row.

| Run | Precision | Recall | F1 |
|---|---:|---:|---:|
| Static extractor | 1.000 | 1.000 | 1.000 |
| Title-only baseline | 1.000 | 0.400 | 0.571 |

DRISHTI returned five correct fields with evidence for all five. Median local
execution time was 0.292 ms over 102 runs on Linux x86_64 with Python 3.12.16.
The dataset tests the contract and gives no estimate of general website
accuracy. Browser navigation, cost and duplicate metrics await those features.
