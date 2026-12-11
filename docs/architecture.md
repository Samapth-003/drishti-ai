# DRISHTI design and requirements

This section records the 0.1.0 foundation. The current extensions and v1 REST contracts follow in [models.md](models.md).

The 0.1.0 requirement is a reproducible CLI and SDK for one static HTML input.
Every returned field needs at least one evidence record. Missing fields remain
explicit. Network retrieval must check the chosen URL and resolved addresses
before opening a connection.

```mermaid
flowchart TD
    A["CLI or Python SDK"] --> B{"Input"}
    B -->|Local HTML| C["Read capped file"]
    B -->|Public HTTPS| D["Access policy and HTTP GET"]
    C --> E["Parse visible HTML"]
    D --> E
    E --> F["Extract and rank fields"]
    F --> G["Validate field evidence"]
    G --> H["Versioned JSON result"]
```

| Field | Source or rule |
|---|---|
| `title` | First nonempty HTML title, with first H1 as a fallback |
| `summary` | Description or Open Graph description metadata |
| `publication_timestamp` | Explicit publication metadata from `article:published_time` or an element marked `datePublished` |
| `passages` | Up to eight visible paragraphs, headings or list items, ranked by token-count cosine similarity |
| `tables` | Up to five simple HTML tables and 50 rows per table. Rows with merged cells are skipped |

Queries rank passages and filter tables by positive token overlap. Scalar
metadata is independent of the query. Whitespace in visible text is
normalized. The parser is built in Python with a small HTML tree and element
limits. Dates without times retain date precision, and dates with times
require explicit offsets.

## Result contract v1

The result contains `task_id`, `schema_version`, `requested_url`, `source_url`,
`retrieved_at` UTC, `data`, `missing_fields`, `validation_status`, `evidence`,
`method`, `confidence`, `duplicate_status`, `sha256`, `duration_ms`, `error`
and ordered `steps`. Local files have a file URI in `source_url` and a null
`requested_url`.

Each evidence record contains the field, an element locator generated from
parser position and source text. Attribute-based fields identify the
attribute. Passage evidence identifies the item index. Table evidence
identifies the table, row and column indices. Indices start at zero. The
locators describe the source HTML tree parsed by DRISHTI and can differ from
the repaired DOM in a browser.

`validation_status` is `complete`, `partial`, `missing` or `error`. Successful
CLI runs exit with 0, extraction failures with 1 and invalid CLI arguments
with 2. Evidence checks confirm that returned fields carry evidence. Human
verification is still needed for claims in the source. Confidence remains
null. SHA-256 identifies the retrieved bytes, and duplicate detection remains
outside this version.

## Acceptance for this milestone

- Produce exact fixture values, including explicit missing status for absent
  information.
- Return source evidence for each returned field.
- Use GET for allowed HTTPS retrieval with a public
  address and verified TLS for the original hostname.
- Install locally as a Python package and show the documented CLI output.
