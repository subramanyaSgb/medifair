import json
from email.message import Message
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest

from scripts.release_smoke import SmokeFailure, run_checks

COMMIT = "a" * 40
VERSION = "0.2.67"


@pytest.fixture
def deployment():
    state = {
        "health": {
            "status": "ok", "commit": COMMIT, "version": VERSION,
            "price_references_verified": False, "uploads_enabled": False, "uploads_disabled": True,
        },
        "capture": f'<script src="/assets/capture.js?v={VERSION}"></script>',
        "result": {"reference_status": "unavailable", "lines": [{"difference": "1.00"}]},
        "cache": "no-store",
        "requests": [],
        "redirect": False,
    }

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, kind, value):
            headers = Message()
            headers["Content-Type"] = kind
            headers["Cache-Control"] = state["cache"]
            self.send_response(200)
            for key, header in headers.items():
                self.send_header(key, header)
            self.end_headers()
            self.wfile.write(value.encode())

        def do_GET(self):
            state["requests"].append(("GET", self.path))
            if state["redirect"]:
                self.send_response(302)
                self.send_header("Location", "/unexpected")
                self.end_headers()
            elif self.path == "/healthz":
                self.reply("application/json", json.dumps(state["health"]))
            else:
                self.reply("text/html", state["capture"])

        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            state["requests"].append(("POST", self.path, payload))
            self.reply("application/json", json.dumps(state["result"]))

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}", state
        finally:
            server.shutdown()
            thread.join(timeout=3)


def test_smoke_checks_exact_deployment_and_sends_only_fictional_arithmetic(deployment):
    base, state = deployment
    result = run_checks(base, COMMIT, VERSION, "paused")
    assert result["uploads"] == "paused"
    assert result["synthetic_difference"] == "1.00"
    assert state["requests"] == [
        ("GET", "/healthz"), ("GET", "/?screen=capture"),
        ("POST", "/api/v1/bill-reviews", {"lines": [
            {"description": "SYNTHETIC RELEASE CHECK", "quantity": "2",
             "unit_price": "10.00", "amount": "21.00", "confirmed": True},
        ]}),
    ]


@pytest.mark.parametrize("change", ["wrong-commit", "price-gate", "wrong-version", "redirect", "cache"])
def test_smoke_stops_before_post_if_deployment_does_not_match(deployment, change):
    base, state = deployment
    if change == "wrong-commit":
        state["health"]["commit"] = "b" * 40
    elif change == "price-gate":
        state["health"]["price_references_verified"] = True
    elif change == "wrong-version":
        state["capture"] = '<script src="/assets/capture.js?v=0.2.0"></script>'
    elif change == "redirect":
        state["redirect"] = True
    elif change == "cache":
        state["cache"] = "public"
    with pytest.raises(SmokeFailure):
        run_checks(base, COMMIT, VERSION, "paused")
    assert not any(r[0] == "POST" for r in state["requests"])
    assert not any(r[1] == "/unexpected" for r in state["requests"])


def test_smoke_rejects_unexpected_origin(deployment):
    with pytest.raises(SmokeFailure, match="origin"):
        run_checks("https://example.invalid", COMMIT, VERSION)


def test_smoke_does_not_repeat_private_or_untrusted_response_text(deployment):
    base, state = deployment
    state["result"] = {"message": "SYNTHETIC RESPONSE CONTENT MARKER"}
    with pytest.raises(SmokeFailure, match="arithmetic") as error:
        run_checks(base, COMMIT, VERSION)
    assert "SYNTHETIC RESPONSE CONTENT MARKER" not in str(error.value)


def test_smoke_stops_before_post_if_ocr_pause_is_not_in_effect(deployment):
    base, state = deployment
    state["health"].update(uploads_enabled=True, uploads_disabled=False)
    with pytest.raises(SmokeFailure, match="expected state"):
        run_checks(base, COMMIT, VERSION, "paused")
    assert state["requests"] == [("GET", "/healthz")]
