from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

@unittest.skipUnless(find_spec("httpx"),"integration extra")
class BridgeTests(unittest.TestCase):
    def test_service_errors_are_scoped_to_memory(self):
        import httpx
        from drishti import extract
        from drishti.memory import MemoryBridge
        with self.assertRaises(ValueError):
            MemoryBridge("http://external.example.org","fake")
        with TemporaryDirectory() as tmp, httpx.Client(transport=httpx.MockTransport(
                lambda r:httpx.Response(503,request=r))) as client:
            bridge=MemoryBridge("http://localhost","test",client=client)
            p=Path(tmp)/"notice.html"
            p.write_text("<title>Verified in source</title>")
            r=extract(file=p,fields=["title"],memory=bridge)
            self.assertEqual(r["memory"],{"status":"unavailable"})
            self.assertEqual(r["validation_status"],"complete")
            bridge.close()

    def test_route_reuse_validates_observation_and_idempotency(self):
        import httpx
        import json
        from drishti.memory import MemoryBridge
        records=[]
        def server(req):
            data=json.loads(req.content)
            if req.url.path=="/v1/search":
                return httpx.Response(200,json=[{"memory":r} for r in records])
            records.append(data)
            return httpx.Response(200,json={"memory_id":"sample"})
        with httpx.Client(transport=httpx.MockTransport(server)) as client:
            memory=MemoryBridge("https://memory.example.org","test",client=client)
            origin="https://source.example.org/"
            path=[origin,origin+"news"]
            records.append({"source":"unrelated","content":"not JSON"})
            memory.save_route(origin,"goal","dom",path)
            self.assertEqual(memory.route(origin,"goal","dom"),path)
            self.assertEqual(memory.route(origin,"goal","new-dom"),[])
            task={"task_id":"r1","evidence":[{"locator":"x","text":"excerpt"}]}
            self.assertEqual(memory.remember(task)["memory_id"],"sample")
            self.assertEqual(json.loads(records[-1]["content"])["evidence_total"],1)
