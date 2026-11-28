"""Pengaturan bersama lab I13."""
import os

RAHASIA = os.environ.get("JWT_RAHASIA", "ganti-rahasia-lab-ini-panjang-dan-acak")  # hanya lab (BL-20)
PENGGUNA = {"ani": "sandi-ani", "budi": "sandi-budi", "citra": "sandi-citra"}      # contoh; jangan simpan sandi polos
ANGGOTA = {"toko-umum": {"ani", "budi", "citra"}, "pengurus": {"ani", "budi"}}       # ruang dan anggotanya
