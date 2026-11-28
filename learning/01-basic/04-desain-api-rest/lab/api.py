"""API toko untuk lab B04: pesanan dan pembayaran.

Sengaja ada gangguan: dengan peluang PUTUS_PERSEN, server SELESAI mencatat
pembayaran tetapi jawabannya "tersangkut" lebih lama dari batas waktu klien.
Bagi klien, kejadian itu tidak bisa dibedakan dari pembayaran yang gagal.
"""
import hashlib
import json
import os
import random
import sqlite3
import threading
import time
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Query, Response
from pydantic import BaseModel, Field

PUTUS_PERSEN = float(os.environ.get("PUTUS_PERSEN", "0"))
DB = sqlite3.connect("/tmp/toko.db", check_same_thread=False, isolation_level=None)
KUNCI_DB = threading.Lock()  # SQLite satu penulis; cukup untuk lab
DB.executescript("""
CREATE TABLE IF NOT EXISTS pesanan (id INTEGER PRIMARY KEY, barang TEXT NOT NULL, total INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS pembayaran (id INTEGER PRIMARY KEY, pesanan_id INTEGER NOT NULL, jumlah INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS idempotensi (kunci TEXT PRIMARY KEY, sidik TEXT NOT NULL, jawaban TEXT NOT NULL);
""")

app = FastAPI(title="Toko Bu Sari API", version="1.0.0",
              description="Lab B04. Buka /docs untuk dokumentasi OpenAPI.")


class PesananBaru(BaseModel):
    barang: str = Field(min_length=1, max_length=100)
    total: int = Field(gt=0, le=100_000_000)


class PembayaranBaru(BaseModel):
    pesanan_id: int = Field(gt=0)
    jumlah: int = Field(gt=0, le=100_000_000)


@app.get("/health")
def health():
    return {"status": "ok", "putus_persen": PUTUS_PERSEN}


@app.post("/v1/pesanan", status_code=201)
def buat_pesanan(p: PesananBaru, response: Response):
    with KUNCI_DB:
        cur = DB.execute("INSERT INTO pesanan (barang, total) VALUES (?, ?)", (p.barang, p.total))
    response.headers["Location"] = f"/v1/pesanan/{cur.lastrowid}"
    return {"id": cur.lastrowid, "barang": p.barang, "total": p.total}


@app.get("/v1/pesanan/{pesanan_id}")
def lihat_pesanan(pesanan_id: int):
    row = DB.execute("SELECT id, barang, total FROM pesanan WHERE id = ?", (pesanan_id,)).fetchone()
    if not row:
        raise HTTPException(404, "pesanan tidak ditemukan")
    bayar = DB.execute("SELECT COUNT(*), COALESCE(SUM(jumlah), 0) FROM pembayaran WHERE pesanan_id = ?",
                       (pesanan_id,)).fetchone()
    return {"id": row[0], "barang": row[1], "total": row[2], "jumlah_pembayaran": bayar[0], "terbayar": bayar[1]}


@app.get("/v1/pesanan")
def daftar_pesanan(limit: int = Query(20, ge=1, le=100), setelah: int = Query(0, ge=0)):
    """Pagination berbasis kursor: minta item dengan id lebih besar dari `setelah`."""
    rows = DB.execute("SELECT id, barang, total FROM pesanan WHERE id > ? ORDER BY id LIMIT ?",
                      (setelah, limit)).fetchall()
    items = [{"id": r[0], "barang": r[1], "total": r[2]} for r in rows]
    berikut = items[-1]["id"] if len(items) == limit else None
    return {"items": items, "kursor_berikut": berikut}


def _catat_pembayaran(p: PembayaranBaru) -> dict:
    if not DB.execute("SELECT 1 FROM pesanan WHERE id = ?", (p.pesanan_id,)).fetchone():
        raise HTTPException(404, "pesanan tidak ditemukan")
    cur = DB.execute("INSERT INTO pembayaran (pesanan_id, jumlah) VALUES (?, ?)", (p.pesanan_id, p.jumlah))
    return {"id": cur.lastrowid, "pesanan_id": p.pesanan_id, "jumlah": p.jumlah}


@app.post("/v1/pembayaran", status_code=201)
def bayar(p: PembayaranBaru, idempotency_key: Optional[str] = Header(default=None, max_length=100)):
    sidik = hashlib.sha256(p.model_dump_json().encode()).hexdigest()
    with KUNCI_DB:
        if idempotency_key:
            lama = DB.execute("SELECT sidik, jawaban FROM idempotensi WHERE kunci = ?",
                              (idempotency_key,)).fetchone()
            if lama:
                if lama[0] != sidik:
                    raise HTTPException(422, "Idempotency-Key sudah dipakai untuk isi request yang berbeda")
                return json.loads(lama[1])  # ulangan: kirim jawaban yang sama, jangan menagih lagi
        DB.execute("BEGIN")
        try:
            hasil = _catat_pembayaran(p)
            if idempotency_key:
                DB.execute("INSERT INTO idempotensi (kunci, sidik, jawaban) VALUES (?, ?, ?)",
                           (idempotency_key, sidik, json.dumps(hasil)))
            DB.execute("COMMIT")
        except Exception:
            DB.execute("ROLLBACK")
            raise
    if random.random() * 100 < PUTUS_PERSEN:
        time.sleep(3)  # pembayaran SUDAH tercatat, tapi jawaban terlambat
    return hasil
