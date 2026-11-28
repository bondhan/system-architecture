"""Demo Atomicity: transfer saldo yang gagal di tengah jalan.

Contoh: python transaksi.py --tanpa-transaksi   lalu   python transaksi.py
"""
import argparse

from db import sambung


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tanpa-transaksi", action="store_true")
    a = ap.parse_args()
    with sambung() as c:
        c.execute("DROP TABLE IF EXISTS saldo; CREATE TABLE saldo (nama text PRIMARY KEY, uang int NOT NULL)")
        c.execute("INSERT INTO saldo VALUES ('Ani', 100000), ('Budi', 0)")
    c = sambung(autocommit=a.tanpa_transaksi)
    try:
        c.execute("UPDATE saldo SET uang = uang - 50000 WHERE nama = 'Ani'")
        raise RuntimeError("server mati di tengah transfer!")  # simulasi crash
        c.execute("UPDATE saldo SET uang = uang + 50000 WHERE nama = 'Budi'")  # noqa: tidak pernah jalan
    except RuntimeError as e:
        print(f"GANGGUAN: {e}")
        if not a.tanpa_transaksi:
            c.rollback()
    finally:
        c.close()
    with sambung() as c:
        rows = c.execute("SELECT nama, uang FROM saldo ORDER BY nama").fetchall()
    total = sum(r[1] for r in rows)
    print("saldo sekarang:", dict(rows), f"→ total {total:,} (seharusnya 100,000)")


if __name__ == "__main__":
    main()
