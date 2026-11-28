"""Near-real-time: dokumen baru tidak langsung bisa dicari sampai index di-refresh (bawaan: tiap 1 detik).

Contoh: python nrt.py
"""
import time

from umum import INDEX, os_

dok = {"id": 999999, "nama": "Payung lipat ungu Nusantara", "deskripsi": "payung lipat warna ungu", "harga": 75000, "terjual": 0}
cari = lambda: os_.search(index=INDEX, body={"query": {"match": {"nama": "payung ungu"}}})["hits"]["total"]["value"]
os_.index(index=INDEX, id=dok["id"], body=dok)
print(f"segera setelah disimpan       : {cari()} hasil")
time.sleep(1.2)
print(f"setelah 1,2 detik (refresh)   : {cari()} hasil")
os_.delete(index=INDEX, id=dok["id"], refresh="wait_for")
os_.index(index=INDEX, id=dok["id"], body=dok, refresh="wait_for")  # tunggu sampai bisa dicari (lebih lambat)
print(f"dengan refresh=wait_for       : {cari()} hasil (langsung)")
os_.delete(index=INDEX, id=dok["id"], refresh="wait_for")
