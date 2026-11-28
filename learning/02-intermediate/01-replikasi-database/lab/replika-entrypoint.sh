#!/bin/sh
# Replika: pada start pertama, salin seluruh data dari primary (pg_basebackup) lewat Toxiproxy,
# lalu jalan sebagai standby yang terus menerima WAL (write-ahead log) dari primary.
set -e
: "${PGDATA:?PGDATA harus diisi}"
if [ ! -s "$PGDATA/PG_VERSION" ]; then
  echo "replika: menyalin data awal dari primary ..."
  mkdir -p "$PGDATA" && chown postgres:postgres "$PGDATA" && chmod 0700 "$PGDATA"
  until gosu postgres pg_basebackup -D "$PGDATA" -R -X stream \
      -d "host=toxiproxy port=5433 user=replikator password=${REPLIKASI_PASSWORD} application_name=replika"; do
    echo "replika: primary belum siap, coba lagi ..."
    find "${PGDATA:?}" -mindepth 1 -delete   # kosongkan sisa salinan yang gagal (bukan folder induknya)
    sleep 2
  done
fi
exec docker-entrypoint.sh postgres -c hot_standby=on -c recovery_min_apply_delay="${TUNDA_REPLIKA:-0}"
