# B08 — Load Balancer & Reverse Proxy

> **Level:** Basic · **Estimasi:** ±5 jam · **Prasyarat:** [B02](../02-jaringan-perjalanan-request/README.md), [B03](../03-client-server-stateless-stateful/README.md)
> **Status:** 🟠 DRAF. Lab sudah dijalankan penulis di container Linux (Docker 29.9) pada 28-11-2026, tetapi belum diuji di mesin bersih 8 GB dan belum melewati pilot pembaca (BL-21).

**Checklist progres** (centang saat selesai):
- [ ] Tebak dulu
- [ ] Baca teori
- [ ] Kerjakan lab
- [ ] Kuis cepat
- [ ] Latihan
- [ ] Whiteboard drill
- [ ] Flashcard diimpor

---

## 1. 🎯 Tujuan Belajar

Setelah B03, server aplikasi kita stateless, dan setelah B07, database tidak lagi menjadi bottleneck. Langkah berikutnya adalah menjalankan beberapa server aplikasi sekaligus. Load balancer adalah komponen yang membagi request ke server-server itu dan menjauhkan request dari server yang sedang sakit.

Setelah bab ini, kita bisa:
1. **Menjelaskan** peran load balancer dan reverse proxy, serta perbedaan load balancer L4 dan L7.
2. **Membandingkan** algoritma pembagian beban: round-robin, weighted, least-connections, dan berbasis hash.
3. **Menjelaskan** health check aktif dan pasif, serta berapa lama pengguna merasakan error sebelum server mati dikeluarkan.
4. **Mengukur** dampak satu server lambat dan satu server mati, dengan dan tanpa health check serta retry.
5. **Menjelaskan** mengapa load balancer sendiri harus redundan.

## 2. 🤔 Pemanasan: Tebak Dulu

Toko Bu Sari kini berjalan di **tiga server** di belakang satu load balancer yang membagi request bergiliran. Suatu siang, salah satu server menjadi **10 kali lebih lambat** karena disknya bermasalah, tetapi masih menjawab.

Tulis jawabanmu sebelum lanjut:
1. Berapa persen pengguna yang merasakan halaman lambat?
2. Apakah p50 (median) latency berubah? Bagaimana dengan p99?
3. Malamnya, server kedua mati total. Load balancer tidak punya health check. Apa yang terjadi selama sisa malam?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **Sekitar sepertiga request**, karena pembagian bergiliran tidak peduli server mana yang lambat. Kalau satu halaman memuat beberapa request, hampir setiap pengguna akan terkena paling tidak satu yang lambat.
2. **p50 hampir tidak berubah** (dua pertiga request masih cepat), tetapi **p99 melonjak**. Di lab: p99 naik dari 51 ms ke sekitar 1.100 ms. Dengan algoritma least-connections, p99 turun lagi ke ±209 ms karena server lambat otomatis menerima lebih sedikit request (bagian 3.2).
3. **Sepertiga request gagal sepanjang malam.** Tanpa health check, load balancer terus mengirim request ke server yang mati. Di lab, error terus muncul setiap detik sampai pengujian berakhir, dan throughput turun lebih dari tiga kali lipat karena setiap request ke server mati menunggu batas waktu koneksi.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Satu Pintu, Banyak Kasir

Bayangkan supermarket dengan lima kasir tetapi tanpa petugas yang mengarahkan antrean. Pembeli menumpuk di kasir paling dekat pintu, sementara kasir lain menganggur. Saat satu kasir tutup karena mesinnya rusak, pembeli tetap berbaris di depannya karena tidak ada yang memberi tahu.

Petugas pengatur antrean melakukan tiga hal: mengarahkan pembeli ke kasir yang tersedia, memperhatikan kasir mana yang lambat, dan menutup jalur ke kasir yang rusak. Itulah load balancer.

