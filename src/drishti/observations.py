"""A local bounded history of content signatures and successful navigation routes."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from time import time

from .html import Document, elements, _text


def signature(html):
    doc = Document()
    doc.feed(html)
    doc.close()
    tags = [n.locator for n in elements(doc.root)]
    structure = hashlib.sha256("\n".join(tags).encode()).hexdigest()
    terms = re.findall(r"[^\W_]+", _text(doc.root).casefold())
    shingles = {" ".join(terms[i:i+3]) for i in range(len(terms)-2)}
    votes = [0]*64
    for shingle in shingles:
        h = int.from_bytes(hashlib.blake2b(shingle.encode(),digest_size=8).digest(),"big")
        for bit in range(64):
            votes[bit] += 1 if h & (1<<bit) else -1
    simhash = sum(1<<bit for bit,v in enumerate(votes) if v>0)
    return structure, f"{simhash:016x}" if len(shingles)>=8 else None


class Observations:
    """Use one database for a trusted local collection. Retains URLs and hashes."""
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS pages(
                url TEXT PRIMARY KEY, sha TEXT NOT NULL, dom TEXT NOT NULL, sim TEXT, seen REAL NOT NULL)""")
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
        dom, sim = signature(html)
        url, sha = result["source_url"],result["sha256"]
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            prior = db.execute("SELECT sha,dom FROM pages WHERE url=?",(url,)).fetchone()
            exact = db.execute("SELECT 1 FROM pages WHERE sha=? LIMIT 1",(sha,)).fetchone()
            duplicate = "exact" if exact else "new"
            if not exact and sim:
                recent = db.execute("SELECT sim FROM pages WHERE sim IS NOT NULL ORDER BY seen DESC LIMIT 256")
                if any((int(sim,16)^int(other,16)).bit_count()<=5 for other, in recent):
                    duplicate = "near"
            db.execute("INSERT OR REPLACE INTO pages VALUES (?,?,?,?,?)",(url,sha,dom,sim,time()))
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
