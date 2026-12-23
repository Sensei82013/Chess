"""Runs the web app's tests in a real browser, headless: the UI regression tests (ui.html:
the built app clicked like a person) and the unit tests (index.html, with the slow ones).

    python tests/browser.py            # finds Chrome, Chromium or Edge
    CHROME=/path/to/chrome python tests/browser.py

Serves the webapp folder on a free local port, opens each page in headless Chrome with a
throwaway profile, and reads the results the page writes. Exit code 1 on any failure.
CI runs it on every push (.github/workflows/ci.yml).
"""
import functools
import html
import http.server
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PAGES = [("UI regression", "tests/ui.html", "ui-done"), ("unit", "tests/index.html?full", None)]


def find_browser():
    if os.environ.get("CHROME"):
        return os.environ["CHROME"]
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge"):
        p = shutil.which(name)
        if p:
            return p
    for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"):
        if os.path.exists(p):
            return p
    sys.exit("no Chrome, Chromium or Edge found: set CHROME to its path")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Quiet, directory=ROOT)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def run_page(browser, url, budget_ms=600000):
    profile = tempfile.mkdtemp(prefix="cb-test-")
    try:
        args = [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                "--disable-extensions", "--mute-audio", "--window-size=1400,1000",
                "--user-data-dir=" + profile, "--virtual-time-budget=%d" % budget_ms, "--dump-dom", url]
        if sys.platform.startswith("linux"):
            args.insert(1, "--no-sandbox")
        r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
        return r.stdout
    finally:
        shutil.rmtree(profile, ignore_errors=True)


def main():
    browser = find_browser()
    srv = serve()
    base = "http://127.0.0.1:%d/" % srv.server_address[1]
    print("browser:", browser)
    failed = False
    for label, page, done_id in PAGES:
        dom = run_page(browser, base + page)
        out = re.search(r'<pre id="out">(.*?)</pre>', dom, re.S)
        lines = html.unescape(re.sub(r"<[^>]+>", "", out.group(1))).splitlines() if out else []
        summary = next((l for l in reversed(lines) if re.search(r"\d+ passed, \d+ failed", l)), None)
        finished = summary and (done_id is None or ('id="%s"' % done_id) in dom)
        for l in lines:
            if "FAIL" in l:
                print(l)
        if not finished:
            print("%s tests did not finish in the browser (%d lines of output)" % (label, len(lines)))
            for l in lines[-5:]:
                print("   ", l)
            failed = True
            continue
        print("%s tests: %s" % (label, summary.strip()))
        if not re.search(r"\b0 failed", summary):
            failed = True
    srv.shutdown()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
