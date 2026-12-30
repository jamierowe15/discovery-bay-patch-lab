# SPDX-License-Identifier: MIT
"""The controller sometimes saves an item and still answers with an error. That must not create a second one."""
import importlib.util
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest


@pytest.fixture
def controller(monkeypatch, tmp_path):
    saved, posts = [], []

    class Flaky(BaseHTTPRequestHandler):
        def answer(self, code, data):
            self.send_response(code)
            self.end_headers()
            self.wfile.write(json.dumps(data).encode())

        def do_GET(self):
            wanted = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            self.answer(200, {"results": [s for s in saved if all(s.get(k) == v for k, v in wanted.items())]})

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            posts.append(body)
            if body.get("name") != "Lost":
                saved.append({"id": len(saved) + 1, **body})
            elif len(posts) > 1:
                return self.answer(201, {"id": 9, **body})
            return self.answer(502, {})

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Flaky)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    for name, value in {"AWX_URL": f"http://127.0.0.1:{server.server_port}", "AWX_PASSWORD": "x", "EVIDENCE": str(tmp_path),
                        "no_proxy": "127.0.0.1"}.items():
        monkeypatch.setenv(name, value)
    spec = importlib.util.spec_from_file_location("configure", Path(__file__).parent.parent / "aap/configure.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module.time, "sleep", lambda _: None)
    yield module, posts
    server.shutdown()


def test_an_item_that_was_saved_is_not_created_twice(controller):
    module, posts = controller
    assert module.create("projects", name="Patching playbooks") == 1
    assert len(posts) == 1


def test_an_item_that_was_not_saved_is_sent_again(controller):
    module, posts = controller
    assert module.create("projects", name="Lost") == 9
    assert len(posts) == 2


def test_a_launch_is_never_repeated(controller):
    module, posts = controller
    with pytest.raises(SystemExit, match="502"):
        module.call("POST", "workflow_job_templates/1/launch/", {}, tries=1)
    assert len(posts) == 1
