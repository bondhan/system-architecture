#!/bin/sh
# Ukur fase sebuah request dengan curl -w, ulang N kali, cetak median (BL-18).
# Pakai: sh ukur.sh <url> [N] [baru|pakai-ulang]
#   baru        = tiap request membuka koneksi baru (default)
#   pakai-ulang = dua request lewat satu koneksi; yang dicatat request kedua
# -k: menerima sertifikat self-signed. HANYA untuk lab; jangan dipakai di produksi.
URL=${1:?url wajib}; N=${2:-7}; MODE=${3:-baru}
FMT='%{time_namelookup} %{time_connect} %{time_appconnect} %{time_starttransfer} %{time_total} %{http_code}\n'
OUT=/tmp/hasil.txt; : > $OUT
curl -sSk -o /dev/null "$URL" || echo "(pemanasan gagal: lihat pesan curl di atas)"   # pemanasan
i=0
while [ $i -lt $N ]; do
  if [ "$MODE" = "pakai-ulang" ]; then
    curl -sk -o /dev/null -o /dev/null -w "$FMT" "$URL" "$URL" | tail -n 1 >> $OUT
  else
    curl -sk -o /dev/null -w "$FMT" "$URL" >> $OUT
  fi
  i=$((i + 1))
done
awk '
function med(a, n,   i, j, t) {
  for (i = 2; i <= n; i++) { t = a[i]; for (j = i - 1; j > 0 && a[j] > t; j--) a[j+1] = a[j]; a[j+1] = t }
  return (n % 2) ? a[(n+1)/2] : (a[n/2] + a[n/2+1]) / 2
}
$6 != "200" { gagal++; next }
{
  dns = $1; tcp = $2 - $1; siap = ($3 > 0) ? $3 : $2
  tls = ($3 > 0) ? $3 - $2 : 0
  tunggu = $4 - siap; unduh = $5 - $4
  if (tcp < 0) tcp = 0; if (tunggu < 0) tunggu = 0
  D[++n] = dns*1000; T[n] = tcp*1000; S[n] = tls*1000; W[n] = tunggu*1000; U[n] = unduh*1000; X[n] = $5*1000
}
END {
  ok = NR - gagal
  if (gagal > 0) printf "GAGAL: %d dari %d request tidak mendapat jawaban 200\n", gagal, NR
  if (ok == 0) exit 1
  printf "median dari %d percobaan yang berhasil (ms)\n", ok
  printf "  DNS    : %7.1f\n", med(D, n)
  printf "  TCP    : %7.1f\n", med(T, n)
  printf "  TLS    : %7.1f\n", med(S, n)
  printf "  TTFB*  : %7.1f   (*kirim request sampai byte pertama: jaringan + kerja server)\n", med(W, n)
  printf "  unduh  : %7.1f\n", med(U, n)
  printf "  TOTAL  : %7.1f\n", med(X, n)
}' $OUT