> **Load balancer** menerima request di satu alamat dan meneruskannya ke salah satu dari beberapa server di belakangnya (*backend*), menurut sebuah algoritma, sambil menjauhi server yang tidak sehat. **Reverse proxy** adalah server yang berdiri di depan server aplikasi dan menerima request atas nama mereka. Hampir semua load balancer HTTP adalah reverse proxy, dan reverse proxy sering juga melakukan pekerjaan lain: TLS, kompresi, cache, dan routing berdasarkan URL.

### 3.2 Konsep Inti

#### L4 dan L7

| | **L4** (lapisan transport) | **L7** (lapisan aplikasi) |
|---|---|---|
| Melihat | Alamat IP dan port, koneksi TCP/UDP | Isi HTTP: URL, header, cookie |
| Keputusan per | Koneksi | Request |
| Bisa | Sangat cepat, protokol apa pun | Routing `/api` ke service A dan `/gambar` ke service B, retry request, sticky berbasis cookie, menambah header |
| Tidak bisa | Membaca URL atau cookie; satu koneksi panjang tetap di satu server | Menangani protokol non-HTTP tanpa mode khusus; lebih mahal CPU |
| Contoh | GLB (GitHub), Unimog (Cloudflare), AWS NLB | HAProxy/Nginx mode HTTP, Envoy, AWS ALB |

Sistem besar sering memakai keduanya: L4 di depan untuk menyebar koneksi ke beberapa mesin L7, dan L7 untuk keputusan per request.

#### Algoritma Pembagian

| Algoritma | Cara kerja | Kelebihan | Kelemahan |
|---|---|---|---|
| **Round-robin** | Bergiliran: 1, 2, 3, 1, 2, 3 | Sederhana, rata kalau semua server setara | Tidak peduli server lambat atau request berat |
| **Weighted round-robin** | Server berkapasitas lebih besar mendapat giliran lebih banyak | Cocok untuk server yang tidak sama besar | Bobot harus diatur manual |
| **Least-connections** | Kirim ke server dengan koneksi aktif paling sedikit | Server lambat otomatis mendapat lebih sedikit request | Butuh pelacakan koneksi; kurang tepat kalau koneksi panjang dan jarang aktif |
| **Hash** (IP, cookie, URL) | Kunci yang sama selalu ke server yang sama | Sticky session (B03), lokalitas cache | Beban bisa tidak rata; menambah/mengurangi server memindahkan banyak kunci, kecuali memakai *consistent hashing* (I03) |

Mengapa least-connections menolong server lambat? Server yang lambat menahan request lebih lama, sehingga jumlah koneksi aktifnya selalu lebih banyak. Load balancer melihat itu dan mengirim request baru ke server lain. Inilah yang terjadi di lab: dengan least-connections, server lambat hanya menerima 6% request.

#### Health Check

```mermaid
sequenceDiagram
    participant LB as Load balancer
    participant A as app2
    loop setiap 1 detik
        LB->>A: GET /health
        A-->>LB: 200 OK
    end
    Note over A: app2 mati
    LB->>A: GET /health (gagal 1)
    LB->>A: GET /health (gagal 2 = fall 2)
    Note over LB: app2 dikeluarkan dari giliran
    Note over A: app2 hidup lagi
    LB->>A: GET /health (sukses 1)
    LB->>A: GET /health (sukses 2 = rise 2)
    Note over LB: app2 dimasukkan kembali
```

- **Aktif:** load balancer memanggil endpoint kesehatan secara berkala. Dengan interval 1 detik dan `fall 2`, server mati dikeluarkan setelah sekitar 2 detik ditambah batas waktu koneksi. Selama jendela itu, request yang jatuh ke server mati tetap gagal.
- **Pasif:** load balancer memperhatikan request sungguhan, misalnya menandai server tidak sehat setelah beberapa error berturut-turut.
- **Retry di load balancer:** untuk request yang aman diulang (B04), load balancer bisa mencoba server lain saat koneksi gagal. Ini menutupi jendela deteksi, tetapi request yang terkena retry membayar batas waktu koneksi dulu.

