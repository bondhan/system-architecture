# B11 — Message Queue Dasar & Async Processing

> **Level:** Basic · **Estimasi:** ±5 jam · **Prasyarat:** [B04](../04-desain-api-rest/README.md), [B08](../08-load-balancer-reverse-proxy/README.md), [B10](../10-estimasi-kapasitas/README.md)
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

Tidak semua pekerjaan harus selesai sebelum pengguna menerima jawaban. Email konfirmasi, pembuatan thumbnail, dan laporan bisa menyusul beberapa detik kemudian. Memindahkan pekerjaan seperti itu ke antrean membuat request lebih cepat, menyerap lonjakan, dan membuat kegagalan satu layanan tidak langsung menjadi kegagalan pengguna. Harganya adalah jenis masalah baru: pesan yang terkirim dua kali dan pesan yang gagal terus.

Setelah bab ini, kita bisa:
1. **Menjelaskan** model producer/consumer dan kapan pekerjaan sebaiknya dibuat asinkron.
2. **Menjelaskan** ack, at-least-once, dan mengapa consumer harus idempotent.
3. **Merancang** retry dan *dead-letter queue* (DLQ) untuk pesan yang gagal.
4. **Mengukur** dampak antrean terhadap latency checkout dan terhadap kegagalan layanan di belakangnya.

## 2. 🤔 Pemanasan: Tebak Dulu

Saat checkout, toko Bu Sari menyimpan pesanan lalu mengirim email konfirmasi lewat penyedia email yang butuh **200 ms** per email. Suatu malam, penyedia email itu mati selama 10 menit.

Tulis jawabanmu sebelum lanjut:
1. Berapa lama pengguna menunggu di setiap checkout, dan apa yang mereka lihat selama penyedia email mati?
2. Kalau email dipindahkan ke antrean dan dikirim oleh *worker* terpisah, apa yang berubah untuk pengguna?
3. Worker mengirim email, lalu mati mendadak sebelum sempat mencatat "selesai". Apa yang terjadi pada email itu?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. Setiap checkout menunggu paling tidak 200 ms untuk email. Saat penyedia mati, **semua checkout gagal**, walaupun pesanan, stok, dan pembayaran baik-baik saja. Di lab: 50 dari 50 checkout gagal dengan `503`.
2. Checkout hanya menaruh pesan di antrean (±25 ms di lab) dan langsung menjawab "email menyusul". Saat penyedia mati, checkout **tetap berhasil**; pesan menunggu di antrean atau di DLQ sampai penyedia hidup lagi.
3. Antrean tidak menerima tanda "selesai" (*ack*), jadi pesan itu dikirim lagi ke worker lain, dan pelanggan menerima **dua email**. Di lab, worker yang crash setiap lima email menghasilkan 16 email ganda dari 100 pesanan. Solusinya adalah consumer yang idempotent (bagian 3.2).

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Semua Dikerjakan di Depan Kasir

Bayangkan restoran yang kasirnya juga memasak. Pelanggan memesan, kasir memasak, baru pelanggan berikutnya dilayani. Kalau kompor rusak, kasir tidak bisa menerima pesanan sama sekali. Restoran yang baik memisahkan keduanya: kasir mencatat pesanan dan menempelkannya di papan pesanan, dan juru masak mengambil pesanan dari papan itu satu per satu. Kasir tetap melayani walaupun dapur sedang penuh, dan saat ramai, pesanan menumpuk di papan, bukan di depan kasir.

Papan pesanan itu adalah antrean.

> **Message queue** (antrean pesan) adalah perantara yang menyimpan pesan dari **producer** (pengirim) sampai diambil dan diproses oleh **consumer** (penerima, sering disebut *worker*). Karena producer tidak menunggu pekerjaan selesai, pekerjaannya menjadi **asinkron**.

### 3.2 Konsep Inti

#### Sinkron dan Asinkron

