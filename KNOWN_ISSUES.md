# Known issues and limitations

- Three of 35 challenge requests produced incorrect schemas. The planner missed a request for the gist, added a summary to one title-and-tables request, and omitted excerpts in one compound request. See the exact outputs in `benchmarks/challenge_results.json`.
- The sample covers English instructions. Complex topics, nested tables and multi-article pages require further evaluation. Signature comparison can miss meaning changes outside the protected terms. A near match is a review signal. No source document is deleted.
- The real inline JavaScript fixture returned browser_unavailable in this workspace. The current build still needs a sandboxed Chromium test. Browser processing is restricted to trusted local snapshots. External JavaScript apps and live public-site accuracy remain unverified.
- The PDF adapter supports text-layer PDFs on Linux. Windows ARM64, Docker and hosted CI for this build remain unverified. Deployed services need externally configured ingress, quotas, TLS and egress policy.
