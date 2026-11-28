# I06 — Microservices vs Modular Monolith

> **Level:** Intermediate · **Estimasi:** ±5 jam · **Prasyarat:** [B04](../../01-basic/04-desain-api-rest/README.md), [B08](../../01-basic/08-load-balancer-reverse-proxy/README.md), [I04](../04-konsistensi-cap-pacelc/README.md), [I05](../05-event-driven-kafka/README.md)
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

Memecah aplikasi menjadi banyak service kecil sering dianggap tanda arsitektur yang "modern". Kenyataannya, setiap pemanggilan fungsi yang berubah menjadi pemanggilan jaringan membawa semua masalah dari bab-bab sebelumnya: latency (B02), kegagalan sebagian (B08), dan data yang tidak lagi bisa dijaga dengan satu transaksi (I04). Bab ini membandingkan microservices dengan alternatif yang sering lebih tepat, modular monolith, dan membahas kapan pemecahan memang layak.

Setelah bab ini, kita bisa:
1. **Membedakan** monolit biasa, modular monolith, dan microservices.
2. **Menjelaskan** biaya pemecahan: latency, kegagalan sebagian, dan konsistensi data antar-service.
3. **Menentukan** batas service (*service boundary*) dan kapan pemecahan layak, termasuk alasan organisasi.
4. **Menjelaskan** peran API gateway dan perbedaan orkestrasi vs koreografi.
5. **Mengukur** perbedaan monolit dan microservices dalam latency, ketahanan, dan konsistensi.

## 2. 🤔 Pemanasan: Tebak Dulu

Tim toko Bu Sari (enam orang) ingin memecah aplikasinya menjadi dua service: **pesanan** dan **stok**, masing-masing dengan database sendiri. Saat checkout, service pesanan menyimpan pesanan, lalu memanggil service stok lewat HTTP.

Tulis jawabanmu sebelum lanjut:
1. Apa yang terjadi pada latency checkout?
2. Service stok mati selama satu menit di jam sibuk. Apa yang dilihat pengguna, dan apa yang terjadi pada data?
3. Apa yang bisa dilakukan versi monolit yang tidak bisa dilakukan versi dua service?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **Naik**, karena ada satu pemanggilan jaringan tambahan. Di lab: p50 dari ±17 ms menjadi ±23 ms, dan p99 dari ±44 ms menjadi ±360 ms. Kalau service stok melambat 100 ms, checkout ikut melambat 100 ms.
2. Sebagian besar checkout **gagal** (`503`). Yang lebih buruk: pesanan **sudah tersimpan** sebelum panggilan ke stok gagal. Di lab, 1.779 pesanan tercatat tanpa stok dikurangi.
3. **Satu transaksi database** untuk pesanan dan stok: keduanya terjadi atau tidak sama sekali. Di lab, monolit selalu konsisten. Untuk dua service dengan dua database, konsistensi harus dibangun sendiri (A04).

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Satu Dapur atau Banyak Warung

Bayangkan sebuah restoran yang ingin menambah menu. Pilihan pertama: satu dapur besar, dengan meja kerja yang jelas pembagiannya (bagian nasi, bagian lauk, bagian minuman), dan semua juru masak bisa saling memberikan bahan dari tangan ke tangan. Pilihan kedua: beberapa warung terpisah di satu jalan, masing-masing dengan kasir dan gudangnya sendiri, dan pesanan lauk harus dikirim lewat kurir ke warung nasi. Pilihan kedua masuk akal kalau setiap warung dikelola tim berbeda yang ingin buka-tutup dan mengganti menu sendiri. Untuk satu tim kecil, kurir di antara warung hanya menambah ongkos dan risiko pesanan tercecer.

> **Monolit** adalah aplikasi yang di-deploy sebagai satu unit. **Modular monolith** adalah monolit yang kodenya dibagi ke modul-modul dengan batas yang jelas dan ditegakkan (modul tidak membaca tabel atau kode internal modul lain). **Microservices** adalah arsitektur di mana fungsi-fungsi itu dijalankan sebagai service terpisah yang di-deploy sendiri-sendiri, berkomunikasi lewat jaringan, dan biasanya memiliki datanya sendiri.

### 3.2 Konsep Inti

