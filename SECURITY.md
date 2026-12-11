# Security and access policy

Report issues to a maintainer privately. Public issues should omit secrets and
sensitive request data.

| Threat | Control in 0.1.0 |
|---|---|
| Network access outside the requested public site | HTTPS and port 443 only. Public DNS addresses are checked, then the connection uses a numeric address with hostname-verified TLS. URL credentials and cross-host redirects are rejected. |
| Website access restrictions | Check the same-origin robots.txt first. Honor supported agent rules, wildcard paths and end anchors. Reject unhandled rate directives and robots errors other than 404/410. Recheck redirected paths. |
| Untrusted HTML and indirect prompt injection | Parse HTML as data. Script tags are excluded and no application action or model instruction originates from the page. |
| Resource consumption | Limit redirects, candidate IP addresses, bytes and HTML nodes and depth. Use socket timeouts and a body-read budget. DNS and response headers depend on the operating system and transport, so a hard end-to-end deadline remains pending. |
| Credential exposure | No credential inputs, cookies or authentication. Assume that source URLs and their query strings may appear in output. Supply credential-free URLs. |

Use the local tool in a trusted process. A public server would require its
own enforced egress restrictions, quotas and use of a hard execution deadline.
