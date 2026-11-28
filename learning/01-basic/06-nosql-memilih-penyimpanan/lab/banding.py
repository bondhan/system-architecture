"""Bandingkan PostgreSQL, MongoDB, dan Redis untuk tiga pola data.

Contoh: python banding.py --pengguna 5000 --ulang 3
  sesi   : simpan/baca sesi berdasarkan kunci (pola key-value)
  profil : baca satu profil lengkap (pola dokumen) - Postgres normal (JOIN) vs JSONB vs Mongo
  teman  : "teman dari teman" satu pengguna (pola graf) - SQL join vs $graphLookup vs set Redis
Angka = median waktu per operasi dalam milidetik (termasuk 1 RTT jaringan Docker).
"""
import argparse
import json
import random
import statistics
import time

from toko import mongo, pg, rds

KOTA = ["Jakarta", "Surabaya", "Bandung", "Medan", "Makassar"]


def profil(i):
    return {"_id": i, "nama": f"Pengguna {i}", "kota": KOTA[i % 5],
            "alamat": [{"label": "rumah", "jalan": f"Jl. Mawar {i}"}, {"label": "kantor", "jalan": f"Jl. Melati {i}"}],
            "preferensi": {"bahasa": "id", "notifikasi": i % 2 == 0}}


def siapkan(n):
    p, m, r = pg(), mongo(), rds()
    p.execute("""
      DROP TABLE IF EXISTS sesi, alamat, pengguna, pengguna_doc, teman;
      CREATE TABLE sesi (sid text PRIMARY KEY, isi text NOT NULL);
      CREATE TABLE pengguna (id int PRIMARY KEY, nama text NOT NULL, kota text NOT NULL,
                             bahasa text NOT NULL, notifikasi bool NOT NULL);
      CREATE TABLE alamat (pengguna_id int REFERENCES pengguna(id), label text, jalan text);
      CREATE INDEX ON alamat (pengguna_id);
      CREATE TABLE pengguna_doc (id int PRIMARY KEY, doc jsonb NOT NULL);
      CREATE TABLE teman (a int NOT NULL, b int NOT NULL, PRIMARY KEY (a, b));
    """)
    m.drop_collection("pengguna")
    r.flushdb()
    rnd = random.Random(42)
    with p.cursor() as c:
        c.executemany("INSERT INTO pengguna VALUES (%s,%s,%s,%s,%s)",
                      [(i, f"Pengguna {i}", KOTA[i % 5], "id", i % 2 == 0) for i in range(n)])
        c.executemany("INSERT INTO alamat VALUES (%s,%s,%s)",
                      [(i, a["label"], a["jalan"]) for i in range(n) for a in profil(i)["alamat"]])
        c.executemany("INSERT INTO pengguna_doc VALUES (%s,%s)", [(i, json.dumps(profil(i))) for i in range(n)])
        pasangan = {(i, rnd.randrange(n)) for i in range(n) for _ in range(20)}
        pasangan = {x for x in pasangan if x[0] != x[1]}
        c.executemany("INSERT INTO teman VALUES (%s,%s) ON CONFLICT DO NOTHING", list(pasangan))
    docs = [profil(i) for i in range(n)]
    teman_dari = {}
    for a, b in pasangan:
        teman_dari.setdefault(a, []).append(b)
    for d in docs:
        d["teman"] = teman_dari.get(d["_id"], [])
    m["pengguna"].insert_many(docs)
    pipe = r.pipeline()
    for a, daftar in teman_dari.items():
        pipe.sadd(f"teman:{a}", *daftar)
    pipe.execute()
    p.execute("ANALYZE")
    return p, m, r


def ukur(fungsi, n_op):
    t = time.perf_counter()
    for i in range(n_op):
        fungsi(i)
    return (time.perf_counter() - t) * 1000 / n_op


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pengguna", type=int, default=5000)
    ap.add_argument("--ulang", type=int, default=3)
    ap.add_argument("--op", type=int, default=500)
    a = ap.parse_args()
    t = time.monotonic()
    p, m, r = siapkan(a.pengguna)
    print(f"data siap: {a.pengguna} pengguna, ±20 teman per pengguna ({time.monotonic() - t:.0f} s)\n")
    n, rnd = a.pengguna, random.Random(7)
    acak = [rnd.randrange(n) for _ in range(a.op)]

    def sesi_redis(i):
        r.set(f"sesi:{i}", "isi-sesi", ex=1800)
        r.get(f"sesi:{i}")

    def sesi_pg(i):
        p.execute("INSERT INTO sesi VALUES (%s,'isi-sesi') ON CONFLICT (sid) DO UPDATE SET isi = excluded.isi", (str(i),))
        p.execute("SELECT isi FROM sesi WHERE sid = %s", (str(i),)).fetchone()

    def sesi_mongo(i):
        m["sesi"].replace_one({"_id": i}, {"_id": i, "isi": "isi-sesi"}, upsert=True)
        m["sesi"].find_one({"_id": i})

    def profil_pg_join(i):
        uid = acak[i % len(acak)]
        p.execute("SELECT u.*, a.label, a.jalan FROM pengguna u JOIN alamat a ON a.pengguna_id = u.id "
                  "WHERE u.id = %s", (uid,)).fetchall()

    def profil_pg_jsonb(i):
        p.execute("SELECT doc FROM pengguna_doc WHERE id = %s", (acak[i % len(acak)],)).fetchone()

    def profil_mongo(i):
        m["pengguna"].find_one({"_id": acak[i % len(acak)]}, {"teman": 0})

    def teman_pg(i):
        p.execute("SELECT count(DISTINCT t2.b) FROM teman t1 JOIN teman t2 ON t2.a = t1.b "
                  "WHERE t1.a = %s AND t2.b <> %s", (acak[i % len(acak)], acak[i % len(acak)])).fetchone()

    def teman_mongo(i):
        list(m["pengguna"].aggregate([
            {"$match": {"_id": acak[i % len(acak)]}},
            {"$lookup": {"from": "pengguna", "localField": "teman", "foreignField": "_id", "as": "t"}},
            {"$project": {"jumlah": {"$size": {"$setDifference": [
                {"$reduce": {"input": "$t.teman", "initialValue": [], "in": {"$setUnion": ["$$value", "$$this"]}}},
                [acak[i % len(acak)]]]}}}}]))

    def teman_redis(i):
        uid = acak[i % len(acak)]
        daftar = r.smembers(f"teman:{uid}")
        if daftar:
            r.sunion(*[f"teman:{t}" for t in daftar])

    skenario = [
        ("sesi (tulis+baca per kunci)", [("Redis", sesi_redis), ("PostgreSQL", sesi_pg), ("MongoDB", sesi_mongo)]),
        ("profil (baca satu profil lengkap)", [("PostgreSQL JOIN", profil_pg_join), ("PostgreSQL JSONB", profil_pg_jsonb),
                                              ("MongoDB", profil_mongo)]),
        ("teman dari teman", [("PostgreSQL JOIN", teman_pg), ("MongoDB $lookup", teman_mongo), ("Redis SUNION", teman_redis)]),
    ]
    for judul, daftar in skenario:
        print(f"== {judul}")
        for nama, f in daftar:
            ukur(f, 50)  # pemanasan
            hasil = [ukur(f, a.op) for _ in range(a.ulang)]
            print(f"   {nama:18s} median {statistics.median(hasil):6.3f} ms/op   (min {min(hasil):.3f}, maks {max(hasil):.3f})")


if __name__ == "__main__":
    main()
