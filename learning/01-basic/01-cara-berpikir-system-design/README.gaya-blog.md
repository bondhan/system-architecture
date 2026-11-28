# B01 — Cara Berpikir System Design: Mulai dari Pertanyaan, Bukan dari Server

> Level: Basic · Estimasi: sekitar 5 jam · Prasyarat: dasar pemrograman, terminal, dan Docker terpasang
> Status: draf eksperimen gaya bahasa. Isinya sama dengan [README.md](README.md), hanya cara bertuturnya berbeda. Lab belum diuji di mesin bersih, jadi semua hasil lab di bawah adalah ekspektasi arah, bukan hasil ukur.

Progres belajar (centang saat selesai):
- [ ] Tebak dulu
- [ ] Baca teori
- [ ] Kerjakan lab
- [ ] Kuis cepat
- [ ] Latihan
- [ ] Whiteboard drill

---

## Kenapa Bab Ini Penting

Banyak orang belajar system design dengan menghafal nama komponen: load balancer, cache, message queue, microservices. Hasilnya, ketika diberi soal, yang muncul pertama kali adalah gambar kotak-kotak. Pertanyaannya belum ada, tapi solusinya sudah digambar.

Masalahnya, desain yang bagus justru dimulai dari hal yang kurang glamor: memahami apa yang diminta, menghitung seberapa besar bebannya, lalu baru memilih komponen.

Setelah bab ini, kita bisa:
→ Membedakan requirement fungsional dan non-fungsional
→ Memakai kerangka 4 langkah: Tanya, Hitung, Gambar, Timbang
→ Mengestimasi kapasitas kasar dalam request per detik (rps)
→ Menjalankan layanan di Docker dan mengukur latency serta throughput-nya
→ Menjelaskan mengapa satu jalur kerja punya batas kapasitas yang bisa dihitung

## Tebak Dulu: Saat Warung Mendadak Viral

Bu Sari punya warung sembako. Pesanan masuk lewat WhatsApp, rata-rata 100 per hari. Anaknya membuatkan toko online. Lalu sebuah video viral, dan pesanan melonjak menjadi 10.000 per hari. Seratus kali lipat.

Sebelum lanjut, tulis jawabanmu:
1. Bagian mana yang paling mungkin rusak lebih dulu: tampilan, server, database, atau pembayaran?
2. Tiga pertanyaan apa yang perlu dijawab sebelum membeli server yang lebih besar?
3. Bu Sari bilang, "Pokoknya tokonya harus cepat." Apakah itu requirement yang jelas?

<details><summary>Buka jawaban (setelah menebak)</summary>

1. Tidak ada jawaban tunggal, dan itu intinya. Yang rusak lebih dulu adalah bottleneck, yaitu bagian dengan kapasitas paling kecil dibanding beban. Tanpa data, kita hanya menebak. Karena itu kita menghitung dulu.
2. Contoh pertanyaan: seberapa sering pelanggan melihat produk dibanding memesan? Berapa lama satu request dilayani? Lonjakan terjadi sepanjang hari atau hanya jam tertentu? Apa yang tidak boleh hilang?
3. Belum. "Cepat" harus berupa angka yang bisa diuji, misalnya "95% halaman produk tampil kurang dari 1 detik".

</details>

## Apa Itu System Design

System design adalah proses memilih susunan komponen, seperti server, database, cache, dan antrean, yang memenuhi kebutuhan dengan biaya dan risiko yang bisa diterima.

Perhatikan kata terakhirnya: bisa diterima. Tidak ada desain terbaik. Yang ada hanya desain yang cocok untuk kondisi tertentu.

Bayangkan warung yang tiba-tiba ramai seratus kali lipat. Kalau pemiliknya langsung membeli freezer besar dan merekrut lima karyawan, bisa jadi uangnya terbuang. Mungkin yang sebenarnya macet hanya satu kasir. Di dunia software, kesalahannya sama. Orang melompat ke solusi seperti "pakai microservices" atau "beli server lebih besar" sebelum tahu apa yang diminta, seberapa besar bebannya, dan di mana macetnya.

## Requirement Fungsional dan Non-Fungsional

Sebuah sistem selalu dinilai dari dua sisi.

| Jenis | Pertanyaan yang dijawab | Contoh pada toko online |
|---|---|---|
| Fungsional | Apa yang dilakukan sistem? | Melihat produk, membuat pesanan, membayar |
| Non-fungsional | Seberapa baik sistem melakukannya? | Halaman tampil kurang dari 1 detik (latency), tetap hidup saat satu server mati (availability), pesanan tidak hilang (durability), stok akurat (consistency), tahan lonjakan 100 kali lipat (scalability), biaya bulanan terbatas (cost) |