#### Apa yang Berubah Saat Fungsi Menjadi Service

| Pemanggilan fungsi (monolit) | Pemanggilan jaringan (microservices) |
|---|---|
| Nanodetik sampai mikrodetik | Milidetik, plus RTT dan serialisasi (B02) |
| Selalu sampai, atau seluruh proses mati | Bisa gagal, lambat, atau berhasil tanpa jawaban (B04) |
| Satu transaksi database untuk semua modul | Setiap service punya transaksinya sendiri; konsistensi lintas service harus dirancang (A04) |
| Satu deploy, satu versi | Banyak versi berjalan bersamaan; kontrak API harus kompatibel (B04) |
| Satu log, satu stack trace | Butuh request ID dan distributed tracing (B12, I08) |

#### Kapan Microservices Layak

Alasan yang kuat biasanya lebih bersifat **organisasi** daripada teknis:
- **Banyak tim** yang saling menghambat saat deploy satu aplikasi besar, sehingga butuh siklus rilis mandiri.
- **Kebutuhan skala yang sangat berbeda** antar-bagian (misalnya pemrosesan video vs halaman profil).
- **Kebutuhan isolasi** yang ketat (bagian pembayaran dengan aturan keamanan khusus).
- **Teknologi yang berbeda** benar-benar dibutuhkan oleh bagian tertentu.

Alasan yang lemah: "agar scalable" (monolit stateless juga bisa di-scale out, B09), "agar modern", atau "agar kodenya rapi" (modular monolith memberi kerapian yang sama tanpa jaringan).

#### Menentukan Batas

Batas yang baik mengikuti **kemampuan bisnis** (pesanan, stok, pembayaran, pengiriman), bukan lapisan teknis (controller, database). Uji sederhananya: berapa sering satu perubahan fitur menyentuh dua modul sekaligus? Kalau sering, batasnya salah, dan memecahnya menjadi service akan membuat setiap fitur butuh dua deploy yang terkoordinasi.

Pola yang aman: **mulai sebagai modular monolith**, tegakkan batas antar-modul di kode, lalu pindahkan modul ke service terpisah hanya saat ada alasan kuat. Modul dengan batas yang bersih jauh lebih mudah dipindahkan.

#### API Gateway

```mermaid
flowchart LR
    K[Klien web/mobile] --> G[API Gateway]
    G -->|/api/pesanan| P[Service pesanan]
    G -->|/api/katalog| C[Service katalog]
    P -->|internal| S[Service stok]
    G -. "auth, rate limit, request ID, routing" .-> G
```

**API gateway** adalah satu pintu masuk untuk klien. Ia meneruskan request ke service yang tepat berdasarkan path, dan menangani hal-hal yang sama untuk semua service: autentikasi (I13), pembatasan laju (I09), request ID (B12), dan batas waktu. Service internal (seperti stok di lab) tidak dibuka ke luar. Risikonya: gateway menjadi titik gagal tunggal dan tempat menumpuknya logika bisnis kalau tidak dijaga.

#### Orkestrasi vs Koreografi

```mermaid
flowchart TB
    subgraph O["Orkestrasi: satu pengatur memanggil berurutan"]
      OP[Service pesanan] -->|1. kurangi stok| OS[Stok]
      OP -->|2. tagih| OB[Pembayaran]
      OP -->|3. kirim| OK[Pengiriman]
    end
    subgraph C["Koreografi: setiap service bereaksi terhadap event"]
      CP[Pesanan] -- "event: pesanan dibuat" --> CS[Stok]
      CS -- "event: stok dikurangi" --> CB[Pembayaran]
      CB -- "event: dibayar" --> CK[Pengiriman]
    end
```

| | Orkestrasi | Koreografi |
|---|---|---|
| Alur | Tertulis di satu tempat (pengatur) | Tersebar di reaksi setiap service terhadap event |
| Melihat status sebuah pesanan | Mudah: tanya pengatur | Sulit: kumpulkan dari banyak service |
| Ketergantungan | Pengatur tahu semua service | Service hanya tahu event, tidak tahu siapa pembacanya |
| Risiko | Pengatur menjadi pusat logika yang besar | Alur sulit dipahami dan di-debug; event berantai tak terduga |
| Cocok untuk | Alur bisnis penting dengan langkah dan kompensasi jelas (saga, A04) | Reaksi yang longgar dan bisa ditambah (notifikasi, analitik, I05) |