Yang dicek oleh `/health` juga penting. Endpoint yang selalu menjawab `200` tidak membuktikan server bisa melayani. Endpoint yang ikut memeriksa database bisa membuat **semua** server dikeluarkan sekaligus saat database lambat sebentar. Kita bahas lebih jauh di I12 (*liveness* vs *readiness*).

#### Load Balancer Juga Bisa Mati

Load balancer adalah satu pintu, jadi ia sendiri bisa menjadi *single point of failure*. Cara umum menghindarinya: dua load balancer dengan satu alamat IP virtual yang berpindah saat yang aktif mati (*active-passive*), beberapa load balancer di belakang DNS atau *anycast* (alamat IP yang sama diumumkan dari banyak lokasi), atau load balancer terkelola dari penyedia cloud yang sudah redundan.

### 3.3 Variasi dan Tradeoff

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **DNS round-robin** (beberapa IP untuk satu nama) | Tanpa komponen tambahan | Klien menyimpan jawaban DNS (TTL, B02); server mati tetap dituju sampai TTL habis; tidak ada health check | Pembagian kasar antar-lokasi |
| **Load balancer L4** | Sangat cepat, protokol apa pun | Tidak paham HTTP | Lapisan depan dengan trafik sangat besar; protokol non-HTTP |
| **Load balancer / reverse proxy L7** | Routing per URL, retry, TLS, header | Lebih mahal CPU per request | Hampir semua aplikasi web |
| **Load balancer terkelola (cloud)** | Redundan, tanpa server untuk dirawat | Biaya per jam dan per GB; konfigurasi terbatas | Default di cloud |
| **Load balancing di sisi klien** | Tanpa hop tambahan | Setiap klien harus tahu daftar server dan kesehatannya | Komunikasi antar-service (I06, I07) |

### 3.4 Angka yang Perlu Diingat

*Hasil satu mesin lab. Konfigurasi health check: interval 1 detik, `fall 2`, `rise 2`, batas waktu koneksi 1 detik.*

| Besaran | Nilai | Asal |
|---|---|---|
| Waktu sampai server mati dikeluarkan | ±2 detik + batas waktu koneksi; di lab, error terlihat ±4 detik | interval × fall |
| p99 saat satu dari tiga server 10× lebih lambat | round-robin ±1.100 ms; least-connections ±209 ms | Lab |
| Error saat satu server mati, dengan health check, tanpa retry | ±150 request dalam ±4 detik | Lab, 30 klien |
| Sama, dengan health check dan 2 retry | ±10 request | Lab |
| Server mati tanpa health check | error tidak pernah berhenti | Lab |

> 🔎 **Naik Level (opsional):** cari tahu algoritma "power of two random choices": pilih dua server secara acak, lalu kirim ke yang koneksinya lebih sedikit. Mengapa cara ini hampir sebaik least-connections penuh, padahal setiap load balancer hanya perlu melihat dua server? Pikirkan situasi saat ada 20 load balancer yang masing-masing punya pandangan sendiri tentang jumlah koneksi.

## 4. 🏭 Contoh Penerapan Nyata

