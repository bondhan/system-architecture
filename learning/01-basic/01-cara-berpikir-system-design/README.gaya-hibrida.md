# B01 — Cara Berpikir System Design: Mulai dari Pertanyaan, Bukan dari Server

> **Level:** Basic · **Estimasi:** ±5 jam · **Prasyarat:** tidak ada (cukup dasar pemrograman, terminal, dan Docker terpasang)
> **Status:** 🟠 DRAF EKSPERIMEN GAYA BAHASA — isi teknis sama dengan [README.md](README.md). Lab belum diuji di mesin bersih, jadi hasil lab di bawah adalah **ekspektasi arah**, bukan hasil ukur.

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

Banyak orang belajar system design dengan menghafal nama komponen: load balancer, cache, message queue, microservices. Akibatnya, saat diberi soal, yang muncul pertama kali adalah gambar kotak-kotak. Pertanyaannya belum ada, tapi solusinya sudah digambar.

Bab ini mengajak kita membalik urutannya. Setelah selesai, kita bisa:
1. **Membedakan** requirement fungsional dan non-fungsional pada sebuah sistem, lengkap dengan contohnya.
2. **Menerapkan** kerangka 4 langkah *Tanya → Hitung → Gambar → Timbang* pada soal desain sederhana.
3. **Mengestimasi** kapasitas kasar dalam request per detik (rps) dari jumlah pengguna dan waktu layanan.
4. **Menjalankan** layanan di Docker, lalu **mengukur** latency dan throughput-nya.
5. **Menjelaskan** mengapa satu jalur kerja punya batas kapasitas yang bisa dihitung.

## 2. 🤔 Pemanasan: Tebak Dulu

Bu Sari punya warung sembako. Pesanan masuk lewat WhatsApp, rata-rata **100 per hari**. Anaknya membuatkan toko online. Lalu sebuah video viral, dan pesanan melonjak menjadi **10.000 per hari**. Seratus kali lipat.

Sebelum lanjut, tulis jawabanmu:
1. Bagian mana yang paling mungkin rusak lebih dulu: tampilan, server, database, atau pembayaran? Mengapa?
2. Tiga pertanyaan apa yang perlu dijawab sebelum membeli server yang lebih besar?
3. Bu Sari bilang, "Pokoknya tokonya harus cepat." Apakah itu requirement yang jelas?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **Tidak ada jawaban tunggal, dan itu intinya.** Yang rusak lebih dulu adalah *bottleneck*, yaitu bagian dengan kapasitas paling kecil dibanding beban. Tanpa data, kita hanya menebak. Karena itu kita **menghitung** dulu (bagian 3.2, langkah Hitung).
2. Contoh pertanyaan: seberapa sering pelanggan melihat produk dibanding memesan? Berapa lama satu request dilayani? Lonjakan terjadi sepanjang hari atau hanya jam tertentu? Apa yang tidak boleh hilang: pesanan, pembayaran?
3. **Belum.** "Cepat" harus berupa angka yang bisa diuji, misalnya "95% halaman produk tampil kurang dari 1 detik". Itu requirement **non-fungsional**.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Apa yang Rusak Tanpa Cara Berpikir Ini?

Bayangkan warung yang mendadak ramai seratus kali lipat. Kalau pemiliknya langsung membeli freezer besar dan merekrut lima karyawan, bisa jadi uangnya terbuang. Mungkin yang sebenarnya macet hanya **satu kasir** dan antrean di depannya.

Di dunia software, kesalahannya sama. Orang melompat ke solusi ("pakai microservices!", "beli server lebih besar!") sebelum tahu apa yang diminta, seberapa besar bebannya, dan di mana macetnya.

> **System design** adalah proses memilih susunan komponen, seperti server, database, cache, dan antrean, yang memenuhi kebutuhan dengan **biaya dan risiko yang bisa diterima**. Tidak ada desain terbaik. Yang ada hanya desain yang cocok untuk kondisi tertentu.

