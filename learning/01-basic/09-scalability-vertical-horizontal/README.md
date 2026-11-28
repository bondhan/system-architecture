# B09 — Scalability: Vertical vs Horizontal

> **Level:** Basic · **Estimasi:** ±5 jam · **Prasyarat:** [B01](../01-cara-berpikir-system-design/README.gaya-hibrida.md), [B03](../03-client-server-stateless-stateful/README.md), [B08](../08-load-balancer-reverse-proxy/README.md)
> **Status:** 🟠 DRAF. Lab sudah dijalankan penulis di container Linux (Docker 29.9, 4 CPU) pada 28-11-2026, tetapi belum diuji di mesin bersih 8 GB dan belum melewati pilot pembaca (BL-21).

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

Ada dua cara menambah kapasitas: membeli mesin yang lebih besar, atau menambah mesin. Keduanya punya batas, dan batas yang paling sering terlupakan adalah komponen bersama yang tidak ikut bertambah. Bab ini juga membahas sisi lain dari "banyak komponen": availability gabungan.

Setelah bab ini, kita bisa:
1. **Membedakan** vertical scaling dan horizontal scaling beserta batas masing-masing.
2. **Menjelaskan** mengapa throughput berhenti naik walaupun server terus ditambah (bottleneck bersama, hukum Amdahl versi sederhana).
3. **Menghitung** availability dalam "nines", serta availability komponen seri dan paralel.
4. **Mengukur** throughput sebelum dan sesudah scale out dan scale up, lalu menemukan bottleneck yang baru.

## 2. 🤔 Pemanasan: Tebak Dulu

Toko Bu Sari berjalan di satu server yang sanggup melayani **37 request per detik**. Setiap request juga memanggil layanan stok gudang yang hanya bisa melayani satu request pada satu waktu, masing-masing 8 ms. Tim menambah server aplikasi dari 1 menjadi 6.

Tulis jawabanmu sebelum lanjut:
1. Berapa throughput dengan 6 server: sekitar 220 rps (6 × 37), atau angka lain? Mengapa?
2. Alternatifnya, satu server diberi CPU dua kali lebih banyak. Apakah throughput-nya dua kali lipat?
3. Sistem terdiri atas load balancer (99,9%), aplikasi (99,9%), dan database (99,95%), semuanya harus hidup. Berapa availability gabungannya?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **Sekitar 113 rps, bukan 220.** Gudang hanya sanggup 1 / 0,008 = 125 request per detik (rumus `1 / S` dari B01), berapa pun jumlah server aplikasinya. Di lab, throughput naik dari 37 ke 74 ke 113, lalu berhenti. Bottleneck pindah dari aplikasi ke gudang.
2. **Tidak.** Di lab, 1 CPU memberi 78 rps, dan 2 CPU hanya 85 rps. Kode Python di lab menjalankan pekerjaan CPU di satu inti per proses, jadi inti kedua hampir tidak terpakai. Vertical scaling dibatasi juga oleh kemampuan software memakai perangkat kerasnya.
3. 0,999 × 0,999 × 0,9995 ≈ **99,75%**, atau sekitar 22 jam downtime per tahun. Availability komponen seri selalu **lebih rendah** daripada komponen terlemahnya (bagian 3.2).

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Antrean di Kasir

Kembali ke analogi kasir dari B01. Antrean panjang bisa diatasi dengan dua cara: melatih kasir agar lebih cepat atau memberinya mesin yang lebih canggih (vertical), atau membuka kasir tambahan (horizontal). Tetapi kalau semua kasir harus menelepon gudang yang sama untuk mengecek stok setiap barang, dan gudang hanya punya satu petugas, menambah kasir sebanyak apa pun tidak akan membuat antrean di gudang hilang.

> **Scalability** adalah kemampuan sistem menangani beban lebih besar dengan menambah sumber daya. **Vertical scaling** (*scale up*) berarti membuat satu mesin lebih besar: CPU, memori, disk lebih cepat. **Horizontal scaling** (*scale out*) berarti menambah mesin dan membagi beban di antaranya.

