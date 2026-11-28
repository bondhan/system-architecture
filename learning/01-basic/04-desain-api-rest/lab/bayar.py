"""Klien pembayaran dengan retry, untuk lab B04.

Contoh: python bayar.py --pesanan 50 --kunci
  --kunci   kirim Idempotency-Key yang sama untuk semua percobaan ulang satu pembayaran
Klien menunggu maksimal 1 detik, lalu mencoba lagi (maksimal 4 percobaan).
"""
import argparse
import json
import os
import socket
import urllib.error
import urllib.request
import uuid

BASE = os.environ.get("TARGET_URL", "http://api:8000")


def kirim(method, path, body=None, headers=None, timeout=1.0):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, json.loads(r.read())


def bayar_dengan_retry(pesanan_id, jumlah, pakai_kunci):
    kunci = str(uuid.uuid4())  # satu kunci untuk SATU niat membayar
    for percobaan in range(1, 5):
        headers = {"Idempotency-Key": kunci} if pakai_kunci else {}
        try:
            kirim("POST", "/v1/pembayaran", {"pesanan_id": pesanan_id, "jumlah": jumlah}, headers)
            return percobaan
        except (TimeoutError, socket.timeout, urllib.error.URLError):
            continue  # tidak tahu apakah berhasil, jadi coba lagi
    return percobaan


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pesanan", type=int, default=50)
    ap.add_argument("--kunci", action="store_true")
    a = ap.parse_args()
    ganda = retry = 0
    for _ in range(a.pesanan):
        _, p = kirim("POST", "/v1/pesanan", {"barang": "beras 5 kg", "total": 68000}, timeout=5)
        retry += bayar_dengan_retry(p["id"], p["total"], a.kunci) - 1
        _, cek = kirim("GET", f"/v1/pesanan/{p['id']}", timeout=5)
        ganda += cek["jumlah_pembayaran"] > 1
    mode = "DENGAN Idempotency-Key" if a.kunci else "TANPA Idempotency-Key"
    print(f"mode                 : {mode}")
    print(f"pesanan dibayar      : {a.pesanan}")
    print(f"percobaan ulang      : {retry}")
    print(f"pelanggan tertagih >1: {ganda}")


if __name__ == "__main__":
    main()
