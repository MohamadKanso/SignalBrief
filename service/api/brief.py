"""Read-only public endpoint. Only directory keys can initiate a fixed-host lookup."""

import json
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlsplit

from filings import DIRECTORY, Unsupported, run


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        params = parse_qs(urlsplit(self.path).query)
        if params.get("v") == ["2"]:
            del params["v"]
        if params == {"directory": ["1"]}:
            return self.reply(200, DIRECTORY, 86400)
        ticker = params.get("ticker", [""])[0]
        if params != {"ticker": [ticker]} or ticker not in DIRECTORY:
            return self.reply(400, {"error": "Select a valid ticker."})
        try:
            report = run(ticker)
        except Unsupported as exc:
            return self.reply(422, {"error": str(exc)})
        except Exception as exc:
            print("Filing lookup failed", type(exc).__name__, getattr(exc, "code", None))
            return self.reply(
                503, {"error": "SEC data is unavailable. Retry or open the quarterly archive."}
            )
        self.reply(200, report)

    def reply(self, status, data, ttl=0):
        payload = json.dumps(data, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header(
            "Cache-Control", "public, max-age=0, s-maxage=" + str(ttl) if ttl else "no-store"
        )
        self.end_headers()
        self.wfile.write(payload)
