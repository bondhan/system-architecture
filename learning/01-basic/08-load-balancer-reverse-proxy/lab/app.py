"""Instance aplikasi untuk lab B08. WORK_MS = waktu kerja per request; NAMA = nama instance."""
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NAMA = os.environ.get("NAMA", "app")
WORK_MS = int(os.environ.get("WORK_MS", "20"))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            body = b"ok"
        elif self.path == "/halaman":
            time.sleep(WORK_MS / 1000)
            body = f"dilayani {NAMA}\n".encode()
        else:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("X-Instance", NAMA)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    request_queue_size = 256


if __name__ == "__main__":
    print(f"{NAMA} :8080 work_ms={WORK_MS}", flush=True)
    Server(("0.0.0.0", 8080), Handler).serve_forever()
