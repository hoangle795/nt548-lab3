"""Ứng dụng mẫu NT548: một image, chạy thành frontend / products / orders (biến ROLE)."""
import json
import multiprocessing
import os
import random
import sys
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

ROLE = os.getenv("ROLE", "frontend")
PRODUCTS_URL = os.getenv("PRODUCTS_URL", "http://products:8000")
ORDERS_URL = os.getenv("ORDERS_URL", "http://orders:8000")
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://frontend:8000")

REQUESTS = Counter("http_requests_total", "Tổng số request HTTP", ["method", "path", "status"])
LATENCY = Histogram("http_request_duration_seconds", "Độ trễ request HTTP", ["path"],
                    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5))


def fetch(url):
    with urllib.request.urlopen(url, timeout=3) as res:
        return json.loads(res.read())


def route(path):
    """Trả về (status, body). /api/fail và /api/slow dùng để gây lỗi khi demo alert."""
    if path == "/api/fail":
        return 500, {"error": "lỗi giả lập"}
    if path == "/api/slow":
        time.sleep(1.5)
        return 200, {"slept": 1.5}
    time.sleep(random.uniform(0.005, 0.08))
    if ROLE == "products" and path == "/api/products":
        return 200, {"products": ["book", "pen", "laptop"]}
    if ROLE == "orders" and path == "/api/orders":
        return 200, {"orders": [101, 102]}
    if ROLE == "frontend" and path in ("/", "/api/shop"):
        try:
            return 200, {**fetch(PRODUCTS_URL + "/api/products"), **fetch(ORDERS_URL + "/api/orders")}
        except Exception as exc:  # dịch vụ phía sau chết -> 502
            return 502, {"error": str(exc)}
    return 404, {"error": "not found"}


KNOWN = {"/", "/api/shop", "/api/products", "/api/orders", "/api/fail", "/api/slow"}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, body, ctype="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/metrics":
            return self.reply(200, generate_latest(), CONTENT_TYPE_LATEST)
        if path == "/healthz":
            return self.reply(200, b"ok", "text/plain")
        start = time.perf_counter()
        status, body = route(path)
        label = path if path in KNOWN else "other"  # tránh bùng nổ cardinality
        REQUESTS.labels("GET", label, str(status)).inc()
        LATENCY.labels(label).observe(time.perf_counter() - start)
        self.reply(status, json.dumps(body).encode())


def call(url):
    try:
        urllib.request.urlopen(url, timeout=5).read()
    except Exception:
        pass


def burn(seconds):
    end = time.time() + seconds
    while time.time() < end:
        pass


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "serve"
    if cmd == "serve":
        ThreadingHTTPServer(("0.0.0.0", int(os.getenv("PORT", "8000"))), Handler).serve_forever()
    elif cmd == "loadgen":  # tạo tải nền
        while True:
            call(FRONTEND_URL + "/api/shop")
            time.sleep(0.2)
    elif cmd == "hit":  # python app.py hit /api/fail 300  -> gọi liên tục trong 300 giây
        path, end = sys.argv[2], time.time() + int(sys.argv[3])
        while time.time() < end:
            call(FRONTEND_URL + path)
            time.sleep(0.1)
    elif cmd == "burn":  # python app.py burn 600  -> ép CPU mọi core
        procs = [multiprocessing.Process(target=burn, args=(int(sys.argv[2]),))
                 for _ in range(os.cpu_count())]
        for p in procs:
            p.start()
        for p in procs:
            p.join()
    else:
        sys.exit(f"lệnh không hợp lệ: {cmd}")


if __name__ == "__main__":
    main()
