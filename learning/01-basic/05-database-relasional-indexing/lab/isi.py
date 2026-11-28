"""Isi tabel pelanggan dengan N baris (default 1 juta). Hapus isi lama dulu.

Contoh: python isi.py --baris 1000000
"""
import argparse
import time

from db import sambung

SKEMA = """
DROP TABLE IF EXISTS pelanggan;
CREATE TABLE pelanggan (
    id      bigint PRIMARY KEY,
    email   text        NOT NULL,
    nama    text        NOT NULL,
    kota    text        NOT NULL,
    dibuat  timestamptz NOT NULL
);
"""
ISI = """
INSERT INTO pelanggan (id, email, nama, kota, dibuat)
SELECT g,
       'pelanggan' || g || '@contoh.id',
       'Nama ' || substr(md5(g::text), 1, 8),
       (ARRAY['Jakarta','Surabaya','Bandung','Medan','Makassar','Semarang','Denpasar','Jayapura'])[1 + g %% 8],
       timestamptz '2023-01-01' + (g %% 1000) * interval '1 day' + (g %% 86400) * interval '1 second'
FROM generate_series(1, %s) AS g;
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baris", type=int, default=1_000_000)
    a = ap.parse_args()
    t = time.monotonic()
    with sambung() as c:
        c.execute(SKEMA)
        c.execute(ISI, (a.baris,))
        c.execute("ANALYZE pelanggan")
        ukuran = c.execute("SELECT pg_size_pretty(pg_total_relation_size('pelanggan'))").fetchone()[0]
    print(f"{a.baris:,} baris dimasukkan dalam {time.monotonic() - t:.1f} s; ukuran tabel + index: {ukuran}")


if __name__ == "__main__":
    main()
