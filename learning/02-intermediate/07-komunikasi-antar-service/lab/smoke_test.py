"""Smoke test lab I07 (dipakai `make test`, BL-16)."""
import json
import urllib.request

import grpc

import pesanan_pb2
import pesanan_pb2_grpc

assert json.loads(urllib.request.urlopen("http://server:8080/", timeout=5).read())["id"] == 42
p = pesanan_pb2_grpc.LayananPesananStub(grpc.insecure_channel("server:50051")).Ambil(pesanan_pb2.AmbilPesanan(id=42), timeout=5)
assert p.id == 42 and len(p.item) == 20, p
print("smoke test LULUS")
