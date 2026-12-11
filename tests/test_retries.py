import unittest
from unittest.mock import Mock
from drishti import extract
from drishti.policy import Response, fetch_with_retry

class RecoveryTests(unittest.TestCase):
    def test_temporary_failure_and_backoff(self):
        responses = [Response(503,{},b""),Response(502,{},b""),Response(200,{},b"ok")]
        pause=Mock()
        self.assertEqual(fetch_with_retry("https://example.org",1,Mock(side_effect=responses),pause).body,b"ok")
        self.assertEqual([c.args[0] for c in pause.call_args_list],[0.15,0.3])

    def test_rate_limit_stops_and_query_credentials_omitted(self):
        get=Mock(return_value=Response(503,{"retry-after":"60"},b""))
        self.assertEqual(fetch_with_retry("https://example.org",1,get).status,503)
        self.assertEqual(get.call_count,1)
        r=extract(url="https://example.org/?access_token=private")
        self.assertIsNone(r["requested_url"])
        self.assertNotIn("private",str(r))