Singkatnya: requirement fungsional menentukan fitur, sedangkan requirement non-fungsional menentukan bentuk arsitektur. Dua toko online dengan fitur identik bisa punya desain yang sangat berbeda karena target non-fungsionalnya berbeda.

## Kerangka 4 Langkah: Tanya, Hitung, Gambar, Timbang

```mermaid
flowchart LR
    T["1. TANYA<br/>requirement dan batasan"] --> H["2. HITUNG<br/>estimasi beban dan kapasitas"]
    H --> G["3. GAMBAR<br/>desain paling sederhana yang cukup"]
    G --> W["4. TIMBANG<br/>tradeoff dan titik gagal"]
    W -. "ada yang tidak cocok?" .-> T
```

→ Tanya: klarifikasi fitur, pengguna, dan target non-fungsional dalam angka. Tulis asumsinya.
→ Hitung: perkirakan request per detik, volume data, dan bandwidth.
→ Gambar: mulai dari versi paling sederhana. Tambah komponen hanya jika angka menuntutnya.
→ Timbang: untuk setiap pilihan, catat apa yang didapat, apa yang dikorbankan, dan apa yang terjadi saat bagian itu gagal.

Kerangka ini mirip dengan metode yang sering dipakai dalam wawancara system design. Bedanya, di sini kita memakainya sebagai kebiasaan berpikir sehari-hari, bukan sekadar trik untuk satu sesi wawancara.

## Berapa Kapasitas Satu Jalur Kerja

Bayangkan satu kasir yang butuh 30 detik untuk melayani satu pelanggan. Dalam satu menit, ia hanya bisa melayani 2 pelanggan. Kalau 5 pelanggan datang per menit, antrean akan terus memanjang.

Prinsip yang sama berlaku pada server. Satu worker (satu thread, satu proses) yang butuh waktu S detik per request hanya bisa melayani:

```
kapasitas maksimum = 1 / S   request per detik
```

Contohnya, S = 50 ms (0,05 detik), maka 1 / 0,05 = 20 request per detik. Request ke-21 dalam detik yang sama harus mengantre. Hasilnya? Latency naik.

Rumus sederhana ini menjadi dasar hampir semua pembahasan scaling di bab-bab berikutnya.

## Angka yang Perlu Diingat

Angka di bawah adalah aritmetika, bukan data empiris. Faktor puncak adalah asumsi yang perlu kita sesuaikan dengan kasusnya.

| Besaran | Nilai kasar | Cara menghitung |
|---|---|---|
| Detik dalam sehari | 86.400, dibulatkan menjadi sekitar 100.000 | Agar hitungan cepat |
| 1 juta request per hari | Sekitar 12 rps rata-rata | 1.000.000 / 86.400 |
| Puncak dibanding rata-rata | Asumsikan 2 sampai 10 kali | Sesuaikan dengan kasus |
| 1 juta baris x 1 KB | Sekitar 1 GB | 10^6 x 10^3 byte |
| 1 worker dengan S = 50 ms | 20 rps | 1 / 0,05 |

## Contoh Perhitungan: Warung Bu Sari

Semua contoh di bab ini fiktif. Contoh dengan perusahaan nyata baru muncul mulai B02, lengkap dengan sumber primernya.

Misalkan setiap pelanggan membuka sekitar 20 halaman atau aksi per pesanan (ini asumsi).

→ 10.000 pesanan x 20 = 200.000 request per hari
→ 200.000 / 86.400 = sekitar 2,3 rps rata-rata
→ Dengan puncak 10 kali lipat: sekitar 23 rps

Satu worker dengan kapasitas 20 rps tidak cukup untuk puncak ini. Tapi kita juga tidak butuh 100 server. Beberapa worker sudah memadai. Angka menyelamatkan kita dari membeli terlalu banyak, sekaligus terlalu sedikit.

## Mulai Sederhana atau Rancang Besar di Depan

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| Mulai sederhana (satu service dan satu database), skalakan saat angka menuntut | Murah, cepat dibangun, mudah di-debug | Perlu disiplin mengukur | Produk baru, beban belum jelas, tim kecil |
| Rancang skala besar sejak awal | Siap menghadapi lonjakan | Mahal, kompleks, berisiko over-engineering | Beban besar sudah pasti dan terukur |

Aturan praktisnya: desain sesederhana mungkin yang memenuhi angka di langkah Hitung, lalu tulis di mana desain itu akan patah pertama kali.

## Kesalahan Umum dan Mitos

