"""Extract values and their source locations from static HTML."""

from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from html.parser import HTMLParser
import json
from math import sqrt
import re

from .policy import ExtractionError


VOID = set("area base br col embed hr img input link meta param source track wbr".split())
INVISIBLE = set("script style template noscript svg canvas".split())
NAVIGATION = {"nav", "aside", "footer", "header"}
PASSAGES = {"p", "li", "blockquote", "pre", "dd", "h1", "h2", "h3", "h4", "h5", "h6"}
FIELDS = ("title", "summary", "publication_timestamp", "passages", "tables")
STOPWORDS = set("a an and are can find for from get in is it me of on please show tell that the to was what which with".split())


@dataclass
class Element:
    tag: str
    attrs: dict
    locator: str
    children: list = field(default_factory=list)
    child_counts: Counter = field(default_factory=Counter)

    @property
    def hidden(self):
        return self.tag in INVISIBLE or "hidden" in self.attrs or self.attrs.get("aria-hidden") == "true"


class Document(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Element("", {}, "")
        self.stack = [self.root]
        self.nodes = 0

    def _start(self, tag, attrs, push):
        self.nodes += 1
        if self.nodes > 25_000 or len(self.stack) > 100:
            raise ExtractionError("html_limit", "The document exceeds the parser complexity limit.")
        parent = self.stack[-1]
        parent.child_counts[tag] += 1
        relative = f"{tag}:nth-of-type({parent.child_counts[tag]})"
        locator = f"{parent.locator} > {relative}" if parent.locator else relative
        element = Element(tag, dict(attrs), locator)
        parent.children.append(element)
        if push:
            self.stack.append(element)

    def handle_starttag(self, tag, attrs):
        # Recover omitted end tags for common text and table elements.
        if tag in {"tr", "td", "th"}:
            close = {"td", "th", "tr"} if tag == "tr" else {"td", "th"}
            while self.stack[-1].tag in close:
                self.stack.pop()
        elif tag in {"li", "p"} and self.stack[-1].tag == tag:
            self.stack.pop()
        self._start(tag, attrs, tag not in VOID)

    def handle_startendtag(self, tag, attrs):
        self._start(tag, attrs, False)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def elements(element, *, exclude=frozenset()):
    for child in element.children:
        if isinstance(child, Element) and not child.hidden and child.tag not in exclude:
            yield child
            yield from elements(child, exclude=exclude)


def _text(element, *, exclude=frozenset()):
    def parts(node):
        for child in node.children:
            if isinstance(child, str):
                yield child
            elif child.tag == "br":
                yield " "
            elif not child.hidden and child.tag not in exclude:
                if child.tag in PASSAGES:
                    yield " "
                yield from parts(child)

    return " ".join("".join(parts(element)).split())


def _meta(element, attr, name):
    return (element.attrs.get(attr) or "").casefold() == name


def _evidence(field_name, node, raw, **details):
    return {"field": field_name, "locator": node.locator, "text": raw, **details}


def _timestamp(raw):
    candidate = raw.strip()
    try:
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", candidate):
            return date.fromisoformat(candidate).isoformat()
        if re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]{1,6})?)?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])",
            candidate,
        ):
            return datetime.fromisoformat(candidate).isoformat()
    except ValueError:
        pass
    return None


def _tokens(text):
    return Counter(word for word in re.findall(r"[^\W_]+", text.casefold()) if word not in STOPWORDS)


def _cosine(query, value):
    if not query:
        return 1.0
    terms = _tokens(value)
    if not terms:
        return 0.0
    dot = sum(weight * terms[term] for term, weight in query.items())
    return dot / sqrt(sum(v * v for v in query.values()) * sum(v * v for v in terms.values()))


def _passages(nodes, query):
    ranked = []
    seen = set()
    for node in nodes:
        if node.tag not in PASSAGES:
            continue
        raw = _text(node)[:1000]
        rank = _cosine(query, raw) if raw else 0.0
        if rank and raw not in seen:
            ranked.append((rank, node, raw))
            seen.add(raw)
    ranked.sort(key=lambda item: item[0], reverse=True)
    top = ranked[:8]
    return [raw for _, _, raw in top], [
        _evidence("passages", node, raw, index=index) for index, (_, node, raw) in enumerate(top)
    ]


