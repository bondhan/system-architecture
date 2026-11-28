"""Muat N produk ke PostgreSQL (dengan index full-text) dan OpenSearch.

Contoh: python muat.py --produk 200000
"""
import argparse
import time

from opensearchpy import helpers

from umum import INDEX, os_, pg, semua_produk

ap = argparse.ArgumentParser()
ap.add_argument("--produk", type=int, default=200_000)
a = ap.parse_args()
t = time.monotonic()
with pg() as c:
    c.execute("DROP TABLE IF EXISTS produk; CREATE TABLE produk (id int PRIMARY KEY, nama text, deskripsi text, "
              "harga int, terjual int)")
    with c.cursor().copy("COPY produk FROM STDIN") as cp:
        for p in semua_produk(a.produk):
            cp.write_row((p["id"], p["nama"], p["deskripsi"], p["harga"], p["terjual"]))
    # Full-text search PostgreSQL: kolom tsvector + index GIN (inverted index di dalam PostgreSQL)
    c.execute("ALTER TABLE produk ADD COLUMN cari tsvector GENERATED ALWAYS AS "
              "(to_tsvector('simple', nama || ' ' || deskripsi)) STORED")
    c.execute("CREATE INDEX ON produk USING gin (cari)")
    c.execute("ANALYZE produk")
print(f"PostgreSQL: {a.produk:,} produk + index GIN dalam {time.monotonic() - t:.0f} s")
t = time.monotonic()
if os_.indices.exists(index=INDEX):
    os_.indices.delete(index=INDEX)
os_.indices.create(index=INDEX, body={"settings": {"number_of_shards": 1, "number_of_replicas": 0,
                                                   "refresh_interval": "1s"}})
helpers.bulk(os_, ({"_index": INDEX, "_id": p["id"], "_source": p} for p in semua_produk(a.produk)), chunk_size=5000)
os_.indices.refresh(index=INDEX)
print(f"OpenSearch: {os_.count(index=INDEX)['count']:,} dokumen terindeks dalam {time.monotonic() - t:.0f} s")