### 3.3 Variasi dan Tradeoff

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **Monolit tanpa batas** | Paling cepat di awal | Kode saling bergantung; makin lama makin sulit diubah | Prototipe |
| **Modular monolith** | Satu deploy, satu transaksi; batas jelas; mudah dipecah nanti | Butuh disiplin menegakkan batas; satu deploy untuk semua tim | Default untuk tim kecil sampai menengah |
| **Microservices** | Deploy dan skala mandiri per tim; isolasi kegagalan dan teknologi | Latency, kegagalan sebagian, konsistensi data, operasional yang jauh lebih rumit | Banyak tim; kebutuhan skala atau isolasi yang berbeda jelas |
| **Microservices dengan database bersama** | Transaksi lintas service masih mungkin | Menggabungkan kelemahan keduanya: service saling terikat lewat skema | Hindari, kecuali sebagai langkah migrasi sementara |

### 3.4 Angka yang Perlu Diingat

*Hasil satu mesin lab, 10 klien serentak.*

| Besaran | Monolit | Dua service + gateway |
|---|---|---|
| p50 / p99 checkout | ±17 / ±44 ms | ±23 / ±360 ms |
| Service stok lambat 100 ms | (tidak berlaku) | p50 ±107 ms |
| Service stok mati selama beban | (tidak berlaku) | 1.779 dari 2.000 checkout gagal |
| Pesanan tanpa pengurangan stok | 0 | 1.779 |

> 🔎 **Naik Level (opsional):** cari istilah "distributed monolith": service yang secara fisik terpisah, tetapi harus di-deploy bersamaan, berbagi database, atau saling memanggil secara sinkron dalam rantai panjang. Ia membawa semua biaya microservices tanpa manfaatnya. Lihat kembali lab ini: apakah service pesanan dan stok sudah bisa di-deploy sendiri-sendiri tanpa saling merusak? Apa yang terjadi kalau service stok mengganti format JSON-nya?

## 4. 🏭 Contoh Penerapan Nyata

