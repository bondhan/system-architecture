# A07 — Stream Processing & Data Pipeline

> **Level:** Advanced · **Estimasi:** ±6 jam · **Prasyarat:** [I05](../../02-intermediate/05-event-driven-kafka/README.md), [A02](../02-waktu-urutan-kejadian/README.md), [A04](../04-transaksi-terdistribusi/README.md)
> **Status:** 🟠 DRAF. Lab sudah dijalankan penulis di container Linux (Docker 29.9) pada 28-11-2026, tetapi belum diuji di mesin bersih 8 GB dan belum melewati pilot pembaca (BL-21).

**Checklist progres** (centang saat selesai):
- [ ] Tebak dulu
- [ ] Baca teori
- [ ] Lab: jendela waktu proses vs waktu event
- [ ] Lab: at-least-once vs exactly-once dengan crash
- [ ] Kuis cepat
- [ ] Latihan
- [ ] Flashcard diimpor

---

## 1. 🎯 Tujuan Belajar

I05 memakai Kafka untuk memindahkan event antar-service. Bab ini memakai event yang sama untuk **menghitung** sesuatu secara terus-menerus: penjualan per menit, deteksi transaksi mencurigakan, dashboard yang selalu segar. Dua masalah dari Level 3 muncul lagi: waktu yang tidak bisa dipercaya (A02) dan crash di tengah pemrosesan (A04).

Setelah bab ini, kita bisa:
1. **Membedakan** batch dan stream, serta arsitektur lambda dan kappa.
2. **Menjelaskan** jendela (tumbling, sliding, session) dan beda waktu event dengan waktu proses.
3. **Menjelaskan** watermark dan tradeoff antara kelengkapan dan latency hasil.
4. **Membedakan** at-most-once, at-least-once, dan exactly-once, dan menunjukkan cara mencapai exactly-once efektif ke database luar.
5. **Merancang** pipeline sederhana dengan backpressure dan pemrosesan ulang (*replay*).

## 2. 🤔 Pemanasan: Tebak Dulu

Toko Bu Sari punya tiga cabang yang mengirim event penjualan ke Kafka. 10% event terlambat 5–40 detik karena sinyal kasir buruk. Dashboard menampilkan total penjualan per 10 detik.

1. Kalau event dimasukkan ke jendela menurut **kapan ia tiba**, berapa persen event yang masuk jendela yang salah?
2. Kalau dimasukkan menurut **kapan transaksi terjadi**, tetapi jendela ditutup tepat waktu tanpa menunggu yang terlambat, berapa event yang dibuang?
3. Berapa lama harus menunggu agar tidak ada event yang dibuang?
4. Agregator crash setelah memproses 1.500 pesan, dan offset Kafka terakhir di-commit 100 pesan sebelumnya. Setelah hidup lagi, berapa pesan yang dihitung dua kali?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **±10%** (lab: 292 dari 3.000 event). Totalnya lengkap, tetapi angka per jendela salah; transaksi pukul 10:00:08 terhitung di jendela 10:00:10–10:00:20.
2. **Lab: 277 event** (9,4% selisih per jendela). Selain yang memang terlambat, event dari partisi berbeda tiba sedikit tidak berurutan.
3. **Sebanding dengan keterlambatan terburuk.** Lab: toleransi 30 detik masih membuang 24 event; toleransi 45 detik membuang 0, tetapi setiap hasil baru keluar 45 detik setelah jendelanya berakhir. Kelengkapan dibayar dengan latency.
4. **100.** Kafka mengirim ulang semua pesan sejak offset yang di-commit. Lab: 3.100 pesan dihitung, total lebih Rp5.363.000. Dengan offset disimpan **dalam transaksi yang sama** dengan total di Postgres, tidak ada yang terhitung dua kali.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Rekap Kasir yang Datang Terlambat

Setiap cabang mengirim struk ke kantor pusat lewat kurir. Kebanyakan sampai dalam satu menit, sebagian terjebak macet. Kantor pusat harus memutuskan: tutup buku jam 10.00 sekarang dengan data yang ada (cepat, kurang lengkap), atau tunggu kurir terakhir (lengkap, terlambat). Dan kalau petugas pingsan saat memasukkan struk ke buku besar, ia harus tahu struk mana yang sudah dicatat agar tidak mencatat dua kali.

