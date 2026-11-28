# B12 — Observability Dasar + Capstone: URL Shortener

> **Level:** Basic · **Estimasi:** ±6 jam · **Prasyarat:** B01–B11
> **Status:** 🟠 DRAF. Lab sudah dijalankan penulis di container Linux (Docker 29.9) pada 28-11-2026, tetapi belum diuji di mesin bersih 8 GB dan belum melewati pilot pembaca (BL-21).

**Checklist progres** (centang saat selesai):
- [ ] Tebak dulu
- [ ] Baca teori (observability)
- [ ] Kerjakan capstone (requirement → estimasi → desain → lab)
- [ ] Kuis cepat
- [ ] Latihan
- [ ] Whiteboard drill 15 menit (definisi selesai Level 1)
- [ ] Flashcard diimpor

---

## 1. 🎯 Tujuan Belajar

Bab terakhir Level 1 punya dua bagian. Bagian A membahas cara **melihat** apa yang terjadi di dalam sistem yang sedang berjalan: log, metrik, dan health check. Bagian B adalah capstone: kita merancang dan menjalankan URL shortener lengkap (API, database, cache, load balancer) memakai semua building block dari B01–B11, lalu merusaknya sambil mengamatinya lewat dashboard.

Setelah bab ini, kita bisa:
1. **Membedakan** log, metrik, dan trace, serta kapan memakai masing-masing.
2. **Menjelaskan** empat *golden signals* (latency, traffic, errors, saturation) dan membacanya di dashboard.
3. **Membedakan** health check *liveness* dan *readiness*.
4. **Merancang** URL shortener dengan kerangka studi kasus: requirement, estimasi, model data, API, desain, dan bottleneck.
5. **Menggambar** desain itu dari ingatan dalam 15 menit, menyebut 3 tradeoff, dan mengestimasi QPS serta storage-nya (definisi selesai Level 1).

## 2. 🤔 Pemanasan: Tebak Dulu

URL shortener kita berjalan di dua instance di belakang load balancer, dengan PostgreSQL dan Redis. Malam ini terjadi tiga hal, satu per satu: Redis mati, lalu satu instance aplikasi mati, lalu database mati.

Tulis jawabanmu sebelum lanjut:
1. Untuk setiap kejadian, berapa persen redirect yang gagal menurutmu?
2. Kalau tidak ada yang mengeluh dan tidak ada error, bagaimana tim tahu bahwa ada yang rusak?
3. Saat database mati, apakah semua tautan berhenti bekerja?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. Di lab: Redis mati, **0 error**, tetapi throughput turun dari ±1.270 menjadi ±400 rps dan p99 naik ke ±2 detik. Satu instance mati, **0 error**, karena load balancer mengulang GET ke instance lain, tetapi kapasitas tinggal separuh. Database mati: **sebagian** gagal (114 dari ±7.000 dalam 15 detik).
2. Dari **metrik**. Error tetap nol, tetapi latency, throughput, jumlah instance hidup, dan hit ratio cache berubah. Tanpa metrik, sistem bisa berjalan "setengah sakit" berjam-jam sampai bagian lain ikut tumbang.
3. **Tidak.** Tautan populer yang sudah ada di cache Redis tetap bisa dialihkan. Hanya tautan yang tidak ada di cache yang gagal. Cache yang dirancang di B07 ternyata juga memberi ketahanan sebagian.

</details>

---

# Bagian A — Observability Dasar

## 3. 📖 Teori

### 3.1 Masalahnya: Terbang Tanpa Panel Instrumen

Bayangkan menyetir mobil tanpa spidometer, tanpa indikator bensin, dan tanpa lampu peringatan mesin. Mobilnya mungkin baik-baik saja, tetapi kamu baru tahu bensin habis saat mobil berhenti di tengah jalan tol.

Sistem tanpa observability sama: tim baru tahu ada masalah saat pelanggan mengeluh, dan saat itu mereka tidak tahu bagian mana yang rusak, sejak kapan, dan seberapa parah.

> **Observability** adalah kemampuan memahami apa yang terjadi di dalam sistem dari data yang dikeluarkannya: log, metrik, dan trace. **Monitoring** adalah memakai data itu untuk mengawasi kesehatan sistem dan membunyikan alarm saat ada yang salah.

### 3.2 Konsep Inti

#### Tiga Jenis Data

