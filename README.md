# DRISHTI AI

DRISHTI 0.1.0 extracts structured information from static HTML. It reports
matched source text, DOM locators, and missing fields in JSON. It runs on
Python 3.12 or newer and uses the standard library at runtime.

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

Use `url=` for a public HTTPS page or `file=` for a local UTF-8 HTML file.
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
