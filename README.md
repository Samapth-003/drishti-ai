# DRISHTI AI 0.3.0

DRISHTI maps an English instruction to a field schema, extracts supported values and returns their source locations. The core CLI and trained model run offline on Python 3.12+. An HTTPS source uses the access policy described below.

```powershell
.\run.cmd --file datasets/notice.html --instruction "headline and publication date"
```

The included wheel installs without a compiler, model download or paid API. For the optional HTTP service install `.[api]`; for Linux PDF support install `.[documents]` in the activated environment. The experimental local browser adapter uses `.[browser]` plus `python -m playwright install chromium --only-shell`. The optional real-browser test requires a sandboxed Chromium runtime.

[Model, capabilities, API and integration](docs/models.md) · [Measured results](BENCHMARKS.md) · [Known issues](KNOWN_ISSUES.md)

## Changes in 0.3.0

The offline planner was retrained on 170 instructions. It can pick a topic out of a request such as `find paragraphs about freight`. An explicit query overrides this topic. Static fields survive a partial browser render, and a single article in JSON-LD can supply missing metadata. The journal adds numeric and negation checks when detecting near duplicates.

## Run in VS Code

Open this folder, then open a PowerShell terminal.

```powershell
.\run.cmd
py -3 scripts/check.py
```

The default run uses `datasets/notice.html`. For other inputs, pass arguments to
the same script.

```powershell
.\run.cmd --file C:\path\to\notice.html --field title --field publication_timestamp
.\run.cmd --url https://example.com/ --field title
.\run.cmd --file datasets/notice.html --query "when is maintenance" --field passages
```

For package development, create a virtual environment and select it as your
interpreter in VS Code. These commands work without PowerShell activation.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe benchmarks/evaluate.py
```

On Linux and macOS use `python3` to create the environment and use
`.venv/bin/python` in its remaining commands. The installed `drishti` command
takes the same arguments as `python -m drishti`. Select the **DRISHTI sample**
debug configuration for the offline example.

## Python SDK

```python
from drishti import extract

result = extract(file="datasets/notice.html", fields=["title", "publication_timestamp"])
print(result["data"])
print(result["evidence"])
```

Use `url=` for a public HTTPS page or `file=` for a local HTML, CSV, JSON or supported PDF file.
Exactly one is required. See [the contract](docs/architecture.md) for supported
fields, outcomes, evidence and access policy.

## Docker

```sh
docker build -t drishti-ai .
docker run --rm drishti-ai
docker run --rm drishti-ai --url https://example.com/ --field title
```

## Troubleshooting

- If Python is missing, confirm `py -3 --version` in a new VS Code terminal.
  Once a local `.venv` exists, `run.cmd` uses it automatically.
- Quote paths with spaces. Use a UTF-8 `.html` file for the offline command.
- For a failed or partial URL extraction, inspect `error`, `missing_fields`
  and `steps` in the output. Some sites need a browser or restrict crawl access.

## Install and evaluation

From the project folder in PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe scripts/check.py
.\.venv\Scripts\python.exe benchmarks/model_eval.py
```

Run `python scripts/train.py` from this project to refit the included parameters. Reinstall the project or use its source tree after retraining. Use `python scripts/line_profile.py` to reproduce the stdlib line-execution measurement. Model tests check deterministic retraining. The automated results are from Linux x86-64. Windows and ARM64 have separate validation gates.

The downloadable source snapshot is a development build based on `Samapth-003/drishti-ai` at `42ecc4aaf1c712b5ffebd8cbcc50bb90fdbc5f1d`. Changes and remaining release gates are tracked in [PROGRESS.md](PROGRESS.md).

The release ZIP also includes `repository.bundle`, with local commits for this development snapshot, and a prebuilt wheel under `dist/`. Neither file is stored in the GitHub repository. With the ZIP, use `git clone -b development-0.3 repository.bundle my-checkout` to open that history, or `python -m pip install --no-index` with the wheel's path to install offline.