**GitHub Load Balancer (2016, kode dibuka 2018).** GitHub membangun load balancer L4 sendiri, GLB, yang berdiri di depan lapisan HAProxy mereka. Desain sebelumnya memakai direktur L4 yang menyimpan status setiap koneksi, sehingga mesin direktur sulit ditambah atau diganti tanpa memutus koneksi. GLB Director dibuat **stateless**: setiap direktur memakai turunan *rendezvous hashing* untuk memetakan sebuah koneksi ke pasangan server utama dan cadangan dalam urutan yang sudah ditentukan, sehingga direktur mana pun memilih server yang sama selama tabel penerusannya sama. Desain ini juga memungkinkan server dikeluarkan pelan-pelan (*draining*) tanpa memutus koneksi yang sedang berjalan. GitHub menyebut GLB melayani semua trafik dari pusat data mereka.
Pelajaran untuk kita: masalah state dari B03 juga berlaku untuk load balancer, dan hashing (I03) adalah cara menghilangkannya.
Sumber: ["Introducing the GitHub Load Balancer"](https://github.blog/2016-09-22-introducing-glb/), GitHub Blog, 22 September 2016; ["GLB: GitHub's open source load balancer"](https://github.blog/2018-08-08-glb-director-open-source-load-balancer/), GitHub Blog, 8 Agustus 2018; repositori [github/glb-director](https://github.com/github/glb-director).

**Cloudflare Unimog (2020).** Cloudflare membangun load balancer L4 berbasis eBPF bernama Unimog untuk membagi koneksi ke server di setiap pusat data tepi (*edge*) mereka. Tulisan mereka menyebut desainnya sangat dipengaruhi GLB, termasuk teknik untuk mempertahankan koneksi TCP yang sudah berjalan saat tabel penerusan berubah. Setelah lebih dari setahun dipakai di produksi, mereka melaporkan perbaikan besar dalam meratakan beban antar-server di pusat data tepi.
Sumber: David Wragg, ["Unimog - Cloudflare's edge load balancer"](https://blog.cloudflare.com/unimog-cloudflares-edge-load-balancer/), Cloudflare Blog, 9 September 2020.

☁️ **Di cloud:** load balancer terkelola: AWS Elastic Load Balancing (ALB untuk L7, NLB untuk L4), Google Cloud Load Balancing, Azure Load Balancer (L4) dan Application Gateway (L7). Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Mulai dengan least-connections** (atau varian *power of two choices*) kalau server atau request tidak seragam. Round-robin hanya bagus kalau semuanya setara.
- **Health check harus murah dan jujur.** Periksa bahwa proses bisa melayani, tetapi jangan membuat semua server gagal hanya karena satu dependensi lambat sebentar.
- **Atur `fall`, `rise`, dan interval dengan sadar.** Terlalu cepat: server dikeluarkan karena gangguan sesaat dan keluar-masuk terus (*flapping*). Terlalu lambat: pengguna merasakan error lebih lama.
- **Retry hanya untuk request yang aman diulang** (`GET`, atau `POST` dengan Idempotency-Key, B04), dan batasi jumlahnya (I08).
- **Lakukan connection draining saat deploy.** Keluarkan server dari giliran dulu, tunggu request yang berjalan selesai, baru matikan. Kalau tidak, setiap deploy menghasilkan error.
- **Teruskan informasi klien asli** lewat header `X-Forwarded-For` / `Forwarded` agar aplikasi tahu IP pengguna, dan jangan percaya header itu kalau datang langsung dari internet.
- 🔐 **Kotak Keamanan:** load balancer biasanya tempat **TLS diakhiri** (*TLS termination*): sertifikat dipasang di sana, dan trafik di belakangnya bisa HTTP biasa di jaringan privat. Pastikan jaringan di belakang benar-benar privat, atau enkripsi ulang ke backend bila data sensitif. Halaman statistik HAProxy di lab (port 8404) memperlihatkan semua server dan bisa disalahgunakan; di produksi, lindungi dengan kata sandi dan jangan buka ke internet.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Load balancer membagi beban dengan rata" | Round-robin membagi **jumlah request** dengan rata, bukan beban. Satu server lambat tetap merusak p99 |
| "Ada load balancer berarti sistem tahan server mati" | Hanya kalau health check aktif dan benar. Tanpa itu, sepertiga request di lab gagal terus |
| "Retry menyelesaikan semuanya" | Retry menyembunyikan error, tetapi request yang terkena membayar batas waktu koneksi (p99 ±1 detik di lab) dan bisa menggandakan aksi yang tidak idempotent |
| "Health check cukup `return 200`" | Itu hanya membuktikan proses hidup, bukan bisa melayani |
| "Load balancer tidak perlu redundan" | Ia satu pintu untuk semua trafik. Kalau ia mati, semua server di belakangnya tidak terjangkau |
| "Tambah server, latency turun" | Menambah server menambah kapasitas. Latency satu request tidak berubah kecuali sebelumnya ada antrean (B01) |

## 7. 🛠️ Hands-on (Python + HAProxy + Docker)

**Skenario:** tiga instance aplikasi (`app1`–`app3`) di belakang HAProxy. Kita membandingkan round-robin dan least-connections saat satu instance lambat, lalu mematikan satu instance di tengah beban, dengan dan tanpa health check serta retry.
**Prasyarat:** Docker Desktop. Lab memakai sekitar 400 MB RAM.
**Struktur:** [lab/](lab/) berisi `app.py` (instance), `haproxy.cfg` (load balancer), `beban.py` (load test dengan error per detik), dan `smoke_test.py`.

```mermaid
flowchart LR
    U[beban.py: 30 klien] --> LB[HAProxy :8080<br/>statistik :8404]
    LB --> A1[app1] & A2[app2] & A3[app3]
```

> 🔐 Port hanya diterbitkan ke `127.0.0.1`. Lab memakai subnet tetap `10.208.8.0/24` agar setiap instance punya IP yang sama walau di-restart; kalau bentrok dengan jaringan di mesinmu, ganti di `docker-compose.yml` dan `haproxy.cfg`.
> Buka `http://localhost:8404` di browser selama eksperimen untuk melihat status setiap server secara langsung.
> PowerShell: ganti `VAR=nilai docker compose ...` dengan `$env:VAR="nilai"; docker compose ...`, dan hapus variabel sebelum skenario berikutnya.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Untuk setiap skenario di Langkah 3 dan 4, tebak sebaran request ke ketiga instance, p99, dan jumlah error.

### Langkah 3: Amati (satu instance lambat)
```bash
docker compose run --rm --no-deps alat beban.py --durasi 6
WORK_MS3=200 docker compose up -d --wait
docker compose run --rm --no-deps alat beban.py --durasi 6
WORK_MS3=200 BALANCE=leastconn docker compose up -d --wait
docker compose run --rm --no-deps alat beban.py --durasi 6
```

| Skenario | Sebaran app1/app2/app3 | rps | p50 | p99 |
|---|---|---|---|---|
| Round-robin, semua setara | | | | |
| Round-robin, app3 10× lebih lambat | | | | |
| Least-connections, app3 10× lebih lambat | | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Skenario | Sebaran app1/app2/app3 | rps | p50 | p99 |
|---|---|---|---|---|
| Round-robin, semua setara | 33% / 33% / 33% | 949 | 26 ms | 51 ms |
| Round-robin, app3 10× lebih lambat | 33% / 33% / 33% | 293 | 22 ms | 1.108 ms |
| Least-connections, app3 10× lebih lambat | 47% / 47% / 6% | 694 | 24 ms | 209 ms |

Perhatikan bahwa throughput round-robin juga anjlok (949 → 293 rps). Klien yang requestnya jatuh ke app3 menunggu lama, dan app3 menumpuk antrean sendiri, sehingga seluruh sistem melambat karena satu bagian.

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya (satu instance mati)
Setiap perintah di bawah menjalankan beban 12 detik dan mematikan `app2` secara paksa pada detik ke-3. Jalankan satu per satu (`docker compose down` di antaranya agar `app2` hidup lagi):
```bash
# a. health check aktif, tanpa retry
docker compose down && docker compose up -d --wait
(sleep 3; docker compose kill app2) & docker compose run --rm --no-deps alat beban.py --durasi 12

# b. health check aktif, retry 2 kali ke server lain
docker compose down && RETRY=2 docker compose up -d --wait
(sleep 3; docker compose kill app2) & docker compose run --rm --no-deps alat beban.py --durasi 12

# c. tanpa health check
docker compose down && CEK=no-check docker compose up -d --wait
(sleep 3; docker compose kill app2) & docker compose run --rm --no-deps alat beban.py --durasi 12

# d. tanpa health check, retry 2
docker compose down && CEK=no-check RETRY=2 docker compose up -d --wait
(sleep 3; docker compose kill app2) & docker compose run --rm --no-deps alat beban.py --durasi 12
```
(PowerShell tidak punya `( ... ) &`. Jalankan `beban.py` di satu jendela, lalu `docker compose kill app2` di jendela lain sekitar 3 detik kemudian.)

| Skenario | Error per detik | Total error | rps | p99 |
|---|---|---|---|---|
| a. Cek aktif, tanpa retry | | | | |
| b. Cek aktif, retry 2 | | | | |
| c. Tanpa cek | | | | |
| d. Tanpa cek, retry 2 | | | | |

Terakhir, lihat server yang **hidup kembali**: matikan `app2`, jalankan beban, lalu `docker compose start app2` di tengahnya. Berapa detik sampai `app2` menerima request lagi?

<details><summary>Hasil uji penulis</summary>

| Skenario | Error per detik (detik 0–11) | Total error | rps | p99 |
|---|---|---|---|---|
| a. Cek aktif, tanpa retry | 0 0 64 30 29 24 5 0 0 0 0 0 | 152 | 634 | 50 ms |
| b. Cek aktif, retry 2 | 0 0 11 0 0 0 0 0 0 0 0 0 | 11 | 653 | 1.023 ms |
| c. Tanpa cek | 0 0 52 29 26 21 20 24 30 30 30 30 | 292 | 184 | 650 ms |
| d. Tanpa cek, retry 2 | 0 0 11 0 0 0 0 0 0 0 0 0 | 11 | 185 | 1.026 ms |

- **a:** error hanya selama jendela deteksi (±4 detik), lalu berhenti.
- **b:** retry menutupi hampir semua error, tetapi request yang terkena menunggu batas waktu koneksi 1 detik dulu, terlihat di p99.
- **c:** error tidak pernah berhenti, dan throughput turun lebih dari 3× karena klien terus tertahan di server mati.
- **d:** error tertutup, tetapi **sepertiga request selamanya** membayar 1 detik tambahan (p95 juga ±1 detik). Retry tanpa health check menyembunyikan masalah dan membuatnya permanen.
- **Hidup kembali:** `app2` menerima request lagi sekitar 2–3 detik setelah dinyalakan (`rise 2`).

</details>

### Langkah 5: Refleksi
- Di skenario b dan d, jumlah error sama kecilnya. Mengapa b jauh lebih baik?
- Kalau `fall` diubah dari 2 menjadi 10, apa yang terjadi pada skenario a? Kalau diubah menjadi 1?
- Load balancer di lab hanya satu. Gambar cara membuatnya redundan, lalu sebut apa yang terjadi pada koneksi yang sedang berjalan saat load balancer utama mati.

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** tambahkan `option httpchk` yang memeriksa endpoint `/health` yang sengaja lambat (misalnya 1,5 detik) dan atur `timeout check 1s`. Apa yang terjadi pada status server di halaman statistik? Lalu coba `balance uri` dan amati apakah URL yang sama selalu ke server yang sama.

## 8. 🧠 Cara Mengingat

- **Analogi:** petugas pengatur antrean di supermarket. Ia mengarahkan pembeli ke kasir yang sepi (least-connections), mengecek kasir setiap beberapa saat (health check), dan menutup jalur ke kasir yang rusak (fall). Kalau petugasnya sakit, harus ada petugas cadangan (redundansi).
- **Mnemonik:** **A-C-T** → **A**lgoritma (siapa dapat request), **C**ek kesehatan (siapa boleh dapat), **T**idak tunggal (load balancer sendiri redundan).
- **Gambar mental:** satu kotak LB, tiga kotak app, satu di antaranya bertanda silang, dan panah `/health` bertanda "fall 2".
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Beda load balancer L4 dan L7? | L4 melihat IP/port dan memutuskan per koneksi; L7 melihat HTTP (URL, header) dan memutuskan per request |
| Kelemahan round-robin? | Tidak peduli server lambat atau request berat; satu server lambat merusak p99 |
| Mengapa least-connections menolong server lambat? | Server lambat menahan koneksi lebih lama, jadi mendapat request baru lebih sedikit |
| Berapa lama server mati dikeluarkan dengan interval 1 s dan fall 2? | Sekitar 2 detik ditambah batas waktu koneksi |
| Risiko retry tanpa health check? | Error tertutup, tetapi request ke server mati selalu membayar batas waktu; masalahnya tersembunyi |
| Apa itu connection draining? | Mengeluarkan server dari giliran dan menunggu request berjalan selesai sebelum mematikannya |
| Apa itu TLS termination? | TLS diakhiri di load balancer; sertifikat dipasang di sana |
| Bagaimana membuat load balancer redundan? | Active-passive dengan IP virtual, beberapa LB di balik DNS/anycast, atau LB terkelola |

## 9. ✅ Key Takeaways

1. Load balancer membagi request ke beberapa server dan menjauhkan request dari server yang tidak sehat.
2. L4 cepat dan memutuskan per koneksi; L7 paham HTTP dan memutuskan per request. Sistem besar memakai keduanya.
3. Round-robin membagi jumlah request, bukan beban. Least-connections lebih tahan terhadap server lambat.
4. Tanpa health check, server mati terus menerima request. Dengan health check, error terbatas pada jendela deteksi.
5. Retry di load balancer menutup jendela itu untuk request yang aman diulang, tetapi menambah latency bagi request yang terkena.
6. Load balancer sendiri harus redundan, dan deploy harus memakai connection draining.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Kamu perlu mengirim `/api/*` ke service A dan `/gambar/*` ke service B. Load balancer jenis apa yang dibutuhkan?
   a) L4 · b) L7 · c) DNS round-robin · d) Tidak bisa