> **Stream processing** adalah pemrosesan data yang terus mengalir dan tidak pernah "selesai" (*unbounded*), dengan hasil yang diperbarui setiap kali data baru datang. **Batch processing** memproses kumpulan data yang terbatas sekaligus, misalnya laporan harian.

### 3.2 Batch, Stream, Lambda, Kappa

| | Batch | Stream |
|---|---|---|
| Input | Terbatas (file per hari, tabel) | Tidak terbatas (topik Kafka) |
| Latency hasil | Menit sampai jam | Detik sampai milidetik |
| Kebenaran | Mudah: semua data sudah ada | Sulit: data terlambat, urutan acak |
| Contoh alat | Spark, dbt, SQL terjadwal | Flink, Kafka Streams, Spark Structured Streaming |

- **Lambda:** dua jalur. Jalur stream memberi hasil cepat yang mungkin kurang tepat; jalur batch menghitung ulang yang benar belakangan. Biayanya: dua kode untuk logika yang sama.
- **Kappa:** satu jalur stream. Untuk menghitung ulang, putar ulang (*replay*) log dari awal dengan kode baru. Butuh log yang disimpan cukup lama (retensi Kafka atau penyimpanan objek).

### 3.3 Jendela

| Jenis | Bentuk | Contoh |
|---|---|---|
| **Tumbling** | Ukuran tetap, tidak tumpang tindih | Penjualan per 10 detik (lab) |
| **Sliding / hopping** | Ukuran tetap, bergeser lebih kecil dari ukurannya | Rata-rata 5 menit, diperbarui setiap menit |
| **Session** | Ditutup setelah jeda tanpa aktivitas | Satu sesi belanja pengguna, berakhir setelah 30 menit tanpa klik |

### 3.4 Waktu Event, Waktu Proses, dan Watermark

- **Waktu event:** kapan kejadian terjadi di perangkat asalnya (dicatat di event).
- **Waktu proses:** jam mesin yang sedang memproses event.

Jendela berdasarkan waktu proses mudah dan cepat, tetapi hasilnya bergantung pada kapan event tiba, sehingga memproses ulang data yang sama memberi hasil berbeda. Jendela berdasarkan waktu event memberi hasil yang benar dan bisa diulang, tetapi menimbulkan pertanyaan: kapan jendela boleh ditutup?

**Watermark** adalah pernyataan "waktu event di aliran ini sudah mencapai t; event dengan waktu sebelum t diperkirakan tidak akan datang lagi". Cara umum menghitungnya: waktu event terbesar yang sudah terlihat dikurangi toleransi keterlambatan (*bounded out-of-orderness*), seperti di lab. Jendela [a, a + 10) ditutup saat watermark ≥ a + 10. Event yang datang setelah itu disebut **terlambat**, lalu dibuang, dicatat terpisah, atau memicu pembaruan hasil (*allowed lateness*).

```mermaid
flowchart LR
    E["event tiba:<br/>waktu event 12, 15, 8, 19, 23"] --> W["watermark = maks(waktu event) − toleransi"]
    W -->|"watermark ≥ 20"| T["tutup jendela [10,20):<br/>keluarkan hasil"]
    W -->|"event waktu 8 tiba setelah [0,10) tutup"| L["terlambat:<br/>buang / catat / perbarui"]
```

Tidak ada toleransi yang sempurna. Makalah Dataflow Model (Akidau dkk., VLDB 2015) menyatakan bahwa untuk data seperti ini kita tidak pernah bisa mengoptimalkan kebenaran, latency, dan biaya sekaligus; yang bisa dilakukan adalah memilih tradeoff yang tepat di ketiganya.

### 3.5 Jaminan Pengiriman

| Jaminan | Cara | Akibat saat crash |
|---|---|---|
| **At-most-once** | Commit offset dulu, baru proses | Pesan yang sedang diproses hilang |
| **At-least-once** | Proses dulu, baru commit offset | Pesan sejak commit terakhir diproses ulang (lab: 100 duplikat) |
| **Exactly-once efektif** | Hasil dan offset disimpan atomik, atau hasil idempotent | Diproses ulang tetapi efeknya sekali |