| Jenis | Isi | Pertanyaan yang dijawab | Contoh di lab |
|---|---|---|---|
| **Log** | Catatan kejadian satu per satu, dengan waktu dan detail | "Apa yang terjadi pada request ini?" | Baris JSON `{"level":"error","pesan":"request gagal","request_id":"0fb6…","error":"PoolTimeout"}` |
| **Metrik** | Angka yang dijumlahkan dari waktu ke waktu | "Berapa banyak, seberapa cepat, seberapa sering gagal?" | `http_requests_total`, `http_request_duration_seconds` |
| **Trace** | Perjalanan satu request melewati banyak service, dengan waktu di setiap langkah | "Di service mana waktu request ini habis?" | Dibahas di I08 dan A10 |

Log menjawab pertanyaan rinci, tetapi mahal disimpan dan dibaca dalam jumlah besar. Metrik murah dan cepat untuk melihat tren dan memicu alarm, tetapi tidak menyimpan detail per request. Keduanya saling melengkapi: metrik memberi tahu **bahwa** ada masalah, log memberi tahu **apa** masalahnya.

Tiga kebiasaan yang membuat log berguna:
1. **Terstruktur** (JSON), agar bisa dicari dan difilter oleh mesin.
2. **Membawa ID request** (`request_id`) yang sama di semua komponen. Di lab, Nginx membuat ID dan meneruskannya lewat header `X-Request-ID`, sehingga satu baris error di aplikasi bisa dicocokkan dengan baris di load balancer.
3. **Tidak mencatat semua hal.** Lab hanya mencatat error dan request yang lambat (> 200 ms), bukan setiap request yang berhasil.

#### Empat Golden Signals

Buku SRE Google menyarankan empat sinyal untuk sistem yang melayani pengguna:

| Sinyal | Arti | Di lab |
|---|---|---|
| **Latency** | Berapa lama request dilayani. Pisahkan latency request sukses dari yang gagal | p50 dan p95 dari histogram |
| **Traffic** | Berapa banyak permintaan | Redirect per detik |
| **Errors** | Berapa banyak yang gagal, termasuk yang "sukses tetapi salah" atau terlalu lambat | % redirect dengan status selain 2xx/3xx |
| **Saturation** | Seberapa penuh sumber daya yang paling terbatas | Jumlah request yang sedang diproses bersamaan |

Saturation sering terlupakan, padahal ia sinyal paling awal: antrean di depan sumber daya yang penuh (B01) naik **sebelum** latency dan error memburuk. Di lab, saat database mati, jumlah request bersamaan naik dari 0 ke 12 karena request menunggu koneksi database.

#### Histogram dan Persentil

Rata-rata menyembunyikan request yang lambat. Prometheus menyimpan latency sebagai **histogram**: hitungan request di setiap "ember" waktu (≤ 1 ms, ≤ 2,5 ms, ≤ 5 ms, …). Dari ember-ember itu, `histogram_quantile(0.95, …)` memperkirakan p95. Karena hanya ember yang disimpan, hasilnya perkiraan dengan ketelitian sebesar lebar ember. Pilih batas ember di sekitar target latency-mu.

#### Liveness dan Readiness

| | **Liveness** (`/health`) | **Readiness** (`/ready`) |
|---|---|---|
| Pertanyaan | "Apakah proses ini masih hidup?" | "Apakah proses ini siap melayani sekarang?" |
| Kalau gagal | Proses di-restart | Proses dikeluarkan sementara dari load balancer, **tidak** di-restart |
| Memeriksa | Hampir tidak ada (proses bisa menjawab) | Dependensi penting yang dibutuhkan untuk melayani (database, pemanasan cache) |

Kalau liveness ikut memeriksa database, maka saat database mati, semua instance di-restart terus-menerus tanpa ada yang membaik. Kita bahas penerapannya di Kubernetes di I12.

### 3.3 Variasi dan Tradeoff

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **Log teks bebas** | Mudah ditulis | Sulit dicari dan dihitung | Skrip kecil |
| **Log JSON terstruktur** | Bisa dicari, difilter, dihitung | Sedikit lebih besar | Default untuk service |
| **Metrik pull (Prometheus mengambil)** | Prometheus tahu target mana yang mati (`up = 0`) | Target harus bisa dijangkau Prometheus | Service yang berjalan lama |
| **Metrik push** | Cocok untuk job singkat | Sulit membedakan "tidak ada data" dari "mati" | Batch job |
| **Label dengan nilai sedikit** (endpoint, status) | Murah | — | Default |
| **Label dengan nilai sangat banyak** (ID pengguna, URL) | Detail | Jumlah deret waktu meledak (*high cardinality*), Prometheus kehabisan memori | Hindari; pakai log atau trace |

