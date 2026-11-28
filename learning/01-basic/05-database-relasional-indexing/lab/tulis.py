"""Ukur biaya menulis: sisipkan N baris baru, laporkan baris per detik.

Contoh: python tulis.py --baris 20000
Baris uji dihapus lagi setelah diukur.
"""
import argparse
import time

from db import sambung


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baris", type=int, default=20000)
    a = ap.parse_args()
    with sambung(autocommit=False) as c:
        mulai_id = c.execute("SELECT coalesce(max(id), 0) + 1 FROM pelanggan").fetchone()[0]
        jumlah_index = c.execute("SELECT count(*) FROM pg_indexes WHERE tablename = 'pelanggan'").fetchone()[0]
        t = time.monotonic()
        with c.cursor() as cur:
            for i in range(mulai_id, mulai_id + a.baris):
                cur.execute("INSERT INTO pelanggan VALUES (%s, %s, %s, 'Jakarta', now())",
                            (i, f"baru{i}@contoh.id", f"Baru {i}"))
                if i % 500 == 0:
                    c.commit()
        c.commit()
        lama = time.monotonic() - t
        c.execute("DELETE FROM pelanggan WHERE id >= %s", (mulai_id,))
        c.commit()
    print(f"index di tabel: {jumlah_index}; {a.baris:,} baris dalam {lama:.1f} s = {a.baris / lama:,.0f} baris/detik")


if __name__ == "__main__":
    main()
