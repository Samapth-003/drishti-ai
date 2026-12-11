# Known issues and release gates

- The held-out planner selected the exact schema for 18 of 24 English instructions. It misclassified three of five unsupported requests. Explicit fields remain available when the schema is known.
- Duplicate F1 reached 90.9% across 12 labeled pairs, below the 95% target. Near matching uses a limited recent history. The six navigation tasks share a small authored site.
- The optional sandboxed browser worker is implemented for trusted inline-script snapshots. Its real Chromium test failed here because the executable was absent and its download returned HTTP 403. Remote JavaScript apps, authenticated sites, interactive tabs and client-side APIs are pending.
- A direct live HTTPS attempt to example.org returned dns_failed in this environment. Public-site reliability and real-site generalization remain unmeasured. DNS and response headers can outlast the navigation scheduling budget.
- PDF parsing currently requires Linux and text-layer PDFs. OCR, layout-aware financial tables, publisher-specific policies and multilingual evaluation remain open. Local inline rendering prioritizes the initial load and does not wait for arbitrary late DOM changes.
- Unknown confidence remains null. The HTTP interface is intended for loopback testing. Public operation needs independent egress enforcement, quotas and an ingress request-size limit.
- Windows ARM64, Docker daemon execution and remote CI status remain unverified.