### 3.2 Konsep Inti

#### Requirement Fungsional dan Non-Fungsional

Sebuah sistem selalu dinilai dari dua sisi.

| Jenis | Pertanyaan yang dijawab | Contoh (toko online) |
|---|---|---|
| **Fungsional** | *Apa* yang dilakukan sistem? | Melihat daftar produk, membuat pesanan, membayar |
| **Non-fungsional** | *Seberapa baik* sistem melakukannya? | Halaman tampil kurang dari 1 detik (**latency**), tetap hidup saat satu server mati (**availability**), pesanan tidak hilang (**durability**), stok akurat (**consistency**), tahan lonjakan 100 kali lipat (**scalability**), biaya bulanan terbatas (**cost**) |

Singkatnya: requirement fungsional menentukan **fitur**, sedangkan requirement non-fungsional menentukan **bentuk arsitektur**. Dua toko online dengan fitur identik bisa punya desain yang sangat berbeda karena target non-fungsionalnya berbeda.

#### Kerangka 4 Langkah: Tanya → Hitung → Gambar → Timbang

```mermaid
flowchart LR
    T["1. TANYA<br/>requirement &amp; batasan"] --> H["2. HITUNG<br/>estimasi beban &amp; kapasitas"]
    H --> G["3. GAMBAR<br/>desain paling sederhana yang cukup"]
    G --> W["4. TIMBANG<br/>tradeoff &amp; titik gagal"]
    W -. "ada yang tak cocok?" .-> T
```

| Langkah | Yang dilakukan | Hasil |
|---|---|---|
| 1. **Tanya** | Klarifikasi fitur, pengguna, dan target non-fungsional dalam angka. Tulis asumsinya | Daftar requirement dan asumsi tertulis |
| 2. **Hitung** | Perkirakan request per detik, volume data, dan bandwidth (lihat 3.4) | Angka kasar untuk menentukan skala |
| 3. **Gambar** | Mulai dari versi paling sederhana. Tambah komponen hanya jika angka di langkah 2 menuntutnya | Diagram beserta alasan tiap komponen |
| 4. **Timbang** | Untuk setiap pilihan: apa yang didapat, apa yang dikorbankan, apa yang terjadi saat bagian itu gagal | Daftar tradeoff dan titik gagal |

Kerangka ini mirip dengan metode yang sering dipakai dalam wawancara system design (lihat "Bandingkan sumber" di bagian 12). Bedanya, di sini kita memakainya sebagai **kebiasaan berpikir**, bukan sekadar trik untuk satu sesi wawancara.

#### Kapasitas Satu Jalur Kerja

Bayangkan satu kasir yang butuh 30 detik untuk melayani satu pelanggan. Dalam semenit, ia hanya sanggup melayani 2 pelanggan. Kalau 5 pelanggan datang per menit, antrean akan terus memanjang.

Prinsip yang sama berlaku pada server. Satu *worker* (satu thread, satu proses) yang butuh waktu **S** detik per request hanya bisa melayani:

```
kapasitas maksimum = 1 / S   request per detik
```

Contohnya, S = 50 ms = 0,05 detik, maka 1 / 0,05 = **20 request per detik**. Request ke-21 dalam detik yang sama harus **mengantre**. Hasilnya? Latency naik. Rumus sederhana ini menjadi dasar hampir semua pembahasan scaling di bab-bab berikutnya.

### 3.3 Variasi dan Tradeoff: Mulai Sederhana atau Rancang Besar di Depan?

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **Mulai sederhana** (satu service dan satu database), skalakan saat angka menuntut | Murah, cepat dibangun, mudah dipahami dan di-debug | Perlu disiplin mengukur. Perubahan besar di kemudian hari butuh usaha | Produk baru, beban belum jelas, tim kecil |
| **Rancang skala besar sejak awal** | Siap menghadapi lonjakan besar | Mahal, kompleks, berisiko *over-engineering* | Beban besar sudah pasti dan terukur |

