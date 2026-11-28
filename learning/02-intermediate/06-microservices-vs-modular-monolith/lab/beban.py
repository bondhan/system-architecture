"""Kirim checkout lewat gateway, ukur latency, lalu periksa konsistensi pesanan vs stok.

Contoh: python beban.py --target monolit --checkout 500
"""
import argparse
import collections
import concurrent.futures as cf
import json
import time
import urllib.error
import urllib.request

URL = {"monolit": "http://gateway/monolit/checkout", "micro": "http://gateway/api/pesanan/checkout"}
HITUNG = {"monolit": ["http://monolit:8080/hitung"], "micro": ["http://pesanan:8080/hitung", "http://stok:8080/hitung"]}


def satu(url):
    t = time.monotonic()
    try:
        req = urllib.request.Request(url, method="POST", data=b'{"barang": 1, "jumlah": 1}')
        with urllib.request.urlopen(req, timeout=5) as r:
            kode = r.status
    except urllib.error.HTTPError as e:
        kode = e.code
    except Exception:
        kode = "putus"
    return (time.monotonic() - t) * 1000, kode


def hitung(target):
    isi = {}
    for u in HITUNG[target]:
        try:
            isi.update(json.loads(urllib.request.urlopen(u, timeout=5).read()))
        except Exception:
            pass
    return isi


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", choices=["monolit", "micro"], default="monolit")
    ap.add_argument("--checkout", type=int, default=500)
    ap.add_argument("--klien", type=int, default=10)
    a = ap.parse_args()
    awal = hitung(a.target)
    with cf.ThreadPoolExecutor(a.klien) as ex:
        hasil = list(ex.map(lambda _: satu(URL[a.target]), range(a.checkout)))
    akhir = hitung(a.target)
    lat = sorted(h[0] for h in hasil)
    q = lambda p: lat[min(len(lat) - 1, int(len(lat) * p))]
    status = collections.Counter(h[1] for h in hasil)
    print(f"{a.target}: {a.checkout} checkout, p50={q(.5):.1f}ms p99={q(.99):.1f}ms, status={dict(status)}")
    d = {k: akhir.get(k, 0) - awal.get(k, 0) for k in ("pesanan", "terjual")}
    if "terjual" in akhir:
        selisih = d["pesanan"] - d["terjual"]
        print(f"  pesanan tercatat +{d['pesanan']}, stok berkurang +{d['terjual']} → "
              f"{'KONSISTEN' if selisih == 0 else f'TIDAK KONSISTEN: {selisih} pesanan tanpa pengurangan stok'}")
    else:
        print(f"  pesanan tercatat +{d['pesanan']}; service stok tidak terjangkau untuk diperiksa")


if __name__ == "__main__":
    main()