**Shopify dan modular monolith (2019).** Shopify menjalankan salah satu aplikasi Ruby on Rails terbesar. Saat basis kodenya makin sulit diubah, mereka mempertimbangkan microservices tetapi memilih tidak, karena kerumitan sistem terdistribusi. Rencananya adalah tetap menyimpan semua kode di satu basis kode, tetapi menetapkan dan menegakkan batas antar-**komponen**. Salah satu langkahnya adalah mengatur ulang kode yang semula dikelompokkan berdasarkan jenis teknis (seperti semua controller di satu folder) menjadi dikelompokkan berdasarkan domain bisnis.
Sumber: Kirsten Westeinde, ["Deconstructing the Monolith: Designing Software that Maximizes Developer Productivity"](https://shopify.engineering/deconstructing-monolith-designing-software-maximizes-developer-productivity), Shopify Engineering, 21 Februari 2019. Penulis membaca ringkasan dan liputannya, bukan seluruh teks tulisan asli.

**Prime Video: kembali ke satu proses untuk satu layanan (2023).** Tim Prime Video membangun layanan pemantauan kualitas audio/video dengan komponen serverless terpisah (AWS Step Functions mengatur banyak fungsi Lambda, dan frame video dipertukarkan lewat S3). Saat skala naik ke ribuan aliran, mereka menghadapi batas jumlah transisi Step Functions dan biaya memindahkan data antar-komponen. Mereka menggabungkan logikanya ke **satu proses** yang berjalan di EC2/ECS, sehingga data berpindah di memori, dan melaporkan biaya infrastruktur turun lebih dari 90%. Kasus ini memicu banyak perdebatan: sebagian pengamat menilai pelajarannya lebih tentang memilih komponen yang cocok untuk aliran data besar daripada "monolit vs microservices".
Sumber: tulisan Marcin Kolny di blog teknis Prime Video, 22 Maret 2023, sebagaimana diliput [InfoQ (Mei 2023)](https://infoq.com/news/2023/05/prime-ec2-ecs-saves-costs). Penulis belum membaca tulisan aslinya; detail di atas diambil dari liputan tersebut.

**Di repositori ini.** Cabang `modular-monolith` di repositori yang sama berisi contoh kecil modular monolith dalam Go dengan modul `auth` dan `user`, masing-masing dengan arsitektur internalnya sendiri. Bandingkan cara batas modul dijaga di sana dengan `toko.py` di lab ini.

☁️ **Di cloud:** API gateway terkelola: Amazon API Gateway, Google Cloud API Gateway / Apigee, Azure API Management. Orkestrasi alur kerja terkelola: AWS Step Functions, Google Workflows, Azure Durable Functions / Logic Apps. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Mulai dari modular monolith.** Tegakkan batas modul dengan aturan di kode (misalnya alat yang menolak import lintas modul) dan pemilikan tabel per modul.
- **Pecah karena alasan yang bisa diukur**: tim yang saling menghambat, kebutuhan skala yang berbeda jauh, atau isolasi keamanan.
- **Satu service, satu pemilik data.** Service lain mengakses data itu lewat API atau event, tidak lewat database.
- **Hitung rantai panggilan sinkron.** Availability seri (B09) berlaku: lima service seri dengan 99,9% masing-masing hanya memberi ±99,5%.
- **Pakai timeout, retry dengan batas, dan circuit breaker** di setiap pemanggilan antar-service (I08).
- **Siapkan observability sebelum memecah**: request ID, tracing, dan dashboard per service (B12).
- 🔐 **Kotak Keamanan:** microservices memperluas permukaan serangan: lebih banyak endpoint dan lebih banyak lalu lintas di jaringan internal. Jangan menganggap jaringan internal aman. Batasi service mana yang boleh memanggil service mana, pakai autentikasi antar-service (misalnya mTLS atau token layanan), dan buka hanya gateway ke luar. Di lab, service stok sengaja tidak dibuka lewat gateway. Model *zero trust* dibahas di A11.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Microservices lebih scalable" | Monolit stateless bisa di-scale out (B09). Microservices memberi skala **per bagian**, dengan biaya kerumitan |
| "Monolit pasti berantakan" | Modular monolith memberi batas yang jelas tanpa biaya jaringan |
| "Pecah dulu, rapikan nanti" | Batas yang salah di microservices jauh lebih mahal diperbaiki daripada di monolit |
| "Setiap service cukup memanggil service lain secara sinkron" | Rantai panggilan sinkron menjumlahkan latency dan mengalikan peluang gagal |
| "Database bersama memudahkan microservices" | Service jadi terikat lewat skema; perubahan tabel merusak service lain |
| "Data tetap konsisten seperti biasa" | Tanpa satu transaksi, konsistensi lintas service harus dirancang (lab: 1.779 pesanan tanpa stok) |

## 7. 🛠️ Hands-on (Python + PostgreSQL + Nginx + Docker)

**Skenario:** satu basis kode toko dengan modul `pesanan` dan `stok`, dijalankan dua kali: sebagai **modular monolith** (satu proses, satu transaksi) dan sebagai **dua service** dengan database masing-masing di belakang API gateway (Nginx). Kita membandingkan latency, lalu memperlambat dan mematikan service stok.
**Prasyarat:** Docker Desktop. Lab memakai sekitar 700 MB RAM.
**Struktur:** [lab/](lab/) berisi `toko.py` (satu kode, tiga peran), `init.sql` (database per service), `nginx.conf` (gateway), `beban.py`, `konsisten.py`, dan `smoke_test.py`.

```mermaid
flowchart LR
    B[beban.py] --> G[Gateway :8080]
    G -->|/monolit| M["monolit<br/>(pesanan + stok, 1 transaksi)"] --> D1[(db: monolit)]
    G -->|/api/pesanan| P[service pesanan] --> D2[(db: pesanan_db)]
    P -->|HTTP internal| S[service stok] --> D3[(db: stok_db)]
```

> 🔐 Hanya gateway yang diterbitkan, ke `127.0.0.1:8080`. Service stok tidak bisa diakses dari luar. Kalau kamu mengubah berkas `.py`, jalankan `docker compose build alat`.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Tebak p50 dan p99 untuk monolit dan microservices, latency saat stok lambat 100 ms, dan jumlah pesanan tanpa pengurangan stok saat service stok mati.

### Langkah 3: Amati
```bash
docker compose run --rm --no-deps alat beban.py --target monolit
docker compose run --rm --no-deps alat beban.py --target micro
STOK_LAMBAT_MS=100 docker compose up -d --wait
docker compose run --rm --no-deps alat beban.py --target micro --checkout 200
docker compose up -d --wait
```

| Skenario | p50 | p99 | Status | Konsisten? |
|---|---|---|---|---|
| Monolit | | | | |
| Microservices | | | | |
| Microservices, stok lambat 100 ms | | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Skenario | p50 | p99 | Status | Konsisten? |
|---|---|---|---|---|
| Monolit | 17,4 ms | 44,0 ms | 500 × 201 | Ya |
| Microservices | 22,9 ms | 360,1 ms | 500 × 201 | Ya |
| Microservices, stok lambat 100 ms | 107,1 ms | 156,6 ms | 200 × 201 | Ya |

Selama semuanya sehat, kedua versi konsisten. Bedanya ada di latency (satu hop tambahan, lebih banyak koneksi) dan di p99 yang jauh lebih lebar.

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
1. **Service stok mati saat beban berjalan.**
   ```bash
   (sleep 1; docker compose kill stok) & docker compose run --rm --no-deps alat beban.py --target micro --checkout 2000
   docker compose up -d --wait stok
   docker compose run --rm --no-deps alat konsisten.py
   ```
2. **Monolit saat database lambat.** Bandingkan: apa yang terjadi pada monolit kalau databasenya mati? (`docker compose stop db`, lalu `beban.py --target monolit --checkout 50`, lalu `docker compose start db`.) Mengapa hasilnya tetap konsisten walaupun gagal?
3. **Ubah kontrak.** Ganti nama field `"jumlah"` menjadi `"qty"` hanya di bagian service stok (`stok_kurangi` dipanggil dengan `body["qty"]`), bangun ulang, jalankan `beban.py --target micro`. Apa yang terjadi? Di monolit, kesalahan yang sama akan ditangkap di mana?

<details><summary>Hasil uji penulis (langkah 1)</summary>

Dari 2.000 checkout, 221 berhasil dan 1.779 gagal dengan `503` setelah service stok mati. `konsisten.py` kemudian menunjukkan 2.200 pesanan tercatat di service pesanan (termasuk 200 dari putaran sebelumnya), tetapi stok hanya berkurang 421: **selisih 1.779**, sama persis dengan jumlah checkout yang gagal. Setiap checkout gagal meninggalkan pesanan yatim. Pengguna melihat error, tetapi pesanannya ada di database. Solusinya ada di A04 (saga, outbox) atau di urutan dan kompensasi yang dirancang sejak awal.

</details>

### Langkah 5: Refleksi
- Mengapa monolit tetap konsisten bahkan saat gagal, sedangkan microservices tidak?
- Bagaimana kamu memperbaiki versi microservices agar tidak meninggalkan pesanan yatim? Sebut paling tidak dua pendekatan dan biayanya.
- Untuk tim enam orang di toko Bu Sari, alasan apa yang akan membuatmu setuju memecah stok menjadi service sendiri?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** ubah service pesanan agar memakai koreografi: setelah menyimpan pesanan dengan status `menunggu`, ia menerbitkan event (misalnya ke Redis Streams atau Kafka dari I05); service stok membaca event, mengurangi stok, lalu menerbitkan event `stok_dikurangi` atau `stok_gagal`; service pesanan memperbarui status pesanan. Ulangi Langkah 4.1. Berapa pesanan yang tidak konsisten **setelah** service stok hidup lagi dan semua event diproses?

## 8. 🧠 Cara Mengingat

- **Analogi:** satu dapur besar dengan meja kerja terpisah (modular monolith) vs beberapa warung dengan kurir di antaranya (microservices). Kurir menambah waktu, bisa tersesat, dan pesanan bisa sampai di satu warung tetapi tidak di warung lain.
- **Mnemonik biaya microservices:** **L-G-K-O** → **L**atency tambahan, **G**agal sebagian, **K**onsistensi tanpa transaksi bersama, **O**perasional berlipat.
- **Gambar mental:** diagram lab: monolit dengan satu silinder database, dan dua service dengan dua silinder serta panah HTTP yang bisa putus di tengah.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Apa itu modular monolith? | Satu unit deploy dengan modul berbatas jelas yang ditegakkan |
| Alasan kuat memakai microservices? | Banyak tim dengan siklus rilis mandiri, kebutuhan skala/isolasi/teknologi yang sangat berbeda |
| Apa yang hilang saat memecah ke service dengan database sendiri? | Transaksi tunggal lintas modul |
| Fungsi API gateway? | Satu pintu masuk: routing, auth, rate limit, request ID, timeout |
| Beda orkestrasi dan koreografi? | Satu pengatur memanggil berurutan vs service bereaksi terhadap event |
| Apa itu distributed monolith? | Service terpisah yang tetap harus di-deploy bersama atau berbagi database |
| Bagaimana batas service sebaiknya dipilih? | Mengikuti kemampuan bisnis, bukan lapisan teknis |
| Availability lima service seri 99,9%? | ±99,5% |

## 9. ✅ Key Takeaways

1. Memecah fungsi menjadi service mengubah pemanggilan fungsi menjadi pemanggilan jaringan, dengan latency, kegagalan sebagian, dan konsistensi yang harus dirancang.
2. Modular monolith memberi batas yang jelas tanpa biaya jaringan, dan merupakan titik awal yang baik untuk kebanyakan tim.
3. Alasan terkuat untuk microservices sering bersifat organisasi: banyak tim yang butuh deploy mandiri.
4. Satu service, satu pemilik data. Database bersama menciptakan distributed monolith.
5. API gateway menyatukan pintu masuk; orkestrasi dan koreografi adalah dua cara menyusun alur antar-service, masing-masing dengan risikonya.
6. Tanpa satu transaksi, kegagalan di tengah alur meninggalkan data yatim; solusinya dibahas di A04.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Alasan mana yang **paling kuat** untuk memecah aplikasi menjadi microservices?
   a) Agar terlihat modern · b) Empat tim saling menghambat saat deploy satu aplikasi · c) Agar kodenya rapi · d) Agar bisa di-scale out