"Exactly-once" hampir selalu berarti **efeknya** terjadi sekali, bukan pesan dikirim sekali. Tiga cara mencapainya:
1. **Offset di tempat yang sama dengan hasil** (lab): satu transaksi database memperbarui total dan menyimpan offset berikutnya per partisi. Saat start, konsumen membaca offset dari database, bukan dari Kafka.
2. **Penulisan idempotent:** setiap event punya ID unik dan sink menolak ID yang sudah ada (B11, A04).
3. **Transaksi Kafka:** untuk alur baca-proses-tulis yang seluruhnya di dalam Kafka (Kafka Streams, Flink dengan sink transaksional). Kafka mendukung producer idempotent dan transaksi yang menulis ke beberapa partisi serta meng-commit offset konsumen secara atomik. Begitu hasil keluar ke sistem lain (database, API), dibutuhkan cara 1 atau 2.

### 3.6 Backpressure dan Replay

- **Backpressure:** kalau tahap hilir lebih lambat dari hulu, antrean di antara keduanya tumbuh. Kafka menyerap ini dengan menyimpan pesan; yang perlu dipantau adalah **consumer lag** (I05). Sistem tanpa log harus memperlambat hulu atau membuang data.
- **Replay:** karena Kafka menyimpan log, bug di agregator bisa diperbaiki lalu dihitung ulang dari offset lama. Syaratnya: retensi cukup panjang dan sink bisa ditimpa (hapus hasil lama atau tulis ke tabel baru).

### 3.7 Kapan Tidak Perlu Stream Processing

Laporan harian, rekonsiliasi akhir bulan, dan analitik yang boleh tertinggal satu jam lebih murah dan lebih mudah dikerjakan dengan batch (SQL terjadwal di data warehouse). Stream layak saat nilai hasilnya turun drastis kalau terlambat: deteksi fraud, alert operasional, harga dinamis, dashboard yang dipakai untuk keputusan saat itu juga.

## 4. 🏭 Contoh Penerapan Nyata