### 3.2 Konsep Inti

#### Vertical dan Horizontal

| | Vertical (scale up) | Horizontal (scale out) |
|---|---|---|
| Caranya | Mesin lebih besar | Mesin lebih banyak + load balancer (B08) |
| Syarat | Software bisa memakai banyak inti dan memori | Server stateless (B03), atau data yang bisa dibagi (I02) |
| Batas | Ukuran mesin terbesar yang dijual; harga naik lebih cepat dari kapasitas di ujung atas; software yang tidak paralel | Komponen bersama (database, gudang, kunci); biaya koordinasi |
| Saat mesin mati | Semua layanan mati | Sebagian kapasitas hilang, sisanya tetap jalan |
| Kerumitan | Rendah: satu mesin, tanpa jaringan antar-instance | Lebih tinggi: load balancer, deploy ke banyak mesin, state di luar |

Keduanya tidak saling meniadakan. Pola yang umum: server aplikasi di-scale out karena stateless, sedangkan database di-scale up selama mungkin karena membaginya mahal.

#### Bottleneck Bersama dan Hukum Amdahl (Versi Sederhana)

Kalau setiap request harus melewati komponen bersama berkapasitas **C**, throughput sistem tidak bisa melewati **C**, berapa pun jumlah server di depannya:

```
throughput ≈ min( jumlah_instance × kapasitas_per_instance , kapasitas_komponen_bersama )
```

```mermaid
flowchart LR
    LB[LB] --> A1[app] & A2[app] & A3[app] & A4[app]
    A1 & A2 & A3 & A4 --> G["gudang<br/>1 jalur, 8 ms<br/>maks 125 rps"]
```

Gagasan yang sama untuk satu pekerjaan dikenal sebagai **hukum Amdahl**: kalau bagian **p** dari pekerjaan bisa dibagi ke **n** pekerja dan sisanya harus dikerjakan satu per satu, percepatan maksimumnya:

```
percepatan = 1 / ((1 − p) + p / n)
```

Dengan p = 0,9 (90% bisa paralel), percepatan dengan n tak terhingga hanya **10×**. Bagian yang tidak bisa dibagi, sekecil apa pun, menentukan batas atasnya.

#### Availability dan "Nines"

| Availability | Downtime per tahun (kira-kira) | Downtime per bulan |
|---|---|---|
| 99% ("dua nines") | 3,65 hari | 7,3 jam |
| 99,9% ("tiga nines") | 8,8 jam | 44 menit |
| 99,95% | 4,4 jam | 22 menit |
| 99,99% ("empat nines") | 53 menit | 4,4 menit |
| 99,999% ("lima nines") | 5 menit | 26 detik |

**Seri** (semua komponen harus hidup, misalnya LB → aplikasi → database):

```
A_seri = A1 × A2 × … × An
```

**Paralel** (cukup satu yang hidup, misalnya dua server aplikasi di belakang LB, dengan failover yang bekerja):

```
A_paralel = 1 − (1 − A1) × (1 − A2) × … × (1 − An)
```

Dua server masing-masing 99% secara paralel memberi 1 − 0,01 × 0,01 = **99,99%**. Rumus paralel ini mengandaikan kegagalan kedua server **tidak saling terkait** dan pengalihan ke server yang hidup selalu berhasil. Di dunia nyata, kedua server sering berbagi listrik, jaringan, versi software, atau bug yang sama, sehingga hasilnya lebih rendah. Gunakan rumus ini sebagai batas atas, lalu tanyakan "apa yang mereka bagi bersama?".

#### Active-Passive dan Active-Active

