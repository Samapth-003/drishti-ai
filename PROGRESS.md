# Development build 0.3.0

Retrained the planner, extracted simple topic phrases, preserved static evidence after rendering and added JSON-LD article metadata. Improved near-duplicate detection and protected changed figures and selected negations.

The planner uses 170 labeled instructions and 39 development examples. The original 24 prompts remain a regression set. New challenge data were written before the revised model was trained. The navigation scorer now checks the page content outside links and menus. Journal upgrades are transactional and existing exact hashes survive.

The main changes are in `src/drishti/intent.py`, `engine.py`, `html.py`, `navigation.py`, `observations.py`, `memory.py`, `scripts/train.py` and `tests/test_intelligence.py`.

56 passed and 1 optional browser case skipped under Python 3.12.16. Python 3.13.5 passed 51 and skipped 6 optional cases in the standard-library environment.

The old journal retained the original page digest and returned exact after upgrading the CLI. The installed model returned the expected title and offset-aware publication timestamp.

Run the real-browser job for this branch and collect separately labeled pages from multiple permitted sites. See [measured results](BENCHMARKS.md) and [open issues](KNOWN_ISSUES.md).
