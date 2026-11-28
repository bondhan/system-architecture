"""Tunjukkan anomali bacaan dengan dua transaksi yang saling menyela (langkah demi langkah).

Contoh:
  python anomali.py kotor --level read_uncommitted     (dirty read: membaca data yang belum di-COMMIT)
  python anomali.py ulang --level read_committed       (non-repeatable read: bacaan kedua berbeda)
"""
import argparse

from db import LEVEL, sambung


def siapkan():
    with sambung() as c:
        c.execute("DROP TABLE IF EXISTS akun; CREATE TABLE akun (nama text PRIMARY KEY, saldo int NOT NULL)")
        c.execute("INSERT INTO akun VALUES ('Ani', 100000)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jenis", choices=["kotor", "ulang"])
    ap.add_argument("--level", choices=LEVEL, default="read_committed")
    a = ap.parse_args()
    siapkan()
    t1, t2 = sambung(autocommit=False), sambung(autocommit=False)
    t1.execute(f"SET TRANSACTION ISOLATION LEVEL {LEVEL[a.level]}")
    baca = lambda: t1.execute("SELECT saldo FROM akun WHERE nama = 'Ani'").fetchone()[0]
    print(f"isolation level T1: {LEVEL[a.level]}")
    if a.jenis == "kotor":
        t2.execute("UPDATE akun SET saldo = 0 WHERE nama = 'Ani'")
        print("T2: UPDATE saldo Ani = 0 (BELUM COMMIT)")
        print(f"T1: membaca saldo Ani = {baca():,}  ← kalau 0, itu dirty read")
        t2.rollback()
        print("T2: ROLLBACK (perubahan dibatalkan)")
    else:
        print(f"T1: bacaan pertama saldo Ani = {baca():,}")
        t2.execute("UPDATE akun SET saldo = saldo - 30000 WHERE nama = 'Ani'")
        t2.commit()
        print("T2: tarik 30.000 lalu COMMIT")
        print(f"T1: bacaan kedua  saldo Ani = {baca():,}  ← kalau berbeda, itu non-repeatable read")
    t1.commit()


if __name__ == "__main__":
    main()