```mermaid
sequenceDiagram
    participant U as Pengguna
    participant A as API checkout
    participant Q as Antrean
    participant W as Worker
    participant E as Penyedia email
    Note over U,E: Sinkron
    U->>A: POST /checkout
    A->>E: kirim email (200 ms)
    E-->>A: ok
    A-->>U: 201 (setelah ±200 ms)
    Note over U,E: Asinkron
    U->>A: POST /checkout
    A->>Q: taruh pesan "email pesanan 42"
    Q-->>A: diterima (konfirmasi)
    A-->>U: 202 "email menyusul" (±25 ms)
    W->>Q: ambil pesan
    W->>E: kirim email
    W->>Q: ack (selesai, hapus pesan)
```

Pekerjaan yang cocok dibuat asinkron: tidak perlu hasilnya untuk menjawab pengguna, boleh selesai beberapa detik atau menit kemudian, dan bisa diulang dengan aman. Contohnya email, notifikasi, thumbnail, sinkronisasi ke sistem lain, dan laporan. Pekerjaan yang **tidak** cocok: yang menentukan jawaban untuk pengguna, seperti "apakah stok masih ada" atau "apakah pembayaran disetujui".

#### Ack dan Jaminan Pengiriman

Consumer mengirim **ack** (*acknowledgement*) setelah selesai memproses pesan. Antrean baru menghapus pesan setelah menerima ack. Kalau consumer mati sebelum ack, pesan diberikan lagi ke consumer lain.

| Jaminan | Cara | Risiko |
|---|---|---|
| **At-most-once** (paling banyak sekali) | Ack **sebelum** memproses | Consumer mati di tengah: pesan hilang |
| **At-least-once** (paling tidak sekali) | Ack **setelah** memproses | Consumer mati setelah memproses tetapi sebelum ack: pesan diproses dua kali |
| **Exactly-once** (tepat sekali) | Sangat sulit di sistem terdistribusi; biasanya dibangun dari at-least-once + consumer idempotent | Klaim "exactly-once" sering punya batasan (I05, BL-14) |

Hampir semua sistem memilih **at-least-once**, lalu membuat consumer **idempotent**: memproses pesan yang sama dua kali menghasilkan akibat yang sama dengan sekali. Caranya mirip Idempotency-Key di B04: catat ID pesanan yang sudah diproses, dan lewati kalau datang lagi.

Ada celah kecil yang perlu disadari. Lab mencatat "sudah terkirim" **setelah** email dikirim. Kalau worker mati tepat di antara mengirim dan mencatat, email tetap terkirim dua kali. Kalau urutannya dibalik (catat dulu, baru kirim), worker yang mati di antaranya membuat email tidak pernah terkirim. Untuk efek samping di luar sistem kita (email, SMS, panggilan ke pihak ketiga), celah ini hanya bisa ditutup kalau pihak ketiga itu juga menerima kunci idempotensi.

#### Retry, Backoff, dan Dead-Letter Queue

Pesan bisa gagal karena masalah sementara (penyedia sibuk) atau masalah permanen (alamat email tidak valid). Pola yang umum:

```mermaid
flowchart LR
    Q[antrean email] --> W{worker}
    W -->|berhasil| ACK[ack, selesai]
    W -->|gagal, percobaan < 3| R[taruh lagi dengan<br/>x-percobaan + 1] --> Q
    W -->|gagal, percobaan = 3| DLQ[(email.dlq)]
    DLQ -. "diperiksa manusia,<br/>lalu diputar ulang" .-> Q
```

- **Batas percobaan** mencegah satu pesan rusak (*poison message*) diproses selamanya.
- **DLQ** menampung pesan yang menyerah, agar tidak hilang dan bisa diperiksa atau diputar ulang setelah masalahnya diperbaiki.
- **Backoff** (jeda yang makin panjang antar-percobaan) penting saat layanan di belakang mati. Lab ini mencoba ulang **tanpa jeda**, dan hasilnya terlihat di Langkah 4: saat penyedia mati, ketiga percobaan habis dalam milidetik dan semua pesan langsung masuk DLQ. Retry dengan backoff dibahas di I08.

#### Antrean sebagai Peredam Lonjakan

Antrean memisahkan **laju masuk** dari **laju proses**. Saat flash sale menghasilkan 500 checkout per detik dan worker hanya sanggup 100 email per detik, antrean bertambah 400 pesan per detik selama lonjakan, lalu habis setelah lonjakan berlalu. Worker tidak perlu disiapkan untuk puncak tertinggi (B10), asalkan pengguna rela email datang beberapa menit kemudian. **Panjang antrean** dan **umur pesan tertua** menjadi metrik yang wajib dipantau (B12): antrean yang terus tumbuh berarti consumer tidak pernah menyusul.

