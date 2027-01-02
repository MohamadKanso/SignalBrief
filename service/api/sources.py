"""Public sources only. Clients cannot specify a URL."""

import json
import re
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlsplit

from evidence import coverage, passages
from filings import DIRECTORY


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        params = parse_qs(urlsplit(self.path).query)
        company = params.get("company", [""])[0]
        ticker = params.get("ticker", [""])[0]
        terms = params.get("terms", [""])[0]
        if (
            not re.fullmatch(r"[\w .&'’+-]{0,90}", terms)
            or set(params) - {"ticker", "company", "terms"}
            or not (
                (ticker in DIRECTORY and not company)
                or (not ticker and re.fullmatch(r"[\w .&'’+-]{1,70}", company))
            )
        ):
            return self.reply(400, [])
        try:
            rows = passages(*DIRECTORY[ticker], terms) if ticker else coverage(company, terms)
        except Exception as exc:
            print("Source request failed", type(exc).__name__, getattr(exc, "code", None))
            return self.reply(503, [])
        self.reply(200, rows)

    def reply(self, status, rows):
        body = json.dumps(rows).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, s-maxage=900" if rows else "no-store")
        self.end_headers()
        self.wfile.write(body)