- **Active-passive:** satu komponen melayani, satu lagi siaga dan mengambil alih saat yang aktif mati. Sederhana, tetapi kapasitas cadangan menganggur, dan pengalihannya butuh waktu.
- **Active-active:** semua komponen melayani bersamaan. Kapasitas terpakai penuh, tetapi saat satu mati, sisanya harus sanggup menanggung bebannya. Dengan tiga server yang masing-masing terpakai 80%, kehilangan satu server berarti dua sisanya harus bekerja 120%, dan itu tidak mungkin.

Kita bahas lebih dalam untuk skala region di A08.

### 3.3 Variasi dan Tradeoff

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **Scale up dulu** | Tanpa perubahan arsitektur; cepat | Batas atas keras; satu titik gagal; harga mahal di ujung atas | Database, beban yang tumbuh perlahan, tim kecil |
| **Scale out server stateless** | Hampir linear sampai bottleneck bersama; tahan satu server mati | Butuh LB, state di luar, deploy ke banyak mesin | Server aplikasi web |
| **Scale out komponen bersama** (replika baca I01, sharding I02) | Mengangkat plafon throughput | Rumit: konsistensi, routing data, migrasi | Saat database terbukti menjadi plafon |
| **Kurangi kerja per request** (cache B07, index B05, kode lebih efisien) | Sering paling murah | Butuh pengukuran dan waktu engineer | Selalu dicoba sebelum menambah mesin |
| **Kapasitas cadangan N+1** | Tahan satu komponen mati tanpa kelebihan beban | Biaya mesin menganggur | Layanan penting |

### 3.4 Angka yang Perlu Diingat

*Hasil satu mesin lab (4 CPU). Lihat bagian 7 untuk rinciannya.*

| Besaran | Nilai | Asal |
|---|---|---|
| Throughput 1 → 2 → 4 → 6 instance (gudang 8 ms) | 37 → 74 → 113 → 113 rps | Lab: plafon gudang ±125 rps |
| Sama, gudang dipercepat jadi 2 ms | 6 instance: 225 rps | Lab |
| 1 instance, 1 CPU vs 2 CPU | 78 vs 85 rps | Lab: satu proses Python memakai satu inti untuk kerja CPU |
| Tiga komponen seri 99,9% / 99,9% / 99,95% | ±99,75% (±22 jam/tahun) | Rumus |
| Dua komponen paralel 99% | 99,99% (±53 menit/tahun), jika kegagalan independen | Rumus |

> 🔎 **Naik Level (opsional):** hukum Amdahl menganggap bagian paralel tidak punya biaya tambahan. Pada sistem sungguhan, menambah pekerja juga menambah biaya koordinasi (kunci, sinkronisasi), sehingga throughput bisa **turun** setelah titik tertentu. Cari istilah "Universal Scalability Law" (Neil Gunther) dan pikirkan: dalam situasi apa menambah server justru membuat sistem lebih lambat?

## 4. 🏭 Contoh Penerapan Nyata

