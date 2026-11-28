#!/bin/sh
# Tambah/hapus jeda jaringan buatan di Toxiproxy.
# Pakai: sh jeda.sh tambah <rtt_ms>   (setengah ke arah server, setengah ke arah klien)
#        sh jeda.sh hapus
API=http://toxiproxy:8474
aksi=${1:?tambah|hapus}
for p in http_lambat https_lambat; do
  for arah in upstream downstream; do
    curl -s -o /dev/null -X DELETE "$API/proxies/$p/toxics/jeda_$arah"
  done
done
if [ "$aksi" = "tambah" ]; then
  rtt=${2:?rtt_ms wajib}; setengah=$((rtt / 2))
  for p in http_lambat https_lambat; do
    for arah in upstream downstream; do
      curl -s -o /dev/null -X POST "$API/proxies/$p/toxics" -H 'Content-Type: application/json' \
        -d "{\"name\":\"jeda_$arah\",\"type\":\"latency\",\"stream\":\"$arah\",\"attributes\":{\"latency\":$setengah}}"
    done
  done
  echo "jeda RTT ${rtt} ms dipasang di http_lambat dan https_lambat"
else
  echo "semua jeda dihapus"
fi
