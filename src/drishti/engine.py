"""Public Python SDK for DRISHTI static extraction."""

import codecs
from datetime import datetime, timezone
from email.message import Message
import hashlib
from pathlib import Path
from time import monotonic
from uuid import uuid4

from .html import FIELDS, extract_fields
from .policy import MAX_BYTES, ExtractionError, canonical_url, fetch_html


def _decode(body, content_type):
    message = Message()
    message["Content-Type"] = content_type
    charset = message.get_content_charset() or "utf-8-sig"
    try:
        code_page = codecs.lookup(charset).name
        if code_page not in {"utf-8", "utf-8-sig", "ascii", "iso8859-1", "cp1252", "utf-16", "utf-16-le", "utf-16-be"}:
            raise LookupError(charset)
        return body.decode(code_page)
    except (UnicodeDecodeError, LookupError) as error:
        raise ExtractionError("unsupported_charset", "The HTML could not be decoded using its declared charset.") from error


def extract(*, url=None, file=None, query="", fields=FIELDS):
    """Return the versioned result dictionary for exactly one URL or local HTML file."""
    fields = tuple(dict.fromkeys(fields))
    if (url is None) == (file is None):
        raise ValueError("Specify one of url or file.")
    if not fields or any(name not in FIELDS for name in fields):
        raise ValueError(f"Select at least one supported field from {', '.join(FIELDS)}.")
    if len(query) > 1000:
        raise ValueError("The search query exceeds 1000 characters.")

    start = monotonic()
    result = {
        "schema_version": 1,
        "task_id": str(uuid4()),
        "requested_url": None,
        "source_url": None,
        "retrieved_at": None,
        "data": {},
        "evidence": [],
        "missing_fields": list(fields),
        "method": "static_https" if url is not None else "local_html",
        "validation_status": None,
        "confidence": None,
        "duplicate_status": "not_checked",
        "sha256": None,
        "duration_ms": None,
        "error": None,
        "steps": ["request_validated"],
    }
    try:
        if url is not None:
            result["requested_url"] = canonical_url(url)
            result["steps"].append("access_policy_started")
            source, body, content_type = fetch_html(result["requested_url"])
        else:
            path = Path(file).resolve()
            if path.suffix.lower() not in {".html", ".htm"}:
                raise ExtractionError("unsupported_file", "Select a local .html or .htm file.")
            if not path.is_file():
                raise ExtractionError("file_unavailable", "The local HTML file is unavailable.")
            with path.open("rb") as stream:
                body = stream.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise ExtractionError("response_too_large", f"The HTML exceeds {MAX_BYTES} bytes.")
            source, content_type = path.as_uri(), "text/html; charset=utf-8-sig"

        result["source_url"] = source
        result["retrieved_at"] = datetime.now(timezone.utc).isoformat()
        result["sha256"] = hashlib.sha256(body).hexdigest()
        result["steps"].append("html_retrieved")
        data, evidence = extract_fields(_decode(body, content_type), query, fields)
        result["steps"].append("fields_extracted")
        if set(data) != {item["field"] for item in evidence}:
            raise ExtractionError("invalid_evidence", "The extraction failed its evidence check.")
        result["data"] = data
        result["evidence"] = evidence
        missing = [name for name in fields if name not in data]
        result["missing_fields"] = missing
        result["validation_status"] = "missing" if not data else "partial" if missing else "complete"
        result["steps"].append("evidence_checked")
    except (ExtractionError, OSError, RuntimeError) as error:
        if isinstance(error, ExtractionError):
            code, message = error.code, str(error)
        else:
            code, message = "file_unavailable", "The local HTML file could not be read."
        result["error"] = {"code": code, "message": message}
        result["validation_status"] = "error"
        result["steps"].append("extraction_failed")
    result["duration_ms"] = round((monotonic() - start) * 1000, 3)
    return result
