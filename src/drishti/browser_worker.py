"""Render trusted inline scripts offline. Load no site cookies, forms or subresources."""
import json
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright

URL="https://snapshot.invalid/"
CSP=("sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline'; "
     "connect-src 'none'; frame-src 'none'; form-action 'none'; base-uri 'none'")

def main():
    source=sys.stdin.buffer.read(2_000_001)
    if len(source)>2_000_000:
        return 1
    with sync_playwright() as driver:
        browser=driver.chromium.launch(headless=True,chromium_sandbox=True,timeout=4000)
        try:
            context=browser.new_context(offline=True,service_workers="block",accept_downloads=False)
            page=context.new_page()
            served=False
            def respond(route):
                nonlocal served
                if not served and route.request.url==URL and route.request.is_navigation_request() and route.request.method=="GET":
                    served=True
                    route.fulfill(body=source,content_type="text/html; charset=utf-8",headers={"Content-Security-Policy":CSP})
                else:
                    route.abort()
            context.route("**/*",respond)
            page.goto(URL,wait_until="load",timeout=3000)
            html=page.content()
            result={"html":html} if len(html.encode())<=2_000_000 else {"error":"response_too_large"}
            Path(sys.argv[1]).write_text(json.dumps(result),encoding="utf-8")
        finally:
            browser.close()
    return 0

if __name__=="__main__":
    raise SystemExit(main())