**Stack Overflow dan sedikit mesin besar (2016).** Pada 2016, Stack Overflow, salah satu situs dengan trafik terbesar untuk programmer, melayani seluruh jaringan situs Stack Exchange dengan **4 server Microsoft SQL Server** dan **11 server web IIS**, ditambah beberapa server untuk Redis, pencarian (Elasticsearch), dan mesin tag. Server SQL untuk klaster Stack Exchange masing-masing memakai **768 GB RAM**. Mereka lebih memilih sedikit mesin yang sangat kuat dan kode yang efisien daripada banyak mesin kecil, dan menuliskan bahwa mereka mengukur dan mengoptimalkan performa secara terus-menerus.
Pelajaran untuk kita: vertical scaling, ditambah kerja per request yang kecil, bisa membawa sistem sangat jauh sebelum database perlu dipecah. Lapisan web tetap di-scale out karena stateless, sementara database di-scale up.
Sumber: Nick Craver, ["Stack Overflow: The Architecture - 2016 Edition"](https://nickcraver.com/blog/2016/02/17/stack-overflow-the-architecture-2016-edition/), 17 Februari 2016, dan ["Stack Overflow: The Hardware - 2016 Edition"](https://nickcraver.com/blog/2016/03/29/stack-overflow-the-hardware-2016-edition/), 29 Maret 2016. Angka ini berlaku pada 2016 dan bukan gambaran arsitektur mereka saat ini.

**Flash sale toko Bu Sari (fiktif, dihitung).** Puncak flash sale diperkirakan 600 rps. Dengan instance 37 rps dan cadangan N+1, butuh ⌈600 / 37⌉ + 1 = 18 instance. Tetapi kalau setiap request menulis ke satu database utama berkapasitas 400 tulis per detik, 18 instance tidak akan pernah melewati 400 rps. Sebelum menyewa 18 server, tim harus mengurangi tulis per request (antrean, B11) atau memecah tulisnya (I02).

☁️ **Di cloud:** vertical scaling berarti mengganti tipe instance (misalnya ukuran mesin virtual yang lebih besar); horizontal scaling biasanya otomatis lewat *autoscaling group* (AWS Auto Scaling, GCP Managed Instance Groups, Azure Virtual Machine Scale Sets) atau HPA di Kubernetes (I12). Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Temukan bottleneck dulu.** Ukur pemakaian CPU, memori, disk, dan koneksi di setiap komponen saat beban puncak. Komponen yang paling dekat 100% adalah yang menentukan.
- **Setelah scale out, cari bottleneck berikutnya.** Ia hampir selalu ada di komponen bersama: database, cache tunggal, layanan pihak ketiga, atau kunci di kode.
- **Pastikan software bisa memakai mesin yang lebih besar** sebelum scale up: jumlah worker/proses, ukuran pool koneksi, batas memori runtime.
- **Rencanakan N+1** (atau N+2 untuk yang sangat penting): kapasitas harus cukup walaupun satu instance mati atau sedang di-deploy.
- **Hitung availability seri sebelum menambah komponen.** Setiap komponen baru di jalur kritis menurunkan availability, kecuali ia redundan.
- **Tanyakan apa yang dibagi bersama** oleh komponen "redundan": listrik, rak, zona, versi software, konfigurasi, dan orang yang menekan tombol deploy.
- 🔐 **Kotak Keamanan:** autoscaling yang tidak dibatasi bisa dimanfaatkan penyerang. Lonjakan trafik palsu membuat sistem menambah mesin terus dan tagihan cloud membengkak (*economic denial of service*). Pasang batas maksimum jumlah instance, alarm biaya, dan pembatasan laju di depan (I09).

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Tambah server, kapasitas bertambah linear" | Hanya sampai komponen bersama penuh. Di lab, throughput berhenti di 113 rps setelah 4 instance |
| "Mesin dua kali lebih besar berarti dua kali lebih cepat" | Hanya kalau software bisa memakai sumber daya tambahan. Di lab, 2 CPU memberi +9% |
| "Horizontal scaling selalu lebih baik" | Ia menambah kerumitan. Untuk database dan tim kecil, scale up sering pilihan pertama yang tepat |
| "Dua server berarti availability dua kali lebih baik" | Rumus paralel mengandaikan kegagalan independen. Bug, konfigurasi, dan jaringan bersama membuat keduanya mati bersamaan |
| "Menambah komponen membuat sistem lebih andal" | Komponen di jalur seri menurunkan availability. Hanya redundansi yang menaikkannya |
| "Scalability = performa" | Performa adalah kecepatan satu request. Scalability adalah seberapa baik sistem menanggung beban yang bertambah. Sistem bisa cepat tapi tidak skala, dan sebaliknya |

## 7. 🛠️ Hands-on (Python + Nginx + Docker)

**Skenario:** aplikasi dengan kerja CPU 10 ms per request di belakang Nginx (least-connections). Setiap request juga memanggil "gudang", layanan bersama yang hanya melayani satu request pada satu waktu (8 ms). Kita menambah instance (horizontal), memperbesar CPU satu instance (vertical), lalu memindahkan bottleneck.
**Prasyarat:** Docker Desktop dengan paling tidak 4 CPU dialokasikan (lihat Settings → Resources). Lab memakai sekitar 600 MB RAM pada 6 instance.
**Struktur:** [lab/](lab/) berisi `app.py` (instance), `gudang.py` (layanan bersama), `nginx.conf`, `beban.py` (load test, 3 putaran), `ketersediaan.py` (kalkulator availability), dan `smoke_test.py`.

> 🔐 Port hanya diterbitkan ke `127.0.0.1`.
> 📊 **Cara membaca hasil:** angka bergantung pada jumlah CPU mesinmu. Kalau mesinmu punya 2 CPU, plafon CPU akan tercapai lebih dulu daripada plafon gudang; catat itu sebagai bottleneck yang berbeda. Bandingkan bentuk kurvanya: naik, lalu mendatar.
> Setiap kali jumlah replika berubah, jalankan `docker compose restart lb`, karena Nginx hanya mencari daftar replika saat start.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Satu instance dibatasi 0,5 CPU dan bekerja 10 ms CPU per request. Gudang butuh 8 ms per request. Perkirakan throughput untuk 1, 2, 4, dan 6 instance, dan untuk 1 instance dengan 1 dan 2 CPU. Di jumlah instance berapa kurvanya mendatar?

### Langkah 3: Amati
```bash
# horizontal: 1, 2, 4, 6 instance (0,5 CPU masing-masing)
docker compose up -d --scale app=1 --wait && docker compose restart lb
docker compose run --rm --no-deps alat beban.py --durasi 6
docker compose up -d --scale app=2 --wait && docker compose restart lb
docker compose run --rm --no-deps alat beban.py --durasi 6
docker compose up -d --scale app=4 --wait && docker compose restart lb
docker compose run --rm --no-deps alat beban.py --durasi 6
docker compose up -d --scale app=6 --wait && docker compose restart lb
docker compose run --rm --no-deps alat beban.py --durasi 6

# vertical: 1 instance dengan 1 dan 2 CPU
APP_CPUS=1 docker compose up -d --scale app=1 --wait && docker compose restart lb
docker compose run --rm --no-deps alat beban.py --durasi 6
APP_CPUS=2 docker compose up -d --scale app=1 --wait && docker compose restart lb
docker compose run --rm --no-deps alat beban.py --durasi 6
```

| Konfigurasi | rps | p50 | p99 |
|---|---|---|---|
| 1 instance × 0,5 CPU | | | |
| 2 instance × 0,5 CPU | | | |
| 4 instance × 0,5 CPU | | | |
| 6 instance × 0,5 CPU | | | |
| 1 instance × 1 CPU | | | |
| 1 instance × 2 CPU | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Konfigurasi | rps | p50 | p99 |
|---|---|---|---|
| 1 instance × 0,5 CPU | 37 | 1.042 ms | 1.382 ms |
| 2 instance × 0,5 CPU | 74 | 508 ms | 789 ms |
| 4 instance × 0,5 CPU | 113 | 346 ms | 495 ms |
| 6 instance × 0,5 CPU | 113 | 347 ms | 430 ms |
| 1 instance × 1 CPU | 78 | 495 ms | 657 ms |
| 1 instance × 2 CPU | 85 | 468 ms | 547 ms |

- Dari 1 ke 2 instance, throughput naik hampir tepat dua kali. Dari 4 ke 6, tidak naik sama sekali: gudang (±125 rps teoretis, ±113 terukur) sudah penuh.
- Dari 1 ke 2 CPU, hanya naik ±9%. Satu proses Python menjalankan kode CPU di satu inti (GIL). Untuk memakai inti kedua, aplikasi harus menjalankan beberapa proses, yang pada dasarnya horizontal scaling di dalam satu mesin.
- p50 yang tinggi (ratusan ms) berasal dari 40 klien yang mengantre di depan kapasitas yang terbatas, bukan dari waktu kerja (B01).

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
1. **Pindahkan bottleneck.** Percepat gudang 4 kali (dari 8 ms ke 2 ms) dengan tetap 6 instance:
   ```bash
   GUDANG_MS=2 docker compose up -d --scale app=6 --wait && docker compose restart lb
   docker compose run --rm --no-deps alat beban.py --durasi 6
   ```
   Apakah throughput naik 4 kali? Komponen mana yang sekarang menjadi plafon?
2. **Matikan komponen bersama.** Dengan 6 instance, jalankan `docker compose kill gudang`, lalu ukur. Berapa availability sistem saat gudang mati, walaupun 6 server aplikasi sehat?
3. **Hitung availability** konfigurasi lab dan beberapa variasinya:
   ```bash
   docker compose run --rm --no-deps alat ketersediaan.py seri 99.9 99.9 99.95
   docker compose run --rm --no-deps alat ketersediaan.py paralel 99 99
   docker compose run --rm --no-deps alat ketersediaan.py seri 99.9 99.9999 99.9
   ```
   Perintah ketiga memodelkan LB 99,9%, enam instance aplikasi paralel (gabungannya sangat tinggi), dan gudang tunggal 99,9%. Apa yang menentukan hasilnya?

<details><summary>Hasil uji penulis</summary>

1. Dengan gudang 2 ms, throughput naik dari 113 ke **225 rps**, bukan 4 kali. Plafon kini gabungan CPU mesin (6 × 0,5 CPU untuk aplikasi ditambah load balancer, gudang, dan pengukur yang berbagi 4 CPU) dan kapasitas aplikasi.
2. Saat gudang mati, **semua** request gagal (127 error dalam 4 detik, 0 berhasil). Enam server aplikasi yang sehat tidak membantu.
3. Hasilnya ±99,80%. Komponen tunggal (LB dan gudang) menentukan availability; enam instance aplikasi hampir tidak berpengaruh lagi.

</details>

### Langkah 5: Refleksi
- Dalam lab ini, apa satu-satunya cara menaikkan plafon 113 rps tanpa mempercepat gudang? (Petunjuk: apakah setiap request **harus** memanggil gudang? B07.)
- Mengapa vertical scaling database tetap populer walaupun horizontal scaling lebih "modern"?
- Kalau gudang dibuat dua (paralel) dengan availability 99,9% masing-masing, apa saja yang mungkin mereka bagi bersama sehingga rumus paralel terlalu optimistis?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** ubah `app.py` agar hanya memanggil gudang untuk 25% request (misalnya karena sisanya terlayani cache). Prediksi dulu plafon baru dengan rumus `kapasitas_gudang / 0,25`, lalu ukur dengan 6 instance. Apakah sesuai?

## 8. 🧠 Cara Mengingat

- **Analogi:** kasir dan gudang. Kasir lebih cepat (vertical) atau kasir lebih banyak (horizontal) hanya menolong sampai petugas gudang yang satu-satunya kewalahan.
- **Mnemonik:** "**Rantai sekuat mata rantai terlemah, tali tambang sekuat gabungannya.**" Seri: kalikan availability (makin rendah). Paralel: kalikan peluang gagal (makin tinggi), asalkan talinya tidak putus bersamaan.
- **Gambar mental:** grafik throughput terhadap jumlah instance yang naik lurus lalu mendatar di garis "kapasitas gudang".
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Beda vertical dan horizontal scaling? | Mesin lebih besar vs mesin lebih banyak |
| Batas utama horizontal scaling? | Komponen bersama yang tidak ikut diperbanyak (database, kunci, layanan tunggal) |
| Batas utama vertical scaling? | Ukuran mesin terbesar, harga, dan kemampuan software memakai sumber daya tambahan |
| Rumus throughput dengan komponen bersama? | min(instance × kapasitas per instance, kapasitas komponen bersama) |
| Hukum Amdahl? | Percepatan = 1 / ((1 − p) + p / n); bagian yang tidak bisa dibagi menentukan batas |
| Downtime per tahun untuk 99,9% dan 99,99%? | ±8,8 jam dan ±53 menit |
| Rumus availability seri dan paralel? | Seri: A1 × A2 × …; paralel: 1 − (1 − A1)(1 − A2)… |
| Asumsi tersembunyi rumus paralel? | Kegagalan saling independen dan failover selalu berhasil |
| Apa itu N+1? | Kapasitas cukup walaupun satu komponen mati |

## 9. ✅ Key Takeaways

1. Vertical scaling sederhana tetapi punya batas keras; horizontal scaling hampir linear sampai bertemu komponen bersama.
2. Throughput sistem tidak bisa melewati kapasitas komponen bersama yang dilewati setiap request.
3. Setelah scale out, bottleneck pindah. Ukur lagi untuk menemukan yang baru.
4. Software menentukan apakah mesin yang lebih besar benar-benar terpakai.
5. Komponen seri menurunkan availability; komponen paralel menaikkannya, hanya jika kegagalannya independen.
6. Rencanakan kapasitas N+1, dan kurangi kerja per request sebelum menambah mesin.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Setiap request memanggil database yang sanggup 500 query/detik. Satu instance aplikasi sanggup 100 rps. Berapa throughput maksimum dengan 10 instance?
   a) 1.000 rps · b) 500 rps · c) 100 rps · d) 600 rps