**Google Dataflow Model (VLDB 2015).** "The Dataflow Model: A Practical Approach to Balancing Correctness, Latency, and Cost in Massive-Scale, Unbounded, Out-of-Order Data Processing" oleh Tyler Akidau, Robert Bradshaw, Craig Chambers, Slava Chernyak, Rafael J. Fernández-Moctezuma, Reuven Lax, Sam McVeety, Daniel Mills, Frances Perry, Eric Schmidt, dan Sam Whittle (*Proceedings of the VLDB Endowment* 8, 2015). Makalah ini membingkai pemrosesan data tak terbatas dan tidak berurutan sebagai pilihan tradeoff antara kebenaran, latency, dan biaya, dan menjadi dasar Apache Beam serta Google Cloud Dataflow.
Sumber: [Google Research](https://research.google/pubs/the-dataflow-model-a-practical-approach-to-balancing-correctness-latency-and-cost-in-massive-scale-unbounded-out-of-order-data-processing/).

**Exactly-once di Apache Kafka (2017).** Neha Narkhede dan Guozhang Wang menjelaskan bahwa producer yang tidak menerima ack bisa mengirim ulang pesan yang sebenarnya sudah tertulis, sehingga pesan sampai lebih dari sekali ke konsumen. Kafka menambahkan producer idempotent dan transaksi agar alur baca-proses-tulis di dalam Kafka bisa exactly-once. *[Medium confidence untuk rincian cakupan: bagian artikel tentang batas jaminan untuk sistem eksternal hanya terbaca lewat ringkasan; periksa teks aslinya sebelum mengutip.]*
Sumber: ["Exactly-Once Semantics Are Possible: Here's How Apache Kafka Does it"](https://www.confluent.io/blog/exactly-once-semantics-are-possible-heres-how-apache-kafka-does-it/), Confluent, 30 Juni 2017 (diperbarui 2025).

**Apache Flink.** Dokumentasi konsep waktunya membedakan waktu event (kapan event terjadi di perangkat asal) dan waktu proses (jam sistem mesin yang menjalankan operasi), dan mendefinisikan watermark sebagai pernyataan bahwa waktu event di aliran itu sudah mencapai t. *[Medium confidence untuk kata-kata persisnya; halaman terbaca lewat ringkasan.]* Sumber: [Flink: Timely Stream Processing](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/time/).

☁️ **Di cloud:** Google Cloud Dataflow (Apache Beam), Amazon Managed Service for Apache Flink, Azure Stream Analytics; Kafka terkelola: Amazon MSK, Confluent Cloud. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Selalu kirim waktu event di dalam event**, diisi oleh sumbernya, dan putuskan secara sadar jendela mana yang memakai waktu event.
- **Ukur distribusi keterlambatan** sebelum memilih toleransi watermark; p99 keterlambatan adalah titik awal yang baik.
- **Event terlambat jangan dibuang diam-diam.** Simpan ke topik terpisah atau hitung metriknya, agar terlihat berapa yang tidak ikut dihitung.
- **Bedakan hasil sementara dan final** di dashboard: tampilkan jendela yang belum ditutup sebagai "sementara".
- **Untuk sink database, simpan offset bersama hasil** atau buat penulisan idempotent; jangan mengandalkan commit offset Kafka saja.
- **Pantau consumer lag** dan umur event tertua yang belum diproses.
- **Rancang untuk replay:** retensi log cukup lama, dan agregasi bisa ditulis ulang ke tabel baru lalu ditukar.
- 🔐 **Kotak Keamanan:** pipeline sering mengalirkan data pribadi (alamat, nomor HP, transaksi) ke banyak sistem hilir. Terapkan minimisasi data di sumber (kirim ID, bukan data lengkap), enkripsi dan ACL per topik di Kafka (lab memakai PLAINTEXT tanpa autentikasi hanya untuk mesin lokal), dan pastikan retensi log tidak menyimpan data lebih lama dari yang diizinkan kebijakan. Kata sandi database di lab ada di `.env.example` dan hanya untuk lokal.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Pakai jam server saat event tiba" | Event terlambat masuk jendela yang salah (lab: 292 dari 3.000) |
| "Watermark menjamin semua event sudah datang" | Hanya perkiraan; event yang lebih terlambat tetap ada (lab: 24 event dengan toleransi 30 s) |
| "Kafka punya exactly-once, jadi database saya aman" | Transaksi Kafka mencakup alur di dalam Kafka; ke database luar butuh offset atomik atau idempotency (lab ALO: 100 duplikat) |
| "Stream selalu lebih baik dari batch" | Lebih mahal dan rumit; pakai kalau latency memang bernilai |
| "Toleransi besar menyelesaikan semuanya" | Hasil makin lambat dan state jendela makin besar di memori |

## 7. 🛠️ Hands-on (Go + Kafka + PostgreSQL + Docker)

**Skenario:** generator membuat 3.000 event penjualan dari tiga cabang selama 120 "detik simulasi". 10% event tertunda 5–40 detik. Event dikirim ke topik `penjualan` (3 partisi, kunci = cabang) dalam urutan kedatangan. Data yang sama dibangkitkan dengan seed tetap, sehingga kebenarannya bisa dihitung ulang.
- `alat jendela` membaca seluruh topik dan menghitung jendela 10 detik dengan waktu proses dan dengan waktu event untuk beberapa toleransi watermark.
- `alat agregasi alo [N]` menjumlahkan penjualan ke Postgres dengan consumer group dan commit offset setiap 100 pesan; `N` = crash setelah N pesan.
- `alat agregasi eo [N]` menyimpan total dan offset berikutnya per partisi dalam satu transaksi Postgres.

**Prasyarat:** Docker Desktop. Go tidak perlu dipasang. Lab memakai ±1 GB RAM (Kafka dibatasi 640 MB) dan tidak menerbitkan port ke mesin.
**Struktur:** [lab/](lab/) berisi `cmd/alat/main.go` (generator, jendela, dua agregator, laporan), `Dockerfile`, dan `docker-compose.yml`.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke       # harus mencetak: smoke test LULUS
docker compose down -v && docker compose up -d --wait   # mulai bersih untuk eksperimen
```

### Langkah 2: Prediksi (tulis dulu!)
Tebak jumlah event yang dibuang untuk toleransi 0, 5, 15, 30, dan 45 detik, dan jumlah pesan yang dihitung dua kali di mode `alo` dan `eo` setelah crash.

### Langkah 3: Amati (jendela)
```bash
docker compose run --rm --no-deps alat kirim
docker compose run --rm --no-deps alat jendela
```

| Metode | Selisih per jendela | Event salah jendela / dibuang | Hasil tersedia |
|---|---|---|---|
| Waktu proses | | | |
| Waktu event, toleransi 0 s | | | |
| Waktu event, toleransi 5 s | | | |
| Waktu event, toleransi 15 s | | | |
| Waktu event, toleransi 30 s | | | |
| Waktu event, toleransi 45 s | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

```
terkirim 3000 event ke penjualan (3 partisi, kunci = toko); 303 (10%) terlambat 5–40 detik
jendela 10 detik, 3000 event, total Rp152503000
  waktu proses                     2.9% selisih per jendela, 292 event di jendela yang salah, hasil tersedia +0 s
  waktu event, toleransi 0 s       9.4% selisih per jendela, 277 event dibuang, hasil tersedia +0 s
  waktu event, toleransi 5 s       8.4% selisih per jendela, 248 event dibuang, hasil tersedia +5 s
  waktu event, toleransi 15 s      4.7% selisih per jendela, 138 event dibuang, hasil tersedia +15 s
  waktu event, toleransi 30 s      0.7% selisih per jendela,  24 event dibuang, hasil tersedia +30 s
  waktu event, toleransi 45 s      0.0% selisih per jendela,   0 event dibuang, hasil tersedia +45 s
```
- "Selisih per jendela" = jumlah selisih mutlak rupiah per jendela dibagi total. Untuk waktu proses angkanya kecil (2,9%) karena rupiah yang pindah dari satu jendela muncul di jendela berikutnya; jumlah event yang salah tempat (292) lebih jujur.
- Toleransi 0 membuang 277 event, bukan hanya 303 yang terlambat dikurangi yang tetap di jendela yang sama: event dari partisi berbeda tiba sedikit tidak berurutan.
- Hanya toleransi yang menutupi keterlambatan terburuk (40 s) yang lengkap, dengan harga hasil terlambat 45 s.

</details>

### Langkah 4: Amati (crash)
```bash
docker compose run --rm --no-deps alat agregasi alo 1500   # crash setelah 1500 pesan
docker compose run --rm --no-deps alat agregasi alo        # lanjut dari offset yang di-commit
docker compose run --rm --no-deps alat agregasi eo 1500
docker compose run --rm --no-deps alat agregasi eo
docker compose run --rm --no-deps alat laporan
```

<details><summary>Hasil uji penulis</summary>

```
CRASH setelah memproses 1500 pesan (100 belum di-commit ke Kafka)
at-least-once: memproses 1600 pesan pada jalan ini
CRASH setelah memproses 1500 pesan (transaksi terakhir belum di-commit)
exactly-once efektif: memproses 1501 pesan pada jalan ini
kebenaran: 3000 pesan, total Rp152503000
  alo: 3100 pesan dihitung, total Rp157866000, selisih Rp5363000 (100 pesan dihitung dua kali)
  eo : 3000 pesan dihitung, total Rp152503000, selisih Rp0 (0 pesan dihitung dua kali)
```
- `alo`: 100 pesan terakhir sudah ditambahkan ke Postgres tetapi offset-nya belum di-commit ke Kafka, sehingga diproses lagi.
- `eo`: transaksi yang sedang berjalan saat crash di-rollback bersama offset-nya. Jalan kedua memproses 1.501 pesan: sisa 1.500 ditambah satu yang transaksinya batal.

</details>

### Langkah 5: 🔥 Rusakkan Sistemnya
Setelah mengubah kode, jalankan `docker compose build alat` lagi. Untuk mengulang dari nol: `docker compose down -v && docker compose up -d --wait`, lalu `alat kirim`.
1. **At-most-once.** Di `agregasiALO`, commit setiap pesan **sebelum** memperbarui Postgres. Ulangi crash. Berapa rupiah yang hilang?
2. **Offset di luar transaksi.** Di `agregasiEO`, pindahkan `INSERT INTO offset_partisi` ke luar transaksi (setelah `Commit`). Crash di titik yang tepat: apa yang bisa terjadi?
3. **Replay.** Jalankan `alat agregasi eo` lagi setelah selesai. Apakah ada yang dihitung ulang? Lalu hapus tabel `offset_partisi` (lewat `docker compose exec db psql -U lab -c "TRUNCATE offset_partisi"`) dan jalankan lagi. Apa hasilnya, dan bagaimana kamu merancang replay yang aman?

### Langkah 6: Refleksi
- Untuk dashboard penjualan dan untuk laporan pajak bulanan, toleransi watermark berapa yang kamu pilih, atau apakah stream perlu sama sekali?
- Mengapa jendela waktu proses memberi hasil berbeda kalau datanya diproses ulang besok?
- Mengapa "exactly-once" lebih tepat disebut "efek tepat sekali"?

### Langkah 7: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** (1) Tambahkan *allowed lateness*: setelah jendela ditutup, event yang terlambat sampai 30 detik lagi memperbarui hasil jendela itu dan menerbitkan "koreksi". Hitung berapa koreksi yang dikirim untuk toleransi 5 detik. (2) Implementasikan jendela session per cabang (jeda 5 detik) dan bandingkan jumlah sesi menurut waktu event dan waktu proses.

## 8. 🧠 Cara Mengingat

- **Analogi:** kantor pusat yang menunggu kurir struk dari cabang: tutup buku sekarang atau tunggu kurir terakhir.
- **Mnemonik:** **WATT** → **W**aktu event, **A**mbang (watermark), **T**oleransi, **T**ransaksi offset.
- **Gambar mental:** diagram watermark di 3.4.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Beda waktu event dan waktu proses? | Kapan kejadian terjadi vs kapan mesin memprosesnya |
| Apa itu watermark? | Pernyataan bahwa waktu event sudah mencapai t; event lebih tua dianggap terlambat |
| Tradeoff toleransi watermark? | Lebih besar = lebih lengkap, tetapi hasil lebih lambat dan state lebih besar |
| Tiga jenis jendela? | Tumbling, sliding, session |
| At-least-once vs at-most-once? | Proses lalu commit (duplikat) vs commit lalu proses (hilang) |
| Cara exactly-once ke database luar? | Simpan offset dalam transaksi yang sama dengan hasil, atau tulis idempotent |
| Lambda vs kappa? | Dua jalur batch + stream vs satu jalur stream dengan replay |

## 9. ✅ Key Takeaways

1. Stream processing menghitung atas data yang tidak pernah selesai; batch tetap lebih murah kalau latency tidak penting.
2. Jendela dengan waktu proses cepat tetapi salah untuk event terlambat; waktu event benar tetapi butuh watermark.
3. Watermark adalah tebakan; pilih toleransi dari distribusi keterlambatan nyata, dan tangani event terlambat secara eksplisit.
4. At-least-once menghasilkan duplikat saat crash; exactly-once efektif butuh offset yang disimpan atomik bersama hasil, atau penulisan idempotent.
5. Log yang disimpan memungkinkan replay; rancang sink agar bisa ditulis ulang.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Event "klik iklan pukul 10:00:58" tiba pukul 10:01:03. Di jendela per menit berdasarkan waktu event, event ini masuk jendela…
   a) 10:01 · b) 10:00 · c) Dibuang selalu · d) Keduanya
2. Watermark = waktu event terbesar − 20 detik. Jendela [10:00:00, 10:01:00) ditutup saat…
   a) Jam server 10:01:00 · b) Ada event dengan waktu ≥ 10:01:20 · c) Setelah 20 detik jam server · d) Tidak pernah
3. Konsumen meng-commit offset sebelum menulis ke database, lalu crash. Akibatnya?
   a) Duplikat · b) Pesan hilang dari hasil · c) Tidak ada · d) Kafka menolak
4. Cara paling sederhana agar agregator ke PostgreSQL tidak menghitung dua kali setelah crash?
   a) Commit offset lebih sering · b) Simpan offset di tabel Postgres dalam transaksi yang sama · c) Restart lebih cepat · d) Pakai 1 partisi
5. Arsitektur yang menghitung ulang dengan memutar ulang log memakai kode stream yang sama disebut…
   a) Lambda · b) Kappa · c) Batch · d) ETL

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Untuk deretan event dengan waktu event 3, 7, 12, 5, 18, 9, 25 (detik) yang tiba dalam urutan itu, hitung watermark dengan toleransi 4 detik setelah setiap event, tentukan kapan jendela [0,10) dan [10,20) ditutup, dan event mana yang terlambat |
| ⭐⭐ Coding / Lab | Kerjakan "Rusakkan Sistemnya" nomor 1 dan 3, lalu tantangan ekstra (1) |
| ⭐⭐⭐ Desain | Rancang deteksi fraud kartu: tandai kartu yang bertransaksi di dua kota berjarak > 500 km dalam 10 menit. Tentukan kunci partisi, jenis jendela, waktu event vs proses, toleransi, state yang disimpan, perilaku saat crash, dan target latency |

**Debat A vs B:** *Pilihan A:* dashboard penjualan dengan pipeline stream (Kafka + agregator) diperbarui setiap 10 detik. *Pilihan B:* query SQL terjadwal setiap 5 menit di replika database. Untuk toko dengan 3 cabang dan 2 developer, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-b · 3-b · 4-b · 5-b.

**Debat A vs B (analisis ringkas):** Untuk 3 cabang dan 2 developer, B hampir selalu cukup: satu query, tanpa Kafka, tanpa watermark, tanpa offset, dan data terlambat otomatis terhitung di jalan berikutnya. A layak kalau keputusan dibuat dalam hitungan detik (harga dinamis, stok kilat), kalau sumber data sudah berupa event di Kafka, atau kalau volume terlalu besar untuk query berulang. Mulai dari B dan ukur kebutuhannya.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Waktu event vs waktu proses | |
| Watermark dan tradeoff toleransi | |
| Jaminan pengiriman dan exactly-once efektif | |
| Memilih stream atau batch sesuai kebutuhan | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Rancang top-K produk terlaris per jam secara real-time | Partisi per produk, jendela tumbling per jam, agregasi parsial lalu gabung, waktu event, watermark | Satu konsumen menyimpan semua di memori tanpa crash handling |
| 2 | Bagaimana menangani event yang terlambat? | Waktu event, watermark, allowed lateness, side output, koreksi | "Abaikan saja" |
| 3 | Jelaskan exactly-once | Efek sekali; idempotent producer/transaksi Kafka; offset atomik atau sink idempotent ke luar | "Kafka menjamin semuanya" |
| 4 | Lambda atau kappa? | Biaya dua kode vs syarat replay; konteks tim dan data | Tidak tahu bedanya |

**Pertanyaan lanjutan ("bagaimana kalau…"):** satu kunci sangat panas (hot partition)? State jendela tidak muat di memori? Skema event berubah di tengah jalan?

## 12. 🔗 Lanjut Belajar

Bab berikutnya, **A08: Multi-Region, DR & Geo-Distribution**, membawa semua yang sudah dibahas ke skala global: replikasi lintas region, RPO/RTO, dan apa yang terjadi saat satu region hilang.

- Bacaan primer: [The Dataflow Model](https://research.google/pubs/the-dataflow-model-a-practical-approach-to-balancing-correctness-latency-and-cost-in-massive-scale-unbounded-out-of-order-data-processing/) (VLDB 2015); [Exactly-once di Kafka](https://www.confluent.io/blog/exactly-once-semantics-are-possible-heres-how-apache-kafka-does-it/) (Confluent, 2017); [Flink: Timely Stream Processing](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/time/).
- Buku: Martin Kleppmann, *Designing Data-Intensive Applications*, bagian "Stream Processing". *[High confidence untuk topik; nomor bab perlu dicek di edisimu.]*
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian asynchronism dan message queue
  → *system-design* (karanpratapsingh): bagian "Message Queues", "Publish-Subscribe", dan "Event-Driven Architecture"
  → *system-design-101* (ByteByteGo): panduan tentang Kafka, batch vs stream, dan arsitektur lambda/kappa *[perlu verifikasi]*
  Bab ini menambahkan pengukuran watermark dan crash yang bisa diulang. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (kurir struk dari cabang). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Dataflow 2015, Confluent 2017, dokumentasi Flink). (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Kotak Keamanan: data pribadi di pipeline, ACL topik, retensi. (BL-09)
- [x] Lab Go (BL-01) dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
