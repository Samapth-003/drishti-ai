# Instruction planner and extraction contracts

The general-purpose static extractor supports five fields. The trained planner maps an English instruction to a subset of those fields. Use `query` separately for the subject of a passage or table search. A request for a publication date can produce an empty field when the source gives only a modification date. Every returned value originates from the source.

| Input | Values | Location carried with the value |
|---|---|---|
| Static HTML, local or approved public HTTPS | Title, description, explicit publication timestamp, visible passages and simple tables | Parsed DOM path, source text, attribute or cell coordinates |
| UTF-8 CSV | Table | Logical CSV record and column, starting at 1 |
| UTF-8 JSON | Scalar values as passages | RFC 6901 JSON pointer, including escaped keys |
| Text-layer PDF on Linux with the documents extra | Page excerpts | One-based page number |
| Trusted local HTML with `render_local=True` | Experimental inline-JavaScript rendering when fields are missing | Rendered DOM path, input hash and rendered hash; real Chromium verification pending |

## Training procedure

The planner fits five one-vs-rest logistic classifiers on 82 hand-labeled requests. Word and character-trigram counts form length-normalized sparse features. A fixed shuffle seed makes the fitting process repeatable. The development set contains 15 other requests. Its micro-F1 selects one shared decision threshold. Test evaluation uses 24 separately authored requests. Some vocabulary and domains repeat across splits. An empty label set produces `unsupported_instruction`. False positives on unsupported requests remain a documented failure mode. Scores select fields internally. The output's extraction confidence remains null.

The model file is `src/drishti/models/intent.json`. It contains class weights, biases, a threshold, a model version and a training-data digest. The inference interface accepts plain text and returns field names. This build uses English. Updating the navigation journal records experience separately from training those weights.

## SDK

```python
from drishti import extract
from drishti.navigation import discover
from drishti.observations import Observations

journal = Observations(".data/site.sqlite3")
result = extract(file="datasets/notice.html", instruction="headline and publication date", observations=journal)
print(result["plan"], result["data"], result["evidence"])
```

Use `discover(url, topic, fields=("passages",), max_pages=4, order="priority", observations=journal)` for same-host static links. Optional orders are `breadth` and `depth`. A validated live link must exist before a remembered route can influence priority. The result reports attempted URLs, individual page failures, the winning path and evidence. Timing stops new page starts, and each network operation also has its own timeout. DNS and response headers still depend on the transport. There is no browser interaction with login screens, remote tabs or forms.

The journal keeps up to 2,048 page signatures, task summaries and successful route entries per table. It retains source URLs, DOM locations, validation outcomes, timings and hashes. SHA-256 detects identical bytes. A 64-bit SimHash over three-word shingles checks the latest 256 candidate pages for near copies, with a maximum Hamming distance of five. Very short pages receive exact checks only. Comparing locator-tree hashes detects layout changes. A stored route is reused only against the same root DOM fingerprint and requested goal.

## HTTP

Install the API extra and start the factory on loopback. PowerShell commands assume an activated environment.

```powershell
$env:DRISHTI_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(32))"
python -m uvicorn drishti.api:create_app --factory --host 127.0.0.1 --port 8011
```

Send `Authorization: Bearer <token>`. `POST /v1/extract` accepts `url`, `instruction` or `fields`, and optional `query`. `POST /v1/discover` accepts `url`, `query`, `fields`, `order` and `max_pages`. Local filesystem inputs are available only through the trusted CLI or SDK. The live OpenAPI schema is at `/docs`. A valid extraction request returns its status and any source failure in the result body. Invalid API inputs use HTTP 422.

## Optional memory

`MemoryBridge(endpoint, token)` from `drishti.memory` implements the SMRITI v1 contract. Pass it to `extract(..., memory=bridge)` or `discover(..., memory=bridge)` and call `bridge.close()` afterwards. Successful extraction and failure events use the task ID as the ingestion key. Replay the same result to retry an interrupted save. The bridge retains bounded evidence, extracted fields when they fit, document metadata and source information. Large events carry evidence counts or omitted field names. A later discovery can retrieve a procedural memory, check its fingerprint and consider its route. Loss of the service yields an unavailable memory status. The deterministic example uses real loopback HTTP for memory and fixture HTML for navigation.

With both packages and the API extras installed in one environment, run `python examples/memory_integration.py` from this project.

For a SANKALAN-style source record, run `python examples/sankalan_brief.py --file datasets/notice.html`. The example reads the supplied document and returns its headline, explicit publication time, retrieval time, quoted passages and original locations. Missing publication times stay null. Replace the file argument with a permitted source URL for a live run.