def _tables(nodes, query):
    data, evidence = [], []
    for table in (node for node in nodes if node.tag == "table"):
        rows = []
        row_evidence = []
        rank_text = []
        for row in (item for item in elements(table, exclude={"table"}) if item.tag == "tr"):
            cells = [
                (item, _text(item)[:300]) for item in row.children
                if isinstance(item, Element) and item.tag in {"td", "th"} and not item.hidden
            ]
            if not cells or any(
                cell.attrs.get(key, "1") != "1"
                for cell, _ in cells for key in ("colspan", "rowspan")
            ):
                continue
            if not any(raw for _, raw in cells):
                continue
            table_index, row_index = len(data), len(rows)
            rows.append([raw for _, raw in cells])
            rank_text.extend(raw for _, raw in cells)
            row_evidence.extend(
                _evidence("tables", cell, raw, table=table_index, row=row_index, column=column)
                for column, (cell, raw) in enumerate(cells)
            )
            if len(rows) == 50:
                break
        if rows and _cosine(query, " ".join(rank_text)):
            data.append(rows)
            evidence.extend(row_evidence)
        if len(data) == 5:
            break
    return data, evidence


def extract_fields(html, query, fields):
    document = Document()
    document.feed(html)
    document.close()
    return fields_from_document(document, query, fields)


def _linked_scripts(parent):
    for node in parent.children:
        if not isinstance(node, Element):
            continue
        if node.tag == "script" and _meta(node, "type", "application/ld+json"):
            yield node
        elif not node.hidden:
            yield from _linked_scripts(node)


def _unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate structured property")
    return obj


def _article_metadata(document, fields):
    """Read one unambiguous article object as data, without following external contexts."""
    article = None
    for script in _linked_scripts(document.root):
        raw = "".join(part for part in script.children if isinstance(part, str))
        if len(raw) > 256_000:
            continue
        try:
            block = json.loads(raw, object_pairs_hook=_unique_object)
        except (ValueError, RecursionError):
            continue
        if isinstance(block, dict) and isinstance(block.get("@graph"), list):
            objects = [(f"/@graph/{i}", row) for i, row in enumerate(block["@graph"])]
        elif isinstance(block, list):
            objects = [(f"/{i}", row) for i, row in enumerate(block)]
        else:
            objects = [("", block)]
        for prefix, row in objects:
            if not isinstance(row, dict):
                continue
            types = row.get("@type", [])
            if isinstance(types, str):
                types = [types]
            if not isinstance(types, list) or not any(
                tag in ("Article", "NewsArticle", "BlogPosting", "Report") for tag in types
            ):
                continue
            if article is not None:
                return
            article = script, prefix, row
    if article is None:
        return
    script, prefix, row = article
    properties = {"title":"headline", "summary":"description", "publication_timestamp":"datePublished"}
    for name in fields:
        prop = properties[name]
        raw = row.get(prop)
        if not isinstance(raw, str) or not raw.strip() or len(raw) > 1000:
            continue
        try:
            raw.encode("utf-8")
        except UnicodeError:
            continue
        value = _timestamp(raw) if name == "publication_timestamp" else raw.strip()
        if value:
            yield name, value, _evidence(name, script, raw, json_pointer=f"{prefix}/{prop}")


def fields_from_document(document, query, fields):
    nodes = list(elements(document.root))
    content = list(elements(document.root, exclude=NAVIGATION))
    keywords = _tokens(query)
    values, evidence = {}, []
    for field_name in fields:
        if field_name == "passages":
            value, sources = _passages(content, keywords)
        elif field_name == "tables":
            value, sources = _tables(content, keywords)
        else:
            value, sources = _metadata(field_name, nodes)
        if value:
            values[field_name] = value
            evidence.extend(sources)
    missing = [name for name in fields if name not in values and name in ("title","summary","publication_timestamp")]
    if missing:
        for name, value, source in _article_metadata(document, missing):
            values[name] = value
            evidence.append(source)
    return values, evidence


def _metadata(field_name, nodes):
    if field_name == "title":
        for tag in ("title", "h1"):
            for node in nodes:
                if node.tag == tag and (raw := _text(node)[:1000]):
                    return raw, [_evidence(field_name, node, raw)]
    elif field_name == "summary":
        for attr, expected in (("name", "description"), ("property", "og:description")):
            for node in nodes:
                if node.tag == "meta" and _meta(node, attr, expected):
                    raw = (node.attrs.get("content") or "").strip()[:1000]
                    if raw:
                        return raw, [_evidence(field_name, node, raw, attribute="content")]
    elif field_name == "publication_timestamp":
        for node in nodes:
            publication_meta = node.tag == "meta" and _meta(node, "property", "article:published_time")
            publication_item = _meta(node, "itemprop", "datepublished")
            if publication_meta or publication_item:
                for attr in ("content", "datetime"):
                    raw = node.attrs.get(attr)
                    if raw and (timestamp := _timestamp(raw)):
                        return timestamp, [_evidence(field_name, node, raw, attribute=attr)]
    return None, []