| Anggapan | Kenyataan |
|---|---|
| System design berarti menggambar banyak kotak canggih | Nilainya ada pada alasan tiap kotak. Kotak tanpa alasan hanya menambah biaya |
| Ada desain yang paling baik | Yang ada hanya desain yang cocok untuk kondisi dan tradeoff tertentu |
| Pasti butuh microservices, Kubernetes, atau Kafka | Itu jawaban, bukan titik awal. Mulai dari angka dan kebutuhan non-fungsional |
| Menghitung kapasitas itu berlebihan | Hitungan lima menit sering mencegah salah beli berbulan-bulan |
| Lebih banyak server pasti lebih cepat | Tidak membantu jika bottleneck ada di tempat lain, misalnya database |
| Requirement non-fungsional bisa dipikirkan nanti | Justru yang paling memengaruhi arsitektur dan paling mahal diubah belakangan |

## Praktik: Menjalankan dan Mengukur Layanan

Tujuannya membuktikan rumus kapasitas dengan pengukuran. Semuanya berjalan di Docker, jadi tidak perlu memasang Python di mesin kita. Port hanya dibuka ke 127.0.0.1. Jangan diubah agar terbuka ke internet.

Satu catatan: laptop itu berisik karena aplikasi lain ikut memakai CPU. Karena itu, baca tren dan rasio, bukan angka mutlak. Skrip sudah melakukan pemanasan, mengulang 3 kali, dan melaporkan median beserta sebaran.

Langkah 1, jalankan (dari folder `lab/`):
```bash
docker compose up -d --build --wait
docker compose run --rm --no-deps loadtest smoke_test.py     # harus mencetak: smoke test LULUS
```

Langkah 2, prediksi sebelum mengukur. Berapa kapasitas maksimum layanan dengan `WORK_MS=50` ms? Apa yang terjadi pada throughput dan latency ketika 20 klien mengirim request bersamaan?

Langkah 3, ukur:
```bash
docker compose run --rm --no-deps loadtest loadtest.py --concurrency 1  --duration 8 --repeat 3
docker compose run --rm --no-deps loadtest loadtest.py --concurrency 20 --duration 8 --repeat 3
MODE=threaded docker compose up -d --wait        # PowerShell: $env:MODE="threaded"; docker compose up -d --wait
docker compose run --rm --no-deps loadtest loadtest.py --concurrency 20 --duration 8 --repeat 3
```

Isi tabel dengan baris MEDIAN dari keluaran:

| Skenario | rps | p50 | p95 | p99 | Error |
|---|---|---|---|---|---|
| single, 1 klien | | | | | |
| single, 20 klien | | | | | |
| threaded, 20 klien | | | | | |

Ekspektasi arah (belum diverifikasi):
→ single dengan 1 klien: latency mendekati waktu layanan
→ single dengan 20 klien: throughput tidak naik melewati batas kapasitas, latency naik jauh karena antrean
→ threaded dengan 20 klien: throughput jauh lebih tinggi, latency kembali dekat waktu layanan

Langkah 4, rusakkan sistemnya:
→ Perlambat pekerjaan 4 kali lipat dengan `MODE=single WORK_MS=200 docker compose up -d --wait`, lalu ukur ulang. Prediksi dulu perubahannya.
→ Jalankan load test, lalu di terminal lain ketik `docker compose stop app`. Perhatikan kolom Error. Apa yang dilihat pengguna sungguhan saat itu?

Langkah 5, refleksi:
→ Apakah throughput mode single mendekati 1 / S? Jika menyimpang, apa penyebab yang masuk akal?
→ Mode threaded menyelesaikan masalah di lab ini. Apa yang tidak ia selesaikan jika bottleneck ada di database yang hanya sanggup 20 query per detik?

Langkah 6, bersihkan: `docker compose down -v`

## Cara Mengingat

Gunakan singkatan T-H-G-T: Tanya, Hitung, Gambar, Timbang. Untuk gambar mentalnya, ingat diagram empat kotak di atas, ditambah satu kotak kasir dengan panah antrean di depannya.

| Pertanyaan | Jawaban |
|---|---|
| Apa beda requirement fungsional dan non-fungsional? | Fungsional: apa yang dilakukan sistem. Non-fungsional: seberapa baik sistem melakukannya |
| Sebutkan 4 langkah kerangka berpikir | Tanya, Hitung, Gambar, Timbang |
| Rumus kapasitas satu worker? | 1 / S request per detik |
| Berapa rps dari 1 juta request per hari? | Sekitar 12 rps rata-rata |
| Mengapa mulai dari desain sederhana? | Murah, cepat, mudah di-debug, dan bisa diskalakan saat angka menuntut |
| Mengapa "cepat" bukan requirement yang baik? | Tidak terukur. Ubah menjadi angka, misalnya p95 kurang dari 1 detik |
| Apa yang terjadi jika laju request melebihi kapasitas? | Antrean tumbuh, latency naik, lalu timeout atau error |