2. Checkout memanggil 4 service secara berurutan, masing-masing p50 20 ms. Kira-kira p50 total?
   a) 20 ms · b) 80 ms atau lebih · c) 5 ms · d) Tidak berubah
3. Dua service berbagi satu database dan saling membaca tabel. Masalah utamanya?
   a) Lambat · b) Perubahan skema satu service bisa merusak service lain · c) Tidak bisa di-backup · d) Tidak ada
4. Alur "pesanan → stok → pembayaran → pengiriman" dengan langkah pembatalan yang jelas. Pendekatan yang lebih mudah dipantau?
   a) Koreografi · b) Orkestrasi · c) Database bersama · d) Polling
5. Service stok mati setelah service pesanan menyimpan pesanan. Tanpa perancangan khusus, akibatnya?
   a) Transaksi dibatalkan otomatis · b) Pesanan tersimpan tanpa stok dikurangi · c) Stok berkurang dua kali · d) Tidak ada

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Untuk aplikasi kursus online (pengguna, kursus, pembayaran, video, sertifikat, forum), tentukan modul-modul modular monolith, data milik setiap modul, dan dua modul yang paling layak dipecah menjadi service pertama. Beri alasan terukur |
| ⭐⭐ Coding / Lab | Ubah `checkout` di service pesanan agar: (1) menyimpan pesanan dengan status `menunggu`, (2) memanggil stok, (3) mengubah status menjadi `berhasil` atau `gagal`. Ulangi Langkah 4.1. Apakah masih ada pesanan yatim? Apa yang terjadi kalau service pesanan sendiri mati di antara langkah 2 dan 3? |
| ⭐⭐⭐ Desain | Rancang rencana migrasi bertahap dari monolit toko menjadi tiga service (katalog, pesanan, pembayaran) selama 6 bulan, tanpa downtime. Sertakan urutan pemindahan, cara memindahkan data, API gateway, dan kriteria berhenti kalau migrasi tidak memberi manfaat |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar arsitektur dengan API gateway, tiga service, dan database masing-masing. Lalu gambar alur checkout dua kali: sebagai orkestrasi dan sebagai koreografi. Tandai di mana data bisa menjadi tidak konsisten.

