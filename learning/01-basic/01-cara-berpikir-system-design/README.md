# B01 — Cara Berpikir System Design

> **Level:** Basic · **Estimasi:** ±5 jam · **Prasyarat:** tidak ada (hanya dasar pemrograman, terminal, dan Docker terpasang)
> **Status:** 🟠 DRAF PILOT — lab belum diuji di mesin bersih (lihat daftar periksa penulis di akhir). Hasil lab di bawah adalah **ekspektasi arah**, bukan hasil ukur.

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
Setelah bab ini, kamu bisa:
1. **Membedakan** requirement fungsional dan non-fungsional pada sebuah sistem, dan memberi contoh masing-masing.
2. **Menerapkan** kerangka 4 langkah *Tanya → Hitung → Gambar → Timbang* pada soal desain sederhana.
3. **Mengestimasi** kapasitas kasar (request per detik) dari jumlah pengguna dan waktu layanan.
4. **Menjalankan** layanan dalam container Docker dan **mengukur** latency serta throughput-nya.
5. **Menjelaskan** mengapa satu server dengan satu jalur kerja punya batas kapasitas yang bisa dihitung.

## 2. 🤔 Pemanasan: Tebak Dulu
**Skenario.** Bu Sari punya warung sembako yang menerima pesanan lewat WhatsApp: rata-rata **100 pesanan per hari**. Anaknya membuatkan toko online. Suatu hari sebuah video viral, dan pesanan melonjak menjadi **10.000 per hari** (100× lipat).

Tulis jawabanmu sebelum lanjut:
1. Hal apa yang paling mungkin rusak lebih dulu: tampilan, server, database, atau pembayaran? Mengapa?
2. Sebelum membeli server yang lebih besar, tiga pertanyaan apa yang harus dijawab dulu?
3. Bu Sari berkata "pokoknya tokonya harus cepat". Apakah itu requirement yang cukup jelas?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **Tidak ada jawaban tunggal; itulah intinya.** Yang rusak pertama adalah *bottleneck*: bagian yang kapasitasnya paling kecil terhadap beban. Tanpa data, kita hanya menebak. Karena itu kita **menghitung** dulu (bagian 3.2, langkah Hitung), bukan langsung membeli apa pun.
2. Contoh pertanyaan: *Seberapa sering pelanggan melihat produk dibanding memesan? Berapa lama satu request dilayani? Apakah lonjakan itu terjadi sepanjang hari atau hanya jam tertentu? Apa yang tidak boleh hilang (pesanan? pembayaran?)*
3. **Belum.** "Cepat" harus berupa angka yang bisa diuji, misalnya "95% halaman produk tampil kurang dari 1 detik". Itu requirement **non-fungsional**.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: apa yang rusak tanpa cara berpikir ini?
Bayangkan warung yang tiba-tiba ramai seratus kali lipat. Kalau pemiliknya langsung membeli freezer besar atau menyewa lima karyawan, uangnya bisa terbuang: mungkin yang sebenarnya macet adalah **satu kasir** dan antrean di depannya.

Dalam software, kesalahannya sama: orang melompat ke solusi ("pakai microservices!", "beli server lebih besar!") sebelum tahu **apa yang diminta**, **seberapa besar bebannya**, dan **di mana macetnya**.

> **System design** adalah memilih susunan komponen (server, database, cache, antrean, dsb.) yang memenuhi kebutuhan dengan **biaya dan risiko yang bisa diterima**. Tidak ada desain "terbaik"; hanya desain yang cocok untuk kondisi tertentu.

### 3.2 Konsep inti

#### Requirement fungsional vs non-fungsional

| Jenis | Pertanyaan yang dijawab | Contoh (toko online) |
|---|---|---|
| **Fungsional** | *Apa* yang dilakukan sistem? | Melihat daftar produk, membuat pesanan, membayar |
| **Non-fungsional** | *Seberapa baik* sistem melakukannya? | Halaman tampil < 1 detik (**latency**), tetap hidup saat satu server mati (**availability**), pesanan tidak boleh hilang (**durability**), data stok akurat (**consistency**), tahan lonjakan 100× (**scalability**), biaya bulanan terbatas (**cost**) |

