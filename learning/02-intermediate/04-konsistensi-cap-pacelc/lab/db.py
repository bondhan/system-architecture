"""Koneksi untuk lab I04."""
import os

import psycopg

LEVEL = {"read_uncommitted": "READ UNCOMMITTED", "read_committed": "READ COMMITTED",
         "repeatable_read": "REPEATABLE READ", "serializable": "SERIALIZABLE"}


def sambung(autocommit=True):
    return psycopg.connect(host="db", user="lab", dbname="toko", autocommit=autocommit,
                           password=os.environ.get("POSTGRES_PASSWORD", "lab"))
