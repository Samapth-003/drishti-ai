"""Network policy and a read-only, size-limited HTTPS transport."""

from dataclasses import dataclass
import http.client
import ipaddress
import re
import socket
import ssl
from time import monotonic, sleep
from urllib.parse import parse_qsl, quote, urljoin, urlsplit, urlunsplit


USER_AGENT = "DrishtiAI"
MAX_BYTES = 2_000_000
REDIRECT_CODES = {301, 302, 303, 307, 308}
DNS_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
PERCENT_ESCAPE = re.compile(r"%([0-9a-fA-F]{2})")
UNRESERVED = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")


class ExtractionError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Response:
    status: int
    headers: dict[str, str]
    body: bytes


def public_address(value):
    address = ipaddress.ip_address(value)
    if isinstance(address, ipaddress.IPv6Address):
        if address.ipv4_mapped:
            return public_address(str(address.ipv4_mapped))
        if address.sixtofour or address.teredo or address in ipaddress.ip_network("64:ff9b::/96"):
            return False
    return address.is_global and not address.is_multicast and not address.is_reserved


def canonical_url(value):
    if not isinstance(value,str) or not value or len(value)>4096 or re.search(r"[\x00-\x20\x7f\\]", value):
        raise ExtractionError("invalid_url", "Provide an HTTPS URL without spaces or control characters.")
    try:
        parts = urlsplit(value)
        port = parts.port
        host = (parts.hostname or "").encode("idna").decode().lower().rstrip(".")
    except (ValueError, UnicodeError) as error:
        raise ExtractionError("invalid_url", "The website URL is malformed.") from error

    if parts.scheme != "https" or port not in (443, None) or "@" in parts.netloc:
        raise ExtractionError("invalid_url", "Use HTTPS on port 443 with no URL credentials.")
    sensitive = {"access_token","api_key","apikey","authorization","password","secret","token","x-amz-signature"}
    if any(k.casefold() in sensitive for k,_ in parse_qsl(parts.query,keep_blank_values=True)):
        raise ExtractionError("invalid_url","Credential-bearing query parameters are unsupported.")
    if len(host) > 253 or not all(DNS_LABEL.fullmatch(x) for x in host.split(".")):
        raise ExtractionError("blocked_host", "Use a public DNS hostname.")
    if "." not in host or not host.rsplit(".", 1)[-1][0].isalpha():
        raise ExtractionError("blocked_host", "Use a public DNS hostname.")
    if host.endswith((".localhost", ".local", ".internal", ".lan", ".test", ".invalid", ".onion", ".home.arpa")):
        raise ExtractionError("blocked_host", "The hostname is reserved for non-public use.")

    path = quote(parts.path or "/", safe="/%:@!$&'()*+,;=-._~")
    decoded_dots = re.sub("(?i)%2e", ".", path)
    if any(segment in {".", ".."} for segment in decoded_dots.split("/")):
        raise ExtractionError("invalid_url", "Dot segments are disabled in website paths.")
    query = quote(parts.query, safe="%/?@:!$&'()*+,;=-._~")
    return urlunsplit(("https", host, path, query, ""))


def resolve_public(host):
    try:
        results = socket.getaddrinfo(host + ".", 443, type=socket.SOCK_STREAM)
    except OSError as error:
        raise ExtractionError("dns_failed", "The website hostname could not be resolved.") from error
    addresses = tuple(dict.fromkeys(result[4][0] for result in results))
    if not addresses or any(not public_address(address) for address in addresses):
        raise ExtractionError("blocked_address", "The hostname must resolve exclusively to public addresses.")
    return addresses


class PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host, address):
        super().__init__(host, port=443, timeout=5, context=ssl.create_default_context())
        self.address = address
        self.tls_socket = None

    def connect(self):
        raw_socket = socket.create_connection((self.address, self.port), self.timeout)
        try:
            self.tls_socket = self._context.wrap_socket(raw_socket, server_hostname=self.host)
            self.sock = self.tls_socket
        except BaseException:
            raw_socket.close()
            raise


def _read_response(response, limit, deadline, tls_socket):
    if response.getheader("Content-Encoding", "identity").strip().lower() != "identity":
        raise ExtractionError("unsupported_encoding", "The response uses an unsupported content encoding.")
    body = bytearray()
    while len(body) <= limit:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise ExtractionError("fetch_timeout", "Reading the response exceeded its time budget.")
        tls_socket.settimeout(min(5, remaining))
        chunk = response.read1(min(32768, limit + 1 - len(body)))
        if not chunk:
            if response.length:
                raise ExtractionError("incomplete_response", "The website closed an incomplete response.")
            return bytes(body)
        body.extend(chunk)
        if len(body) <= limit and response.isclosed():
            if response.length:
                raise ExtractionError("incomplete_response", "The website closed an incomplete response.")
            return bytes(body)
    raise ExtractionError("response_too_large", f"The response exceeds {limit} bytes.")