### 3.4 Angka yang Perlu Diingat

| Besaran | Nilai kasar | Catatan |
|---|---|---|
| Interval scrape Prometheus | 15–60 detik di produksi | Lab memakai 2 detik agar cepat terlihat |
| Jendela `rate()` | paling tidak 4× interval scrape | Lab: `[30s]` |
| Biaya satu metrik counter | sangat kecil (operasi memori) | Biaya sebenarnya ada pada jumlah kombinasi label |

### 3.5 💡 Tips & Trik

- **Mulai dari empat golden signals** untuk setiap service, sebelum menambah metrik lain.
- **Pasang alarm pada gejala yang dirasakan pengguna** (latency, error rate), bukan pada setiap penyebab (CPU 80%). Penyebab dicari setelah alarm berbunyi.
- **Log error dan request lambat, bukan semua request.** Untuk volume tinggi, sampel sebagian kecil request yang sukses.
- **Satu `request_id` dari pintu masuk sampai database.** Buat di load balancer kalau klien tidak mengirimnya.
- **Uji alarm dengan merusak sistem secara sengaja**, seperti di Langkah 4. Alarm yang belum pernah berbunyi belum terbukti bekerja.
- 🔐 **Kotak Keamanan:** (1) Jangan menulis data rahasia ke log: kata sandi, token, nomor kartu, dan isi lengkap URL yang mungkin berisi token di parameter. Log disimpan lama dan dibaca banyak orang. (2) Endpoint metrik (`:9100`) dan Grafana tanpa login di lab ini membocorkan informasi internal; di produksi, batasi aksesnya. (3) URL shortener bisa disalahgunakan untuk menyamarkan tautan phishing. `app.py` hanya menerima `http`/`https` (menolak `javascript:` dan `file:`), tetapi layanan publik juga butuh batas laju (I09) dan pemindaian URL tujuan.

### 3.6 ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Tidak ada error berarti sistem sehat" | Di lab, Redis mati dan satu instance mati tanpa satu error pun, tetapi kapasitas turun drastis |
| "Rata-rata latency cukup" | Rata-rata menyembunyikan request yang lambat. Pakai p95/p99 dari histogram |
| "Makin banyak label makin bagus" | Label dengan nilai sangat banyak membuat jumlah deret waktu meledak dan menjatuhkan Prometheus |
| "Health check cukup satu" | Liveness dan readiness menjawab pertanyaan berbeda; mencampurnya membuat restart berantai |
| "Log semua hal, nanti dicari" | Biaya penyimpanan dan pencarian tumbuh cepat, dan data rahasia ikut tercatat |
| "Observability bisa ditambahkan nanti" | Saat insiden pertama terjadi, sudah terlambat untuk menambah metrik yang dibutuhkan |

---

# Bagian B — Capstone: URL Shortener

## 4. 🏗️ Requirement

| Jenis | Requirement |
|---|---|
| Fungsional | (1) Membuat tautan pendek dari URL panjang. (2) Mengalihkan (*redirect*) tautan pendek ke URL aslinya |
| Non-fungsional | Redirect p95 < 50 ms di server; tersedia 99,9%; tautan yang sudah dibuat tidak boleh hilang (durability); kode tidak mudah ditebak berurutan |
| Di luar cakupan | Akun pengguna, kode kustom, kedaluwarsa tautan, statistik klik, pemindai URL berbahaya (dibahas sebagai latihan) |

## 5. 🧮 Estimasi (B10)

*Semua angka di bawah adalah asumsi latihan.*

| Besaran | Asumsi | Hitungan | Hasil |
|---|---|---|---|
| Tautan baru | 100 juta per bulan | 10⁸ / 2,6 × 10⁶ | ±40 tulis/detik |
| Redirect | rasio baca:tulis 100:1 | 40 × 100 | ±4.000 rps; puncak 3× ±12.000 rps |
| Storage | 500 byte per tautan, 5 tahun | 10⁸ × 12 × 5 × 500 B | ±3 TB (±9 TB dengan 3 salinan) |
| Ruang kode | 7 karakter base62 | 62⁷ | ±3,5 × 10¹² kode; setelah 5 tahun (6 × 10⁹ tautan), peluang tabrakan per sisipan ±0,2%, cukup dengan coba lagi |
| Memori cache | aturan 80/20: cache 20% tautan yang dibaca per hari; misalnya 10 juta tautan unik dibaca per hari | 0,2 × 10⁷ × 500 B | ±1 GB |
| Bandwidth keluar | 12.000 rps × ±500 byte | | ±6 MB/s (redirect kecil) |
| Server aplikasi | lab: ±600 rps per instance Python | 12.000 / 600 + 1 | ±21 instance; bahasa yang lebih efisien butuh jauh lebih sedikit |

