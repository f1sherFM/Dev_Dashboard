"""Shared container port and liveness contract; no Django boot required."""
import json
import os
from urllib.request import ProxyHandler, build_opener


def server_port():
    raw = os.getenv("PORT", "8000")
    if not raw.isascii() or not raw.isdecimal() or len(raw) > 5 or not 1 <= int(raw) <= 65535:
        raise ValueError("PORT must be an integer between 1 and 65535.")
    return int(raw)


def healthcheck():
    url = f"http://127.0.0.1:{server_port()}/healthz/"
    with build_opener(ProxyHandler({})).open(url, timeout=3) as response:
        return response.status == 200 and json.load(response) == {"status": "ok", "service": "dev_dashboard"}


if __name__ == "__main__":
    raise SystemExit(0 if healthcheck() else 1)
