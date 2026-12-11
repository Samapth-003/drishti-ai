# Development build 0.2.0

Trained multilabel field planning, PDF/CSV/JSON support, bounded discovery, observation journal, API and optional memory bridge.

Training and inference: `scripts/train.py`, `src/drishti/intent.py`, `src/drishti/models/`. Runtime: `engine.py`, `documents.py`, `pdf_worker.py`, `navigation.py`, `observations.py`, `policy.py`, `api.py` and `memory.py`. Experimental browser: `browser.py`, `browser_worker.py`. Fixtures and evidence: `datasets/`, `tests/`, `benchmarks/`.

CPython 3.12.16 with installed API and document extras: 48 passed, 1 optional Chromium test skipped (49 discovered). With the browser test explicitly enabled, the real render did not pass because Chromium could not be installed. CPython 3.13.5 with stdlib only: 43 passed, 6 optional cases skipped.

The integration demo used real HTTP on loopback, fixture site navigation, a fresh SQLite database and a simulated endpoint outage after server shutdown. It checked a retry, recovered strategy, isolation of the optional service and evidence-backed success without the service.

Next action: Run the real inline-JS test with sandboxed Chromium. See [benchmarks](BENCHMARKS.md) and [open gates](KNOWN_ISSUES.md).
