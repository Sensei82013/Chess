"""Runs the web app's tests in a real browser, headless: the UI regression tests (ui.html:
the built app clicked like a person) and the unit tests (index.html, with the slow ones).

    python tests/browser.py            # finds Chrome, Chromium or Edge
    CHROME=/path/to/chrome python tests/browser.py

Serves the webapp folder on a free local port, opens each page in headless Chrome with a
throwaway profile, and waits for the page to post its results back to that server. Chrome
runs on real time, not on --virtual-time-budget: virtual time jumps the page's clocks ahead
while a worker computes, so Stockfish (a WebAssembly worker) would time out under it.
Exit code 1 on any failure. CI runs it on every push (.github/workflows/ci.yml).
"""
import functools
import http.server
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PAGES = [("UI regression", "ui", "tests/ui.html?report"), ("unit", "unit", "tests/index.html?full&report")]
TIMEOUT_S = 600
RESULTS = {}
POSTED = threading.Condition()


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

    def do_POST(self):
        # a test page reporting: POST /__report?page=<name>, body = its output
        m = re.match(r"/__report\?page=(\w+)$", self.path)
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8", "replace")
        self.send_response(204 if m else 404)
        self.end_headers()
        if m:
            with POSTED:
                RESULTS[m.group(1)] = body
                POSTED.notify_all()


def serve():
    handler = functools.partial(Quiet, directory=ROOT)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def run_page(browser, url, name):
    """Open the page headless and wait (real time) until it posts its results."""
    profile = tempfile.mkdtemp(prefix="cb-test-")
    args = [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
            "--disable-extensions", "--mute-audio", "--window-size=1400,1000",
            "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
            "--user-data-dir=" + profile, url]
    if sys.platform.startswith("linux"):
        args.insert(1, "--no-sandbox")
    proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.time() + TIMEOUT_S
        with POSTED:
            while name not in RESULTS and proc.poll() is None and time.time() < deadline:
                POSTED.wait(1)
            return RESULTS.get(name)
    finally:
        proc.kill()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            pass
        time.sleep(0.5)   # Windows lets go of the profile a moment after
        shutil.rmtree(profile, ignore_errors=True)


def main():
    browser = find_browser()
    srv = serve()
    base = "http://127.0.0.1:%d/" % srv.server_address[1]
    print("browser:", browser)
    failed = False
    for label, name, page in PAGES:
        t0 = time.time()
        text = run_page(browser, base + page, name)
        lines = (text or "").splitlines()
        summary = next((l for l in reversed(lines) if re.search(r"\d+ passed, \d+ failed", l)), None)
        finished = text is not None and summary
        for l in lines:
            if "FAIL" in l or l.startswith("NOTE"):
                print(l)
        if not finished:
            print("%s tests did not finish in the browser in %d s (%d lines of output)" % (label, time.time() - t0, len(lines)))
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