Aturan praktisnya: **desain sesederhana mungkin yang memenuhi angka di langkah Hitung, lalu tulis di mana desain itu akan patah pertama kali.**

### 3.4 Angka yang Perlu Diingat

*Angka di bawah adalah aritmetika, bukan data empiris. Faktor puncak adalah asumsi yang perlu kita sesuaikan dengan kasusnya.*

| Besaran | Nilai kasar | Cara menghitung |
|---|---|---|
| Detik dalam sehari | 86.400, dibulatkan jadi sekitar **10⁵** | Agar hitungan cepat |
| 1 juta request per hari | Sekitar **12 rps** rata-rata | 1.000.000 / 86.400 |
| Puncak dibanding rata-rata | Asumsikan **2× sampai 10×** | Sesuaikan dengan kasus; lonjakan promo bisa lebih besar |
| 1 juta baris × 1 KB | Sekitar **1 GB** | 10⁶ × 10³ byte |
| 1 worker dengan S = 50 ms | **20 rps** | 1 / 0,05 |

Rujukan lengkap akan ada di `CHEATSHEET.md` (belum dibuat; angka latensi menyusul sesuai BL-15).

> 🔎 **Naik Level (opsional):** Hubungan antara jumlah request yang sedang diproses, laju kedatangan, dan waktu layanan dikenal sebagai *Hukum Little* (L = λ × W). Coba terapkan pada hasil lab: jika ada 20 klien yang selalu menunggu dan satu worker melayani 20 request per detik, berapa kira-kira waktu tunggu per request? Cocokkan dengan p50 yang kamu ukur.

## 4. 🏭 Contoh Penerapan

> Sesuai keputusan BL-06, bab ini **tidak menyebut klaim arsitektur perusahaan nyata**. Contoh nyata dengan sumber primer baru muncul mulai B02. Tiga contoh di bawah adalah **skenario fiktif** untuk latihan menghitung.

**Contoh 1: Warung Bu Sari (fiktif).** Misalkan setiap pelanggan membuka sekitar 20 halaman atau aksi per pesanan (ini asumsi).
→ 10.000 pesanan × 20 = 200.000 request per hari
→ 200.000 / 86.400 ≈ **2,3 rps** rata-rata
→ Dengan puncak 10×: sekitar **23 rps**

Satu worker dengan kapasitas 20 rps tidak cukup untuk puncak ini. Tapi kita juga tidak butuh 100 server. Beberapa worker sudah memadai. Angka menyelamatkan kita dari membeli terlalu banyak, sekaligus terlalu sedikit.

**Contoh 2: Kafe dengan satu kasir (analogi).** Satu kasir butuh 30 detik per pelanggan, berarti kapasitasnya 2 pelanggan per menit. Jika 5 pelanggan datang per menit, antrean tumbuh tanpa batas. Solusinya menambah kasir (horizontal) atau mempercepat kasir (vertikal). Keduanya punya batas dan biaya, dibahas di B09.

**Contoh 3: Tiket konser (fiktif).** Fungsional: lihat acara, beli tiket. Yang sebenarnya menentukan desain justru dua requirement non-fungsional: *tidak boleh menjual tiket yang sama dua kali* (consistency) dan *tahan lonjakan saat penjualan dibuka* (scalability). Fitur "beli tiket" bukan bagian yang sulit.

## 5. 💡 Tips & Trik