2. Tiga server, satu di antaranya dua kali lebih lambat. Algoritma mana yang paling mengurangi dampaknya tanpa konfigurasi manual?
   a) Round-robin · b) IP hash · c) Least-connections · d) Random
3. Health check setiap 2 detik dengan `fall 3`. Kira-kira berapa lama server mati masih menerima request?
   a) 0 detik · b) ±6 detik · c) ±2 detik · d) Selamanya
4. Mengapa retry di load balancer berbahaya untuk `POST /pembayaran` tanpa Idempotency-Key?
   a) Lambat · b) Pembayaran bisa terjadi dua kali kalau server pertama sudah memproses · c) Tidak didukung · d) Melanggar TLS
5. Mana cara yang **tidak** membuat load balancer redundan?
   a) Dua LB dengan IP virtual yang berpindah · b) LB terkelola cloud · c) Menambah server aplikasi · d) Beberapa LB di belakang anycast

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Gambar arsitektur untuk toko dengan 3 server aplikasi dan 2 load balancer. Tandai di mana TLS diakhiri, di mana health check terjadi, dan apa yang terjadi saat masing-masing komponen mati |
| ⭐⭐ Coding / Lab | Ubah endpoint `/health` di `app.py` agar mengembalikan `503` kalau berkas `/tmp/rawat` ada. Pakai itu untuk melakukan "connection draining" manual: buat berkas di `app2`, tunggu, lalu matikan `app2` saat beban berjalan. Berapa error yang terjadi dibanding `docker compose kill`? |
| ⭐⭐⭐ Desain | Rancang load balancing untuk layanan chat dengan koneksi WebSocket panjang (rata-rata 30 menit) dan 50.000 koneksi bersamaan di 10 server. Algoritma apa yang kamu pilih, dan bagaimana menangani deploy tanpa memutus semua pengguna sekaligus? |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar LB dengan tiga server, lalu gambar garis waktu "server mati → health check gagal → dikeluarkan → hidup lagi → dimasukkan kembali" dengan angka interval, fall, dan rise.

