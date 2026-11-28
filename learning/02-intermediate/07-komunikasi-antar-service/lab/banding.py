"""Bandingkan ukuran pesan dan latency REST/JSON vs gRPC/Protobuf.

Contoh: python banding.py --ulang 2000
"""
import argparse
import http.client
import json
import statistics
import time
import urllib.request

import grpc

import pesanan_pb2
import pesanan_pb2_grpc
from data import PESANAN


def ukur(f, n):
    for _ in range(50):
        f()  # pemanasan
    hasil = []
    for _ in range(n):
        t = time.perf_counter()
        f()
        hasil.append((time.perf_counter() - t) * 1000)
    hasil.sort()
    return statistics.median(hasil), hasil[int(len(hasil) * 0.99)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ulang", type=int, default=2000)
    a = ap.parse_args()
    js = json.dumps(PESANAN).encode()
    pb = pesanan_pb2.Pesanan(**{**PESANAN, "item": [pesanan_pb2.Item(**i) for i in PESANAN["item"]]}).SerializeToString()
    print(f"ukuran satu pesanan (20 item): JSON {len(js)} byte, Protobuf {len(pb)} byte ({100 * len(pb) / len(js):.0f}%)")

    def rest_baru():
        with urllib.request.urlopen("http://server:8080/pesanan/42", timeout=5) as r:
            json.loads(r.read())

    keep = http.client.HTTPConnection("server", 8080, timeout=5)

    def rest_keepalive():
        keep.request("GET", "/pesanan/42")
        json.loads(keep.getresponse().read())

    kanal = grpc.insecure_channel("server:50051")
    stub = pesanan_pb2_grpc.LayananPesananStub(kanal)

    def grpc_unary():
        stub.Ambil(pesanan_pb2.AmbilPesanan(id=42), timeout=5)

    print(f"latency per panggilan ({a.ulang} kali, satu klien):")
    for nama, f in (("REST, koneksi baru tiap panggilan", rest_baru), ("REST, koneksi dipakai ulang", rest_keepalive),
                    ("gRPC, satu channel HTTP/2", grpc_unary)):
        p50, p99 = ukur(f, a.ulang)
        print(f"  {nama:34s} p50 {p50:6.3f} ms   p99 {p99:6.3f} ms")


if __name__ == "__main__":
    main()
