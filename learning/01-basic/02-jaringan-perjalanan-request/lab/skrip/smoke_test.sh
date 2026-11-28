#!/bin/sh
# Smoke test lab B02 (dipakai `make test`, BL-16).
set -e
for url in http://server:8080/halaman https://server:8443/halaman http://toxiproxy:9080/halaman https://toxiproxy:9443/halaman; do
  kode=$(curl -sk -o /dev/null -w '%{http_code}' "$url")
  [ "$kode" = "200" ] || { echo "GAGAL: $url -> $kode"; exit 1; }
done
tls=$(curl -sk -o /dev/null -w '%{time_appconnect}' https://server:8443/halaman)
[ "$tls" != "0.000000" ] || { echo "GAGAL: tidak ada handshake TLS"; exit 1; }
echo "smoke test LULUS"
