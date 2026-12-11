"""Exercise both installed applications over a real loopback HTTP socket and an isolated database."""
from contextlib import contextmanager
import json
from pathlib import Path
import secrets
import socket
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep
from unittest.mock import patch

import uvicorn
from drishti import extract
from drishti.memory import MemoryBridge
from drishti.navigation import discover
from smriti import MemoryStore
from smriti.api import create_app


@contextmanager
def service(app):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(app,log_level="error",ws="none",lifespan="off"))
        worker=Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
        worker.start()
        try:
            deadline=monotonic()+5
            while not server.started:
                if not worker.is_alive() or monotonic()>=deadline:
                    raise RuntimeError("The local service did not start.")
                sleep(0.01)
            yield f"http://127.0.0.1:{port}"
        finally:
            server.should_exit=True
            worker.join(5)


def main():
    root=Path(__file__).resolve().parents[1]
    base="https://research.example.org/"
    pages={base:b'<a href="/bulletins">Bulletins</a>',
           base+"bulletins":b'<article><p>Canal inspections begin on Monday.</p></article>'}
    def site(url):
        return url,pages[url],"text/html"
    with TemporaryDirectory() as tmp:
        store=MemoryStore(Path(tmp)/"memory.sqlite3")
        token=secrets.token_urlsafe(32)
        app=create_app(store,{token:["research","drishti"]})
        with service(app) as endpoint:
            bridge=MemoryBridge(endpoint,token)
            try:
                task=extract(file=root/"datasets/notice.html",instruction="return the headline",memory=bridge)
                assert task["memory"]["status"]=="stored"
                assert bridge.remember(task)==task["memory"]
                # Deterministic website fixtures use a replaced fetch function only.
                # Both strategy lookups and writes go through the real HTTP service.
                with patch("drishti.navigation.fetch_html",side_effect=site):
                    first=discover(base,"canal inspections",memory=bridge)
                    repeat=discover(base,"canal inspections",memory=bridge)
                assert first["status"]==repeat["status"]=="found"
                assert not first["strategy_hint"] and repeat["strategy_hint"]
                assert len(store.list("research"))==2
            finally:
                bridge.close()
        offline=MemoryBridge(endpoint,token)
        try:
            local=extract(file=root/"datasets/notice.html",fields=["title"],memory=offline)
            assert local["memory"]["status"]=="unavailable" and local["validation_status"]=="complete"
        finally:
            offline.close()
        return {"extracted_title":task["data"]["title"],"replay_same_memory":True,
                "stored_memories":len(store.list("research")),"second_run_used_route":repeat["strategy_hint"],
                "offline_extraction":local["validation_status"],"offline_memory":local["memory"]["status"]}


if __name__=="__main__":
    print(json.dumps(main(),indent=2))
