"""Koneksi ke primary dan replika untuk lab I01."""
import os

import psycopg


def sambung(host, **kw):
    return psycopg.connect(host=host, user="lab", dbname="toko", autocommit=True, connect_timeout=3,
                           password=os.environ.get("POSTGRES_PASSWORD", "lab"), **kw)
