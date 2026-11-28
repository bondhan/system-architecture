"""Bandingkan cara membuat ID unik (BL-32).

Contoh: python id_unik.py
"""
import os
import random
import string
import threading
import time
import uuid


class Snowflake:
    """ID 64-bit gaya Snowflake: 41 bit waktu (ms sejak EPOCH) | 10 bit mesin | 12 bit urutan."""
    EPOCH = 1_704_067_200_000  # 1 Jan 2024 UTC, epoch kustom

    def __init__(self, mesin):
        assert 0 <= mesin < 1024
        self.mesin, self.urutan, self.terakhir = mesin, 0, -1
        self.kunci = threading.Lock()

    def berikut(self):
        with self.kunci:
            ms = int(time.time() * 1000) - self.EPOCH
            if ms < self.terakhir:
                raise RuntimeError("jam mundur! menolak membuat ID agar tidak bentrok")
            if ms == self.terakhir:
                self.urutan = (self.urutan + 1) & 0xFFF
                if self.urutan == 0:  # 4096 ID dalam 1 ms habis: tunggu ms berikutnya
                    while ms <= self.terakhir:
                        ms = int(time.time() * 1000) - self.EPOCH
            else:
                self.urutan = 0
            self.terakhir = ms
            return (ms << 22) | (self.mesin << 12) | self.urutan


def uji_tabrakan(panjang, jumlah, ulang=5):
    huruf = string.ascii_letters + string.digits  # 62 karakter
    ruang = 62 ** panjang
    harapan = jumlah * (jumlah - 1) / (2 * ruang)  # pendekatan paradoks ulang tahun
    terjadi = []
    for _ in range(ulang):
        lihat, tabrak = set(), 0
        for _ in range(jumlah):
            k = "".join(random.choices(huruf, k=panjang))
            tabrak += k in lihat
            lihat.add(k)
        terjadi.append(tabrak)
    print(f"  kode acak {panjang} karakter, {jumlah:,} kode: ruang {ruang:,}; "
          f"tabrakan diharapkan ±{harapan:.1f}, terjadi {terjadi}")


def main():
    n = 200_000
    print("Kecepatan membuat ID (satu proses):")
    t = time.perf_counter()
    for _ in range(n):
        uuid.uuid4()
    print(f"  UUIDv4     : {n / (time.perf_counter() - t):,.0f} ID/detik, 128 bit, acak")
    sf = Snowflake(mesin=7)
    t = time.perf_counter()
    ids = [sf.berikut() for _ in range(n)]
    print(f"  Snowflake  : {n / (time.perf_counter() - t):,.0f} ID/detik, 64 bit, terurut waktu")
    assert len(set(ids)) == n and ids == sorted(ids)
    contoh = ids[-1]
    print(f"\nBedah satu ID Snowflake {contoh}:")
    print(f"  waktu  = {time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(((contoh >> 22) + Snowflake.EPOCH) / 1000))} UTC")
    print(f"  mesin  = {(contoh >> 12) & 0x3FF}")
    print(f"  urutan = {contoh & 0xFFF}")
    print(f"  41 bit waktu cukup untuk ±{(2 ** 41) / 1000 / 86400 / 365:.0f} tahun sejak epoch")
    u = [uuid.uuid4() for _ in range(5)]
    print("\nUUIDv4 tidak terurut waktu:", ["…" + str(x)[-6:] for x in u])
    print("\nTabrakan pada kode pendek acak (paradoks ulang tahun):")
    uji_tabrakan(4, 20_000)
    uji_tabrakan(5, 50_000)
    uji_tabrakan(7, 50_000, ulang=1)


if __name__ == "__main__":
    main()
