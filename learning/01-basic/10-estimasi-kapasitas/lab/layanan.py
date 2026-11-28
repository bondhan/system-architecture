"""Layanan dengan kapasitas yang diketahui, untuk memvalidasi kalkulator (lab B10).

WORKERS jalur kerja paralel, masing-masing WORK_MS per request.
Kapasitas teoretis = WORKERS × 1000 / WORK_MS request per detik.
"""
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WORKERS = int(os.environ.get("WORKERS", "4"))
WORK_MS = float(os.environ.get("WORK_MS", "25"))
jalur = threading.Semaphore(WORKERS)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/kerja":
            with jalur:
                time.sleep(WORK_MS / 1000)
        self.send_response(200)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    request_queue_size = 512


if __name__ == "__main__":
    print(f"workers={WORKERS} work_ms={WORK_MS} kapasitas teoretis={WORKERS * 1000 / WORK_MS:.0f} rps", flush=True)
    Server(("0.0.0.0", 8080), Handler).serve_forever()
