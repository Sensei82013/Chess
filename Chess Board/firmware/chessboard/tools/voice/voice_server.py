"""Receives the voice clips that webapp/tools/voice-pack.html renders with Kokoro.

    python tools/voice/voice_server.py [out_dir]      (default: tools/voice/out)

Listens on http://127.0.0.1:8791. Each POST /clip carries one rendered piece of
audio (float32, little endian, mono, at the rate in the query) and its details in
the query string; it is saved as <out>/<voice>/<n>.f32 and listed in
<out>/manifest.jsonl. POST /reset empties the output first. Then run
make_voice_pack.py on the folder.
"""
import json
import os
import shutil
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out"))
count = {}


class Handler(BaseHTTPRequestHandler):
    def cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self):
        self.send_response(204)
        self.cors()
        self.end_headers()

    def reply(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.cors()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        n = sum(count.values())
        self.reply(200, {"out": OUT, "clips": n, "voices": count})

    def do_POST(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        length = int(self.headers.get("Content-Length") or 0)
        data = self.rfile.read(length) if length else b""
        if url.path == "/reset":
            shutil.rmtree(OUT, ignore_errors=True)
            os.makedirs(OUT, exist_ok=True)
            count.clear()
            return self.reply(200, {"ok": True})
        if url.path != "/clip":
            return self.reply(404, {"error": "unknown path"})
        voice = "".join(c for c in q.get("voice", "") if c.isalnum() or c in "_-")
        if not voice or len(data) % 4:
            return self.reply(400, {"error": "need voice and float32 data"})
        os.makedirs(os.path.join(OUT, voice), exist_ok=True)
        n = count.get(voice, 0)
        count[voice] = n + 1
        name = f"{voice}/{n:04d}.f32"
        with open(os.path.join(OUT, name), "wb") as f:
            f.write(data)
        entry = {"voice": voice, "file": name, "rate": int(q.get("rate", 24000)),
                 "kind": q.get("kind", ""), "key": q.get("key", ""), "event": q.get("event", ""),
                 "part": int(q.get("part", 0)), "parts": int(q.get("parts", 1)),
                 "text": q.get("text", "")}
        with open(os.path.join(OUT, "manifest.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self.reply(200, {"ok": True, "file": name})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    print(f"saving voice clips to {OUT} on http://127.0.0.1:8791")
    ThreadingHTTPServer(("127.0.0.1", 8791), Handler).serve_forever()
