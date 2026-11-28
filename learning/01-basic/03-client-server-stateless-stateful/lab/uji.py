"""Simulasi pembeli keranjang belanja untuk lab B03.

Mode penuh (default): tiap pembeli menambah N barang satu per satu dan mengecek
isi keranjang setelah setiap penambahan.
  python uji.py --pembeli 20 --barang 5

Mode dua tahap (untuk eksperimen restart):
  python uji.py --tahap isi   # isi keranjang, simpan cookie pembeli ke /data
  (restart sesuatu)
  python uji.py --tahap cek   # baca ulang keranjang dengan cookie yang sama
"""
import argparse
import collections
import json
import os
import urllib.request
from http.cookiejar import LWPCookieJar

BASE = os.environ.get("TARGET_URL", "http://lb")
FILE_COOKIE = "/data/pembeli-{}.txt"


def buka(jar):
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def tambah(opener, barang):
    req = urllib.request.Request(f"{BASE}/keranjang/tambah?barang={barang}", method="POST")
    with opener.open(req, timeout=5) as r:
        return json.loads(r.read())


def lihat(opener):
    with opener.open(f"{BASE}/keranjang", timeout=5) as r:
        return json.loads(r.read())


def mode_penuh(a):
    tulis, baca = collections.Counter(), collections.Counter()
    salah = 0
    for _ in range(a.pembeli):
        op = buka(LWPCookieJar())
        for i in range(1, a.barang + 1):
            tulis[tambah(op, f"barang{i}")["instance"]] += 1
            isi = lihat(op)
            baca[isi["instance"]] += 1
            salah += len(isi["isi"]) != i
    total = a.pembeli * a.barang
    print(f"cek keranjang          : {total}")
    print(f"keranjang salah        : {salah} ({100 * salah / total:.0f}%)")
    print(f"tambah dilayani oleh   : {dict(sorted(tulis.items()))}")
    print(f"lihat dilayani oleh    : {dict(sorted(baca.items()))}")


def mode_isi(a):
    for p in range(a.pembeli):
        jar = LWPCookieJar(FILE_COOKIE.format(p))
        op = buka(jar)
        for i in range(1, a.barang + 1):
            tambah(op, f"barang{i}")
        jar.save(ignore_discard=True)
    print(f"{a.pembeli} pembeli masing-masing mengisi {a.barang} barang; cookie disimpan")


def mode_cek(a):
    utuh = 0
    for p in range(a.pembeli):
        jar = LWPCookieJar(FILE_COOKIE.format(p))
        jar.load(ignore_discard=True)
        utuh += len(lihat(buka(jar))["isi"]) == a.barang
    print(f"keranjang masih utuh   : {utuh} dari {a.pembeli}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pembeli", type=int, default=20)
    ap.add_argument("--barang", type=int, default=5)
    ap.add_argument("--tahap", choices=["penuh", "isi", "cek"], default="penuh")
    a = ap.parse_args()
    {"penuh": mode_penuh, "isi": mode_isi, "cek": mode_cek}[a.tahap](a)


if __name__ == "__main__":
    main()