**Debat A vs B:** *Pilihan A:* modular monolith dengan modul berbatas ketat. *Pilihan B:* lima microservices. Untuk startup dengan 8 engineer, produk yang belum menemukan pasarnya, dan beban 50 request per detik, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-b · 3-b · 4-b · 5-b.

**Latihan ⭐⭐ (kerangka kunci):** status `menunggu` membuat pesanan yang gagal terlihat jelas dan bisa dibersihkan, tetapi kalau service pesanan mati setelah memanggil stok dan sebelum mengubah status, pesanan tertahan di `menunggu` padahal stok sudah berkurang. Butuh proses pemeriksa yang mencocokkan status dengan service stok (rekonsiliasi), atau pola saga/outbox (A04).

**Debat A vs B (analisis ringkas):** 50 rps sangat kecil, 8 engineer tidak saling menghambat, dan produk yang belum menemukan pasar akan sering mengubah batas fitur. Semua itu mendukung A: perubahan lintas modul tetap murah, satu transaksi tetap ada, dan modul berbatas ketat bisa dipecah nanti. B menambah latency, kegagalan sebagian, konsistensi lintas service, dan operasional lima deploy, tanpa masalah yang perlu diselesaikan.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Alasan memecah bersifat terukur atau organisasi | |
| Menyebut biaya: latency, kegagalan, konsistensi, operasional | |
| Batas mengikuti kemampuan bisnis | |
| Menyebut kepemilikan data per service | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Kapan memilih microservices dibanding monolit? | Alasan organisasi dan skala/isolasi yang berbeda; biaya jaringan dan konsistensi; modular monolith sebagai alternatif | "Selalu microservices" |
| 2 | Bagaimana menentukan batas service? | Kemampuan bisnis, kepemilikan data, frekuensi perubahan bersama | Membagi per lapisan teknis |
| 3 | Bagaimana menjaga konsistensi data lintas service? | Tidak ada transaksi bersama; saga, outbox, idempotensi, rekonsiliasi (A04) | "Pakai transaksi terdistribusi saja" tanpa menyebut biayanya |
| 4 | Apa fungsi API gateway dan risikonya? | Routing, auth, rate limit; titik gagal tunggal dan tempat logika menumpuk | Tidak tahu fungsinya |
| 5 | Orkestrasi atau koreografi? | Alur penting dengan kompensasi → orkestrasi; reaksi longgar → koreografi; sebut kesulitan debugging | Memilih satu tanpa tradeoff |

