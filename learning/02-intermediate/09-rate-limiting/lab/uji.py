"""Uji pembatas laju dengan beberapa pola trafik dari SATU klien (X-Klien: penguji).

Contoh:
  python uji.py --pola rata --rps 30 --durasi 5    30 request/detik selama 5 detik (batas 10/detik)
  python uji.py --pola ledakan --jumlah 50         50 request serentak sekaligus
  python uji.py --pola batas                       10 request tepat sebelum pergantian jendela + 10 tepat sesudahnya
"""
import argparse
import collections
import concurrent.futures as cf
import time
import urllib.error
import urllib.request


def kirim():
    try:
        urllib.request.urlopen(urllib.request.Request("http://lb/data", headers={"X-Klien": "penguji"}), timeout=5).read()
        return 200
    except urllib.error.HTTPError as e:
        return e.code


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pola", choices=["rata", "ledakan", "batas"], default="rata")
    ap.add_argument("--rps", type=int, default=30)
    ap.add_argument("--durasi", type=float, default=5)
    ap.add_argument("--jumlah", type=int, default=50)
    a = ap.parse_args()
    ex = cf.ThreadPoolExecutor(64)
    if a.pola == "rata":
        per_detik = collections.Counter()
        t0, futs = time.time(), []
        for i in range(int(a.rps * a.durasi)):
            time.sleep(max(0, t0 + i / a.rps - time.time()))
            futs.append((int(time.time() - t0), ex.submit(kirim)))
        for detik, f in futs:
            per_detik[(detik, f.result())] += 1
        for d in range(int(a.durasi)):
            print(f"  detik {d}: diizinkan {per_detik[(d, 200)]:3d}, ditolak {per_detik[(d, 429)]:3d}")
        print(f"  total diizinkan {sum(v for (d, k), v in per_detik.items() if k == 200)} "
              f"(batas ideal {int(a.durasi * 10)} untuk {a.durasi:.0f} detik × 10/detik)")
    elif a.pola == "ledakan":
        hasil = collections.Counter(ex.map(lambda _: kirim(), range(a.jumlah)))
        print(f"  {a.jumlah} request serentak: diizinkan {hasil[200]}, ditolak {hasil[429]} (batas 10)")
    else:
        list(ex.map(lambda _: urllib.request.urlopen("http://lb/health", timeout=5).read(), range(64)))  # panaskan thread
        detik = int(time.time()) + 2
        time.sleep(detik - 0.15 - time.time())             # 0,15 detik sebelum detik berganti
        t1 = time.time()
        sebelum = collections.Counter(ex.map(lambda _: kirim(), range(10)))
        time.sleep(max(0, detik + 0.05 - time.time()))      # 0,05 detik setelah detik berganti
        t2 = time.time()
        sesudah = collections.Counter(ex.map(lambda _: kirim(), range(10)))
        print(f"  10 request di akhir detik: diizinkan {sebelum[200]}; 10 request di awal detik berikutnya "
              f"(jarak {t2 - t1:.2f} s): diizinkan {sesudah[200]} → {sebelum[200] + sesudah[200]} request (batas 10/detik)")


if __name__ == "__main__":
    main()