Requirement fungsional menentukan **fitur**. Requirement non-fungsional menentukan **bentuk arsitektur**. Dua toko online dengan fitur identik bisa punya desain sangat berbeda karena target non-fungsionalnya berbeda.

#### Kerangka 4 langkah: Tanya → Hitung → Gambar → Timbang

```mermaid
flowchart LR
    T["1. TANYA<br/>requirement &amp; batasan"] --> H["2. HITUNG<br/>estimasi beban &amp; kapasitas"]
    H --> G["3. GAMBAR<br/>desain paling sederhana yang cukup"]
    G --> W["4. TIMBANG<br/>tradeoff &amp; titik gagal"]
    W -. "ada yang tak cocok?" .-> T
```

| Langkah | Yang dilakukan | Hasil |
|---|---|---|
| 1. **Tanya** | Klarifikasi fitur, pengguna, target non-fungsional (dalam angka), apa yang di luar cakupan | Daftar requirement + asumsi tertulis |
| 2. **Hitung** | Perkirakan request per detik, data yang disimpan, bandwidth (lihat 3.4) | Angka kasar untuk menentukan skala |
| 3. **Gambar** | Mulai dari versi paling sederhana; tambah komponen hanya bila angka di langkah 2 menuntutnya | Diagram + alasan tiap komponen |
| 4. **Timbang** | Untuk tiap pilihan: apa yang didapat, apa yang dikorbankan, apa yang terjadi saat bagian ini gagal | Daftar tradeoff dan titik gagal |

Kerangka ini sengaja mirip dengan metode wawancara yang umum dipakai (lihat "Bandingkan sumber" di bagian 12), tetapi di bab ini ia berfungsi sebagai **kebiasaan berpikir**, bukan hanya trik wawancara.

#### Kapasitas satu jalur kerja

Satu *worker* (satu kasir, satu thread, satu proses) yang butuh waktu **S** detik per request hanya bisa melayani:

```
kapasitas maksimum = 1 / S   request per detik
```

Contoh: S = 50 ms = 0,05 detik → 1 / 0,05 = **20 request per detik** per worker. Request ke-21 dalam satu detik harus **antre**, dan antrean membuat latency naik. Rumus sederhana ini adalah dasar hampir semua pembahasan scaling di bab-bab berikutnya.

### 3.3 Variasi & tradeoff: mulai sederhana atau rancang besar di depan?

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **Mulai sederhana** (satu service + satu database), skalakan saat angka menuntut | Murah, cepat dibangun, mudah dipahami dan di-debug | Perlu disiplin mengukur; perubahan besar kelak butuh usaha | Produk baru, beban belum jelas, tim kecil |
| **Rancang skala besar sejak awal** | Siap lonjakan besar | Mahal, kompleks, banyak komponen yang mungkin tidak pernah dipakai (*over-engineering*) | Beban besar sudah pasti dan terukur (mis. migrasi sistem yang sudah ada) |

Aturan praktis bab ini: **desain sesederhana mungkin yang memenuhi angka di langkah Hitung, lalu tulis di mana ia akan patah pertama kali.**

### 3.4 Angka yang perlu diingat
*(Aritmetika, bukan data empiris. Aturan "puncak = N × rata-rata" adalah asumsi yang harus kamu sesuaikan dengan kasus.)*

| Besaran | Nilai kasar | Cara ingat |
|---|---|---|
| Detik dalam sehari | 86.400 ≈ **~10⁵** | Dibulatkan agar hitungan cepat |
| 1 juta request/hari | ≈ **12 request/detik** rata-rata | 1.000.000 / 86.400 |
| Puncak vs rata-rata | Asumsikan **2×–10×** rata-rata | Sesuaikan; lonjakan promo bisa lebih |
| 1 juta baris × 1 KB | ≈ **1 GB** | 10⁶ × 10³ byte |
| 1 worker, S = 50 ms | **20 request/detik** | 1 / 0,05 |

Rujukan lengkap akan ada di `CHEATSHEET.md` (belum dibuat; angka latensi menyusul sesuai BL-15).

> 🔎 **Naik Level (opsional):** Hubungan antara jumlah request yang sedang diproses, laju kedatangan, dan waktu layanan dikenal sebagai *Hukum Little* (L = λ × W). Coba terapkan pada hasil lab: bila ada 20 klien yang selalu menunggu dan satu worker melayani 20 request/detik, berapa kira-kira waktu tunggu per request? Cocokkan dengan p50 yang kamu ukur.

