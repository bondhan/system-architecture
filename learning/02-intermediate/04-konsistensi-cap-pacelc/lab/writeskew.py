"""Write skew: dua dokter jaga sama-sama minta izin pulang. Aturan: minimal satu dokter harus jaga.

Contoh: python writeskew.py --level repeatable_read   lalu   --level serializable
Masing-masing transaksi memeriksa "masih ada >= 2 dokter jaga?" lalu mengubah BARIS YANG BERBEDA.
"""
import argparse

import psycopg

from db import LEVEL, sambung


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", choices=LEVEL, default="repeatable_read")
    a = ap.parse_args()
    with sambung() as c:
        c.execute("DROP TABLE IF EXISTS jaga; CREATE TABLE jaga (dokter text PRIMARY KEY, sedang_jaga bool NOT NULL)")
        c.execute("INSERT INTO jaga VALUES ('dr. Ani', true), ('dr. Budi', true)")
    t1, t2 = sambung(autocommit=False), sambung(autocommit=False)
    for t in (t1, t2):
        t.execute(f"SET TRANSACTION ISOLATION LEVEL {LEVEL[a.level]}")
    cek = "SELECT count(*) FROM jaga WHERE sedang_jaga"
    n1, n2 = t1.execute(cek).fetchone()[0], t2.execute(cek).fetchone()[0]
    print(f"isolation {LEVEL[a.level]}: T1 melihat {n1} dokter jaga, T2 melihat {n2} → keduanya merasa boleh pulang")
    t1.execute("UPDATE jaga SET sedang_jaga = false WHERE dokter = 'dr. Ani'")
    t2.execute("UPDATE jaga SET sedang_jaga = false WHERE dokter = 'dr. Budi'")
    for nama, t in (("T1 (dr. Ani)", t1), ("T2 (dr. Budi)", t2)):
        try:
            t.commit()
            print(f"{nama}: COMMIT berhasil")
        except psycopg.errors.SerializationFailure as e:
            print(f"{nama}: DITOLAK database ({str(e).splitlines()[0]})")
    with sambung() as c:
        n = c.execute(cek).fetchone()[0]
    print(f"hasil akhir: {n} dokter jaga  {'← ATURAN DILANGGAR' if n == 0 else '(aturan terjaga)'}")


if __name__ == "__main__":
    main()
