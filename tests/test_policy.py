from io import BytesIO
import socket
from time import monotonic
import unittest
from unittest.mock import Mock, patch

from drishti.policy import (
    ExtractionError, Response, _read_response, _robots_allows, canonical_url, fetch_html, public_address, resolve_public,
)


class AccessPolicyTests(unittest.TestCase):
    def test_rejects_unsafe_url_forms(self):
        for url in (
            "http://example.com/", "https://example.com:8443/", "https://127.0.0.1/",
            "https://site.local/", "https://example.com\\internal", "https://example.com\n/notice",
            "https://example.com/archive/%2e%2e/restricted",
        ):
            with self.subTest(url=url), self.assertRaises(ExtractionError):
                canonical_url(url)

    def test_normalizes_international_path_and_removes_fragment(self):
        self.assertEqual(
            canonical_url("https://Example.COM/प्रेस#title"),
            "https://example.com/%E0%A4%AA%E0%A5%8D%E0%A4%B0%E0%A5%87%E0%A4%B8",
        )

    def test_private_ranges_are_blocked(self):
        for address in ("127.0.0.1", "10.1.1.1", "::1", "169.254.2.3", "::ffff:192.168.0.1", "ff02::1"):
            with self.subTest(address=address):
                self.assertFalse(public_address(address))
        self.assertTrue(public_address("93.184.216.34"))

    @patch("drishti.policy.socket.getaddrinfo")
    def test_rejects_mixed_public_and_private_dns_answers(self, resolve):
        resolve.return_value = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443)),
        ]
        with self.assertRaisesRegex(ExtractionError, "exclusively"):
            resolve_public("example.com")

    def test_checks_robots_before_fetching_html(self):
        transport = Mock(return_value=Response(200, {}, b"User-agent: *\nDisallow: /private*\n"))
        with self.assertRaisesRegex(ExtractionError, "disallows"):
            fetch_html("https://example.com/private-draft", transport)
        transport.assert_called_once_with("https://example.com/robots.txt", 512_000)

    def test_robots_matches_specific_agents_allow_and_encoded_paths(self):
        transport = Mock(side_effect=[
            Response(200, {}, (
                b"User-agent: *\nDisallow: /\n"
                b"User-agent: DrishtiAI\nDisallow: /draft*\nAllow: /draft-public$\n"
            )),
            Response(200, {"content-type": "text/html"}, b"title"),
        ])
        final, body, _ = fetch_html("https://example.com/%64raft-public", transport)
        self.assertEqual(final, "https://example.com/%64raft-public")
        self.assertEqual(body, b"title")

    def test_empty_disallow_closes_the_robots_group(self):
        # A common file: everyone may crawl, one named bot may not.
        rules = b"User-agent: *\nDisallow:\n\nUser-agent: OtherBot\nDisallow: /\n"
        self.assertTrue(_robots_allows(rules, "/news"))
        shared = b"User-agent: *\nUser-agent: OtherBot\nDisallow: /private\n"
        self.assertFalse(_robots_allows(shared, "/private"))

    def test_refuses_unsupported_robots_rate_directive(self):
        transport = Mock(return_value=Response(200, {}, b"User-agent: *\nCrawl-delay: 20\n"))
        with self.assertRaisesRegex(ExtractionError, "rate directive"):
            fetch_html("https://example.com/published", transport)

    def test_rechecks_robots_for_same_host_redirect(self):
        transport = Mock(side_effect=[
            Response(200, {}, b"User-agent: *\nDisallow: /internal\n"),
            Response(302, {"location": "/internal"}, b""),
        ])
        with self.assertRaisesRegex(ExtractionError, "disallows"):
            fetch_html("https://example.com/notice", transport)
        self.assertEqual(transport.call_count, 2)

    def test_follows_permitted_same_host_redirect(self):
        transport = Mock(side_effect=[
            Response(404, {}, b""),
            Response(302, {"location": "/current"}, b""),
            Response(200, {"content-type": "text/html"}, b"<title>Report</title>"),
        ])
        final, content, _ = fetch_html("https://example.com/previous", transport)
        self.assertEqual(final, "https://example.com/current")
        self.assertEqual(content, b"<title>Report</title>")

    def test_cross_host_redirect_is_rejected(self):
        transport = Mock(side_effect=[
            Response(404, {}, b""),
            Response(302, {"location": "https://elsewhere.example.com/target"}, b""),
        ])
        with self.assertRaisesRegex(ExtractionError, "different hostname"):
            fetch_html("https://example.com/notice", transport)
        self.assertEqual(transport.call_count, 2)

    def test_probe_fails_closed_on_robots_server_error(self):
        transport = Mock(return_value=Response(503, {}, b""))
        with self.assertRaisesRegex(ExtractionError, "HTTP 503"):
            fetch_html("https://example.com/notice", transport)

    def test_rejects_unsupported_documents(self):
        transport = Mock(side_effect=[
            Response(404, {}, b""),
            Response(200, {"content-type": "application/pdf"}, b""),
        ])
        with self.assertRaisesRegex(ExtractionError, "not HTML"):
            fetch_html("https://example.com/resource", transport)

    def test_rejects_oversized_network_body(self):
        response = Mock()
        response.getheader.return_value = "identity"
        response.read1.side_effect = BytesIO(b"too much").read1
        with self.assertRaisesRegex(ExtractionError, "exceeds"):
            _read_response(response, 4, monotonic() + 1, Mock())

    def test_rejects_incomplete_network_body(self):
        response = Mock()
        response.getheader.return_value = "identity"
        response.read1.return_value = b""
        response.length = 4
        with self.assertRaisesRegex(ExtractionError, "incomplete"):
            _read_response(response, 100, monotonic() + 1, Mock())


if __name__ == "__main__":
    unittest.main()