## Latihan

Kuis cepat:
1. Mana requirement non-fungsional? (a) Pengguna dapat mengganti kata sandi, (b) Halaman login tampil kurang dari 500 ms pada p95, (c) Pengguna dapat melihat riwayat pesanan, (d) Admin dapat menambah produk
2. Satu worker butuh 25 ms per request. Kapasitas maksimumnya? (a) 25 rps, (b) 40 rps, (c) 400 rps, (d) 2,5 rps
3. Layanan menerima 5 juta request per hari. Rata-rata per detik? (a) sekitar 6, (b) sekitar 60, (c) sekitar 600, (d) sekitar 6.000
4. Server terasa lambat. Langkah pertama yang paling tepat? (a) Beli server lebih besar, (b) Ukur untuk menemukan bottleneck, (c) Pecah menjadi microservices, (d) Tambah cache
5. Laju request melebihi kapasitas. Apa yang terjadi? (a) Latency tetap, (b) Antrean dan latency tumbuh, (c) Kapasitas naik otomatis, (d) Request dipercepat

Latihan berjenjang:
→ Konsep: dari fitur toko online, tulis 4 requirement fungsional dan 4 non-fungsional dalam bentuk angka
→ Lab: ubah `WORK_MS` menjadi 25 dan 100, prediksi lalu ukur kapasitasnya
→ Desain: rancang layanan antrean pendaftaran vaksin untuk 50.000 pendaftar yang dibuka pukul 08.00 dengan 4 langkah di atas

Whiteboard drill (10 menit): tanpa melihat catatan, gambar desain toko online Bu Sari untuk puncak 23 rps, lengkap dengan requirement non-fungsional dan estimasinya.

<details><summary>Kunci jawaban</summary>

Kuis: 1-b, 2-b (1 / 0,025 = 40 rps), 3-b (5.000.000 / 86.400 sekitar 58), 4-b, 5-b.

Lab: kapasitas teoretis untuk WORK_MS=25 adalah 40 rps, dan untuk 100 adalah 10 rps. Penyimpangan kecil wajar karena overhead HTTP dan Docker.

Whiteboard (contoh): klien, lalu satu service dengan 2 sampai 3 worker (kapasitas sekitar 40 sampai 60 rps, jauh di atas 23 rps), lalu satu database. Titik patah pertama: database atau worker jika beban naik dua kali lipat atau lebih. Ini bukan satu-satunya jawaban benar, jadi nilai alasannya.

</details>

## Pertanyaan Wawancara

| Pertanyaan | Kerangka jawaban | Tanda bahaya |
|---|---|---|
| Rancang sistem X. Apa yang dilakukan pertama kali? | Klarifikasi requirement dan batasan, tulis asumsi dalam angka | Langsung menggambar komponen tanpa bertanya |
| Apa beda requirement fungsional dan non-fungsional? | Fitur versus kualitas terukur, disertai contoh | Menyebut "performa" tanpa angka |
| Bagaimana memperkirakan beban sistem? | Pengguna aktif, aksi per pengguna, rps rata-rata, faktor puncak, asumsi dinyatakan | Hanya berkata "banyak" |
| Mengapa tidak langsung memakai microservices? | Kompleksitas operasional, mulai sederhana, pecah saat angka atau organisasi menuntut | Menolak atau menerima tanpa alasan terukur |

## Ringkasan

→ System design adalah memilih tradeoff di bawah batasan, bukan mencari solusi terbaik
→ Requirement fungsional menentukan fitur, non-fungsional menentukan bentuk arsitektur
→ Ubah kata sifat seperti "cepat" dan "andal" menjadi angka yang bisa diuji
→ Kerangka Tanya, Hitung, Gambar, Timbang mencegah kita melompat ke solusi
→ Kapasitas satu worker sekitar 1 / waktu layanan
→ Mulai dari desain paling sederhana yang memenuhi angka, dan catat di mana ia patah pertama
→ Ukur, jangan percaya

Di bab berikutnya (B02), kita mengikuti perjalanan sebuah request dari browser sampai ke server.

## Referensi

Sumber berikut dipakai sebagai pembanding, bukan untuk disalin. Isinya belum diverifikasi penuh (BL-42), jadi periksa langsung sebelum mengandalkannya.

→ donnemartin, system-design-primer: bagian "How to approach a system design interview question"
→ karanpratapsingh, system-design: bagian "What is system design?"
→ ByteByteGo, system-design-101: panduan "How to Ace System Design Interviews"
→ Kerangka bab ini: lihat [SOURCES.md](../../SOURCES.md)