- **Tulis asumsi sebagai angka**, lalu minta dikoreksi. Angka salah yang eksplisit lebih berguna daripada angka benar yang tidak pernah diucapkan.
- **Ubah kata sifat jadi angka.** "Cepat" menjadi "p95 kurang dari 1 detik". "Andal" menjadi "tersedia 99,9%". "Besar" menjadi "10 juta pengguna".
- **Mulai dari alur data**: siapa mengirim apa ke siapa. Komponen menyusul.
- **Tanya terus: "apa yang terjadi kalau ini mati?"** untuk setiap kotak di diagram.
- **Bulatkan secara agresif** saat menghitung (86.400 jadi 100.000). Tujuannya orde besaran, bukan ketelitian.
- 🔐 **Kotak Keamanan:** Lab menerbitkan port hanya ke `127.0.0.1`. Biasakan sejak awal untuk tidak membuka port lab ke jaringan umum dan tidak menaruh kredensial di repositori (pakai `.env.example`). Keamanan aplikasi (OWASP dasar) dibahas di B04.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "System design berarti menggambar banyak kotak canggih" | Nilainya ada pada **alasan** tiap kotak. Kotak tanpa alasan hanya menambah biaya |
| "Ada desain yang paling baik" | Yang ada hanya desain yang cocok untuk kondisi dan tradeoff tertentu |
| "Pasti butuh microservices, Kubernetes, atau Kafka" | Itu jawaban, bukan titik awal. Mulai dari angka dan kebutuhan non-fungsional |
| "Menghitung kapasitas itu berlebihan" | Hitungan lima menit sering mencegah salah beli berbulan-bulan |
| "Lebih banyak server pasti lebih cepat" | Tidak membantu jika bottleneck ada di tempat lain (misalnya database), dan tidak mempercepat satu request tunggal |
| "Requirement non-fungsional bisa dipikirkan nanti" | Justru yang paling memengaruhi arsitektur dan paling mahal diubah belakangan |

## 7. 🛠️ Hands-on (Python + Docker)

**Skenario:** menjalankan "toko online mini" di container, lalu membuktikan rumus `kapasitas = 1 / S` lewat pengukuran throughput dan latency.
**Prasyarat:** Docker Desktop (8 GB RAM cukup; lab memakai kurang dari 200 MB). **Tidak perlu memasang Python** di mesinmu karena semuanya berjalan di container.
**Struktur:** [lab/](lab/) berisi `docker-compose.yml`, `app.py` (layanan), `loadtest.py` (pengukur), dan `smoke_test.py`.

> 🔐 Port hanya diterbitkan ke `127.0.0.1`. Jangan diubah menjadi `0.0.0.0` atau dibuka ke internet.
> 📊 **Cara membaca hasil:** laptop itu "berisik" karena aplikasi lain ikut memakai CPU. Baca **tren dan rasio** (misalnya "sekitar 20 kali lebih lambat"), bukan angka mutlak. Skrip sudah melakukan pemanasan, mengulang 3 kali, dan melaporkan median beserta sebaran.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose run --rm --no-deps loadtest smoke_test.py     # harus mencetak: smoke test LULUS
```
Buka `http://localhost:8080/produk` di browser. Kamu akan melihat daftar produk dalam format JSON. Layanan ini punya satu "jalur kerja" (mode `single`) dan butuh `WORK_MS=50` ms per request.

### Langkah 2: Prediksi (tulis dulu!)
Dengan rumus di 3.2, berapa **kapasitas maksimum (rps)** layanan ini? Perkirakan juga latency-nya jika 1 klien mengirim request satu per satu. Lalu, apa yang terjadi pada throughput dan latency jika 20 klien mengirim bersamaan?

### Langkah 3: Amati
```bash
docker compose run --rm --no-deps loadtest loadtest.py --concurrency 1  --duration 8 --repeat 3
docker compose run --rm --no-deps loadtest loadtest.py --concurrency 20 --duration 8 --repeat 3
```
Isi tabel dengan baris **MEDIAN** dari keluaran:

| Skenario | rps | Latency p50 | p95 | p99 | Error |
|---|---|---|---|---|---|
| `single`, 1 klien | | | | | |
| `single`, 20 klien | | | | | |