2. 95% pekerjaan bisa dibagi ke banyak pekerja. Berapa percepatan maksimum dengan pekerja tak terhingga?
   a) 95× · b) 20× · c) 5× · d) Tak terhingga
3. LB 99,95%, aplikasi (dua instance paralel, masing-masing 99%), database 99,9%. Availability gabungan kira-kira?
   a) 99,99% · b) 99,85% · c) 98% · d) 99,5%
4. Tiga server active-active masing-masing terpakai 75%. Satu mati. Apa yang terjadi?
   a) Tidak ada masalah · b) Dua sisanya harus bekerja ±112%, jadi kelebihan beban · c) Beban turun · d) Availability naik
5. Mana yang **paling** mungkin membuat dua server "redundan" mati bersamaan?
   a) Kartu jaringan berbeda · b) Konfigurasi baru yang salah di-deploy ke keduanya · c) Lokasi berbeda · d) Load balancer
   
### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Untuk arsitektur toko: DNS (99,99%), LB tunggal (99,9%), 3 server aplikasi paralel (99% masing-masing), Redis tunggal (99,9%), PostgreSQL tunggal (99,95%). Hitung availability gabungan, lalu tentukan satu komponen yang paling layak dibuat redundan dan hitung ulang |
| ⭐⭐ Coding / Lab | Ubah `app.py` agar menjalankan beberapa proses (misalnya dengan `multiprocessing` atau dengan menjalankan beberapa server pada port berbeda di satu container). Ukur lagi 1 instance × 2 CPU. Apakah sekarang mendekati 2 kali 1 CPU? |
| ⭐⭐⭐ Desain | Layanan pemesanan tiket konser diperkirakan menerima 5.000 rps saat penjualan dibuka, dan setiap pemesanan harus mengurangi stok kursi di satu tabel. Rancang strategi scaling: komponen mana yang di-scale out, mana yang di-scale up, dan bagaimana mengurangi tekanan pada tabel stok. Sebut bottleneck pertama dan kedua |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar kurva throughput terhadap jumlah instance dengan plafon komponen bersama. Di sebelahnya, tulis rumus seri dan paralel, lalu hitung availability LB 99,9% → 2 app paralel 99% → DB 99,9%.

