"""Stands in for Razorpay, for the browser tests and the preview. It never moves money."""

import itertools
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Starts from the time, so a restart never repeats a number the database already knows.
ids, orders, paid, refunds = itertools.count(int(time.time())), {}, {}, {}


class Razorpay(BaseHTTPRequestHandler):
    """Every order counts as paid as soon as POST /pay/{order} is called, which the test page does."""

    def answer(self, body, status=200):
        raw = json.dumps(body).encode()
        self.send_response(status)
        for k, v in (("Content-Type", "application/json"), ("Content-Length", str(len(raw))), ("Access-Control-Allow-Origin", "*")):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or "{}")
        part = self.path.strip("/").split("/")
        if part[0] == "orders":
            key = f"order_{next(ids)}"
            orders[key] = body["amount"]
            return self.answer({"id": key})
        if part[0] == "pay":
            paid[part[1]] = {"id": f"pay_{next(ids)}", "order_id": part[1], "amount": orders[part[1]], "status": "captured", "fee": 1180}
            return self.answer(paid[part[1]])
        r = {"id": f"rfnd_{next(ids)}", "amount": body["amount"], "status": "processed", "notes": body["notes"]}
        refunds.setdefault(part[1], []).append(r)
        self.answer(r)

    def do_GET(self):
        part = self.path.split("?")[0].strip("/").split("/")
        self.answer({"items": ([paid[part[1]]] if part[1] in paid else []) if part[0] == "orders" else refunds.get(part[1], [])})

    def log_message(self, *_):
        pass


def serve(port: int) -> None:
    threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", port), Razorpay).serve_forever, daemon=True).start()
