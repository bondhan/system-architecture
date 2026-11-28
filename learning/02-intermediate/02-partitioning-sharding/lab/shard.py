"""Router sharding di sisi aplikasi untuk lab I02.

STRATEGI=hash  : shard = hash(pelanggan_id) mod N
STRATEGI=range : shard ditentukan rentang pelanggan_id (1-1000 → 0, 1001-2000 → 1, ...)
"""
import hashlib
import os

import psycopg

SHARD = [h for h in os.environ.get("SHARD_HOSTS", "shard0,shard1,shard2").split(",")]
STRATEGI = os.environ.get("STRATEGI", "hash")
RENTANG = 1000  # pelanggan per shard untuk strategi range


def h(kunci):
    # hash stabil (bukan hash() bawaan Python, yang berubah tiap proses)
    return int.from_bytes(hashlib.md5(str(kunci).encode()).digest()[:8], "big")


def shard_untuk(pelanggan_id, n=None, strategi=None):
    n = n or len(SHARD)
    if (strategi or STRATEGI) == "range":
        return min((pelanggan_id - 1) // RENTANG, n - 1)
    return h(pelanggan_id) % n


def sambung(i):
    return psycopg.connect(host=SHARD[i], user="lab", dbname="toko", autocommit=True,
                           password=os.environ.get("POSTGRES_PASSWORD", "lab"))


def semua():
    return [sambung(i) for i in range(len(SHARD))]
