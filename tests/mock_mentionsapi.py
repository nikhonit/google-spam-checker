"""Mock of MentionsAPI POST /v1/check (response shape per mentionsapi.com/docs/api/check), for offline tests."""
import http.server
import json
import sys


class H(http.server.BaseHTTPRequestHandler):
    calls = 0

    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != "/v1/check":
            return self._send(404, {"code": "not_found"})
        if self.headers.get("Authorization", "") != "Bearer lvk_live_test":
            return self._send(401, {"code": "missing_authorization"})
        req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        H.calls += 1
        if H.calls > 5:
            return self._send(402, {"code": "insufficient_balance", "balance_cents": 10, "required_cents": 35,
                                    "topup_url": "https://mentionsapi.com/billing"})
        mentioned = "transcript" in req["query"].lower()
        cites = [{"url": "https://www.competitor-one.com/guide", "title": "Guide"},
                 {"url": "https://docs.example.org/x", "title": "Docs"}]
        if mentioned:
            cites.append({"url": "https://testkit.example/blog/article-1", "title": "Ours"})
        self._send(200, {"request_id": "r", "id": "c", "mode": req["mode"], "query": req["query"],
                         "brand": req["brand"], "providers": {req["mode"]: {
                             "mentioned": mentioned, "rank": 2 if mentioned else None,
                             "context": "TestKit returns clean transcripts..." if mentioned else "",
                             "citations": cites, "fan_out": []}},
                         "cost_cents": 15, "cache_hit": False})


port = int(sys.argv[1]) if len(sys.argv) > 1 else 8766
http.server.ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
