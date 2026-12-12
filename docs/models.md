# Instruction planner and extraction contracts

The general-purpose static extractor supports five fields. The trained planner maps an English instruction to a subset of those fields. An explicit `query` has priority. Simple topic phrases such as “paragraphs about oil” and “tables on transport” can also supply the query. A request for a publication date can produce an empty field when the source gives only a modification date. Every returned value originates from the source.

| Input | Values | Location carried with the value |
|---|---|---|
| Static HTML, local or approved public HTTPS | Title, description, explicit publication timestamp, visible passages and simple tables | Parsed DOM path, source text, attribute or cell coordinates. An unambiguous article JSON-LD fallback adds a JSON pointer. |
| UTF-8 CSV | Table | Logical CSV record and column, starting at 1 |
| UTF-8 JSON | Scalar values as passages | RFC 6901 JSON pointer, including escaped keys |
| Text-layer PDF on Linux with the documents extra | Page excerpts | One-based page number |
| Trusted local HTML with `render_local=True` | Experimental inline-JavaScript rendering when fields are missing | Rendered DOM path, input hash and rendered hash; real Chromium verification pending |

## Training procedure

The planner fits five one-vs-rest logistic classifiers on 170 hand-labeled requests. Word and character-trigram counts form length-normalized sparse features. A fixed shuffle seed makes the fitting process repeatable. The development set contains 39 other requests. Exact field-set accuracy selects one decision threshold, with micro-F1 as a tiebreaker. Evaluation covers 24 prior regression prompts and 35 additional challenge prompts. Some vocabulary and domains repeat across splits. An empty label set produces `unsupported_instruction`. False positives on unsupported requests remain a documented failure mode. Scores select fields internally. The output's extraction confidence remains null.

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

The journal keeps up to 2,048 page signatures, task summaries and successful route entries per table. It retains source URLs, DOM locations, validation outcomes, timings and hashes. SHA-256 detects identical bytes. The latest 256 eligible signatures are checked for near matches. A sample of up to 128 three-word hashes feeds a 64-bit SimHash with maximum Hamming distance five and an alternate 80% overlap test for at least 16 sampled hashes. Numbers and selected polarity terms must agree. Pages with fewer than eight shingles use exact hashes. Existing journals gain the two signature columns on open, and a revisit populates those columns. Rendered snapshots use their rendered DOM digest for change tracking. Comparing locator-tree hashes detects layout changes. A stored route is reused only against the same root DOM fingerprint and requested goal.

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


## Evidence and navigation

JSON-LD processing reads only inline metadata. It accepts a single Article, NewsArticle, BlogPosting or Report within a top-level object, list or @graph. Scripts are parsed as data. Malformed, ambiguous or overly large blocks are skipped. Fields already present in the DOM take priority. A dateModified value alone never establishes publication. During browser fallback, evidence uses `origin` to distinguish fields from the initial HTML and from the rendered snapshot. Navigation requires matching content outside menus and links before accepting a page.
