from datetime import date
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import argparse
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from policy import answer

HTML = (Path(__file__).parent / "index.html").read_bytes()


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, content_type, data):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def json(self, status, value):
        self.respond(status, "application/json", json.dumps(value).encode())

    def do_GET(self):
        parts = urlsplit(self.path)
        if parts.path == "/":
            self.respond(HTTPStatus.OK, "text/html; charset=utf-8", HTML)
        elif parts.path == "/health":
            self.json(HTTPStatus.OK, {"status": "ok"})
        elif parts.path == "/api/search":
            try:
                query = parse_qs(parts.query, max_num_fields=4)
                text, on = query["q"][0].strip(), date.fromisoformat(query["on"][0])
                if not 4 <= len(text) <= 300:
                    raise ValueError
            except (KeyError, ValueError):
                self.json(HTTPStatus.BAD_REQUEST, {"error": "Provide a question of 4–300 characters and a valid date."})
                return
            self.json(HTTPStatus.OK, answer(text, on))
        else:
            self.json(HTTPStatus.NOT_FOUND, {"error": "Not found"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", default=8761, type=int)
    args = parser.parse_args()
    print(f"PolicyTrace at http://127.0.0.1:{args.port}", flush=True)
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.serve_forever()