Kesimpulan dari angka: **beban baca jauh lebih besar daripada tulis**, data muat di satu database besar selama bertahun-tahun, dan hampir semua redirect bisa dilayani dari cache.

## 6. 🗂️ Model Data & API

```sql
CREATE TABLE tautan (
    kode   text PRIMARY KEY,          -- 7 karakter base62 acak
    url    text NOT NULL,             -- maks. 2048 karakter, http/https
    dibuat timestamptz NOT NULL DEFAULT now()
);
```

| Endpoint | Input | Output | Catatan |
|---|---|---|---|
| `POST /v1/tautan` | `{"url": "https://..."}` | `201 {"kode": "aB3x9Qz", "pendek": "http://localhost:8080/aB3x9Qz"}` | Validasi skema URL; `422` kalau tidak sah. Tidak idempotent: dua kali POST menghasilkan dua kode (lihat latihan) |
| `GET /{kode}` | — | `302 Location: <url asli>` atau `404` | Jalur panas; dilayani dari cache bila mungkin |
| `GET /health`, `GET /ready` | — | `200` / `503` | Liveness dan readiness |

**301 atau 302?** `301 Moved Permanently` boleh disimpan browser dan proxy, sehingga kunjungan berikutnya tidak sampai ke server kita. Itu hemat beban, tetapi kita kehilangan kemampuan menghitung klik dan mengubah tujuan. `302 Found` membuat setiap kunjungan lewat server kita. Lab memakai 302.

## 7. 🧱 Desain Tingkat Tinggi

```mermaid
flowchart LR
    U[Pengguna] --> LB[Nginx<br/>load balancer]
    LB --> A1[app1] & A2[app2]
    A1 & A2 -->|1. cari kode| C[(Redis<br/>cache-aside)]
    A1 & A2 -->|2. kalau miss| D[(PostgreSQL)]
    P[Prometheus] -. scrape :9100 .-> A1 & A2
    G[Grafana] -.-> P
```

## 8. 🔧 Desain Detail

| Komponen | Opsi | Pilihan & alasan | Tradeoff |
|---|---|---|---|
| Pembuatan kode | Counter + base62; hash URL; acak | **Acak 7 karakter + coba lagi saat bentrok**: tidak bisa ditebak berurutan, tanpa layanan counter terpusat | Perlu cek ke database setiap pembuatan; URL yang sama menghasilkan kode berbeda |
| Penyimpanan | Relasional; key-value | **PostgreSQL**: data muat bertahun-tahun di satu server (B05, B09), primary key sudah index | Untuk puluhan miliar tautan, perlu sharding atau key-value (I02, B06) |
| Cache | Tanpa; di memori proses; Redis | **Redis cache-aside, TTL 1 jam**: rasio baca 100:1, tautan hampir tidak pernah berubah | Satu komponen lagi; saat mati, database menanggung semua beban |
| Saat Redis gagal | Error; anggap miss | **Anggap miss** dengan timeout 50 ms (pelajaran B07) | Database bisa kewalahan kalau Redis mati saat puncak |
| Load balancer | Round-robin; least-conn | **Nginx round-robin dengan health check pasif dan retry GET** | Tanpa health check aktif; instance mati baru terdeteksi saat request gagal (B08) |
| Redirect | 301; 302 | **302** | Lebih banyak beban, tetapi klik bisa dihitung dan tujuan bisa diubah |

## 9. 🔥 Bottleneck & Kegagalan

| # | Pertanyaan | Jawaban (dan bukti dari lab) |
|---|---|---|
| 1 | Bagaimana kalau satu instance aplikasi mati? | Load balancer mengulang GET ke instance lain; 0 error di lab, kapasitas turun separuh. `up` di Prometheus turun ke 1 |
| 2 | Apakah Redis single point of failure? | Tidak untuk kebenaran (aplikasi menganggapnya miss), tetapi ya untuk kapasitas: throughput turun ±3× dan p99 naik ke ±2 s di lab |
| 3 | Apakah database single point of failure? | Ya untuk pembuatan tautan dan tautan yang tidak di-cache. Solusi: replika dan failover (I01) |
| 4 | Bagaimana kalau beban naik 10×? | Tambah instance aplikasi (stateless); naikkan memori Redis; replika baca database (I01). Tulis 40 rps masih sangat kecil |
| 5 | Bagaimana kalau biaya dipangkas setengah? | Kurangi instance dan bergantung lebih banyak pada cache; atau 301 untuk tautan yang tidak perlu statistik; atau CDN untuk redirect populer (I10) |

