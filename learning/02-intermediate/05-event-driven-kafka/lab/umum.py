"""Pengaturan bersama lab I05."""
import redis

KAFKA = "kafka:9092"
TOPIK = "pesanan"
r = redis.Redis(host="redis", decode_responses=True)  # "gudang": tempat hasil pemrosesan dicatat
