"""Bandingkan TOTAL pesanan dengan TOTAL pengurangan stok (bukan hanya selisih satu putaran beban).

Contoh: python konsisten.py
"""
import json
import urllib.request


def ambil(url):
    return json.loads(urllib.request.urlopen(url, timeout=5).read())


m = ambil("http://monolit:8080/hitung")
p, s = ambil("http://pesanan:8080/hitung"), ambil("http://stok:8080/hitung")
print(f"monolit      : pesanan {m['pesanan']:5d}, stok terjual {m['terjual']:5d} → selisih {m['pesanan'] - m['terjual']}")
print(f"microservice : pesanan {p['pesanan']:5d}, stok terjual {s['terjual']:5d} → selisih {p['pesanan'] - s['terjual']}"
      f"{'  ← pesanan tersimpan tanpa stok dikurangi' if p['pesanan'] != s['terjual'] else ''}")
