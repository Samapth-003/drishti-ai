# Executed verification

CPython 3.12.16 with installed API and document extras: 48 passed, 1 optional Chromium test skipped (49 discovered). With the browser test explicitly enabled, the real render did not pass because Chromium could not be installed. CPython 3.13.5 with stdlib only: 43 passed, 6 optional cases skipped.

The integration demo used real HTTP on loopback, fixture site navigation, a fresh SQLite database and a simulated endpoint outage after server shutdown. It checked a retry, recovered strategy, isolation of the optional service and evidence-backed success without the service.

Source line execution: 889/1040 (85.5%) on CPython 3.12 x86-64 Linux. The included stdlib measurement counts executed bytecode line locations across the unittest runner and non-isolated Python child processes. Isolated workers are included in the denominator. This measure differs from branch coverage.

Base wheels were built from source and exercised from a clean virtual environment. See `benchmarks/` for evaluation outputs. The configured GitHub Actions matrix and Docker image have not been executed here. ARM64 Windows requires native validation.
