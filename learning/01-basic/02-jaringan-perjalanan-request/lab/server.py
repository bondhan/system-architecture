"""Server lab B02: melayani HTTP (8080) dan HTTPS (8443) dari kode yang sama.

SERVER_MS mensimulasikan waktu kerja server per request. Sengaja kecil (20 ms)
agar terlihat bahwa sebagian besar waktu tunggu terjadi di jaringan.
"""
import os
import ssl
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SERVER_MS = int(os.environ.get("SERVER_MS", "20"))
HALAMAN = ("<html><body><h1>Toko Bu Sari</h1>" + "<p>produk</p>" * 200 + "</body></html>").encode()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"  # koneksi bisa dipakai ulang (keep-alive)

    def do_GET(self):
        if self.path == "/health":
            body = b"ok"
        elif self.path == "/halaman":
            time.sleep(SERVER_MS / 1000)
            body = HALAMAN
        else:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def jalankan_http():
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()


def jalankan_https():
    srv = ThreadingHTTPServer(("0.0.0.0", 8443), Handler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion[os.environ.get("TLS_MIN", "TLSv1_2")]
    ctx.maximum_version = ssl.TLSVersion[os.environ.get("TLS_MAX", "TLSv1_3")]
    ctx.load_cert_chain("cert.pem", "key.pem")
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    srv.serve_forever()


if __name__ == "__main__":
    print(f"HTTP :8080, HTTPS :8443, server_ms={SERVER_MS}", flush=True)
    threading.Thread(target=jalankan_http, daemon=True).start()
    jalankan_https()