#### Antrean dan Pub/Sub

| Pola | Satu pesan diterima oleh | Contoh |
|---|---|---|
| **Antrean kerja** (*work queue*) | **Satu** dari beberapa worker | Kirim email; 5 worker berbagi pekerjaan |
| **Publish/subscribe** | **Setiap** pelanggan (subscriber) | Event "pesanan dibuat" diterima layanan email, gudang, dan analitik masing-masing |

Bab ini memakai antrean kerja. Pub/sub dan log seperti Kafka dibahas di I05.

### 3.3 Variasi dan Tradeoff

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **Sinkron** | Sederhana; pengguna tahu hasilnya langsung | Latency bertambah; kegagalan layanan belakang menjadi kegagalan pengguna | Pekerjaan yang menentukan jawaban |
| **Antrean (RabbitMQ, SQS)** | Request cepat; tahan layanan belakang mati; meredam lonjakan | Komponen tambahan; at-least-once berarti duplikat; hasil tidak langsung terlihat | Email, notifikasi, pekerjaan berat yang bisa menyusul |
| **Redis list/streams** | Ringan, sudah ada di banyak sistem | Jaminan ketahanan bergantung konfigurasi Redis (B03) | Pekerjaan kecil yang boleh hilang sesekali |
| **Tabel database sebagai antrean** | Tanpa komponen baru; bisa satu transaksi dengan data | Polling membebani database; sulit di skala tinggi | Volume kecil, atau pola *outbox* (A04) |
| **Log terdistribusi (Kafka)** | Throughput sangat tinggi, pesan disimpan dan bisa dibaca ulang | Lebih rumit dioperasikan | Event stream, banyak consumer (I05) |

### 3.4 Angka yang Perlu Diingat

*Hasil satu mesin lab (penyedia email 200 ms, 5 worker, 20 klien).*

| Besaran | Nilai | Asal |
|---|---|---|
| p50 checkout: sinkron vs asinkron | ±204 ms vs ±25 ms | Lab |
| Checkout berhasil saat penyedia mati: sinkron vs asinkron | 0 dari 50 vs 50 dari 50 | Lab |
| Pesan ke DLQ dengan 30% gagal, 3 percobaan | 8 dari 200 (perkiraan 0,3³ × 200 ≈ 5) | Lab |
| Email ganda saat worker crash setiap 5 email | 16 dari 100, menjadi 0 dengan consumer idempotent | Lab |
| Waktu menghabiskan antrean | panjang antrean / (jumlah worker × laju per worker) | Rumus |

> 🔎 **Naik Level (opsional):** *prefetch* menentukan berapa pesan yang boleh dipegang satu worker sebelum ack. Prefetch besar membuat throughput tinggi tetapi pembagian kerja tidak rata, dan saat worker crash, lebih banyak pesan harus dikirim ulang. Ubah `PREFETCH` di `worker.py` menjadi 1 dan 100, lalu amati kolom "sedang diproses" dan waktu habisnya antrean.

## 4. 🏭 Contoh Penerapan Nyata

