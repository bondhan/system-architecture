"""Pasang, hapus, atau daftar index tambahan pada tabel pelanggan.

Contoh: python index.py pasang | hapus | daftar
"""
import sys
import time

from db import sambung

INDEX = {
    "idx_pelanggan_email": "CREATE INDEX idx_pelanggan_email ON pelanggan (email)",
    "idx_pelanggan_email_pola": "CREATE INDEX idx_pelanggan_email_pola ON pelanggan (email text_pattern_ops)",
    "idx_pelanggan_kota_dibuat": "CREATE INDEX idx_pelanggan_kota_dibuat ON pelanggan (kota, dibuat)",
}


def main():
    aksi = sys.argv[1] if len(sys.argv) > 1 else "daftar"
    with sambung() as c:
        if aksi == "pasang":
            for nama, sql in INDEX.items():
                t = time.monotonic()
                c.execute(f"DROP INDEX IF EXISTS {nama}")
                c.execute(sql)
                print(f"{nama:28s} dibuat dalam {time.monotonic() - t:.1f} s")
            c.execute("ANALYZE pelanggan")
        elif aksi == "hapus":
            for nama in INDEX:
                c.execute(f"DROP INDEX IF EXISTS {nama}")
            print("index tambahan dihapus (primary key tetap ada)")
        rows = c.execute("""SELECT indexrelname, pg_size_pretty(pg_relation_size(indexrelid))
                            FROM pg_stat_user_indexes WHERE relname = 'pelanggan' ORDER BY 1""").fetchall()
        for nama, ukuran in rows:
            print(f"  index {nama:28s} {ukuran}")


if __name__ == "__main__":
    main()
