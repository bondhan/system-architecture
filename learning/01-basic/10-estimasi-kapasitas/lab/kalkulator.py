"""Kalkulator kapasitas kasar (back-of-the-envelope) untuk lab B10.

Contoh: python kalkulator.py skenario/twitter-mini.json
Semua angka masukan adalah ASUMSI. Ubah berkas JSON-nya, jangan percaya angkanya begitu saja.
"""
import json
import math
import sys

DETIK_SEHARI = 86_400


def ukuran(byte):
    for satuan in ("B", "KB", "MB", "GB", "TB", "PB"):
        if byte < 1000:
            return f"{byte:,.1f} {satuan}"
        byte /= 1000
    return f"{byte:,.1f} EB"


def rps(x):
    return f"{x:12,.1f}" if x < 100 else f"{x:12,.0f}"


def main():
    s = json.load(open(sys.argv[1]))
    dau = s["pengguna_aktif_harian"]
    tulis_hari = dau * s["tulis_per_pengguna_per_hari"]
    baca_hari = dau * s["baca_per_pengguna_per_hari"]
    puncak = s["faktor_puncak"]
    tulis_rps, baca_rps = tulis_hari / DETIK_SEHARI, baca_hari / DETIK_SEHARI
    data_hari = tulis_hari * s["byte_per_tulis"]
    data_total = data_hari * 365 * s["retensi_tahun"] * s["salinan_replikasi"]
    bw_masuk = tulis_rps * s["byte_per_tulis"] * puncak
    bw_keluar = baca_rps * s["byte_per_baca"] * puncak
    rps_puncak = (tulis_rps + baca_rps) * puncak
    server = math.ceil(rps_puncak / s["rps_per_server"]) + 1  # N+1 (B09)

    print(f"== {s['nama']}")
    print(f"   tulis rata-rata : {rps(tulis_rps)} rps   puncak {rps(tulis_rps * puncak)} rps")
    print(f"   baca rata-rata  : {rps(baca_rps)} rps   puncak {rps(baca_rps * puncak)} rps")
    print(f"   rasio baca:tulis: {baca_rps / tulis_rps:,.0f} : 1")
    print(f"   data baru/hari  : {ukuran(data_hari)}")
    print(f"   total disimpan  : {ukuran(data_total)} ({s['retensi_tahun']} tahun, {s['salinan_replikasi']} salinan)")
    print(f"   bandwidth puncak: masuk {ukuran(bw_masuk)}/s, keluar {ukuran(bw_keluar)}/s")
    print(f"   server aplikasi : {server} (puncak {rps_puncak:,.0f} rps / {s['rps_per_server']} rps per server, +1 cadangan)")
    for catatan in s.get("catatan", []):
        print(f"   catatan         : {catatan}")


if __name__ == "__main__":
    main()