**Slack dan antrean pekerjaannya (2017).** Slack menjalankan banyak pekerjaan asinkron (misalnya mengirim notifikasi dan memproses pesan) lewat antrean pekerjaan yang dibangun di atas Redis. Dalam tulisan ini, mereka menjelaskan bahwa Redis, yang menyimpan antrean di memori, menjadi titik rawan ketika antrean menumpuk. Mereka tidak membuang Redis. Mereka menaruh **Kafka di depannya** sebagai penyangga yang tahan lama: pekerjaan baru ditulis ke Kafka, lalu layanan *stateless* bernama JQRelay memindahkannya ke Redis secepat Redis sanggup menerima. Logika antrean di aplikasi tidak perlu diubah.
Pelajaran untuk kita: antrean adalah state (B03), dan antrean yang hanya ada di memori bisa menjadi bottleneck dan titik gagal baru. Ketahanan antrean itu sendiri harus direncanakan.
Sumber: ["Scaling Slack's Job Queue"](https://slack.engineering/scaling-slacks-job-queue/), Slack Engineering, Desember 2017. Angka jumlah pekerjaan per hari yang beredar di ringkasan pihak ketiga tidak penulis periksa ke tulisan asli, jadi tidak dicantumkan.

**Flash sale toko Bu Sari (fiktif, dihitung).** Lonjakan 600 checkout per detik selama 5 menit menghasilkan 180.000 email. Dengan 5 worker × 5 email per detik (200 ms per email) = 25 email per detik, antrean butuh sekitar 2 jam untuk habis. Itu terlalu lama untuk email konfirmasi. Dengan 50 worker (250 per detik), sekitar 12 menit. Antrean tidak menghilangkan kebutuhan kapasitas; ia mengubah pertanyaannya dari "berapa server untuk puncak?" menjadi "berapa lama pengguna rela menunggu?".

☁️ **Di cloud:** antrean terkelola: Amazon SQS (dengan DLQ bawaan), Google Cloud Pub/Sub, Azure Service Bus. RabbitMQ terkelola juga tersedia, misalnya Amazon MQ. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Ack setelah selesai, dan buat consumer idempotent.** Ini kombinasi default yang aman.
- **Sertakan ID unik di setiap pesan** (misalnya ID pesanan), agar consumer bisa mendeteksi duplikat.
- **Simpan data dulu, kirim pesan kemudian, dan sadari celahnya.** Kalau pesanan tersimpan tetapi pesan gagal diterbitkan, email tidak pernah terkirim. Pola *transactional outbox* (A04) menutup celah ini.
- **Pakai konfirmasi dari broker** (*publisher confirms*) agar producer tahu pesan benar-benar diterima. Lab memakai `confirm_delivery()`.
- **Batasi percobaan dan pasang DLQ.** Pantau DLQ; pesan yang masuk ke sana adalah masalah yang perlu dilihat manusia.
- **Pantau panjang antrean dan umur pesan tertua.** Itu cara tercepat tahu bahwa worker tidak menyusul.
- **Pakai ulang koneksi ke broker.** Membuka koneksi baru untuk setiap pesan mahal. Versi pertama lab ini melakukan kesalahan itu dan p50 asinkron menjadi ±90 ms, sebelum diperbaiki menjadi satu koneksi bersama.
- 🔐 **Kotak Keamanan:** isi pesan sering berisi data pribadi (email, alamat). Antrean menyimpannya di disk, dan DLQ bisa menyimpannya lama. Simpan sesedikit mungkin di pesan (misalnya hanya ID pesanan, lalu worker membaca detailnya dari database), batasi siapa yang bisa membaca antrean, dan jangan biarkan halaman manajemen broker terbuka ke internet. Kredensial `lab/lab` di lab ini hanya untuk mesin lokal.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Pakai antrean, jadi pesan pasti terkirim tepat sekali" | Hampir semua antrean memberi at-least-once. Duplikat itu normal; consumer harus siap |
| "Retry terus sampai berhasil" | Pesan rusak akan dicoba selamanya dan menyumbat antrean. Batasi percobaan dan pakai DLQ |
| "Retry langsung saja, tidak perlu jeda" | Saat layanan di belakang mati, semua percobaan habis dalam milidetik (lab: semua pesan masuk DLQ) |
| "Antrean membuat sistem tak terbatas kapasitasnya" | Antrean hanya menunda. Kalau laju masuk selalu di atas laju proses, antrean tumbuh sampai disk penuh |
| "Asinkron selalu lebih baik" | Pengguna tidak tahu hasilnya langsung, debugging lebih sulit, dan urutan pesan tidak selalu terjaga |
| "Kalau broker restart, pesan hilang" | Pesan persisten di antrean durable bertahan (lab Langkah 4). Pesan non-persisten tidak |

## 7. 🛠️ Hands-on (Python + RabbitMQ + Docker)

**Skenario:** API checkout yang mengirim email konfirmasi, secara sinkron atau lewat antrean RabbitMQ dengan 5 worker. Penyedia email palsu bisa dibuat lambat, gagal sebagian, atau mati. Worker bisa dibuat crash.
**Prasyarat:** Docker Desktop. Lab memakai sekitar 900 MB RAM.
**Struktur:** [lab/](lab/) berisi `api.py` (checkout), `worker.py` (pengirim email), `penyedia.py` (penyedia email palsu), `antrean.py` (pengaturan antrean dan DLQ), `beban.py` (pengirim checkout), `status.py` (isi antrean dan laporan email), dan `smoke_test.py`.

```mermaid
flowchart LR
    B[beban.py] --> API[api.py]
    API -- MODE=sync --> P[penyedia.py]
    API -- MODE=async --> Q[(RabbitMQ: email)]
    Q --> W1[worker] & W2[worker] & W5[… 5 worker]
    W1 & W2 & W5 --> P
    W1 -. gagal 3× .-> D[(email.dlq)]
    W1 & W2 & W5 -. IDEMPOTEN=ya .-> R[(Redis: sudah terkirim)]
```

> 🔐 Hanya halaman manajemen RabbitMQ yang diterbitkan, ke `127.0.0.1:15672` (pengguna `lab`, sandi `lab`). Buka di browser untuk melihat antrean bertambah dan berkurang secara langsung.
> 📊 **Cara membaca hasil:** bandingkan **p50**. p99 di lab ini sekitar 0,8 detik di semua mode karena perilaku pengukur dan koneksi pertama, bukan karena antrean.
> PowerShell: ganti `VAR=nilai docker compose ...` dengan `$env:VAR="nilai"; docker compose ...`, dan hapus variabel sebelum skenario berikutnya.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
MODE=async docker compose up -d --build --wait --scale worker=5
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Untuk 200 checkout dengan 20 klien: berapa p50 sinkron dan asinkron? Berapa lama 5 worker menghabiskan 200 email (200 ms per email)? Dengan 30% kegagalan dan 3 percobaan, berapa pesan yang masuk DLQ?

### Langkah 3: Amati
```bash
MODE=sync docker compose up -d --wait --scale worker=5
docker compose run --rm --no-deps alat beban.py
MODE=async docker compose up -d --wait --scale worker=5
docker compose run --rm --no-deps alat status.py --reset
docker compose run --rm --no-deps alat beban.py
docker compose run --rm --no-deps alat status.py --tunggu
```

| Skenario | p50 checkout | Checkout berhasil | Email terkirim | Lama antrean habis |
|---|---|---|---|---|
| Sinkron | | | | — |
| Asinkron, 5 worker | | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Skenario | p50 checkout | Checkout berhasil | Email terkirim | Lama antrean habis |
|---|---|---|---|---|
| Sinkron | ±204 ms | 200/200 | 200 | — |
| Asinkron, 5 worker | ±25 ms | 200/200 | 200 | beberapa detik setelah beban selesai |

Teoretisnya, 5 worker × 5 email/detik = 25 email/detik, jadi 200 email butuh ±8 detik. `status.py --tunggu` menunggu sampai antrean kosong beberapa kali berturut-turut, jadi angka "menunggu" yang dicetaknya sedikit lebih panjang dari waktu sebenarnya.

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
Jalankan `status.py --reset` sebelum setiap skenario agar hasil sebelumnya tidak tercampur.

1. **Penyedia email mati.** Bandingkan sinkron dan asinkron:
   ```bash
   MODE=sync docker compose up -d --wait --scale worker=5 && docker compose stop penyedia
   docker compose run --rm --no-deps alat beban.py --checkout 50
   MODE=async docker compose up -d --wait --scale worker=5 && docker compose stop penyedia
   docker compose run --rm --no-deps alat status.py --reset
   docker compose run --rm --no-deps alat beban.py --checkout 50
   docker compose run --rm --no-deps alat status.py
   ```
   Lalu hidupkan penyedia dan putar ulang DLQ:
   ```bash
   docker compose start penyedia
   docker compose run --rm --no-deps alat status.py --putar-ulang-dlq
   docker compose run --rm --no-deps alat status.py --tunggu
   ```
2. **Worker mati, broker restart.** Pesan persisten harus bertahan:
   ```bash
   docker compose run --rm --no-deps alat status.py --reset
   docker compose stop worker
   docker compose run --rm --no-deps alat beban.py --checkout 100
   docker compose restart rabbitmq
   MODE=async docker compose up -d --wait --scale worker=5
   docker compose run --rm --no-deps alat status.py --tunggu
   ```
3. **Penyedia gagal 30%.**
   ```bash
   docker compose down -v
   MODE=async GAGAL_PERSEN=30 docker compose up -d --wait --scale worker=5
   docker compose run --rm --no-deps alat beban.py
   docker compose run --rm --no-deps alat status.py --tunggu
   ```
4. **Worker crash sebelum ack**, tanpa dan dengan consumer idempotent:
   ```bash
   docker compose down -v
   MODE=async CRASH_SETELAH=5 docker compose up -d --wait --scale worker=5
   docker compose run --rm --no-deps alat beban.py --checkout 100
   docker compose run --rm --no-deps alat status.py --tunggu
   docker compose down -v
   MODE=async CRASH_SETELAH=5 IDEMPOTEN=ya docker compose up -d --wait --scale worker=5
   docker compose run --rm --no-deps alat beban.py --checkout 100
   docker compose run --rm --no-deps alat status.py --tunggu
   ```

| Kerusakan | Hasil |
|---|---|
| 1. Penyedia mati: checkout berhasil (sinkron / asinkron) | |
| 1. Isi DLQ setelah penyedia mati; email terkirim setelah diputar ulang | |
| 2. Email terkirim setelah worker mati dan broker restart | |
| 3. Email terkirim / masuk DLQ dengan 30% gagal | |
| 4. Email ganda tanpa / dengan idempotent | |

<details><summary>Hasil uji penulis</summary>

| Kerusakan | Hasil |
|---|---|
| 1. Penyedia mati: checkout berhasil | sinkron 0/50 (semua `503`); asinkron 50/50 (`202`) |
| 1. DLQ dan putar ulang | 50 pesan langsung masuk DLQ (retry tanpa jeda habis dalam milidetik); setelah diputar ulang, 50/50 email terkirim |
| 2. Worker mati, broker restart | 100 pesan menunggu di antrean, tetap 100 setelah broker restart, lalu 100/100 email terkirim saat worker hidup |
| 3. 30% gagal | 192 terkirim, 8 masuk DLQ (perkiraan ±5) |
| 4. Email ganda | tanpa idempotent: 122 email untuk 100 pesanan (16 pesanan menerima ganda); dengan idempotent: 100 email, 0 ganda |

</details>

### Langkah 5: Refleksi
- Mengapa semua pesan langsung masuk DLQ saat penyedia mati? Apa yang harus diubah di `worker.py` agar pesan menunggu beberapa menit sebelum menyerah?
- Di skenario 4, mengapa jumlah email ganda kira-kira sama dengan jumlah crash?
- Data apa di toko Bu Sari yang **tidak boleh** diproses asinkron? Mengapa?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** tambahkan backoff ke `worker.py`: pesan yang gagal tidak langsung diterbitkan ulang ke `email`, tetapi ke antrean `email.tunda` dengan `x-message-ttl` 5.000 ms yang dead-letter-nya diarahkan kembali ke `email`. Ulangi skenario "penyedia mati" selama 20 detik. Berapa pesan yang masuk DLQ sekarang?

## 8. 🧠 Cara Mengingat

- **Analogi:** papan pesanan di restoran. Kasir menempel pesanan (producer), juru masak mengambil dan mencentang setelah selesai (consumer + ack). Kalau juru masak pingsan sebelum mencentang, pesanan diberikan ke juru masak lain, dan kadang masakannya jadi dua (at-least-once). Pesanan yang tiga kali gagal dimasak ditaruh di papan "perlu dicek manajer" (DLQ).
- **Mnemonik:** **A-I-D** → **A**ck setelah selesai, **I**dempotent consumer, **D**LQ untuk yang menyerah.
- **Gambar mental:** diagram alir retry di 3.2, dengan panah dari DLQ kembali ke antrean bertuliskan "diputar ulang".
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Apa itu producer dan consumer? | Pengirim pesan ke antrean dan pemroses pesan dari antrean |
| Pekerjaan apa yang cocok dibuat asinkron? | Yang tidak menentukan jawaban untuk pengguna dan boleh menyusul: email, notifikasi, thumbnail |
| Beda at-most-once dan at-least-once? | Ack sebelum proses (bisa hilang) vs ack setelah proses (bisa ganda) |
| Mengapa consumer harus idempotent? | At-least-once membuat duplikat normal |
| Apa itu DLQ? | Antrean penampung pesan yang menyerah setelah batas percobaan |
| Mengapa retry butuh backoff? | Tanpa jeda, semua percobaan habis dalam milidetik saat layanan belakang mati |
| Metrik antrean yang wajib dipantau? | Panjang antrean dan umur pesan tertua |
| Beda antrean kerja dan pub/sub? | Satu pesan ke satu worker vs ke setiap subscriber |

## 9. ✅ Key Takeaways

1. Antrean memisahkan pekerjaan yang bisa menyusul dari request pengguna: request lebih cepat, dan kegagalan layanan belakang tidak langsung menjadi kegagalan pengguna.
2. Ack setelah selesai memberi at-least-once. Duplikat itu normal, jadi consumer harus idempotent.
3. Batasi percobaan, beri jeda yang makin panjang, dan tampung yang menyerah di DLQ.
4. Antrean meredam lonjakan, tetapi tidak menghapus kebutuhan kapasitas. Pantau panjang antrean dan umur pesan.
5. Pesan persisten di antrean durable bertahan saat broker restart. Antrean itu sendiri adalah state yang harus dijaga.
6. Jangan membuat asinkron pekerjaan yang menentukan jawaban untuk pengguna.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Pekerjaan mana yang **paling tidak** cocok dibuat asinkron?
   a) Kirim email konfirmasi · b) Buat thumbnail foto · c) Cek apakah saldo cukup sebelum transfer · d) Kirim notifikasi ke ponsel