**Pertanyaan lanjutan ("bagaimana kalau…"):** satu service dipakai 20 service lain? Tim berkurang dari 30 menjadi 8 orang? Gateway mati?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**I07: Komunikasi Antar-Service (REST, gRPC, Async)**), kita melihat pilihan cara service-service ini saling berbicara dan berapa biayanya. Konsep dari bab ini akan kembali di I08 (timeout, retry, circuit breaker), I12 (menjalankan banyak service di Kubernetes), A04 (saga dan outbox untuk konsistensi lintas service), dan A11 (keamanan antar-service).

- Bacaan dalam repositori ini: cabang `modular-monolith` (contoh Go dengan modul `auth` dan `user`).
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian "Microservices" dan "Service discovery"
  → *system-design* (karanpratapsingh): bab "Monoliths and Microservices", "API Gateway", dan "Service Discovery"
  → *system-design-101* (ByteByteGo): panduan tentang microservices, API gateway, serta orkestrasi vs koreografi
  Sumber-sumber ini menjelaskan pola microservices dengan baik. Bab ini menambahkan pengukuran biaya (latency, data yatim) dan menempatkan modular monolith sebagai titik awal, sejalan dengan pengalaman Shopify. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (satu dapur vs banyak warung). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber + tahun (Shopify 2019 primer; Prime Video 2023 lewat liputan, ditandai). (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] API gateway dan orkestrasi vs koreografi. (BL-37)
- [x] Kotak Keamanan: permukaan serangan, autentikasi antar-service. (BL-09)
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