Lalu ganti ke mode banyak jalur kerja dan ulangi dengan 20 klien:
```bash
MODE=threaded docker compose up -d --wait        # PowerShell: $env:MODE="threaded"; docker compose up -d --wait
docker compose run --rm --no-deps loadtest loadtest.py --concurrency 20 --duration 8 --repeat 3
```

| Skenario | rps | Latency p50 | p95 | p99 | Error |
|---|---|---|---|---|---|
| `threaded`, 20 klien | | | | | |

**Ekspektasi arah** *(belum diverifikasi di mesin bersih)*:
→ `single`, 1 klien: latency sekitar waktu layanan (±50 ms), throughput mendekati kapasitas teoretis
→ `single`, 20 klien: throughput **tidak naik** melewati batas kapasitas, sedangkan latency **naik jauh** karena antrean
→ `threaded`, 20 klien: throughput **jauh lebih tinggi** dan latency kembali dekat waktu layanan

### Langkah 4: 🔥 Rusakkan Sistemnya
1. **Perlambat pekerjaan.** Ubah waktu layanan menjadi 4 kali lebih lama, lalu ukur lagi (mode `single`, 20 klien):
   ```bash
   MODE=single WORK_MS=200 docker compose up -d --wait
   docker compose run --rm --no-deps loadtest loadtest.py --concurrency 20 --duration 8 --repeat 3
   ```
   Prediksi dulu: kapasitas dan latency berubah berapa kali lipat?
2. **Matikan layanan saat diuji.** Jalankan load test, lalu di terminal lain ketik `docker compose stop app`. Catat kolom **Error**. Apa yang dilihat pengguna sungguhan saat itu? (Penanganannya dibahas di B08 dan I08.)

### Langkah 5: Refleksi
- Apakah throughput mode `single` mendekati `1 / S`? Jika menyimpang, apa penyebab yang masuk akal (pengukuran, overhead jaringan container)?
- Latency p50 pada 20 klien kira-kira berapa kali waktu layanan? Hubungkan dengan antrean di depan kasir.
- Mode `threaded` menyelesaikan masalah di lab ini. Lalu apa yang **tidak** ia selesaikan jika bottleneck-nya ada di database yang hanya sanggup 20 query per detik?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** hitung berapa worker yang dibutuhkan Warung Bu Sari saat puncak 23 rps dengan margin keamanan 2×, lalu coba ubah lab untuk mendekati angka itu.

## 8. 🧠 Cara Mengingat

- **Analogi:** sistem itu warung. Requirement adalah apa yang dijual dan seberapa cepat harus dilayani. Estimasi adalah menghitung pelanggan per jam. Desain adalah jumlah kasir dan rak. Tradeoff adalah kenyataan bahwa kasir tambahan makin mahal.
- **Mnemonik:** **T-H-G-T** → **T**anya, **H**itung, **G**ambar, **T**imbang.
- **Gambar mental (bisa digambar ulang dalam 1 menit):** diagram 4 kotak di bagian 3.2, ditambah satu kotak "kasir" dengan panah antrean di depannya.
- **Flashcard** (format Q/A, siap diimpor ke Anki, lihat BL-24):

| Pertanyaan | Jawaban |
|---|---|
| Apa beda requirement fungsional dan non-fungsional? | Fungsional: *apa* yang dilakukan sistem. Non-fungsional: *seberapa baik* (latency, availability, dsb.) |
| Sebutkan 4 langkah kerangka berpikir | Tanya, Hitung, Gambar, Timbang |
| Rumus kapasitas satu worker? | 1 / S request per detik, dengan S = waktu layanan per request (detik) |
| Berapa rps dari 1 juta request per hari? | Sekitar 12 rps rata-rata (1.000.000 / 86.400) |
| Mengapa mulai dari desain sederhana? | Murah, cepat, mudah di-debug, dan bisa diskalakan saat angka menuntut |
| Mengapa "cepat" bukan requirement yang baik? | Tidak terukur. Ubah menjadi angka, misalnya "p95 kurang dari 1 detik" |
| Apa yang terjadi jika laju request melebihi kapasitas? | Antrean tumbuh, latency naik, lalu timeout atau error |