2. Worker melakukan ack **sebelum** memproses, lalu crash. Akibatnya?
   a) Pesan diproses dua kali · b) Pesan hilang · c) Pesan masuk DLQ · d) Tidak ada
3. Antrean menerima 300 pesan/detik, 10 worker masing-masing memproses 20 pesan/detik. Apa yang terjadi?
   a) Antrean stabil · b) Antrean tumbuh 100 pesan/detik tanpa henti · c) Antrean kosong · d) Pesan hilang
4. Satu pesan selalu membuat worker error karena datanya rusak. Tanpa batas percobaan, apa yang terjadi?
   a) Pesan dibuang · b) Pesan dicoba selamanya dan membuang kapasitas worker · c) Masuk DLQ · d) Broker mati
5. Consumer idempotent untuk email biasanya dibuat dengan…
   a) Ack lebih cepat · b) Mencatat ID pesanan yang sudah diproses dan melewatinya bila datang lagi · c) Satu worker saja · d) Mematikan retry

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Untuk aplikasi pemesanan tiket bioskop, daftar lima pekerjaan dan tentukan mana yang sinkron dan mana yang asinkron. Untuk yang asinkron, tentukan apa ID idempotensinya |
| ⭐⭐ Coding / Lab | Kerjakan tantangan ekstra (antrean tunda dengan TTL). Ukur berapa pesan yang masuk DLQ saat penyedia mati selama 20 detik, dengan dan tanpa backoff |
| ⭐⭐⭐ Desain | Rancang sistem notifikasi untuk 2 juta pengguna yang harus menerima pesan promo dalam 30 menit, lewat penyedia SMS yang membatasi 500 SMS per detik dan kadang gagal. Hitung waktu minimum, tentukan jumlah worker, rancang retry/DLQ, dan cara mencegah satu pengguna menerima SMS ganda |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar alur checkout asinkron (API, antrean, worker, penyedia, DLQ, catatan idempotensi). Tandai di mana pesan bisa hilang dan di mana bisa ganda.

