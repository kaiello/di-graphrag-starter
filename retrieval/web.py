"""Synthetic, read-only loopback demo. Identity is fixed at server startup."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import sys

from . import search

PUBLIC_PORT = 8765
STATIC = Path(__file__).resolve().parents[1] / "web"
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css")}
SEARCH, EVIDENCE = "/v1/search", "/v1/evidence"


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def parse(path, raw):
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if not isinstance(obj, dict):
        raise ValueError
    if path == SEARCH:
        text, k = obj.get("text"), obj.get("k", 5)
        if (obj.keys() - {"text", "route", "k", "expect"}
                or not isinstance(text, str) or not text.strip() or len(text) > 512
                or "\x00" in text or type(k) is not int or not 1 <= k <= 20
                or obj.get("route", "lexical") not in ("lexical", "graph")
                or ("expect" in obj and obj["expect"] not in ("r1", "r2"))):
            raise ValueError
        text.encode("utf-8")  # Reject lone escaped surrogates before SQL binding.
        return {"route": "lexical", **obj}
    if path != EVIDENCE or obj.keys() != {"release", "generation", "scope", "evidence_id"}:
        raise ValueError
    for key, prefix in (("scope", "scope"), ("evidence_id", "evidence")):
        if not isinstance(obj[key], str) or not re.fullmatch(prefix + r":[a-f0-9]{64}", obj[key]):
            raise ValueError
    if (obj["release"] not in ("r1", "r2") or type(obj["generation"]) is not int
            or not 1 <= obj["generation"] < 2**63):
        raise ValueError
    return obj


def lookup(role, path, obj):
    from . import store
    with store.connect(role) as c:
        if path == SEARCH:
            return search.read(c, **obj)
        return search.source(c, obj["release"], obj["evidence_id"],
                             scope=obj["scope"], generation=obj["generation"])


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, *args):
        # Do not log search text, identifiers or untrusted request paths.
        pass

    def send(self, status, body, mime="application/json"):
        if mime == "application/json":
            body = json.dumps(body).encode()
        self.send_response(status)
        if status != 204:
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        host = self.headers.get("Host")
        if (self.headers.get_all("Host") != [host] or host not in self.server.hosts
                or self.headers.get_all("Origin", []) not in ([], ["http://" + host])):
            self.send(403, {"error": "forbidden"})
            return False
        return True

    def do_GET(self):
        if not self.local():
            return
        if self.path == "/favicon.ico":
            return self.send(204, b"", None)
        if self.path not in FILES:
            return self.send(404, {"error": "unavailable"})
        name, mime = FILES[self.path]
        self.send(200, (STATIC / name).read_bytes(), mime)

    def do_POST(self):
        if not self.local():
            return
        if self.path not in (SEARCH, EVIDENCE):
            return self.send(404, {"error": "unavailable"})
        if self.headers.get_content_type() != "application/json":
            return self.send(415, {"error": "expected_json"})
        sizes = self.headers.get_all("Content-Length", [])
        if ("Transfer-Encoding" in self.headers or len(sizes) != 1
                or not re.fullmatch("[0-9]{1,10}", sizes[0])):
            return self.send(400, {"error": "invalid_length"})
        size = int(sizes[0])
        if size > 4096:
            return self.send(413, {"error": "too_large"})
        try:
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise ValueError
            obj = parse(self.path, raw)
        except (ValueError, RecursionError):
            return self.send(400, {"error": "invalid_request"})
        try:
            result = lookup(self.server.role, self.path, obj)
        except Exception as exc:
            print(type(exc).__name__, file=sys.stderr, flush=True)
            return self.send(503, {"error": "verification_failed"})
        if result is None:
            return self.send(404, {"error": "unavailable"})
        self.send(200, result)


def server(address, role="reader", public_port=None):
    if role not in ("reader", "limited", "outsider"):
        raise ValueError("Expected a test reader")
    http = ThreadingHTTPServer(address, Handler)
    http.role = role
    port = public_port or http.server_port
    http.hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    return http


if __name__ == "__main__":
    # The Compose publication is restricted to 127.0.0.1 on the host.
    with server(("0.0.0.0", 8080), public_port=PUBLIC_PORT) as app:
        app.serve_forever()
