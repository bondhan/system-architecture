"""Kalkulator availability: komponen seri (semua harus hidup) dan paralel (cukup satu hidup).

Contoh:
  python ketersediaan.py seri 99.9 99.9 99.95
  python ketersediaan.py paralel 99 99
  python ketersediaan.py nines 99.95
"""
import sys

MENIT_PER_TAHUN = 365 * 24 * 60


def downtime(a):
    menit = (1 - a) * MENIT_PER_TAHUN
    return f"{menit / 60:.1f} jam/tahun" if menit >= 120 else f"{menit:.0f} menit/tahun"


def main():
    mode, angka = sys.argv[1], [float(x) / 100 for x in sys.argv[2:]]
    if mode == "seri":
        a = 1.0
        for x in angka:
            a *= x
    elif mode == "paralel":
        gagal = 1.0
        for x in angka:
            gagal *= 1 - x
        a = 1 - gagal
    else:
        a = angka[0]
    print(f"availability = {a * 100:.4f}%  → perkiraan downtime {downtime(a)}")


if __name__ == "__main__":
    main()
