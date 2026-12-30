import json
import os
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import agents

GRAPH = agents.build_graph()
LOCK = threading.Lock()


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        with open(os.path.join(ROOT, "web", "index.html"), "rb") as page:
            self._send(200, "text/html", page.read())

    def do_POST(self):
        try:
            size = min(int(self.headers.get("Content-Length", 0)), 2000)
            body = json.loads(self.rfile.read(size))
            with LOCK:
                if "task" in body:
                    data = agents.start(GRAPH, str(uuid.uuid4()), str(body["task"])[:300])
                elif "approved" in body:
                    data = agents.resume(GRAPH, str(body["thread_id"]), body["approved"] is True)
                else:
                    data = agents.view(GRAPH, str(body["thread_id"]))
            self._send(200, "application/json", json.dumps(data).encode())
        except Exception as exc:
            self._send(400, "application/json", json.dumps({"error": str(exc)}).encode())

    def _send(self, status, kind, body):
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)