## 4. 🏭 Contoh Penerapan

> Sesuai keputusan BL-06, bab ini **tidak menyebut klaim arsitektur perusahaan nyata**. Contoh nyata bersumber primer mulai dari B02. Tiga contoh di bawah adalah **skenario fiktif** untuk latihan menghitung.

**Contoh 1 — Warung Bu Sari (fiktif).** 10.000 pesanan/hari. Misalkan setiap pelanggan membuka ±20 halaman/aksi per pesanan (asumsi) → 200.000 request/hari ÷ 86.400 ≈ **2,3 request/detik rata-rata**. Dengan puncak 10× → **~23 request/detik**.
*Keputusan:* satu worker dengan S = 50 ms (kapasitas 20 rps) **sudah tidak cukup di puncak**. Tidak perlu 100 server; cukup beberapa worker. Angka menyelamatkan kita dari membeli terlalu banyak maupun terlalu sedikit.

**Contoh 2 — Kafe dengan satu kasir (analogi).** Satu kasir butuh 30 detik per pelanggan → kapasitas 2 pelanggan/menit. Bila 5 pelanggan datang per menit, antrean tumbuh tanpa batas. Tambah kasir (horizontal) atau percepat kasir (vertikal): kedua jalan punya batas dan biaya (dibahas di B09).

**Contoh 3 — Tiket konser (fiktif).** Fungsional: lihat acara, beli tiket. Non-fungsional yang menentukan desain: *tidak boleh jual tiket yang sama dua kali* (consistency), *tahan lonjakan saat penjualan dibuka* (scalability). Perhatikan: dua requirement non-fungsional inilah yang membuat sistem ini sulit, bukan fitur "beli tiket".

## 5. 💡 Tips & Trik
- **Tulis asumsi sebagai angka**, lalu minta dikoreksi. Angka salah yang eksplisit lebih berguna daripada angka benar yang tak pernah diucapkan.
- **Ubah kata sifat jadi angka.** "Cepat" → "p95 < 1 detik". "Andal" → "tersedia 99,9%". "Besar" → "10 juta pengguna".
- **Mulai dari alur data**: siapa mengirim apa ke siapa. Komponen menyusul.
- **Selalu tanya: "apa yang terjadi kalau ini mati?"** untuk setiap kotak di diagram.
- **Bulatkan agresif** saat menghitung (86.400 → 100.000). Tujuannya orde besaran, bukan ketelitian.
- 🔐 **Kotak Keamanan:** Lab menerbitkan port hanya ke `127.0.0.1`. Kebiasaan baik sejak awal: jangan membuka port lab ke jaringan umum, dan jangan menaruh kredensial di repositori (pakai `.env.example`). Keamanan aplikasi (OWASP dasar) dibahas di B04.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "System design = menggambar banyak kotak canggih" | Nilainya ada pada **alasan** tiap kotak. Kotak tanpa alasan adalah biaya. |
| "Ada desain terbaik" | Hanya ada desain yang cocok untuk kondisi dan tradeoff tertentu. |
| "Pasti butuh microservices / Kubernetes / Kafka" | Itu jawaban, bukan titik awal. Pertanyaannya dulu: angka dan kebutuhan non-fungsionalnya apa? |
| "Menghitung kapasitas itu berlebihan" | Hitungan 5 menit sering mencegah salah beli berbulan-bulan. |
| "Lebih banyak server pasti lebih cepat" | Menambah server tidak membantu bila bottleneck ada di tempat lain (mis. database), dan tidak mempercepat satu request tunggal. |
| "Requirement non-fungsional itu urusan nanti" | Justru yang paling memengaruhi arsitektur dan paling mahal diubah belakangan. |

## 7. 🛠️ Hands-on (Python + Docker)

**Skenario:** menjalankan "toko online mini" dalam container dan membuktikan rumus `kapasitas = 1 / S` dengan mengukur throughput serta latency.
**Prasyarat:** Docker Desktop (8 GB RAM cukup; lab memakai < 200 MB). **Tidak perlu memasang Python** di mesinmu; semua berjalan di container.
**Struktur:** [lab/](lab/) berisi `docker-compose.yml`, `app.py` (layanan), `loadtest.py` (pengukur), `smoke_test.py`.

