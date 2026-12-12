"""Public Python SDK for DRISHTI static extraction."""

import codecs
from datetime import datetime, timezone
from email.message import Message
import hashlib
from pathlib import Path
from time import monotonic
from uuid import uuid4

from .html import FIELDS, extract_fields
from .documents import extract_document
from .intent import plan, topic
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


def extract(*, url=None, file=None, query="", fields=None, instruction=None, observations=None, memory=None, render_local=False):
    """Return the versioned result dictionary for exactly one URL or local HTML file."""
    if render_local and (file is None or Path(file).suffix.lower() not in {".html",".htm"}):
        raise ValueError("Browser rendering accepts a trusted local HTML snapshot.")
    if instruction is not None and fields is not None:
        raise ValueError("Provide either an instruction or an explicit field list.")
    planned = plan(instruction) if instruction is not None else None
    fields = tuple(dict.fromkeys(FIELDS if fields is None else fields))
    if (url is None) == (file is None):
        raise ValueError("Specify one of url or file.")
    if not fields or any(name not in FIELDS for name in fields):
        raise ValueError(f"Select at least one supported field from {', '.join(FIELDS)}.")
    if not isinstance(query,str) or len(query) > 1000:
        raise ValueError("The search query exceeds 1000 characters.")

    if planned is not None:
        fields = tuple(planned)
        query = query.strip() or topic(instruction, fields)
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
        if planned is not None:
            result["plan"] = {"model": "intent-v2", "fields": planned, "query": query}
            result["steps"].append("instruction_interpreted")
            if not planned:
                raise ExtractionError("unsupported_instruction", "The planner could not identify a supported field.")
        if url is not None:
            result["requested_url"] = canonical_url(url)
            result["steps"].append("access_policy_started")
            source, body, content_type = fetch_html(result["requested_url"], documents=True)
        else:
            path = Path(file).resolve()
            media_types = {".html":"text/html",".htm":"text/html",".csv":"text/csv",
                           ".json":"application/json",".pdf":"application/pdf"}
            if path.suffix.lower() not in media_types:
                raise ExtractionError("unsupported_file", "Use an HTML, CSV, JSON or PDF document.")
            if not path.is_file():
                raise ExtractionError("file_unavailable", "The local file is unavailable.")
            with path.open("rb") as stream:
                body = stream.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise ExtractionError("response_too_large", f"The document exceeds {MAX_BYTES} bytes.")
            source, content_type = path.as_uri(), media_types[path.suffix.lower()]

        result["source_url"] = source
        result["retrieved_at"] = datetime.now(timezone.utc).isoformat()
        result["sha256"] = hashlib.sha256(body).hexdigest()
        media = content_type.partition(";")[0].strip().lower()
        html = None
        if media in {"text/html","application/xhtml+xml"}:
            result["steps"].append("html_retrieved")
            html = _decode(body, content_type)
            data, evidence = extract_fields(html, query, fields)
            if render_local and any(f not in data for f in fields):
                from .browser import render
                try:
                    html = render(html)
                except ExtractionError as error:
                    if not data:
                        raise
                    result["render_error"] = {"code":error.code,"message":str(error)}
                else:
                    # Preserve the evidence for fields found before rendering.
                    missing = [field for field in fields if field not in data]
                    additions, rendered_evidence = extract_fields(html, query, missing)
                    data.update(additions)
                    for item in evidence:
                        item["origin"] = "static"
                    evidence.extend({**item, "origin": "rendered"} for item in rendered_evidence)
                    result["method"] = "local_rendered_dom"
                    result["rendered_sha256"] = hashlib.sha256(html.encode()).hexdigest()
                    result["steps"].append("rendered_offline")
        else:
            result["method"] = ("https_" if url else "local_") + media.split("/")[-1]
            result["steps"].append("document_retrieved")
            data,evidence = extract_document(body,media,query,fields)
        result["steps"].append("fields_extracted")
        if set(data) != {item["field"] for item in evidence}:
            raise ExtractionError("invalid_evidence", "The extraction failed its evidence check.")
        result["data"] = data
        result["evidence"] = evidence
        missing = [name for name in fields if name not in data]
        result["missing_fields"] = missing
        result["validation_status"] = "missing" if not data else "partial" if missing else "complete"
        result["steps"].append("evidence_checked")
        if observations is not None and html is not None:
            observations.record(result, html)
    except (ExtractionError, OSError, RuntimeError) as error:
        if isinstance(error, ExtractionError):
            code, message = error.code, str(error)
        else:
            code, message = "file_unavailable", "The local file could not be read."
        result["error"] = {"code": code, "message": message}
        result["validation_status"] = "error"
        result["steps"].append("extraction_failed")
    result["duration_ms"] = round((monotonic() - start) * 1000, 3)
    if observations is not None:
        observations.audit(result, fields)
    if memory is not None:
        result["memory"] = memory.remember(result)
    return result
