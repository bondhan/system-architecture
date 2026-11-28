"""Satu pesanan contoh dengan 20 item, dipakai bersama oleh server REST dan gRPC."""
ITEM = [{"produk_id": i, "nama": f"Produk nomor {i}", "jumlah": i % 5 + 1, "harga": 10000 + i * 250} for i in range(1, 21)]
PESANAN = {"id": 42, "pelanggan": "Bu Sari", "item": ITEM, "total": sum(x["jumlah"] * x["harga"] for x in ITEM),
           "catatan": "kirim sore"}
