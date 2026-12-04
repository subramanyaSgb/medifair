"""Check a known MediFair deployment using only fictional arithmetic."""
import argparse
import json
import re
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

PRODUCTION = "https://medifair.vercel.app"
MAX_BODY = 512_000
FIXTURE = {"lines": [{
    "description": "SYNTHETIC RELEASE CHECK", "quantity": "2",
    "unit_price": "10.00", "amount": "21.00", "confirmed": True,
}]}


class SmokeFailure(Exception):
    """A sanitized failure, safe to record without response data."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def run_checks(base, commit, version, expected_uploads=None):
    try:
        target = urlsplit(base)
        local = (
            target.scheme == "http" and target.hostname == "127.0.0.1"
            and target.port is not None and target.netloc == f"127.0.0.1:{target.port}"
            and not target.path and not target.query and not target.fragment
        )
    except ValueError:
        local = False
    if base != PRODUCTION and not local:
        raise SmokeFailure("Use the exact production origin or a loopback test server.")
    valid_commit = re.fullmatch(r"[0-9a-f]{40}", commit)
    valid_version = re.fullmatch(r"[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}", version)
    if not valid_commit or not valid_version:
        raise SmokeFailure("Use a full commit SHA and a numeric release version.")

    opener = build_opener(NoRedirect)

    def read(path, *, payload=None, json_output=True):
        headers = {"Cache-Control": "no-cache"}
        body = None
        if payload is not None:
            body = json.dumps(payload).encode()
            headers["Content-Type"] = "application/json"
        try:
            with opener.open(Request(base + path, data=body, headers=headers), timeout=8) as response:
                value = response.read(MAX_BODY + 1)
                cache = response.headers.get("Cache-Control", "").lower().split(",")
                kind = response.headers.get_content_type()
                if len(value) > MAX_BODY or response.status != 200:
                    raise SmokeFailure(f"{path}: unexpected response status or size.")
        except HTTPError as exc:
            raise SmokeFailure(f"{path}: unexpected HTTP status {exc.code}.") from None
        except (OSError, HTTPException, ValueError):
            raise SmokeFailure(f"{path}: connection or response failed.") from None
        if not json_output:
            if kind != "text/html":
                raise SmokeFailure(f"{path}: expected an HTML response.")
            return value
        if "no-store" not in {token.strip() for token in cache} or kind != "application/json":
            raise SmokeFailure(f"{path}: expected non-cacheable JSON.")
        try:
            data = json.loads(value)
        except (ValueError, RecursionError):
            raise SmokeFailure(f"{path}: invalid JSON.") from None
        if not isinstance(data, dict):
            raise SmokeFailure(f"{path}: invalid JSON object.")
        return data

    health = read("/healthz")
    if (health.get("status"), health.get("commit"), health.get("version")) != ("ok", commit, version):
        raise SmokeFailure("The production commit or release version does not match.")
    if health.get("price_references_verified") is not False:
        raise SmokeFailure("The price-reference gate did not report disabled.")
    uploads = {(False, True): "paused", (True, False): "enabled", (False, False): "unconfigured"}
    enabled, paused = health.get("uploads_enabled"), health.get("uploads_disabled")
    if not isinstance(enabled, bool) or not isinstance(paused, bool) or (enabled, paused) not in uploads:
        raise SmokeFailure("Upload configuration flags are inconsistent.")
    upload_status = uploads[enabled, paused]
    if expected_uploads is not None and upload_status != expected_uploads:
        raise SmokeFailure("Upload configuration does not match the expected state.")
    shell = read("/?screen=capture", json_output=False)
    if f'src="/assets/capture.js?v={version}"'.encode() not in shell:
        raise SmokeFailure("The capture shell does not reference the expected version.")
    report = read("/api/v1/bill-reviews", payload=FIXTURE)
    lines = report.get("lines")
    if (report.get("reference_status") != "unavailable" or not isinstance(lines, list) or len(lines) != 1
            or not isinstance(lines[0], dict) or lines[0].get("difference") != "1.00"):
        raise SmokeFailure("Fictional bill arithmetic or price abstention did not match.")
    return {"commit": commit, "version": version, "uploads": upload_status, "synthetic_difference": "1.00"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--expect-uploads", choices=("enabled", "paused", "unconfigured"))
    parser.add_argument("--base-url", default=PRODUCTION)
    args = parser.parse_args()
    try:
        result = run_checks(args.base_url, args.commit, args.version, args.expect_uploads)
    except SmokeFailure as exc:
        parser.exit(1, f"Smoke failed: {exc}\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
