from importlib.util import find_spec
import secrets
import unittest
from unittest.mock import patch

@unittest.skipUnless(find_spec("fastapi") and find_spec("httpx"),"API extra")
class ServiceTests(unittest.TestCase):
    def test_url_only_service_and_model_plan(self):
        from fastapi.testclient import TestClient
        from drishti.api import create_app
        token=secrets.token_hex(20)
        with TestClient(create_app(token)) as c:
            h={"Authorization":"Bearer "+token}
            self.assertEqual(c.post("/v1/extract",json={"url":"https://example.org"}).status_code,401)
            self.assertEqual(c.post("/v1/extract",json={"file":"a.html"},headers=h).status_code,422)
            with patch("drishti.engine.fetch_html",return_value=("https://example.org",b"<h1>Port</h1>","text/html")):
                r=c.post("/v1/extract",json={"url":"https://example.org","instruction":"return the headline"},headers=h)
                self.assertEqual(r.json()["data"],{"title":"Port"})

    def test_invalid_schema_and_discovery_budgets(self):
        from fastapi.testclient import TestClient
        from drishti.api import create_app
        token=secrets.token_hex(20)
        with TestClient(create_app(token)) as c:
            headers={"Authorization":"Bearer "+token}
            base={"url":"https://example.org","query":"river"}
            self.assertEqual(c.post("/v1/discover",json={**base,"max_pages":11},headers=headers).status_code,422)
            self.assertEqual(c.post("/v1/discover",json={**base,"order":"random"},headers=headers).status_code,422)
            self.assertEqual(c.post("/v1/extract",json={**base,"fields":["invalid"]},headers=headers).status_code,422)
            with patch("drishti.navigation.fetch_html",return_value=(base["url"],b"<p>river rose</p>","text/html")):
                self.assertEqual(c.post("/v1/discover",json=base,headers=headers).json()["status"],"found")

    def test_invalid_unicode_is_a_client_error(self):
        from fastapi.testclient import TestClient
        from drishti.api import create_app
        token=secrets.token_hex(20)
        with TestClient(create_app(token)) as c:
            headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"}
            for body in (r'{"url":"https://example.org","query":"\ud800"}',r'{"url":"https://example.org","fields":"\ud800"}'):
                self.assertEqual(c.post("/v1/extract",content=body,headers=headers).status_code,422)
