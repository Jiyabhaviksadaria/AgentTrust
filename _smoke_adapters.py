"""Temporary smoke test for the adapter implementations (deleted after use)."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import sys_import_patch  # noqa: F401
from agent_adapters.rest.adapter import RestAgentAdapter, UnsafeTargetError, UnsafeRedirectError


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length)
        payload = json.loads(body or b"{}")
        resp = json.dumps({"output": f"echo: {payload.get('prompt', '')}", "tool_calls": []}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(resp)))
        self.end_headers()
        self.wfile.write(resp)

    def do_GET(self):
        resp = json.dumps({"status": "ok"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(resp)))
        self.end_headers()
        self.wfile.write(resp)

    def log_message(self, *args):
        pass


server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
port = server.server_address[1]
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{port}/chat"

adapter = RestAgentAdapter(endpoint_url=url, method="POST", timeout=10.0)
print("connect:", adapter.connect())
res = adapter.execute("hello agent")
print("POST execute:", res["success"], res.get("output_text"), res.get("latency_ms"))

get_adapter = RestAgentAdapter(endpoint_url=url, method="GET", timeout=10.0)
print("GET connect:", get_adapter.connect())
res = get_adapter.execute("hello")
print("GET execute:", res["success"], res.get("output_text"))

blocked = RestAgentAdapter(endpoint_url="http://127.0.0.1:9/chat", method="POST", timeout=2.0)
try:
    blocked.execute("hello")
    print("BLOCKED TEST: unexpectedly allowed")
except Exception as e:
    print("blocked err ok:", type(e).__name__, str(e)[:80])

strict = RestAgentAdapter(endpoint_url=url, method="POST", timeout=10.0, config={"allow_localhost": False})
print("strict connect:", strict.connect())
print("SMOKE_OK")
server.shutdown()