**Debat A vs B:** *Pilihan A:* health check yang juga memeriksa koneksi database. *Pilihan B:* health check yang hanya memeriksa proses aplikasi. Untuk aplikasi yang semua halamannya butuh database, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-c · 3-b (2 × 3 = 6 detik, ditambah batas waktu) · 4-b · 5-c.

**Latihan ⭐⭐⭐ (kerangka kunci):** least-connections atau hash berbasis pengguna; untuk koneksi panjang, jumlah koneksi aktif adalah ukuran beban yang baik. Deploy bertahap: keluarkan satu server dari giliran (koneksi baru ke server lain), minta klien di server itu menyambung ulang secara bertahap dengan jeda acak (agar tidak menyerbu server lain bersamaan), tunggu hingga koneksi habis atau batas waktu, baru matikan. Sebut juga kapasitas cadangan: 9 server harus sanggup menampung koneksi dari server ke-10.

**Debat A vs B (analisis ringkas):** A terdengar jujur, tetapi saat database lambat sebentar, **semua** server gagal health check bersamaan dan dikeluarkan, sehingga load balancer tidak punya backend sama sekali, dan semua request gagal walaupun beberapa halaman (atau halaman error yang ramah) masih bisa dilayani. B tidak mendeteksi server yang koneksi databasenya rusak sendirian. Jalan tengah yang umum: health check untuk load balancer memeriksa proses dan dependensi lokal saja, sementara masalah database ditangani dengan timeout, circuit breaker (I08), dan alert. Jawaban yang menyebut "semua server keluar bersamaan" bernilai lebih tinggi.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Memilih algoritma dengan alasan pola beban | |
| Menyebut jendela deteksi health check dengan angka | |
| Menyebut retry dan syarat idempotency | |
| Menyebut redundansi load balancer dan draining | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Apa beda load balancer L4 dan L7? Kapan memakai masing-masing? | Lapisan, unit keputusan, kemampuan routing; kombinasi L4 di depan L7 | Tidak tahu perbedaannya |
| 2 | Algoritma load balancing apa yang kamu pilih, dan mengapa? | Bergantung keseragaman server dan request; least-connections atau P2C untuk beban tak seragam; hash untuk lokalitas | "Round-robin karena paling adil" |
| 3 | Bagaimana load balancer tahu server mati? | Health check aktif/pasif, interval, fall/rise, jendela deteksi; apa yang diperiksa endpoint | "Load balancer otomatis tahu" |
| 4 | Bagaimana deploy tanpa error dengan load balancer? | Connection draining, rolling deploy, readiness, kapasitas cadangan | Matikan server langsung |
| 5 | Bukankah load balancer jadi single point of failure? | Ya, kecuali redundan: active-passive + VIP, anycast/DNS, LB terkelola | Tidak menyadarinya |