> 🔐 Port diterbitkan hanya ke `127.0.0.1`. Jangan ubah menjadi `0.0.0.0` atau membukanya ke internet.
> 📊 **Cara membaca hasil:** laptop itu "berisik" (aplikasi lain ikut memakai CPU). Baca **tren dan rasio** (mis. "sekitar 20× lebih lambat"), bukan angka mutlak. Skrip sudah melakukan pemanasan, mengulang 3 kali, dan melaporkan median + sebaran.

### Langkah 1 — Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose run --rm --no-deps loadtest smoke_test.py     # harus mencetak: smoke test LULUS
```
Buka `http://localhost:8080/produk` di browser: kamu melihat daftar produk (JSON).
Layanan ini punya satu "jalur kerja" (mode `single`) dan butuh `WORK_MS=50` ms per request.

### Langkah 2 — Prediksi (tulis dulu!)
Dengan rumus 3.2, berapa **kapasitas maksimum (rps)** layanan ini? Perkirakan juga: bila 1 klien mengirim request satu per satu, berapa latency-nya? Bila 20 klien mengirim bersamaan, apa yang terjadi pada throughput dan latency?

### Langkah 3 — Amati
```bash
docker compose run --rm --no-deps loadtest loadtest.py --concurrency 1  --duration 8 --repeat 3
docker compose run --rm --no-deps loadtest loadtest.py --concurrency 20 --duration 8 --repeat 3
```
Isi tabel (gunakan baris **MEDIAN** dari keluaran):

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
- `single`, 1 klien: latency sekitar waktu layanan (±50 ms), throughput mendekati kapasitas teoretis.
- `single`, 20 klien: throughput **tidak naik** melewati batas kapasitas, sedangkan latency **naik jauh** karena antrean.
- `threaded`, 20 klien: throughput **jauh lebih tinggi** dan latency kembali dekat waktu layanan.

### Langkah 4 — 🔥 Rusakkan sistemnya
1. **Perlambat pekerjaan.** Ubah waktu layanan menjadi 4× lebih lama dan ukur lagi (mode `single`, 20 klien):
   ```bash
   MODE=single WORK_MS=200 docker compose up -d --wait
   docker compose run --rm --no-deps loadtest loadtest.py --concurrency 20 --duration 8 --repeat 3
   ```
   Prediksi dulu: kapasitas dan latency berubah berapa kali lipat?
2. **Matikan layanan saat diuji.** Jalankan load test, lalu di terminal lain: `docker compose stop app`. Catat kolom **Error**. Apa yang dilihat pengguna sungguhan pada saat itu? (Kita bahas penanganannya di B08 dan I08.)

### Langkah 5 — Refleksi
- Apakah throughput mode `single` mendekati `1 / S`? Kalau menyimpang, apa penyebab yang masuk akal (pengukuran, overhead jaringan container)?
- Latency p50 pada 20 klien kira-kira sama dengan berapa kali waktu layanan? Hubungkan dengan "antrean di depan kasir".
- Mode `threaded` menyelesaikan masalah di lab ini. Apa yang **tidak** ia selesaikan bila bottleneck-nya ada di database yang hanya sanggup 20 query/detik?

### Langkah 6 — Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** hitung berapa worker yang dibutuhkan Warung Bu Sari saat puncak 23 rps dengan margin keamanan 2×, lalu coba ubah lab untuk mendekati angka itu.

## 8. 🧠 Cara Mengingat
- **Analogi:** Sistem = warung. Requirement = apa yang dijual dan seberapa cepat harus dilayani. Estimasi = menghitung pelanggan per jam. Desain = jumlah kasir dan rak. Tradeoff = kasir tambahan makin mahal.
- **Mnemonik:** **T-H-G-T** → **T**anya, **H**itung, **G**ambar, **T**imbang.
- **Gambar mental yang bisa digambar ulang dalam 1 menit:** diagram 4 kotak di bagian 3.2, ditambah satu kotak "kasir" dengan panah antrean di depannya.
- **Flashcard** (format Q/A; siap diimpor ke Anki, lihat BL-24):