**Debat A vs B:** *Pilihan A:* simpan pesanan ke database lalu terbitkan pesan ke antrean di kode aplikasi. *Pilihan B:* simpan pesanan dan baris "pesan keluar" dalam satu transaksi database, lalu proses terpisah yang memindahkannya ke antrean (*outbox*). Untuk email konfirmasi pesanan, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-c · 2-b · 3-b (300 − 200 = 100/detik) · 4-b · 5-b.

**Latihan ⭐⭐⭐ (kerangka kunci):** 2 juta / 500 per detik = 4.000 detik ≈ 67 menit. Target 30 menit **tidak mungkin** dengan satu penyedia, berapa pun jumlah worker. Bottleneck-nya batas laju penyedia, sama seperti gudang di B09. Pilihan: tambah penyedia kedua, negosiasi batas, atau ubah target. Worker cukup sebanyak yang diperlukan untuk 500/detik dengan latency penyedia (misalnya 500 × 0,2 s = 100 permintaan bersamaan). Retry dengan backoff dan DLQ; idempotensi per (pengguna, kampanye), dan pakai kunci idempotensi penyedia kalau ada.

**Debat A vs B (analisis ringkas):** A sederhana, tetapi kalau aplikasi crash setelah menyimpan pesanan dan sebelum menerbitkan pesan, email tidak pernah terkirim, dan tidak ada yang tahu. B menjamin bahwa pesan ada kalau pesanan ada, karena keduanya satu transaksi, dengan biaya satu proses tambahan dan kemungkinan pesan terkirim dua kali (jadi consumer tetap harus idempotent). Untuk email konfirmasi yang jarang hilang dan tidak kritis, A mungkin cukup di awal; untuk sesuatu yang wajib terjadi (misalnya memicu pengiriman barang), B lebih tepat (A04).

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Memisahkan pekerjaan sinkron dan asinkron dengan alasan | |
| Menyebut at-least-once dan idempotensi | |
| Merancang retry dengan batas, backoff, dan DLQ | |
| Menghitung laju dan waktu habis antrean | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Kapan memakai message queue? | Pekerjaan yang bisa menyusul, decoupling, meredam lonjakan, isolasi kegagalan; sebut biayanya | "Selalu, karena lebih scalable" |
| 2 | Bagaimana menjamin pesan diproses tepat sekali? | At-least-once + consumer idempotent; jelaskan celah efek samping eksternal | Mengklaim antrean memberi exactly-once tanpa syarat |
| 3 | Bagaimana menangani pesan yang terus gagal? | Batas percobaan, backoff, DLQ, alert, putar ulang setelah diperbaiki | Retry tanpa batas |
| 4 | Antrean terus memanjang. Apa yang kamu lakukan? | Cek laju masuk vs proses, tambah worker, cari bottleneck di belakang (penyedia, database), batasi laju masuk | Hanya menambah worker tanpa melihat bottleneck |
| 5 | Bagaimana kalau broker antrean mati? | Durable + persisten + replikasi/cluster, producer confirms, rencana saat broker tidak terjangkau (tolak atau simpan sementara) | Tidak sadar antrean adalah state |

