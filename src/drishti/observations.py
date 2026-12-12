"""A local bounded history of content signatures and successful navigation routes."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import heapq
import struct
import re
import sqlite3
from time import time

from .html import Document, elements, _text


def structure_hash(document):
    digest = hashlib.sha256()
    for index, node in enumerate(elements(document.root)):
        if index:
            digest.update(b"\n")
        digest.update(node.locator.encode())
    return digest.hexdigest()


# A near match must also retain these potentially material changes.
_FACTS = re.compile(
    r"[+−-]?\d+(?:[.,:/-]\d+)*%?|\b(?:not|no|never|without|cancelled|canceled|withdrawn|"
    r"increase[ds]?|decrease[ds]?|fell|rose|profit|loss|approved|rejected|denied|closed|opened)\b"
)


def _signature(html):
    document = Document()
    document.feed(html)
    document.close()
    visible = _text(document.root).casefold()
    protected = hashlib.sha256(" ".join(_FACTS.findall(visible)).encode()).digest()
    words = re.findall(r"[^\W_]+", visible)
    # Keep only a bounded sample of the smallest unique shingle hashes. Never store the page text.
    hashes = set()
    for index in range(len(words) - 2):
        shingle = " ".join(words[index:index + 3]).encode()
        hashes.add(int.from_bytes(hashlib.blake2b(shingle, digest_size=8).digest(), "big"))
        if len(hashes) > 512:
            hashes = set(heapq.nsmallest(128, hashes))
    sampled = heapq.nsmallest(128, hashes)
    if len(sampled) < 8:
        return structure_hash(document), None, None, None
    votes = [0] * 64
    for value in sampled:
        for bit in range(64):
            votes[bit] += 1 if value & (1 << bit) else -1
    simhash = sum(1 << bit for bit, vote in enumerate(votes) if vote > 0)
    sketch = struct.pack(f">{len(sampled)}Q", *sampled)
    return structure_hash(document), f"{simhash:016x}", sketch, protected


def signature(html):
    """Preserve the original two-element public helper."""
    return _signature(html)[:2]


def _near(sim, sketch, stored_sim, stored_sketch):
    if (int(sim, 16) ^ int(stored_sim, 16)).bit_count() <= 5:
        return True
    current = {value for value, in struct.iter_unpack(">Q", sketch)}
    previous = {value for value, in struct.iter_unpack(">Q", stored_sketch)}
    # Compare at a shared cutoff if either sample filled the sketch.
    union = heapq.nsmallest(128, current | previous)
    overlap = sum(value in current and value in previous for value in union)
    return len(union) >= 16 and overlap / len(union) >= 0.80


class Observations:
    """Use one database for a trusted local collection. Retains URLs and hashes."""
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS pages(
                url TEXT PRIMARY KEY, sha TEXT NOT NULL, dom TEXT NOT NULL, sim TEXT, seen REAL NOT NULL)""")
            columns = {row[1] for row in db.execute("PRAGMA table_info(pages)")}
            if "sketch" not in columns:
                db.execute("ALTER TABLE pages ADD COLUMN sketch BLOB")
                db.execute("ALTER TABLE pages ADD COLUMN protected BLOB")
            db.execute("CREATE INDEX IF NOT EXISTS pages_sha ON pages(sha)")
            db.execute("""CREATE TABLE IF NOT EXISTS routes(
                origin TEXT, goal TEXT, dom TEXT, path TEXT, wins INTEGER, seen REAL,
                PRIMARY KEY(origin,goal))""")
            db.execute("""CREATE TABLE IF NOT EXISTS runs(
                id TEXT PRIMARY KEY, source TEXT, status TEXT, detail TEXT, duration_ms REAL,
                selectors TEXT, fields TEXT, seen REAL)""")

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.path, timeout=5)
        try:
            with db:
                yield db
        finally:
            db.close()

    def record(self, result, html):
        dom, sim, sketch, protected = _signature(html)
        url = result["source_url"]
        sha = result.get("rendered_sha256", result["sha256"])
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            prior = db.execute("SELECT sha,dom FROM pages WHERE url=?",(url,)).fetchone()
            exact = db.execute("SELECT 1 FROM pages WHERE sha=? LIMIT 1",(sha,)).fetchone()
            duplicate = "exact" if exact else "new"
            if not exact and sim:
                recent = db.execute(
                    "SELECT sim, sketch, protected FROM pages WHERE sketch IS NOT NULL ORDER BY seen DESC LIMIT 256"
                )
                if any(guard == protected and _near(sim, sketch, other, prior_sketch)
                       for other, prior_sketch, guard in recent):
                    duplicate = "near"
            db.execute(
                "INSERT OR REPLACE INTO pages(url,sha,dom,sim,seen,sketch,protected) VALUES (?,?,?,?,?,?,?)",
                (url, sha, dom, sim, time(), sketch, protected),
            )
            db.execute("DELETE FROM pages WHERE url IN (SELECT url FROM pages ORDER BY seen DESC LIMIT -1 OFFSET 2048)")
        result["duplicate_status"] = duplicate
        result["change"] = {"dom":dom,"body_changed":prior[0]!=sha if prior else None,
                            "structure_changed":prior[1]!=dom if prior else None}

    def audit(self,result,fields):
        with self._db() as db:
            selectors = [item["locator"] for item in result["evidence"][:50]]
            db.execute("INSERT INTO runs VALUES (?,?,?,?,?,?,?,?)",
                       (result["task_id"],result["source_url"] or result["requested_url"],result["validation_status"],
                        (result["error"] or {}).get("code"),result["duration_ms"],json.dumps(selectors),json.dumps(fields),time()))
            db.execute("DELETE FROM runs WHERE id IN (SELECT id FROM runs ORDER BY seen DESC LIMIT -1 OFFSET 2048)")

    def route(self, origin, goal, dom):
        with self._db() as db:
            row = db.execute("SELECT path FROM routes WHERE origin=? AND goal=? AND dom=?",
                             (origin,goal,dom)).fetchone()
        return json.loads(row[0]) if row else []

    def remember(self, origin, goal, dom, path):
        with self._db() as db:
            db.execute("""INSERT INTO routes VALUES (?,?,?,?,1,?)
                       ON CONFLICT(origin,goal) DO UPDATE SET dom=excluded.dom,path=excluded.path,
                       wins=routes.wins+1,seen=excluded.seen""",(origin,goal,dom,json.dumps(path),time()))
            db.execute("DELETE FROM routes WHERE rowid IN (SELECT rowid FROM routes ORDER BY seen DESC LIMIT -1 OFFSET 2048)")