| Pertanyaan | Jawaban |
|---|---|
| Apa beda requirement fungsional dan non-fungsional? | Fungsional = *apa* yang dilakukan sistem; non-fungsional = *seberapa baik* (latency, availability, dsb.). |
| Sebutkan 4 langkah kerangka berpikir. | Tanya, Hitung, Gambar, Timbang. |
| Rumus kapasitas satu worker? | 1 / S request per detik, S = waktu layanan per request (detik). |
| Berapa request/detik dari 1 juta request/hari? | ≈ 12 rps rata-rata (1.000.000 / 86.400). |
| Mengapa mulai dari desain sederhana? | Murah, cepat, mudah di-debug; skalakan bila angka menuntut. |
| Mengapa "cepat" bukan requirement yang baik? | Tidak terukur; ubah jadi angka, mis. "p95 < 1 detik". |
| Apa yang terjadi bila laju request melebihi kapasitas? | Antrean tumbuh, latency naik, akhirnya timeout/error. |

## 9. ✅ Key Takeaways
1. System design adalah memilih tradeoff di bawah batasan; tidak ada solusi terbaik universal.
2. Requirement **fungsional** menentukan fitur; **non-fungsional** menentukan bentuk arsitektur.
3. Ubah kata sifat ("cepat", "andal") menjadi **angka yang bisa diuji**.
4. Kerangka **Tanya → Hitung → Gambar → Timbang** mencegah melompat ke solusi.
5. Kapasitas satu worker ≈ **1 / waktu layanan**; di atas itu, antrean dan latency naik.
6. Mulai dari desain paling sederhana yang memenuhi angka; catat di mana ia patah pertama.
7. Ukur, jangan percaya: lab menghasilkan angka untuk membuktikan teori.

## 10. 📝 Latihan

### Kuis cepat (5 soal)
1. Mana yang merupakan requirement **non-fungsional**?
   a) Pengguna dapat mengganti kata sandi · b) Halaman login tampil dalam < 500 ms pada p95 · c) Pengguna dapat melihat riwayat pesanan · d) Admin dapat menambah produk
2. Satu worker butuh 25 ms per request. Kapasitas maksimumnya?
   a) 25 rps · b) 40 rps · c) 400 rps · d) 2,5 rps
3. Sebuah layanan menerima 5 juta request/hari. Perkiraan rata-rata per detik?
   a) ~6 rps · b) ~60 rps · c) ~600 rps · d) ~6.000 rps
4. Server lambat. Langkah pertama yang paling tepat?
   a) Membeli server lebih besar · b) Mengukur untuk menemukan bottleneck · c) Memecah menjadi microservices · d) Menambah cache
5. Laju kedatangan request melebihi kapasitas. Yang terjadi?
   a) Latency tetap · b) Antrean dan latency tumbuh · c) Kapasitas naik otomatis · d) Request otomatis dipercepat

### Latihan berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Dari fitur toko online, tulis 4 requirement fungsional dan 4 non-fungsional (dalam angka). |
| ⭐⭐ Coding / Lab | Ubah `WORK_MS` menjadi 25 dan 100. Prediksi lalu ukur kapasitas tiap kondisi; apakah sesuai `1 / S`? Catat penyimpangan dan penyebab yang masuk akal. |
| ⭐⭐⭐ Desain | Rancang (dengan 4 langkah) layanan "antrean pendaftaran vaksin" untuk 50.000 pendaftar yang dibuka pukul 08.00. Tulis requirement, estimasi puncak, desain paling sederhana, dan titik patah pertamanya. |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar desain toko online Bu Sari untuk 23 rps puncak: klien, jumlah worker, penyimpanan data. Tulis di sampingnya requirement non-fungsional dan estimasimu. Cocokkan dengan kunci di bawah.

**Debat A vs B:** *Pilihan A:* beli satu server dua kali lebih kuat. *Pilihan B:* jalankan dua server yang sama dan bagi beban. Untuk toko online yang beban puncaknya 1,2× kapasitas saat ini, mana yang kamu pilih? Tulis pilihanmu + 3 alasan, lalu bandingkan dengan analisis. *(Jawaban lengkap tentang vertikal vs horizontal ada di B09; di sini latih menalar dengan angka.)*

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-b (1 / 0,025 = 40 rps) · 3-b (5.000.000 / 86.400 ≈ 58 → ~60) · 4-b · 5-b.

