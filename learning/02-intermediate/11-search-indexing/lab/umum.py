"""Koneksi dan data contoh untuk lab I11."""
import os
import random

import psycopg
from opensearchpy import OpenSearch

INDEX = "produk"
pg = lambda: psycopg.connect(host="db", user="lab", dbname="toko", autocommit=True,
                             password=os.environ.get("POSTGRES_PASSWORD", "lab"))
os_ = OpenSearch([{"host": "opensearch", "port": 9200}], use_ssl=False, timeout=60)

JENIS = ["sepatu", "sandal", "kaos", "kemeja", "celana", "tas", "jaket", "topi", "kaos kaki", "dompet"]
SIFAT = ["lari", "kulit", "katun", "olahraga", "anak", "wanita", "pria", "gunung", "santai", "kantor"]
WARNA = ["hitam", "putih", "merah", "biru", "hijau", "coklat", "abu", "kuning"]
MEREK = ["Nusantara", "Garuda", "Merapi", "Bahari", "Rinjani", "Samudra", "Cendana", "Toba"]


def produk(i, rnd):
    jenis, sifat, warna, merek = rnd.choice(JENIS), rnd.choice(SIFAT), rnd.choice(WARNA), rnd.choice(MEREK)
    nama = f"{jenis.title()} {sifat} {warna} {merek}"
    desk = f"{jenis} {sifat} warna {warna} dari {merek}, nyaman dipakai " + rnd.choice(
        ["sehari-hari", "untuk olahraga", "ke kantor", "saat liburan", "di gunung"])
    return {"id": i, "nama": nama, "deskripsi": desk, "harga": rnd.randint(20, 900) * 1000, "terjual": rnd.randint(0, 5000)}


def semua_produk(n, seed=1):
    rnd = random.Random(seed)
    return (produk(i, rnd) for i in range(1, n + 1))
