"""Jalankan beberapa query, laporkan median waktu dan jenis rencana (plan).

Contoh: python ukur.py --ulang 5
Waktu diambil dari EXPLAIN ANALYZE (waktu eksekusi di dalam database).
"""
import argparse
import json
import statistics

from db import sambung

QUERY = [
    ("Q1 cari 1 email (=)", "SELECT * FROM pelanggan WHERE email = 'pelanggan500000@contoh.id'"),
    ("Q2 email diawali (LIKE 'x%')", "SELECT * FROM pelanggan WHERE email LIKE 'pelanggan77777%'"),
    ("Q3 nama mengandung (LIKE '%x%')", "SELECT * FROM pelanggan WHERE nama LIKE '%abcd%'"),
    ("Q4 kota + rentang waktu", "SELECT count(*) FROM pelanggan WHERE kota = 'Medan' "
                                "AND dibuat >= '2025-06-01' AND dibuat < '2025-06-08'"),
    ("Q5 rentang waktu saja", "SELECT count(*) FROM pelanggan WHERE dibuat >= '2025-06-01' AND dibuat < '2025-06-08'"),
]


def node_utama(plan):
    """Ambil jenis node pemindai paling bawah (Seq Scan / Index Scan / ...)."""
    jenis = []

    def jalan(p):
        if "Scan" in p["Node Type"]:
            jenis.append(p["Node Type"] + (f" ({p['Index Name']})" if "Index Name" in p else ""))
        for anak in p.get("Plans", []):
            jalan(anak)
    jalan(plan)
    return ", ".join(dict.fromkeys(jenis))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ulang", type=int, default=5)
    a = ap.parse_args()
    with sambung() as c:
        print(f"{'query':34s} {'median ms':>10s}  rencana")
        for nama, sql in QUERY:
            waktu, plan = [], None
            for i in range(a.ulang + 1):  # percobaan pertama = pemanasan cache
                hasil = c.execute(f"EXPLAIN (ANALYZE, FORMAT JSON) {sql}").fetchone()[0]
                hasil = hasil if isinstance(hasil, list) else json.loads(hasil)
                plan = hasil[0]["Plan"]
                if i:
                    waktu.append(hasil[0]["Execution Time"])
            print(f"{nama:34s} {statistics.median(waktu):10.2f}  {node_utama(plan)}")


if __name__ == "__main__":
    main()
