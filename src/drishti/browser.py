"""Opt-in rendering of trusted local HTML snapshots in an offline Chromium context."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from .policy import ExtractionError, MAX_BYTES


def render(html):
    if importlib.util.find_spec("playwright") is None:
        raise ExtractionError("browser_unavailable","Install the browser extra and its Chromium runtime.")
    if len(html.encode())>MAX_BYTES:
        raise ExtractionError("response_too_large","Browser input exceeds the document limit.")
    with TemporaryDirectory() as tmp:
        output = Path(tmp)/"rendered.json"
        try:
            job=subprocess.run([sys.executable,"-I",str(Path(__file__).with_name("browser_worker.py")),str(output)],
                               input=html.encode(),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=12)
        except subprocess.TimeoutExpired as err:
            raise ExtractionError("render_timeout","Browser rendering exceeded the time budget.") from err
        if job.returncode or not output.is_file():
            raise ExtractionError("browser_unavailable","A working sandboxed Chromium installation is required.")
        result=json.loads(output.read_text(encoding="utf-8"))
        if "error" in result:
            raise ExtractionError(result["error"],"The snapshot could not be rendered within the limits.")
        return result["html"]
