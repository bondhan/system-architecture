#!/bin/sh
# Dijalankan sekali saat primary pertama kali dibuat: buat pengguna replikasi dan izinkan ia tersambung.
set -e
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" <<SQL
CREATE ROLE replikator WITH REPLICATION LOGIN PASSWORD '${REPLIKASI_PASSWORD}';
CREATE TABLE catatan (id bigserial PRIMARY KEY, isi text NOT NULL, dibuat timestamptz NOT NULL DEFAULT now());
SQL
echo "host replication replikator all scram-sha-256" >> "$PGDATA/pg_hba.conf"
