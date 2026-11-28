"""Koneksi bersama untuk skrip lab B05."""
import os

import psycopg


def sambung(autocommit=True):
    return psycopg.connect(
        host=os.environ.get("PGHOST", "db"),
        user=os.environ.get("POSTGRES_USER", "lab"),
        password=os.environ.get("POSTGRES_PASSWORD", "lab"),
        dbname=os.environ.get("POSTGRES_DB", "toko"),
        autocommit=autocommit,
    )
