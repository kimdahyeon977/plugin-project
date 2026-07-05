"""HTTP client with the same get_snapshot() contract as MockService, so the
Sampler can poll a real endpoint. Any connection error or non-200 answer
returns None — an unreachable service is itself an outage signal."""
import json
import urllib.request


class HttpService:
    def __init__(self, base_url):
        self._url = base_url.rstrip("/") + "/health"

    def get_snapshot(self):
        try:
            with urllib.request.urlopen(self._url, timeout=5) as resp:
                if resp.status != 200:
                    return None
                return json.loads(resp.read().decode("utf-8"))
        except Exception:
            return None