**Lab ⭐⭐:** kapasitas teoretis WORK_MS=25 → 40 rps; 100 → 10 rps. Penyimpangan kecil wajar (overhead HTTP/Docker, mesin berisik). Penyimpangan besar → periksa apakah mode `single`, apakah ada proses lain berat, dan apakah pemanasan berjalan.

**Whiteboard (contoh kunci):** klien → satu service dengan 2–3 worker (kapasitas ≈ 40–60 rps dengan S = 50 ms, jauh di atas 23 rps puncak) → satu database. Non-fungsional: p95 < 1 detik, pesanan tidak boleh hilang. Titik patah pertama: database atau worker bila beban naik ≥ 2×. Kunci ini bukan satu-satunya jawaban benar; nilai alasannya.

**Debat A vs B (analisis ringkas):** Untuk kelebihan beban hanya 1,2×, A paling sederhana (tanpa komponen baru) tetapi berhenti di batas perangkat keras dan server tunggal tetap *single point of failure*. B memberi toleransi kegagalan sebagian, tetapi menuntut pembagi beban dan layanan yang tak menyimpan state (B03, B08). Keduanya masuk akal; yang dinilai adalah alasan dan angkanya.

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
| 1 | "Rancang sistem X." Apa yang kamu lakukan pertama kali? | Klarifikasi requirement fungsional + non-fungsional dan batasan; tulis asumsi sebagai angka. | Langsung menggambar komponen tanpa bertanya. |
| 2 | Apa beda requirement fungsional dan non-fungsional? Beri contoh. | Fitur vs kualitas terukur; contoh latency/availability/consistency. | Menyebut "performa" tanpa angka. |
| 3 | Bagaimana kamu memperkirakan beban sistem? | Pengguna aktif → aksi per pengguna → rps rata-rata → faktor puncak; asumsi dinyatakan. | Hanya berkata "banyak" atau menghitung tanpa asumsi. |
| 4 | Satu worker butuh 40 ms per request; berapa kapasitasnya? | 1 / 0,04 = 25 rps. | Salah satuan atau tak tahu rumus dasar. |
| 5 | Mengapa tidak langsung memakai microservices? | Kompleksitas operasional; mulai sederhana, pecah bila angka/organisasi menuntut. | Menolak/menerima tanpa alasan terukur. |

**Pertanyaan lanjutan ("bagaimana kalau…"):** beban naik ×10? Satu komponen mati? Anggaran dipotong setengah?

## 12. 🔗 Lanjut Belajar
- Bab berikutnya: **B02 Jaringan & Perjalanan Sebuah Request**. Konsep yang akan kembali: estimasi kapasitas (B10), skala (B09), titik gagal (B08, I08).
- 🔍 **Bandingkan sumber** (BL-40) — sumber luar sebagai pembanding, **bukan untuk disalin**; baca setelah menulis pemahamanmu sendiri:
  - *system-design-primer* (donnemartin): bagian "How to approach a system design interview question" (metode 4 langkah: use case & asumsi → desain tingkat tinggi → komponen inti → skala).
  - *system-design* (karanpratapsingh): bab "What is system design?" dan kerangka studi kasus (requirements → estimasi → model data → API → desain).
  - *system-design-101* (ByteByteGo): panduan "How to Ace System Design Interviews" di kategori Technical Interviews.
  - Beda dengan bab ini: ketiganya berorientasi wawancara; bab ini menekankan *kebiasaan berpikir* dan membuktikan rumus kapasitas lewat pengukuran. Isi tautan di atas belum diverifikasi penuh (BL-42); periksa sendiri sebelum mengandalkannya.
- Pertanyaan terbuka? → catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (warung, kasir, kafe). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03) — *`GLOSSARY.md` sudah diisi istilah B01.*
- [x] Tidak ada klaim perusahaan nyata; semua contoh fiktif/analogi. (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [ ] **Lab diuji di mesin bersih 8 GB. (BL-04) — BELUM.** Docker engine tidak berjalan saat bab ini ditulis; ekspektasi arah dan semua keluaran lab belum diverifikasi.
- [ ] Pilot dengan 2–3 pembaca memakai [PILOT_FEEDBACK_FORM.md](../../PILOT_FEEDBACK_FORM.md). (BL-21)
- [ ] Hasil uji dimasukkan ke bagian 7 bila sudah diverifikasi.
