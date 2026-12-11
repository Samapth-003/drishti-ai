# Progress

| Area | Verified work | Source |
|---|---|---|
| Static extraction | Semantic HTML traversal, metadata parsing, simple tables and cosine-ranked passages | `src/drishti/html.py` |
| Access policy | Public address validation, same-origin redirects, robots matching and response bounds | `src/drishti/policy.py`, `tests/test_policy.py` |
| Output | Versioned result, SHA-256, evidence and explicit missing-field status | `src/drishti/engine.py` |
| Execution | Installed CLI, local fixture and executable regression tests | `pyproject.toml`, `run.cmd`, `tests/` |

Benchmark and environment limitations appear in [BENCHMARKS.md](BENCHMARKS.md)
and [TEST_REPORT.md](TEST_REPORT.md). The next implementation task is a browser
adapter with a controlled, JavaScript-rendered test page.
