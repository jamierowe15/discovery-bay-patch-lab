# SPDX-License-Identifier: MIT
"""The business application on every server. Patching must never leave it unhealthy."""
import json
import os
import platform
from http.server import BaseHTTPRequestHandler, HTTPServer

CONFIG = "/etc/harbour/health.conf"


def status():
    if os.path.exists(CONFIG):
        with open(CONFIG) as handle:
            return handle.read().strip().partition("=")[2] or "unknown"
    return "ok"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        state = status()
        body = json.dumps({"app": "harbour", "status": state, "host": platform.node()}).encode()
        self.send_response(200 if state == "ok" else 503)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