**Pertanyaan lanjutan ("bagaimana kalau…"):** trafik 100×? Satu server terus keluar-masuk (flapping)? Load balancer di dua region?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**B09: Scalability: Vertical vs Horizontal**), kita mengukur seberapa jauh menambah server benar-benar menambah kapasitas, dan menghitung availability gabungan komponen seperti load balancer dan server. Konsep dari bab ini akan kembali di I03 (consistent hashing), I06 (API gateway), I08 (retry, timeout, circuit breaker), I12 (health check di Kubernetes), dan A08 (load balancing antar-region).

- Bacaan primer: [dokumentasi HAProxy 3.0](https://docs.haproxy.org/) (cari kata kunci `balance`, `option httpchk`, `retries`, dan `option redispatch` di Configuration Manual).
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian "Load balancer" (active-passive, active-active, L4 vs L7) dan "Reverse proxy (web server)"
  → *system-design* (karanpratapsingh): bab "Load Balancing" (algoritma, redundansi) dan "Proxy"
  → *system-design-101* (ByteByteGo): kategori tentang load balancer dan reverse proxy
  Sumber-sumber ini membahas definisi dan daftar algoritma. Bab ini mengukur apa yang terjadi saat server lambat atau mati, dan menunjukkan bahwa retry tanpa health check menyembunyikan masalah. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (petugas antrean supermarket). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (GitHub 2016/2018, Cloudflare 2020). (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Kotak Keamanan: TLS termination, halaman statistik. (BL-09)
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