**Pertanyaan lanjutan ("bagaimana kalau…"):** urutan pesan harus terjaga per pelanggan? Volume 100×? Satu pesan butuh 10 menit untuk diproses?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**B12: Observability Dasar + Capstone: URL Shortener**), kita menyatukan semua building block Level 1 dan belajar melihat apa yang terjadi di dalamnya lewat log, metrik, dan health check, termasuk panjang antrean. Konsep dari bab ini akan kembali di I05 (Kafka, pub/sub, dan jaminan pengiriman yang lebih rinci), I08 (retry dengan backoff, backpressure), dan A04 (outbox dan saga).

- Bacaan primer: dokumentasi RabbitMQ tentang [consumer acknowledgements and publisher confirms](https://www.rabbitmq.com/docs/confirms) dan [dead letter exchanges](https://www.rabbitmq.com/docs/dlx).
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian "Asynchronism" (message queues, task queues, back pressure)
  → *system-design* (karanpratapsingh): bab "Message Queues" dan "Publish-Subscribe"
  → *system-design-101* (ByteByteGo): kategori tentang message queue dan pola pengiriman pesan
  Sumber-sumber ini menjelaskan konsep dan jenis antrean. Bab ini menunjukkan lewat lab bahwa duplikat muncul dengan sendirinya saat worker crash, dan bahwa retry tanpa jeda mengirim semua pesan ke DLQ. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (papan pesanan restoran). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Slack 2017); angka sekunder tidak dipakai. (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Kotak Keamanan: data pribadi di pesan, halaman manajemen broker. (BL-09)
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
