"""Server lab I07: data yang sama lewat REST/JSON (HTTP/1.1, port 8080) dan gRPC/Protobuf (HTTP/2, port 50051)."""
import json
import threading
from concurrent import futures
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import grpc

import pesanan_pb2
import pesanan_pb2_grpc
from data import PESANAN

JSON = json.dumps(PESANAN).encode()


class Rest(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"  # izinkan keep-alive

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(JSON)))
        self.end_headers()
        self.wfile.write(JSON)

    def log_message(self, *args):
        pass


class Grpc(pesanan_pb2_grpc.LayananPesananServicer):
    def Ambil(self, req, ctx):
        return pesanan_pb2.Pesanan(**{**PESANAN, "item": [pesanan_pb2.Item(**i) for i in PESANAN["item"]]})


if __name__ == "__main__":
    threading.Thread(target=ThreadingHTTPServer(("0.0.0.0", 8080), Rest).serve_forever, daemon=True).start()
    g = grpc.server(futures.ThreadPoolExecutor(max_workers=16))
    pesanan_pb2_grpc.add_LayananPesananServicer_to_server(Grpc(), g)
    g.add_insecure_port("0.0.0.0:50051")  # tanpa TLS: hanya lab
    g.start()
    print("REST :8080, gRPC :50051", flush=True)
    g.wait_for_termination()
