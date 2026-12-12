# Engineering decisions

- Use the Python standard library for the static release. The Windows sample
  runs without a browser download or package installation.
- Keep local HTML input explicit and outside the network URL code path.
- Keep query processing deterministic with token cosine ranking. Future
  semantic ranking can use the same scored-passage boundary.
- Keep real HTTP transport behind the access policy. Tests exercise it at
  deterministic boundaries without hitting arbitrary sites.
- Use MIT for this source release. Runtime code uses the Python standard
  library. Fixture documents were authored for this project.

## Model development build

Use independent native-Python logistic classifiers so a Windows laptop can infer and refit the planner without binary ML dependencies. Field names and content queries remain separate. Store experience in SQLite and transmit optional memory through a versioned, authenticated interface. Use a bounded subprocess for Linux PDF parsing. Keep browser execution experimental until its real integration test passes.

Retain the existing MIT license for project code, authored fixtures and trained parameters. The core wheel contains project files and uses the Python standard library. Optional dependencies are installed separately. Installed distribution metadata identifies FastAPI and Pydantic as MIT, Uvicorn as BSD-3-Clause and HTTPX as BSD. The optional pypdf parser is BSD-3-Clause and Playwright is Apache-2.0. Chromium is downloaded separately.

## Version 0.3.0

The planner uses 170 labeled instructions and 39 development examples. The original 24 prompts remain a regression set. New challenge data were written before the revised model was trained. The navigation scorer now checks the page content outside links and menus. Journal upgrades are transactional and existing exact hashes survive.