## 9. ✅ Key Takeaways

1. System design adalah memilih tradeoff di bawah batasan. Tidak ada solusi terbaik yang berlaku universal.
2. Requirement **fungsional** menentukan fitur, **non-fungsional** menentukan bentuk arsitektur.
3. Ubah kata sifat ("cepat", "andal") menjadi **angka yang bisa diuji**.
4. Kerangka **Tanya → Hitung → Gambar → Timbang** mencegah kita melompat ke solusi.
5. Kapasitas satu worker sekitar **1 / waktu layanan**. Di atas itu, antrean dan latency naik.
6. Mulai dari desain paling sederhana yang memenuhi angka, lalu catat di mana ia patah pertama.
7. Ukur, jangan percaya. Lab menghasilkan angka untuk membuktikan teori.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Mana yang merupakan requirement **non-fungsional**?
   a) Pengguna dapat mengganti kata sandi · b) Halaman login tampil kurang dari 500 ms pada p95 · c) Pengguna dapat melihat riwayat pesanan · d) Admin dapat menambah produk
2. Satu worker butuh 25 ms per request. Kapasitas maksimumnya?
   a) 25 rps · b) 40 rps · c) 400 rps · d) 2,5 rps
3. Sebuah layanan menerima 5 juta request per hari. Perkiraan rata-rata per detik?
   a) sekitar 6 · b) sekitar 60 · c) sekitar 600 · d) sekitar 6.000
4. Server terasa lambat. Langkah pertama yang paling tepat?
   a) Membeli server lebih besar · b) Mengukur untuk menemukan bottleneck · c) Memecah menjadi microservices · d) Menambah cache
5. Laju kedatangan request melebihi kapasitas. Apa yang terjadi?
   a) Latency tetap · b) Antrean dan latency tumbuh · c) Kapasitas naik otomatis · d) Request otomatis dipercepat

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Dari fitur toko online, tulis 4 requirement fungsional dan 4 non-fungsional (dalam angka) |
| ⭐⭐ Coding / Lab | Ubah `WORK_MS` menjadi 25 dan 100. Prediksi lalu ukur kapasitas tiap kondisi. Apakah sesuai `1 / S`? Catat penyimpangan dan penyebab yang masuk akal |
| ⭐⭐⭐ Desain | Rancang (dengan 4 langkah) layanan "antrean pendaftaran vaksin" untuk 50.000 pendaftar yang dibuka pukul 08.00. Tulis requirement, estimasi puncak, desain paling sederhana, dan titik patah pertamanya |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar desain toko online Bu Sari untuk puncak 23 rps: klien, jumlah worker, dan penyimpanan data. Tulis di sampingnya requirement non-fungsional dan estimasimu, lalu cocokkan dengan kunci di bawah.

**Debat A vs B:** *Pilihan A:* beli satu server dua kali lebih kuat. *Pilihan B:* jalankan dua server yang sama dan bagi beban. Untuk toko online yang beban puncaknya 1,2× kapasitas saat ini, mana yang kamu pilih? Tulis pilihanmu beserta 3 alasan, lalu bandingkan dengan analisis. *(Pembahasan lengkap vertikal vs horizontal ada di B09. Di sini kita melatih menalar dengan angka.)*

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-b (1 / 0,025 = 40 rps) · 3-b (5.000.000 / 86.400 ≈ 58, jadi sekitar 60) · 4-b · 5-b.

**Lab ⭐⭐:** kapasitas teoretis untuk WORK_MS=25 adalah 40 rps, dan untuk 100 adalah 10 rps. Penyimpangan kecil wajar karena overhead HTTP dan Docker serta mesin yang berisik. Jika penyimpangannya besar, periksa apakah mode `single`, apakah ada proses lain yang berat, dan apakah pemanasan berjalan.

