"""Bandingkan tiga cara mencari produk: LIKE, full-text PostgreSQL, dan OpenSearch.

Contoh: python cari.py "sepatu lari hitam"
        python cari.py "sepatu lri hitm"      (salah ketik)
"""
import statistics
import sys
import time

from umum import INDEX, os_, pg

kata = sys.argv[1] if len(sys.argv) > 1 else "sepatu lari hitam"
c = pg()


def ukur(f, n=5):
    f()
    hasil, keluar = [], None
    for _ in range(n):
        t = time.perf_counter()
        keluar = f()
        hasil.append((time.perf_counter() - t) * 1000)
    return statistics.median(hasil), keluar


def like():
    pola = [f"%{k}%" for k in kata.split()]
    sql = "SELECT nama FROM produk WHERE " + " AND ".join(["(nama ILIKE %s OR deskripsi ILIKE %s)"] * len(pola))
    rows = c.execute(sql + " LIMIT 5", [p for p in pola for _ in (0, 1)]).fetchall()
    total = c.execute(sql.replace("SELECT nama", "SELECT count(*)"), [p for p in pola for _ in (0, 1)]).fetchone()[0]
    return total, [r[0] for r in rows]


def fts():
    q = "plainto_tsquery('simple', %s)"
    rows = c.execute(f"SELECT nama FROM produk WHERE cari @@ {q} ORDER BY ts_rank(cari, {q}) DESC, terjual DESC LIMIT 5",
                     (kata, kata)).fetchall()
    total = c.execute(f"SELECT count(*) FROM produk WHERE cari @@ {q}", (kata,)).fetchone()[0]
    return total, [r[0] for r in rows]


def opensearch():
    r = os_.search(index=INDEX, body={"size": 5, "track_total_hits": True, "query": {"multi_match": {
        "query": kata, "fields": ["nama^2", "deskripsi"], "fuzziness": "AUTO", "operator": "and"}}})
    return r["hits"]["total"]["value"], [h["_source"]["nama"] for h in r["hits"]["hits"]]


print(f'kata kunci: "{kata}"')
for nama, f in (("PostgreSQL LIKE '%...%'", like), ("PostgreSQL full-text + GIN", fts), ("OpenSearch (BM25, fuzzy)", opensearch)):
    ms, (total, teratas) = ukur(f)
    print(f"  {nama:27s} {ms:8.1f} ms  {total:6,} hasil  teratas: {teratas[:3]}")