def request(url, limit):
    parts = urlsplit(url)
    host = parts.hostname
    addresses = resolve_public(host)
    target = urlunsplit(("", "", parts.path, parts.query, ""))
    for address in addresses[:2]:
        connection = PinnedHTTPSConnection(host, address)
        deadline = monotonic() + 15
        try:
            connection.request(
                "GET", target,
                headers={"User-Agent": USER_AGENT, "Connection": "close", "Accept-Encoding": "identity"},
            )
            with connection.getresponse() as response:
                headers = {key.lower(): value for key, value in response.getheaders()}
                body = b""
                if response.status == 200:
                    body = _read_response(response, limit, deadline, connection.tls_socket)
                return Response(response.status, headers, body)
        except ssl.SSLCertVerificationError as error:
            raise ExtractionError("tls_failed", "The website TLS certificate failed verification.") from error
        except (OSError, http.client.HTTPException):
            continue
        finally:
            connection.close()
    raise ExtractionError("fetch_failed", "The HTTPS request failed or timed out.")


def _normalize_robot_path(value):
    def replace_escape(match):
        character = chr(int(match[1], 16))
        return character if character in UNRESERVED else "%" + match[1].upper()

    encoded = quote(value, safe="/%?*:$@!&'()+,;=-._~")
    return PERCENT_ESCAPE.sub(replace_escape, encoded)


def _rules(text):
    agents, entries, has_rules = [], [], False
    for line in text.splitlines():
        key, separator, value = line.split("#", 1)[0].partition(":")
        if not separator:
            continue
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent":
            if not value:
                continue
            if has_rules:
                yield agents, entries
                agents, entries, has_rules = [], [], False
            agents.append(value.lower())
        elif agents and key in {"allow", "disallow", "crawl-delay", "request-rate"}:
            # An empty Disallow permits everything, and it still closes the list of agents.
            has_rules = True
            if value:
                entries.append((key, value))
    if agents:
        yield agents, entries


def _robots_allows(body, target):
    try:
        robots = body.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ExtractionError("robots_unavailable", "The robots.txt file is not valid UTF-8.") from error
    groups = list(_rules(robots))
    matched = [entries for agents, entries in groups if USER_AGENT.lower() in agents]
    if not matched:
        matched = [entries for agents, entries in groups if "*" in agents]

    target = _normalize_robot_path(target)
    # A bounded linear wildcard matcher avoids running a remote regular expression.
    best = (-1, True)
    for entries in matched:
        for rule, value in entries:
            if rule in {"crawl-delay", "request-rate"}:
                raise ExtractionError(
                    "robots_rate_limit", "This site's robots.txt specifies a rate directive unsupported by this client."
                )
            if not value.startswith("/"):
                continue
            pattern = _normalize_robot_path(value)
            anchored = pattern.endswith("$")
            pattern = pattern.removesuffix("$")
            if _matches(pattern, target, anchored):
                best = max(best, (len(pattern.replace("*", "")), rule == "allow"))
    return best[1]


def _matches(pattern, target, anchored):
    fragments = pattern.split("*")
    if len(fragments) == 1:
        return pattern == target if anchored else target.startswith(pattern)
    first, *middle, last = fragments
    if not target.startswith(first):
        return False
    end = len(target) - len(last) if anchored else len(target)
    if anchored and (len(first) > end or not target.endswith(last)):
        return False
    index = len(first)
    for fragment in middle:
        if fragment:
            offset = target.find(fragment, index, end)
            if offset == -1:
                return False
            index = offset + len(fragment)
    return anchored or not last or target.find(last, index) != -1


def fetch_with_retry(url, limit, transport=request, pause=sleep):
    """Retry temporary service/gateway errors. A server rate directive ends the attempt."""
    for attempt in range(3):
        response = transport(url,limit)
        if response.status not in (502,503,504) or "retry-after" in response.headers or attempt==2:
            return response
        pause(0.15*2**attempt)


def fetch_html(url, transport=fetch_with_retry, *, documents=False):
    url = canonical_url(url)
    hostname = urlsplit(url).hostname
    robots_url = urljoin(url, "/robots.txt")
    robots = transport(robots_url, 512_000)
    if robots.status not in {200, 404, 410}:
        raise ExtractionError("robots_unavailable", f"robots.txt returned HTTP {robots.status}.")

    seen = set()
    for _ in range(4):
        if url in seen:
            raise ExtractionError("redirect_loop", "The website redirects in a loop.")
        seen.add(url)
        parts = urlsplit(url)
        target = urlunsplit(("", "", parts.path, parts.query, ""))
        if robots.status == 200 and not _robots_allows(robots.body, target):
            raise ExtractionError("robots_disallowed", "The website robots.txt disallows this path.")
        response = transport(url, MAX_BYTES)
        if response.status in REDIRECT_CODES:
            destination = response.headers.get("location")
            if not destination:
                raise ExtractionError("invalid_redirect", "The redirect did not provide a destination.")
            url = canonical_url(urljoin(url, destination))
            if urlsplit(url).hostname != hostname:
                raise ExtractionError("redirect_origin", "Redirects to a different hostname are disabled.")
            continue
        if response.status != 200:
            raise ExtractionError("http_status", f"The website returned HTTP {response.status}.")
        content_type = response.headers.get("content-type", "")
        accepted = {"text/html", "application/xhtml+xml"}
        if documents:
            accepted.update({"text/csv","application/json","application/pdf"})
        if content_type.split(";", 1)[0].strip().lower() not in accepted:
            raise ExtractionError("unsupported_content_type", "The response is not HTML.")
        return url, response.body, content_type
    raise ExtractionError("redirect_limit", "The website exceeded the redirect limit.")
