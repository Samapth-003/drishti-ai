"""Check transport behavior with deterministic sockets and HTTP responses."""
from io import BytesIO
from time import monotonic
from unittest import TestCase
from unittest.mock import Mock, patch
from drishti.policy import ExtractionError, PinnedHTTPSConnection, _read_response, request


class TransportTests(TestCase):
    def test_connection_verifies_original_hostname_and_closes_on_failed_handshake(self):
        with patch("drishti.policy.ssl.create_default_context") as context, patch("drishti.policy.socket.create_connection") as dial:
            conn=PinnedHTTPSConnection("example.org","192.0.2.22")
            conn.connect()
            self.assertEqual(dial.call_args.args[0],("192.0.2.22",443))
            context.return_value.wrap_socket.assert_called_once_with(dial.return_value,server_hostname="example.org")
            self.assertIs(conn.sock,conn.tls_socket)
            context.return_value.wrap_socket.side_effect=OSError()
            with self.assertRaises(OSError):
                conn.connect()
            dial.return_value.close.assert_called_once()

    def test_get_reads_bounded_body_and_normalizes_headers(self):
        import unittest.mock as mock
        with patch("drishti.policy.resolve_public",return_value=("192.0.2.22",)),patch("drishti.policy.PinnedHTTPSConnection") as connection:
            stream=mock.MagicMock()
            stream.status=200
            stream.getheaders.return_value=[("Content-Type","text/html")]
            stream.getheader.return_value="identity"
            stream.read1.side_effect=BytesIO(b"notice").read1
            stream.isclosed.return_value=False
            stream.length=0
            connection.return_value.getresponse.return_value.__enter__.return_value=stream
            result=request("https://example.org/notice?day=2",100)
            self.assertEqual(result.body,b"notice")
            self.assertEqual(result.headers,{"content-type":"text/html"})
            self.assertEqual(connection.return_value.request.call_args.args,("GET","/notice?day=2"))
            connection.return_value.close.assert_called_once()

    def test_timeout_and_unsupported_encoding(self):
        response=Mock()
        response.getheader.return_value="br"
        with self.assertRaises(ExtractionError) as err:
            _read_response(response,100,monotonic()+1,Mock())
        self.assertEqual(err.exception.code,"unsupported_encoding")
        response.getheader.return_value="identity"
        with self.assertRaises(ExtractionError) as err:
            _read_response(response,100,monotonic()-1,Mock())
        self.assertEqual(err.exception.code,"fetch_timeout")
