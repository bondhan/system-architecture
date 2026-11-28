"""Evolusi skema: apa yang terjadi saat pengirim dan penerima memakai versi kontrak berbeda?

Contoh: python kompatibel.py
"""
import json

import pesanan_pb2 as v2
import pesanan_v1_pb2 as v1

baru = v2.Pesanan(id=7, pelanggan="Ani", total=50000, catatan="titip satpam")
lama = v1.Pesanan()
lama.ParseFromString(baru.SerializeToString())
print(f"Protobuf v2 → klien v1 : id={lama.id}, pelanggan={lama.pelanggan}, total={lama.total} "
      f"(field 'catatan' tidak dikenal, diabaikan dengan aman)")
dari_lama = v2.Pesanan()
dari_lama.ParseFromString(v1.Pesanan(id=8, pelanggan="Budi", total=20000).SerializeToString())
print(f"Protobuf v1 → server v2: catatan='{dari_lama.catatan}' (field baru bernilai default, bukan error)")

# JSON: penambahan field juga aman, tetapi mengganti NAMA field merusak klien tanpa peringatan
json_baru = json.dumps({"id": 9, "nama_pelanggan": "Citra", "total": 1})  # 'pelanggan' diganti nama
d = json.loads(json_baru)
print(f"JSON, field diganti nama: klien lama membaca pelanggan={d.get('pelanggan')!r} (diam-diam kosong)")
# Protobuf: mengganti NAMA aman (yang dipakai di kabel adalah NOMOR field); mengganti NOMOR atau TIPE yang berbahaya
