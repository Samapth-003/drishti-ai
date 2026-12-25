# Changelog

## Unreleased

- robots.txt: an empty `Disallow:` now closes its group. Rules for another bot no longer block DRISHTI on sites that allow everyone.
- JSON values holding an unpaired surrogate are skipped, and requests with invalid Unicode return HTTP 422 instead of 500.
- The CLI reports an unusable `--state` database as an error message instead of a traceback.
- Installation steps no longer point at a wheel that is absent from the GitHub repository. Launcher line endings are normalized.

## 0.3.0 development build

- Retrained the planner, extracted simple topic phrases, preserved static evidence after rendering and added JSON-LD article metadata. Improved near-duplicate detection and protected changed figures and selected negations.
- Rechecked offline upgrades and both evaluation splits.

## 0.2.0 development build

- Trained multilabel field planning, PDF/CSV/JSON support, bounded discovery, observation journal, API and optional memory bridge.
- Added reproducible training, held-out evaluation and source distributions.

## 0.1.0

- Added the first runnable DRISHTI implementation, with a command-line
  interface, Python SDK, sample inputs, and a VS Code debug configuration.