**Whiteboard (contoh kunci):** klien → satu service dengan 2–3 worker (kapasitas sekitar 40–60 rps dengan S = 50 ms, jauh di atas puncak 23 rps) → satu database. Non-fungsional: p95 kurang dari 1 detik, pesanan tidak boleh hilang. Titik patah pertama: database atau worker jika beban naik 2× atau lebih. Ini bukan satu-satunya jawaban benar, jadi nilai alasannya.

**Debat A vs B (analisis ringkas):** untuk kelebihan beban hanya 1,2×, pilihan A paling sederhana (tanpa komponen baru), tetapi berhenti di batas perangkat keras dan server tunggal tetap menjadi *single point of failure*. Pilihan B memberi toleransi kegagalan sebagian, tetapi menuntut pembagi beban dan layanan yang tidak menyimpan state (B03, B08). Keduanya masuk akal. Yang dinilai adalah alasan dan angkanya.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Requirement non-fungsional berupa angka | |
| Estimasi menyertakan asumsi tertulis | |
| Desain dimulai sederhana dan tiap komponen beralasan | |
| Titik patah pertama disebutkan | |
| Tradeoff dinyatakan, bukan "ini yang terbaik" | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | "Rancang sistem X." Apa yang kamu lakukan pertama kali? | Klarifikasi requirement fungsional dan non-fungsional serta batasan. Tulis asumsi sebagai angka | Langsung menggambar komponen tanpa bertanya |
| 2 | Apa beda requirement fungsional dan non-fungsional? Beri contoh | Fitur versus kualitas terukur; contoh latency, availability, consistency | Menyebut "performa" tanpa angka |
| 3 | Bagaimana kamu memperkirakan beban sistem? | Pengguna aktif → aksi per pengguna → rps rata-rata → faktor puncak; asumsi dinyatakan | Hanya berkata "banyak", atau menghitung tanpa asumsi |
| 4 | Satu worker butuh 40 ms per request. Berapa kapasitasnya? | 1 / 0,04 = 25 rps | Salah satuan, atau tidak tahu rumus dasar |
| 5 | Mengapa tidak langsung memakai microservices? | Kompleksitas operasional. Mulai sederhana, pecah saat angka atau organisasi menuntut | Menolak atau menerima tanpa alasan terukur |

**Pertanyaan lanjutan ("bagaimana kalau…"):** beban naik 10×? Satu komponen mati? Anggaran dipotong setengah?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**B02: Jaringan & Perjalanan Sebuah Request**), kita mengikuti satu request dari browser sampai ke server. Konsep yang akan kembali: estimasi kapasitas (B10), scaling (B09), dan titik gagal (B08, I08).

- 🔍 **Bandingkan sumber** (BL-40). Ketiga sumber ini dipakai sebagai pembanding, bukan untuk disalin. Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian "How to approach a system design interview question" (use case dan asumsi, desain tingkat tinggi, komponen inti, skala)
  → *system-design* (karanpratapsingh): bab "What is system design?" dan kerangka studi kasusnya
  → *system-design-101* (ByteByteGo): panduan "How to Ace System Design Interviews"
  Ketiganya berorientasi wawancara, sedangkan bab ini menekankan kebiasaan berpikir dan membuktikan rumus kapasitas lewat pengukuran. Isi tautan belum diverifikasi penuh (BL-42), jadi periksa sendiri sebelum mengandalkannya.
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (warung, kasir, kafe). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Tidak ada klaim perusahaan nyata; semua contoh fiktif atau analogi. (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [ ] **Lab diuji di mesin bersih 8 GB. (BL-04) — BELUM.** Docker engine tidak berjalan saat bab ini ditulis.
- [ ] Pilot dengan 2–3 pembaca memakai [PILOT_FEEDBACK_FORM.md](../../PILOT_FEEDBACK_FORM.md). (BL-21)
- [ ] Hasil uji dimasukkan ke bagian 7 setelah diverifikasi.