## 10. 🏭 Contoh Penerapan Nyata

**Google SRE dan golden signals (2016).** Buku *Site Reliability Engineering* dari Google, bab "Monitoring Distributed Systems", memperkenalkan empat golden signals: latency, traffic, errors, dan saturation. Buku itu menyarankan, kalau hanya bisa mengukur empat metrik untuk sistem yang melayani pengguna, ukurlah keempat itu. Buku yang sama juga mengingatkan bahwa error tidak selalu berupa kode 500: jawaban `200` dengan isi yang salah, atau jawaban yang lebih lambat dari janji, juga termasuk kegagalan. Dashboard di lab ini dibangun langsung dari empat sinyal tersebut.
Sumber: Rob Ewaschuk, ["Monitoring Distributed Systems"](https://sre.google/sre-book/monitoring-distributed-systems/), dalam *Site Reliability Engineering*, O'Reilly, 2016 (dapat dibaca gratis di sre.google).

**URL shortener (fiktif, dari lab).** Penulis tidak menemukan tulisan primer dari penyedia URL shortener besar tentang arsitektur mereka yang bisa diverifikasi, sehingga sesuai BL-06 bab ini tidak mengutip klaim arsitektur perusahaan tertentu. Angka di bagian 5 dan hasil lab di bagian 11 adalah pengganti yang jujur: asumsi tertulis dan pengukuran sendiri.

☁️ **Di cloud:** metrik dan dashboard: Amazon CloudWatch / Managed Service for Prometheus, Google Cloud Monitoring, Azure Monitor; banyak juga yang memakai Grafana terkelola. Log: CloudWatch Logs, Cloud Logging, Azure Monitor Logs. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 11. 🛠️ Hands-on (Python + PostgreSQL + Redis + Nginx + Prometheus + Grafana)

**Skenario:** URL shortener lengkap dengan dua instance, cache, database, load balancer, metrik, dan dashboard. Kita mengukur kondisi normal, lalu mematikan Redis, satu instance, dan database satu per satu sambil membaca golden signals.
**Prasyarat:** Docker Desktop. Lab memakai sekitar **1 GB RAM** dan unduhan image ±800 MB (Grafana dan Prometheus).
**Struktur:** [lab/](lab/) berisi `app.py` (URL shortener), `nginx.conf`, `prometheus.yml`, folder `grafana/` (sumber data dan dashboard yang dipasang otomatis), `beban.py` (load test 80/20), `sinyal.py` (golden signals dari Prometheus di terminal), dan `smoke_test.py`.

> 🔐 Port hanya diterbitkan ke `127.0.0.1`: aplikasi `8080`, Prometheus `9090`, Grafana `3000` (tanpa login, hanya untuk lab).
> Buka `http://localhost:3000` di browser selama eksperimen. Dashboard "URL Shortener: Golden Signals" terbuka otomatis dan diperbarui setiap 5 detik. Pengguna yang tidak bisa membuka browser cukup menjalankan `sinyal.py`.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
```
Coba sendiri:
```bash
curl -s -X POST localhost:8080/v1/tautan -H 'Content-Type: application/json' -d '{"url":"https://example.com"}'
curl -si localhost:8080/<kode-dari-jawaban-tadi> | head -3
```

### Langkah 2: Prediksi (tulis dulu!)
Untuk kondisi normal dan tiga kerusakan di Langkah 4, tebak: error per detik, throughput, dan sinyal mana di dashboard yang paling berubah.

### Langkah 3: Amati (kondisi normal)
```bash
docker compose run --rm --no-deps alat beban.py --durasi 15
docker compose run --rm --no-deps alat sinyal.py
```

### Langkah 4: 🔥 Rusakkan Sistemnya
Setiap perintah menjalankan beban 15 detik dan merusak satu komponen di detik ke-±7. Pulihkan sebelum lanjut.
```bash
# a. Redis mati
(sleep 7; docker compose kill redis) & docker compose run --rm --no-deps alat beban.py --durasi 15
docker compose run --rm --no-deps alat sinyal.py
docker compose up -d --wait redis

# b. satu instance aplikasi mati
(sleep 7; docker compose kill app1) & docker compose run --rm --no-deps alat beban.py --durasi 15
docker compose run --rm --no-deps alat sinyal.py
docker compose up -d --wait app1

# c. database mati
(sleep 7; docker compose stop db) & docker compose run --rm --no-deps alat beban.py --durasi 15
docker compose run --rm --no-deps alat sinyal.py
docker compose logs app1 | grep '"error"' | tail -3
docker compose up -d --wait db
```
(PowerShell: jalankan `beban.py` di satu jendela, dan perintah `kill`/`stop` di jendela lain sekitar 7 detik kemudian.)

| Kondisi | Error | Redirect rps | p99 | Sinyal yang berubah |
|---|---|---|---|---|
| Normal | | | | |
| a. Redis mati | | | | |
| b. app1 mati | | | | |
| c. Database mati | | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Kondisi | Error | Redirect rps | p99 | Sinyal yang berubah |
|---|---|---|---|---|
| Normal | 0 | 1.271 | 33 ms | hit ratio ±96%, target up = 2 |
| a. Redis mati | 0 | 398 | 2.016 ms | traffic turun, latency naik, hit ratio turun (dalam jendela 30 detik) |
| b. app1 mati | 0 | 906 | 43 ms | target up = 1; traffic per instance pindah ke app2 |
| c. Database mati | 114 | 477 | 38 ms | error rate naik, **saturation naik ke 12**, log berisi `PoolTimeout` |

Yang patut dicatat:
- Di kejadian a dan b, **error tetap nol**. Tanpa metrik, tidak ada yang tahu bahwa sistem sedang berjalan dengan sepertiga atau separuh kapasitasnya.
- Di kejadian c, error muncul bergelombang setiap 2 detik. Itu batas waktu pengambilan koneksi dari pool. Request yang meminta tautan yang tidak ada di cache menunggu 2 detik lalu gagal; tautan populer tetap dialihkan dari cache.
- `request_id` di log aplikasi sama dengan yang ada di log Nginx (`docker compose logs lb | grep 503`). Itulah gunanya ID request.

</details>

### Langkah 5: Refleksi
- Alarm apa yang akan kamu pasang agar kejadian a dan b ketahuan, padahal error nol? Tulis kondisinya dalam bahasa sehari-hari, misalnya "p95 > 50 ms selama 5 menit".
- Di kejadian c, mengapa batas waktu pool 2 detik penting? Apa yang terjadi kalau batasnya 30 detik?
- Readiness di lab memeriksa database. Saat database mati, apakah semua instance sebaiknya dikeluarkan dari load balancer? Ingat bahwa tautan yang di-cache masih bisa dilayani.

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** tambahkan statistik klik tanpa memperlambat redirect: setiap redirect menaikkan penghitung di Redis (`INCR klik:<kode>`), lalu proses terpisah memindahkannya ke PostgreSQL setiap 10 detik. Ukur p50 redirect sebelum dan sesudah. Apa yang hilang kalau Redis mati sebelum penghitung dipindahkan (B03, B11)?

## 12. 🧠 Cara Mengingat

- **Analogi:** panel instrumen mobil. Spidometer (traffic), indikator suhu mesin (saturation), lampu peringatan (errors), dan waktu tempuh (latency). Liveness bertanya "mesinnya hidup?"; readiness bertanya "mobilnya siap dikendarai?".
- **Mnemonik golden signals:** **L-T-E-S** → **L**atency, **T**raffic, **E**rrors, **S**aturation. "Lihat Tanda-tanda Error Sebelum terlambat."
- **Gambar mental:** diagram desain tingkat tinggi di bagian 7, ditambah empat kotak dashboard di bawahnya.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Beda log, metrik, trace? | Kejadian satu per satu; angka agregat dari waktu ke waktu; perjalanan satu request lintas service |
| Empat golden signals? | Latency, traffic, errors, saturation |
| Mengapa saturation penting? | Naik paling awal, sebelum latency dan error memburuk |
| Beda liveness dan readiness? | Proses hidup (restart kalau gagal) vs siap melayani (keluarkan dari LB kalau gagal) |
| Mengapa log butuh request ID? | Mencocokkan kejadian yang sama di semua komponen |
| Apa itu high cardinality? | Label metrik dengan nilai sangat banyak (mis. ID pengguna), membuat jumlah deret waktu meledak |
| 301 vs 302 untuk URL shortener? | 301 di-cache klien (hemat, tanpa statistik); 302 selalu lewat server (statistik, tujuan bisa diubah) |
| Kode 7 karakter base62 cukup untuk berapa? | ±3,5 triliun kode |

## 13. ✅ Key Takeaways

1. Metrik memberi tahu **bahwa** ada masalah, log memberi tahu **apa** masalahnya, trace memberi tahu **di mana** waktunya habis.
2. Dashboard dasar cukup empat golden signals: latency, traffic, errors, saturation.
3. Sistem bisa rusak sebagian tanpa satu error pun. Hanya metrik yang menunjukkannya.
4. Liveness memeriksa proses, readiness memeriksa kesiapan melayani. Jangan tukar keduanya.
5. URL shortener adalah sistem yang sangat didominasi baca: cache, server stateless, dan satu database sudah membawanya sangat jauh.
6. Setiap komponen yang ditambahkan di Level 1 (cache, LB, antrean) mengubah cara sistem gagal. Ukur, lalu rusakkan dengan sengaja.

## 14. 📝 Latihan

### Kuis Cepat (5 soal)
1. Error rate 0%, tetapi p95 naik dari 10 ms ke 900 ms. Sinyal mana yang **paling** mungkin naik lebih dulu?
   a) Traffic · b) Saturation · c) Errors · d) Tidak ada
2. Health check mana yang tepat untuk mengeluarkan instance dari load balancer saat database tidak terjangkau?
   a) Liveness · b) Readiness · c) Keduanya · d) Tidak perlu
3. Label metrik mana yang berbahaya?
   a) `endpoint` · b) `status` · c) `user_id` · d) `instance`
4. Untuk 1 miliar tautan dan kode acak, panjang kode base62 minimum yang masuk akal (dengan cek tabrakan)?
   a) 4 · b) 5 · c) 7 · d) 12
5. Mengapa lab memakai 302, bukan 301?
   a) Lebih cepat · b) Agar setiap kunjungan lewat server sehingga klik bisa dihitung dan tujuan bisa diubah · c) 301 tidak didukung browser · d) Lebih aman

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Tulis lima aturan alarm untuk URL shortener ini (kondisi + durasi + siapa yang dihubungi). Pastikan kejadian a, b, dan c di lab memicu paling tidak satu alarm |
| ⭐⭐ Coding / Lab | Buat `POST /v1/tautan` idempotent dengan `Idempotency-Key` (B04): kunci yang sama mengembalikan kode yang sama. Uji dengan mengirim request yang sama dua kali |
| ⭐⭐⭐ Desain | Tambahkan fitur "statistik klik per tautan per hari" untuk 12.000 redirect per detik saat puncak, tanpa menaikkan p95 redirect lebih dari 5 ms. Rancang alur datanya (B11), hitung volume tulisnya (B10), dan tentukan apa yang boleh hilang |

**Whiteboard Drill (15 menit, definisi selesai Level 1):** tanpa melihat catatan, gambar desain URL shortener (bagian 7), tulis estimasi QPS dan storage dengan asumsimu (bagian 5), lalu sebut **3 tradeoff** (misalnya kode acak vs counter, 301 vs 302, cache vs tanpa cache) dan **2 titik gagal** beserta dampaknya. Cocokkan dengan bagian 4–9.

**Debat A vs B:** *Pilihan A:* kode dibuat dari counter global yang dikodekan base62 (`1 → "1"`, `62 → "10"`, …). *Pilihan B:* kode acak 7 karakter. Untuk URL shortener publik, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-b · 3-c · 4-c (62⁶ ≈ 5,7 × 10¹⁰ masih bisa, tetapi 7 karakter memberi ruang ±3.500× lebih besar dari 10⁹) · 5-b.

**Latihan ⭐ (contoh):** (1) error rate redirect > 1% selama 5 menit → on-call; (2) p95 redirect > 50 ms selama 5 menit → on-call; (3) `up` < 2 selama 2 menit → tiket; (4) hit ratio cache < 80% selama 10 menit → tiket; (5) request bersamaan > 10 per instance selama 2 menit → on-call. Kejadian a memicu (2) dan (4), b memicu (3), c memicu (1) dan (5).

**Latihan ⭐⭐⭐ (kerangka kunci):** redirect tidak menulis ke database. Setiap redirect menaikkan penghitung di Redis (atau menerbitkan event ke antrean/log, I05). Proses agregasi memindahkan penghitung per (kode, hari) ke tabel ringkasan setiap beberapa detik. 12.000 klik/detik menjadi beberapa ribu baris upsert per interval, bukan 12.000 sisipan per detik. Statistik boleh sedikit hilang atau terlambat; redirect tidak boleh lambat.

**Debat A vs B (analisis ringkas):** counter (A) tidak pernah bertabrakan dan menghasilkan kode terpendek, tetapi kode bisa ditebak berurutan, sehingga orang lain bisa menelusuri semua tautan yang pernah dibuat (masalah privasi, mirip BOLA di B04), dan counter global menjadi titik koordinasi. Acak (B) tidak bisa ditebak dan tidak butuh koordinasi, dengan biaya cek tabrakan. Untuk layanan publik, B biasanya lebih tepat. Varian yang patut disebut: counter yang diacak dengan permutasi rahasia.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Requirement dan "di luar cakupan" dinyatakan | |
| Estimasi dengan asumsi tertulis | |
| Desain dimulai sederhana, tiap komponen beralasan | |
| 3 tradeoff disebut dengan angka | |
| Titik gagal dan cara mendeteksinya (metrik) disebut | |

</details>

## 15. 🎤 Wawancara Tiruan: "Rancang URL Shortener"

Rekam dirimu selama 30 menit menjawab "Rancang layanan seperti bit.ly", lalu nilai dengan rubrik:

| Aspek | Nilai (0–2) | Catatan |
|---|:-:|---|
| Mengajukan pertanyaan klarifikasi (skala, fitur, kustom kode, kedaluwarsa, statistik) | | |
| Estimasi masuk akal dan asumsi dinyatakan | | |
| Desain dimulai sederhana, berkembang bertahap | | |
| Tradeoff disebut dengan angka (kode, 301/302, cache) | | |
| Kegagalan dan bottleneck diantisipasi, termasuk cara mendeteksinya | | |
| Komunikasi jelas dan terstruktur | | |

| # | Pertanyaan lanjutan pewawancara | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Bagaimana membuat kode unik di 50 server? | Acak + cek, counter per rentang, atau ID gaya Snowflake yang dikodekan (B10) | Tidak memikirkan tabrakan |
| 2 | Bagaimana menangani 100.000 redirect per detik? | Cache, server stateless, replika baca, CDN untuk tautan populer | Langsung sharding tanpa menghitung |
| 3 | Bagaimana mencegah penyalahgunaan (phishing, spam)? | Validasi skema, batas laju per IP/akun (I09), pemindaian URL, pelaporan | Tidak menyebut sama sekali |
| 4 | Bagaimana tahu sistem sehat? | Empat golden signals, alarm, log dengan request ID | "Kalau tidak ada keluhan berarti sehat" |

## 16. 🔗 Lanjut Belajar

**Definisi selesai Level 1:** kamu dapat menggambar desain URL shortener dari ingatan dalam 15 menit, menyebut 3 tradeoff, dan mengestimasi QPS serta storage-nya. Kalau belum, ulangi Whiteboard Drill minggu depan sebelum lanjut.

Level 2 dimulai dengan **I01: Replikasi Database**, jawaban untuk titik gagal nomor 3 di bagian 9: database tunggal. Konsep dari bab ini akan kembali di I08 (distributed tracing sebagai Naik Level, BL-07), I12 (liveness dan readiness di Kubernetes), dan A10 (SLI, SLO, error budget, dan alarm yang bermakna).

- Bacaan primer: ["Monitoring Distributed Systems"](https://sre.google/sre-book/monitoring-distributed-systems/) (Google SRE book, 2016) dan dokumentasi Prometheus tentang [histogram dan summary](https://prometheus.io/docs/practices/histograms/).
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): "Design Pastebin.com (or Bit.ly)" di bagian solusi soal desain
  → *system-design* (karanpratapsingh): studi kasus "URL Shortener"
  → *system-design-101* (ByteByteGo): panduan tentang URL shortener dan tentang log/metrik/trace
  Ketiganya berhenti di desain. Bab ini menambahkan observability dan pengukuran kegagalan, dan menunjukkan bahwa kegagalan paling berbahaya adalah yang tidak menghasilkan error. Primer dan Karan berbeda dalam cara membuat kode (hash/encoding vs layanan pembuat kunci); bandingkan keduanya dengan tabel di bagian 8. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (panel instrumen mobil). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Google SRE 2016); tidak ada klaim URL shortener yang tidak terverifikasi. (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Capstone mengikuti kerangka [CASE_STUDY_TEMPLATE.md](../../CASE_STUDY_TEMPLATE.md) (requirement → estimasi → model data/API → desain → detail → bottleneck sebagai pertanyaan). (BL-39)
- [x] Kotak Keamanan: data rahasia di log, endpoint metrik, penyalahgunaan URL shortener. (BL-09)
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
