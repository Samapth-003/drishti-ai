# Test report

| Environment | Command or check | Result |
|---|---|---|
| Linux x86_64, Python 3.12.16 | Install wheel via pip, run installed-package unit suite | 24 passed |
| Linux x86_64, Python 3.13.5 | `python3.13 scripts/check.py` | 24 passed |
| Linux x86_64, Python 3.12.16 | Installed CLI on `datasets/notice.html` | Complete JSON with five fields and a source timestamp |
| Linux x86_64, Python 3.12.16 | Labeled fixture benchmark | Five of five expected fields matched |

Network policy tests simulate external transport and DNS. The offline fixture,
CLI subprocess, package installation and benchmark ran against real files.
Live website requests, Windows ARM64, Docker, GitHub Actions and coverage
measurement were outside the tests run here.
