"""Bounded same-site traversal. Every hop uses the same restricted HTML transport."""
from collections import deque
import hashlib
import json
from time import monotonic
from urllib.parse import urljoin, urlsplit

from .engine import _decode
from .html import Document, _cosine, _text, _tokens, elements, fields_from_document, FIELDS, NAVIGATION
from .observations import structure_hash
from .policy import ExtractionError, canonical_url, fetch_html


def discover(url, query, *, fields=("passages",), order="priority", max_pages=4, seconds=25,
             observations=None, memory=None, _clock=monotonic):
    """Return page-specific values, DOM evidence, errors and the checked route."""
    start = canonical_url(url)
    if order not in {"breadth","depth","priority"}:
        raise ValueError("Choose breadth, depth or priority traversal.")
    if not isinstance(query,str) or not query.strip() or len(query)>1000:
        raise ValueError("Supply a topic of 1 to 1000 characters.")
    if type(max_pages) is not int or not 1<=max_pages<=10 or not 0<seconds<=90:
        raise ValueError("Use 1–10 pages and a time budget of at most 90 seconds.")
    fields = tuple(dict.fromkeys(fields))
    if not fields or any(f not in FIELDS for f in fields):
        raise ValueError("Select supported fields.")
    goal = hashlib.sha256(json.dumps([query.casefold(),fields]).encode()).hexdigest()
    terms = _tokens(query)
    if not terms:
        raise ValueError("The topic must contain searchable terms.")
    frontier, queued = deque([(start, [start], 0.0)]), {start}
    attempted, matches, failures = [], [], []
    root_dom, cached_path = None, []
    deadline = _clock()+seconds
    while frontier and len(attempted)<max_pages and _clock()<deadline:
        if order=="priority":
            next_item = max(frontier, key=lambda entry: entry[2])
            frontier.remove(next_item)
        else:
            next_item = frontier.popleft() if order=="breadth" else frontier.pop()
        current, path, _ = next_item
        attempted.append(current)
        try:
            final, body, ctype = fetch_html(current)
            text = _decode(body,ctype)
            document = Document()
            document.feed(text)
            document.close()
            if root_dom is None and current==start:
                root_dom = structure_hash(document)
                if observations:
                    cached_path = observations.route(start,goal,root_dom)
                if memory and not cached_path:
                    cached_path = memory.route(start,goal,root_dom)
            data, evidence = fields_from_document(document, query, fields)
            # A matching menu label is a route hint, not evidence for the current page.
            content = _text(document.root, exclude=NAVIGATION | {"a"})
            relevant = _cosine(terms, content) > 0
            if relevant and len(data)==len(fields):
                matches.append({"url":final,"data":data,"evidence":evidence,
                                "sha256":hashlib.sha256(body).hexdigest(),"path":path})
                if observations and root_dom:
                    observations.remember(start,goal,root_dom,path)
                if memory and root_dom:
                    memory.save_route(start,goal,root_dom,path)
                break
            for node in elements(document.root):
                if node.tag!="a" or "download" in node.attrs or not node.attrs.get("href"):
                    continue
                try:
                    target = canonical_url(urljoin(final,node.attrs["href"]))
                except (ExtractionError, ValueError):
                    continue
                if urlsplit(target).netloc!=urlsplit(start).netloc or target in queued:
                    continue
                if len(queued)>=100:
                    break
                score = _cosine(terms,_text(node)+" "+urlsplit(target).path)
                if cached_path[:len(path)+1]==path+[target]:
                    score += 2
                queued.add(target)
                frontier.append((target,path+[target],score))
        except ExtractionError as exc:
            failures.append({"url":current,"code":exc.code})
    return {"schema_version":1,"status":"found" if matches else "missing","attempted":attempted,
            "matches":matches,"errors":failures,"strategy_hint":bool(cached_path),
            "stop":"match" if matches else "budget" if frontier else "exhausted"}
