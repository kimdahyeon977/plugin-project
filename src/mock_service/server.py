"""Standalone HTTP mode for the mock MTS service, so the watcher genuinely
polls over the network and faults can be injected from another terminal.

    python3 src/mock_service/server.py [--port 8642]

Endpoints:
    GET  /health             -> 200 JSON snapshot (503 when taken down)
    POST /inject/<PATTERN>   -> inject EXECUTION_DELAY | CONNECTIVITY_OUTAGE
    POST /clear              -> clear all faults
    POST /down               -> service stops answering health checks
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from clock import SystemClock
from mock_service import MockService


def make_handler(service):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/health":
                return self._reply(404, {"error": "not found"})
            snapshot = service.get_snapshot()
            if snapshot is None:
                return self._reply(503, {"error": "service down"})
            return self._reply(200, snapshot)

        def do_POST(self):
            if self.path.startswith("/inject/"):
                pattern = self.path.split("/inject/", 1)[1]
                try:
                    service.inject_fault(pattern)
                except ValueError as exc:
                    return self._reply(400, {"error": str(exc)})
                return self._reply(200, {"injected": pattern})
            if self.path == "/clear":
                service.clear_faults()
                return self._reply(200, {"cleared": True})
            if self.path == "/down":
                service.take_down()
                return self._reply(200, {"down": True})
            return self._reply(404, {"error": "not found"})

        def log_message(self, fmt, *args):
            print(f"[mock-service] {fmt % args}")

        def _reply(self, status, body):
            data = json.dumps(body).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return Handler


def main(argv):
    port = int(argv[argv.index("--port") + 1]) if "--port" in argv else 8642
    service = MockService(SystemClock())
    server = HTTPServer(("127.0.0.1", port), make_handler(service))
    print(f"[mock-service] listening on http://127.0.0.1:{port} (Ctrl-C to stop)")
    server.serve_forever()


if __name__ == "__main__":
    main(sys.argv[1:])