**Debat A vs B:** *Pilihan A:* satu server database yang sangat besar (scale up) dengan replika siaga. *Pilihan B:* memecah database ke 4 server kecil (sharding, I02). Untuk toko dengan 5 juta pesanan per tahun dan tim lima orang, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-b (1 / 0,05 = 20) · 3-b (0,9995 × 0,9999 × 0,999 ≈ 99,84%) · 4-b (75% × 3 / 2 = 112,5%) · 5-b.

**Latihan ⭐ (kerangka):** 3 app paralel: 1 − 0,01³ ≈ 99,9999%. Seri: 0,9999 × 0,999 × 0,999999 × 0,999 × 0,9995 ≈ 99,74%. Komponen tunggal 99,9% (LB dan Redis) adalah yang terlemah; membuat LB redundan (dua LB paralel 99,9% ≈ 99,9999%) menaikkan gabungan ke sekitar 99,84%. Sebut juga bahwa Redis yang mati mungkin tidak mematikan sistem kalau aplikasi menganggapnya miss (B07).

**Debat A vs B (analisis ringkas):** 5 juta pesanan per tahun hanya sekitar 0,16 tulis per detik rata-rata; bahkan dengan puncak 100× pun, satu database yang dirawat baik masih sanggup. A jauh lebih sederhana untuk tim lima orang: transaksi lintas data tetap mudah, laporan tetap satu query. B menambah kerumitan besar (routing, transaksi lintas shard, migrasi) tanpa kebutuhan terukur. Contoh Stack Overflow menunjukkan seberapa jauh A bisa dibawa.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Menemukan komponen bersama sebagai plafon | |
| Menghitung availability dengan rumus yang tepat | |
| Menyebut asumsi independensi | |
| Memilih scale up/out dengan alasan terukur | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Vertical atau horizontal scaling? | Bergantung komponen: stateless di-scale out, database di-scale up dulu; sebut batas dan biaya masing-masing | Memilih satu untuk semua tanpa alasan |
| 2 | Kita menambah server tapi throughput tidak naik. Mengapa? | Bottleneck bersama: database, kunci, layanan tunggal, batas koneksi; cara mengukurnya | "Tambah lagi servernya" |
| 3 | Hitung availability arsitektur ini | Pisahkan seri dan paralel, kalikan dengan benar, sebut asumsi independensi | Menjumlahkan persentase |
| 4 | Apa arti 99,99% dalam menit per bulan? | Sekitar 4,4 menit per bulan, 53 menit per tahun | Tidak bisa mengonversi |
| 5 | Bagaimana merencanakan kapasitas untuk lonjakan? | Estimasi puncak (B10), kapasitas per instance terukur, N+1, plafon komponen bersama, autoscaling dengan batas | Hanya "pakai autoscaling" |

**Pertanyaan lanjutan ("bagaimana kalau…"):** beban 10×? Database utama mati (I01)? Anggaran server dipotong setengah?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**B10: Estimasi Kapasitas**), kita belajar menghitung angka beban seperti di bab ini dari awal: berapa request per detik, berapa GB data, dan berapa bandwidth, sebelum ada server sama sekali. Konsep dari bab ini akan kembali di I01 (replika untuk memperbesar kapasitas baca), I02 (sharding untuk memperbesar kapasitas tulis), I12 (autoscaling di Kubernetes), dan A08 (availability antar-region).

- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian "Performance vs scalability", "Availability vs consistency", dan "Availability in numbers" (seri dan paralel)
  → *system-design* (karanpratapsingh): bab "Scalability" dan "Availability"
  → *system-design-101* (ByteByteGo): panduan tentang scaling dan availability "nines"
  Sumber-sumber ini memuat tabel nines dan rumus yang sama. Bab ini menambahkan pengukuran plafon komponen bersama dan batas vertical scaling oleh software, serta peringatan tentang asumsi independensi. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (kasir dan gudang, rantai dan tali). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Stack Overflow 2016). (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Matematika availability: nines, seri, paralel, active-passive/active-active. (BL-31)
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
