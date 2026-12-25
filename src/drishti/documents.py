"""Bounded extraction from CSV, JSON, and text-layer PDFs with source locations."""
import csv
import io
import json
from pathlib import Path
import subprocess
import sys

from .html import _cosine, _tokens
from .policy import ExtractionError


def _passages(candidates, query):
    terms = _tokens(query)
    scored = [(score, pos, locator, body) for pos, (locator, body) in enumerate(candidates)
              if body and (score := _cosine(terms, body)) > 0]
    selected = sorted(scored,key=lambda row:(-row[0],row[1]))[:8]
    return [body for _,_,_,body in selected], [
        {"field":"passages","index":i,"locator":loc,"text":body}
        for i,(_,_,loc,body) in enumerate(selected)]


def _json_values(obj, path="", depth=0):
    if depth>50:
        raise ExtractionError("document_limit","JSON exceeds the nesting limit.")
    if isinstance(obj, (list,dict)):
        pairs = obj.items() if isinstance(obj,dict) else enumerate(obj)
        for key,value in pairs:
            escaped = str(key).replace("~","~0").replace("/","~1")
            yield from _json_values(value,path+"/"+escaped,depth+1)
    elif obj is not None:
        value = obj if isinstance(obj,str) else json.dumps(obj,allow_nan=False)
        try:
            (path+value).encode("utf-8")
        except UnicodeEncodeError:
            return  # An unpaired surrogate cannot be stored or returned as UTF-8 evidence.
        yield path or "",value[:1000]


def _pdf(body):
    # Address-space and CPU limits apply in the child before the optional parser imports.
    if sys.platform!="linux":
        raise ExtractionError("pdf_platform","The isolated PDF parser currently requires Linux.")
    try:
        job = subprocess.run([sys.executable,"-I",str(Path(__file__).with_name("pdf_worker.py"))],
                             input=body,capture_output=True,timeout=8)
    except subprocess.TimeoutExpired as e:
        raise ExtractionError("document_limit","PDF parsing exceeded its time budget.") from e
    if job.returncode==3:
        raise ExtractionError("pdf_dependency","Install drishti-ai[documents] for PDF parsing.")
    if job.returncode:
        raise ExtractionError("invalid_document","PDF is unreadable, encrypted, or exceeds parser limits.")
    return json.loads(job.stdout)


def extract_document(body, media, query, fields):
    values, evidence = {}, []
    try:
        if media=="text/csv":
            if "tables" not in fields:
                return {},[]
            reader = csv.reader(io.StringIO(body.decode("utf-8-sig"),newline=""),strict=True)
            rows = []
            record_numbers = []
            for record_number,row in enumerate(reader,1):
                if len(row)>100 or record_number>500:
                    raise ExtractionError("document_limit","CSV exceeds 500 records or 100 columns.")
                if row:
                    rows.append(row)
                    record_numbers.append(record_number)
            if rows and _cosine(_tokens(query)," ".join(cell for row in rows for cell in row)):
                values["tables"] = [rows]
                evidence = [{"field":"tables","locator":f"csv:record={record_numbers[r]},column={c+1}",
                             "text":cell,"table":0,"row":r,"column":c}
                            for r,row in enumerate(rows) for c,cell in enumerate(row)]
        elif "passages" in fields:
            if media=="application/pdf":
                items = [(f"pdf:page={i}",v) for i,v in _pdf(body)]
            else:
                def reject_constant(value):
                    raise ValueError("Nonstandard JSON constant")
                def unique_keys(pairs):
                    obj = dict(pairs)
                    if len(pairs)!=len(obj):
                        raise ValueError("Ambiguous JSON object")
                    return obj
                doc = json.loads(body.decode("utf-8-sig"),parse_constant=reject_constant,object_pairs_hook=unique_keys)
                items = []
                for locator,value in _json_values(doc):
                    if len(items)>=5000:
                        raise ExtractionError("document_limit","JSON exceeds 5000 scalar values.")
                    items.append(("json-pointer:"+locator,value))
            passages, evidence = _passages(items,query)
            if passages:
                values["passages"]=passages
    except (ValueError, UnicodeError, RecursionError, csv.Error) as e:
        raise ExtractionError("invalid_document","Document structure or encoding is unsupported.") from e
    return values,evidence
