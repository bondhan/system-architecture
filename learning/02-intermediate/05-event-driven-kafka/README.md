# I05 — Event-Driven & Message Broker (Kafka)

> **Level:** Intermediate · **Estimasi:** ±5 jam · **Prasyarat:** [B11](../../01-basic/11-message-queue-async/README.md), [I02](../02-partitioning-sharding/README.md), [I04](../04-konsistensi-cap-pacelc/README.md)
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

Di B11, antrean RabbitMQ menyimpan pesan sampai diproses, lalu menghapusnya. Kafka bekerja dengan cara berbeda: pesan ditulis ke **log** yang disimpan berhari-hari, dan setiap pembaca mencatat sendiri sampai di mana ia sudah membaca. Perbedaan kecil ini membuat banyak hal baru mungkin: banyak sistem membaca event yang sama secara mandiri, event lama bisa dibaca ulang, dan urutan per kunci terjaga. Bab ini juga membahas jaminan pengiriman, termasuk apa yang sebenarnya dimaksud "exactly-once".

Setelah bab ini, kita bisa:
1. **Menjelaskan** topic, partition, offset, dan consumer group di Kafka.
2. **Membedakan** antrean kerja (B11) dan log event (Kafka): siapa menyimpan posisi baca, dan apa artinya.
3. **Menjelaskan** urutan pesan: terjaga per partisi (per kunci), tidak di seluruh topik.
4. **Menunjukkan** at-least-once dan at-most-once saat konsumen crash, dan menjelaskan batas "exactly-once" Kafka.
5. **Menjelaskan** event sourcing dan CQRS sebagai pola yang dibangun di atas log (Naik Level).

## 2. 🤔 Pemanasan: Tebak Dulu

Setiap pesanan di toko Bu Sari menerbitkan event "pesanan dibuat". Tiga sistem butuh event itu: **gudang** (menyiapkan barang), **notifikasi** (mengirim email), dan **analitik** (laporan), yang baru dibuat bulan depan.

Tulis jawabanmu sebelum lanjut:
1. Dengan antrean kerja dari B11, apa yang terjadi kalau gudang dan notifikasi membaca dari antrean yang sama?
2. Bulan depan, sistem analitik ingin membaca semua pesanan sejak awal bulan ini. Bisakah?
3. Gudang memakai 3 konsumen agar lebih cepat. Apakah urutan event milik satu pelanggan (dibuat, dibayar, dibatalkan) tetap terjaga?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. Setiap pesan hanya diterima **satu** konsumen, jadi gudang dan notifikasi akan saling merebut pesan; masing-masing hanya melihat sebagian. Di Kafka, setiap **consumer group** membaca semua event secara mandiri. Di lab, grup `gudang` dan grup `notifikasi` sama-sama memproses 300 dari 300 event.
2. **Bisa di Kafka**, selama event masih dalam masa simpan (*retention*). Grup baru mulai membaca dari offset paling awal. Antrean B11 sudah menghapus pesan setelah di-ack.
3. **Ya, kalau event diberi kunci** (misalnya ID pelanggan). Semua event dengan kunci yang sama masuk partisi yang sama, dan satu partisi hanya dibaca satu konsumen dalam satu grup. Di lab: 0 event salah urut per pelanggan. Urutan **antar-pelanggan** tidak dijamin.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Satu Berita, Banyak Pendengar

Bayangkan papan pengumuman koperasi. Dengan antrean kerja (B11), setiap pengumuman adalah kertas yang **diambil** oleh orang pertama yang membacanya. Orang kedua tidak pernah melihatnya. Dengan log, pengumuman ditempel berurutan di buku harian yang tidak pernah disobek. Setiap orang menyimpan pembatas bukunya sendiri, sehingga bendahara, sekretaris, dan pengawas bisa membaca semua pengumuman dengan kecepatan masing-masing, dan anggota baru bisa membaca dari halaman pertama.

> **Apache Kafka** adalah platform *event streaming* yang menyimpan event dalam **log**: urutan catatan yang hanya bisa ditambah di ujung (*append-only*), disimpan untuk jangka waktu tertentu, dan dibaca oleh banyak pembaca yang masing-masing mencatat posisinya sendiri.

### 3.2 Konsep Inti

#### Topic, Partition, Offset

```mermaid
flowchart LR
    P[Produsen] -->|"kunci p1 → partisi 1"| T
    subgraph T["Topik 'pesanan'"]
      P0["Partisi 0: [0][1][2][3]…"]
      P1["Partisi 1: [0][1][2][3][4][5]…"]
      P2["Partisi 2: [0][1]…"]
    end
    T --> G1["Grup 'gudang'<br/>konsumen A ← partisi 0<br/>konsumen B ← partisi 1<br/>konsumen C ← partisi 2"]
    T --> G2["Grup 'notifikasi'<br/>satu konsumen ← semua partisi"]
```

- **Topic** adalah nama aliran event, misalnya `pesanan`.
- **Partition** adalah potongan topik. Setiap partisi adalah log terurut tersendiri, dan partisi-partisi bisa disimpan di broker berbeda (sharding, I02). Event dengan **kunci** yang sama selalu masuk partisi yang sama (`hash(kunci) mod jumlah_partisi`).
- **Offset** adalah nomor urut event di dalam satu partisi.

#### Consumer Group

- Dalam satu **grup**, setiap partisi dibaca oleh **tepat satu** konsumen. Konsumen membagi partisi di antara mereka. Konsumen yang lebih banyak dari partisi akan menganggur.
- **Grup yang berbeda** membaca topik yang sama secara mandiri, masing-masing dengan offset sendiri. Inilah pub/sub (B11) di Kafka.
- Saat konsumen bergabung, keluar, atau mati, partisi dibagi ulang (**rebalancing**). Konsumen yang mati baru dianggap mati setelah tidak memberi kabar selama `session.timeout.ms`.

#### Offset yang Di-commit Menentukan Jaminan

Setiap grup menyimpan offset terakhir yang sudah selesai ke Kafka (*commit*). Setelah crash, konsumen pengganti mulai dari offset yang di-commit itu.

| Urutan | Jaminan | Saat crash |
|---|---|---|
| Proses, lalu commit | **At-least-once** | Event sejak commit terakhir diproses ulang (lab: 10 ganda) |
| Commit, lalu proses | **At-most-once** | Event yang sudah di-commit tetapi belum diproses hilang (lab: 1 hilang) |

Sama seperti B11, pilihan yang umum adalah **at-least-once + konsumen idempotent** (lab: 0 ganda).

#### "Exactly-once" di Kafka: Batasnya

Kafka menawarkan dua fitur yang sering disebut "exactly-once":
1. **Produsen idempotent** (`enable.idempotence`): broker membuang duplikat yang terjadi karena produsen mengirim ulang setelah koneksi terganggu. Ini mencegah duplikat **di log**.
2. **Transaksi**: produsen menulis ke beberapa topik **dan** meng-commit offset konsumen dalam satu transaksi atomik. Konsumen yang memakai `isolation.level=read_committed` hanya melihat event dari transaksi yang selesai. Ini memberi pemrosesan tepat-sekali untuk pola **baca dari Kafka → proses → tulis ke Kafka**.

Batas pentingnya: jaminan itu berlaku **di dalam Kafka**. Begitu pemrosesan punya efek samping di luar Kafka (menulis ke database lain, mengirim email, memanggil API pembayaran), crash di tengah tetap bisa membuat efek itu terjadi dua kali. Untuk itu tetap butuh konsumen idempotent atau mekanisme khusus di sistem tujuan. Cara aman menyebutnya: "**effectively once** = at-least-once + pemrosesan idempotent" (BL-14).

#### Antrean (B11) vs Log (Kafka)

| | Antrean kerja (RabbitMQ) | Log (Kafka) |
|---|---|---|
| Setelah diproses | Pesan dihapus | Pesan tetap disimpan sampai masa simpan habis |
| Posisi baca | Disimpan broker per pesan (ack) | Disimpan per grup sebagai offset |
| Banyak sistem membaca | Butuh antrean terpisah per sistem | Cukup grup berbeda |
| Membaca ulang | Tidak bisa | Bisa: atur offset ke belakang |
| Urutan | Per antrean, mudah rusak dengan banyak worker | Per partisi (per kunci), terjaga |
| Pesan gagal diproses | DLQ bawaan, retry per pesan | Tidak ada DLQ bawaan; satu pesan macet menahan partisinya |
| Cocok untuk | Tugas yang dibagi ke worker | Event yang dibaca banyak sistem, aliran data, riwayat |

### 3.3 Variasi dan Tradeoff

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **Sedikit partisi** | Sederhana; urutan lebih luas | Paralelisme konsumen terbatas (maks. = jumlah partisi) | Topik bervolume kecil |
| **Banyak partisi** | Paralelisme tinggi | Overhead broker; menambah partisi mengubah pemetaan kunci (I03) | Topik bervolume besar |
| **Kunci = ID entitas** (pelanggan, pesanan) | Urutan per entitas | Kunci yang sangat aktif menjadi partisi panas (lab: 10 kunci → 30/90/180 event per partisi) | Event yang urutannya penting |
| **Tanpa kunci** | Sebaran rata | Tidak ada jaminan urutan | Log aktivitas, metrik |
| **Retensi panjang** | Bisa membaca ulang jauh ke belakang | Disk besar | Sumber kebenaran, event sourcing |

### 3.4 Angka yang Perlu Diingat

*Hasil lab: satu broker, topik 3 partisi, 10 kunci pelanggan.*

| Besaran | Nilai | Asal |
|---|---|---|
| Sebaran 300 event, 10 kunci, 3 partisi | 90 / 180 / 30 | Lab: kunci sedikit → timpang |
| Grup kedua membaca topik yang sama | 300 dari 300 | Lab |
| Rebalancing saat satu konsumen berhenti | 0 hilang, 0 ganda | Lab |
| Crash, at-least-once (commit per 20 event) | 0 hilang, 10 ganda | Lab |
| Crash, at-least-once + idempotent | 0 hilang, 0 ganda | Lab |
| Crash, at-most-once | 1 hilang, 0 ganda | Lab |

> 🔎 **Naik Level (opsional): Event Sourcing & CQRS (BL-34).** Dalam **event sourcing**, sumber kebenaran bukan tabel berisi keadaan terakhir ("saldo = 70.000"), tetapi log semua event yang pernah terjadi ("setor 100.000", "tarik 30.000"). Keadaan saat ini dihitung dengan memutar ulang event. Keuntungannya: riwayat lengkap untuk audit, dan kemampuan membangun tampilan baru dari masa lalu (seperti grup `analitik` di lab). Kerugiannya: skema event sulit diubah, dan memutar ulang jutaan event butuh *snapshot*. **CQRS** (*Command Query Responsibility Segregation*) memisahkan model tulis (perintah yang menghasilkan event) dari model baca (tabel yang dioptimalkan untuk query, dibangun dari event). Model baca bersifat eventual (I04). Coba rancang: dari topik `pesanan` di lab, bangun tabel "total belanja per pelanggan" sebagai model baca, lalu pikirkan apa yang terjadi saat event yang sama diproses dua kali.

## 4. 🏭 Contoh Penerapan Nyata

**LinkedIn dan log sebagai pusat data (2013).** Kafka lahir di LinkedIn. Jay Kreps, salah satu pembuatnya, menulis esai panjang yang menjelaskan gagasan di baliknya: log, yaitu urutan catatan yang hanya bisa ditambah dan terurut menurut waktu, adalah abstraksi penyimpanan paling sederhana, dan cocok untuk menyatukan berbagai aliran data di sebuah perusahaan. Di LinkedIn, Kafka dipakai sebagai log publish-subscribe pusat yang menghubungkan aplikasi, pemrosesan aliran data, dan pemuatan data ke Hadoop. Alih-alih setiap sistem tersambung langsung ke setiap sistem lain, semuanya menulis dan membaca dari log bersama.
Sumber: Jay Kreps, ["The Log: What every software engineer should know about real-time data's unifying abstraction"](https://engineering.linkedin.com/distributed-systems/log-what-every-software-engineer-should-know-about-real-time-datas-unifying), LinkedIn Engineering, 16 Desember 2013.

**Transaksi Kafka dan batas "exactly-once" (2017).** Sejak versi 0.11, Kafka mendukung produsen idempotent dan transaksi. Penjelasan resmi fitur ini menegaskan bahwa transaksi dirancang untuk aplikasi baca-proses-tulis di dalam Kafka: offset konsumen dan hasil tulisan di-commit sebagai satu unit atomik, dan konsumen `read_committed` hanya membaca dari transaksi yang selesai. Dokumentasi tentang jaminan pengiriman Kafka juga mengingatkan bahwa klaim exactly-once sering tidak memperhitungkan kegagalan produsen atau konsumen di luar sistem, dan menyarankan mekanisme seperti pengelolaan offset otomatis Kafka Connect untuk sistem lain.
Sumber: Apurva Mehta & Jason Gustafson, ["Transactions in Apache Kafka"](https://www.confluent.io/blog/transactions-apache-kafka/), Confluent Blog, 2017; dokumentasi [Kafka Message Delivery Guarantees](https://docs.confluent.io/kafka/design/delivery-semantics.html) dan bagian "Message Delivery Semantics" di [dokumentasi Apache Kafka](https://kafka.apache.org/documentation/#semantics). Penulis memeriksa ini pada November 2026 untuk BL-14.

☁️ **Di cloud:** Kafka terkelola: Amazon MSK, Confluent Cloud, Google Cloud Managed Service for Apache Kafka, Azure Event Hubs (kompatibel dengan protokol Kafka). Layanan streaming lain dengan konsep mirip: Amazon Kinesis, Google Pub/Sub. Nama layanan sering berubah; periksa dokumentasi resmi. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Pilih kunci partisi dari kebutuhan urutan.** Event milik satu pesanan atau satu pelanggan harus berkunci sama.
- **Hindari kunci yang terlalu sedikit atau terlalu panas.** Lab hanya memakai 10 kunci dan satu partisi mendapat 60% event.
- **Jumlah partisi menentukan paralelisme maksimum** dalam satu grup. Rencanakan dari awal; menambah partisi mengubah partisi tujuan sebagian kunci.
- **Commit offset setelah selesai memproses**, dan buat konsumen idempotent memakai ID event.
- **Pantau consumer lag** (offset akhir dikurangi offset grup) per partisi. Lag yang terus naik berarti konsumen tidak menyusul.
- **Tangani event yang gagal diproses** dengan topik "coba lagi" dan topik "mati" buatan sendiri, karena satu event macet menahan seluruh partisinya.
- **Jaga kompatibilitas skema event** (misalnya dengan schema registry dan aturan seperti B04: menambah field opsional aman, menghapus field tidak).
- 🔐 **Kotak Keamanan:** Kafka di lab tanpa autentikasi dan tanpa TLS. Di produksi: aktifkan TLS dan autentikasi (SASL atau mTLS), dan batasi siapa yang boleh menulis dan membaca topik tertentu dengan ACL. Ingat bahwa retensi panjang berarti data pribadi di dalam event ikut tersimpan lama, termasuk setelah pengguna meminta datanya dihapus. Simpan sesedikit mungkin data pribadi di event, atau rancang cara menghapusnya (misalnya kunci enkripsi per pengguna yang bisa dibuang).

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Kafka menjamin urutan" | Hanya per partisi. Event dengan kunci berbeda bisa diproses tidak berurutan |
| "Kafka menjamin exactly-once" | Untuk baca-proses-tulis di dalam Kafka dengan transaksi. Efek samping di luar Kafka tetap butuh idempotensi (BL-14) |
| "Tambah konsumen, makin cepat" | Konsumen melebihi jumlah partisi akan menganggur |
| "Kafka sama saja dengan RabbitMQ" | Log yang disimpan dan dibaca ulang vs antrean yang dihapus setelah diproses; pilihan desainnya berbeda |
| "Konsumen yang crash langsung digantikan" | Ia baru dianggap mati setelah session timeout; sampai saat itu partisinya tidak diproses |
| "Event lama selalu bisa dibaca ulang" | Hanya selama masa retensi |

## 7. 🛠️ Hands-on (Python + Kafka + Redis + Docker)

**Skenario:** topik `pesanan` dengan 3 partisi di Kafka satu node (mode KRaft). Produsen menerbitkan event berkunci pelanggan. Konsumen dalam beberapa grup memproses event dan mencatat hasilnya di Redis, sehingga event yang hilang, ganda, atau salah urut bisa dihitung.
**Prasyarat:** Docker Desktop. Lab memakai sekitar **900 MB RAM** (Kafka dibatasi heap 256 MB) dan unduhan image ±630 MB.
**Struktur:** [lab/](lab/) berisi `produsen.py`, `konsumen.py` (grup, jumlah konsumen, crash, mode commit, idempoten), `laporan.py` (hilang, ganda, salah urut, lag), dan `smoke_test.py`.

> 🔐 Port Kafka tidak diterbitkan ke host. Kalau kamu mengubah berkas `.py`, jalankan `docker compose build alat`.
> Pesan baris yang diawali `%4|` atau `%5|` adalah log pustaka klien Kafka (librdkafka), misalnya saat broker baru siap. Biasanya aman diabaikan.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Untuk setiap perintah di Langkah 3 dan 4, tebak: berapa event yang diproses setiap konsumen, berapa yang hilang, berapa yang ganda.

### Langkah 3: Amati
```bash
docker compose run --rm --no-deps alat produsen.py --pesanan 300

# satu grup, tiga konsumen
docker compose run --rm --no-deps alat konsumen.py --grup gudang --jumlah 3 --durasi 10
docker compose run --rm --no-deps alat laporan.py --grup gudang

# grup kedua membaca event yang sama
docker compose run --rm --no-deps alat konsumen.py --grup notifikasi --durasi 10
docker compose run --rm --no-deps alat laporan.py --grup notifikasi

# rebalancing: konsumen #0 berhenti di detik 3, 300 event baru terbit di detik 6
(sleep 6; docker compose run --rm --no-deps alat produsen.py --pesanan 300) &
docker compose run --rm --no-deps alat konsumen.py --grup gudang3 --jumlah 3 --berhenti 0:3 --durasi 16
docker compose run --rm --no-deps alat laporan.py --grup gudang3
```

| Percobaan | Event per konsumen | Hilang | Ganda | Salah urut |
|---|---|---|---|---|
| Grup `gudang`, 3 konsumen | | | | |
| Grup `notifikasi`, 1 konsumen | | | | |
| Rebalancing | | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Percobaan | Event per konsumen | Hilang | Ganda | Salah urut |
|---|---|---|---|---|
| Grup `gudang`, 3 konsumen | 90 / 180 / 30 (satu partisi per konsumen) | 0 | 0 | 0 |
| Grup `notifikasi`, 1 konsumen | 300 (ketiga partisi) | 0 | 0 | 0 |
| Rebalancing | #0: 180 lalu berhenti; #1: 630, mengambil alih partisi 0; #2: 90 | 0 | 0 | 0 |

Sebarannya timpang (90/180/30) karena hanya ada 10 kunci pelanggan dan beberapa kunci kebetulan jatuh di partisi yang sama. Dengan ribuan kunci, sebarannya mendekati rata.

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
Konsumen mencatat offset (commit) setiap 20 event. `--crash-setelah 50` membuat proses mati mendadak setelah 50 event. Setelah crash, jalankan konsumen lagi di grup yang sama.
```bash
# a. at-least-once
docker compose run --rm --no-deps alat konsumen.py --grup c1 --crash-setelah 50 --durasi 10
docker compose run --rm --no-deps alat konsumen.py --grup c1 --durasi 20
docker compose run --rm --no-deps alat laporan.py --grup c1

# b. at-least-once + konsumen idempotent
docker compose run --rm --no-deps alat konsumen.py --grup c2 --crash-setelah 50 --idempoten --durasi 10
docker compose run --rm --no-deps alat konsumen.py --grup c2 --idempoten --durasi 20
docker compose run --rm --no-deps alat laporan.py --grup c2

# c. at-most-once (commit sebelum memproses)
docker compose run --rm --no-deps alat konsumen.py --grup c3 --mode at-most-once --crash-setelah 50 --durasi 10
docker compose run --rm --no-deps alat konsumen.py --grup c3 --mode at-most-once --durasi 20
docker compose run --rm --no-deps alat laporan.py --grup c3
```

| Mode | Hilang | Ganda |
|---|---|---|
| a. at-least-once | | |
| b. at-least-once + idempotent | | |
| c. at-most-once | | |

<details><summary>Hasil uji penulis</summary>

| Mode | Hilang | Ganda |
|---|---|---|
| a. at-least-once | 0 | 10 (event 41–50 diproses ulang karena commit terakhir ada di event ke-40) |
| b. at-least-once + idempotent | 0 | 0 |
| c. at-most-once | 1 (event yang offset-nya sudah di-commit saat crash) | 0 |

Konsumen pengganti baru mulai bekerja setelah Kafka menyadari anggota lama mati (`session.timeout.ms` = 6 detik di lab). Dengan nilai bawaan (45 detik), partisi itu tidak diproses selama hampir satu menit setelah crash.

</details>

### Langkah 5: Refleksi
- Mengapa jumlah event ganda di skenario a tepat sama dengan jarak antara commit terakhir dan crash?
- Untuk email konfirmasi, mana yang lebih buruk: email ganda atau email hilang? Untuk pemotongan saldo?
- Grup baru `analitik` dibuat sekarang. Apa yang ia baca, dan apa yang membatasi seberapa jauh ke belakang ia bisa membaca?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** ubah `produsen.py` agar memakai 1.000 kunci pelanggan, lalu ulangi Langkah 3. Seberapa rata sebarannya sekarang? Lalu tambahkan partisi topik dari 3 menjadi 6 (`kafka-topics.sh --alter --partitions 6` dari dalam container `kafka`) dan terbitkan event baru: apakah event milik pelanggan yang sama sekarang bisa berada di dua partisi berbeda? Apa akibatnya bagi urutan?

## 8. 🧠 Cara Mengingat

- **Analogi:** buku harian pengumuman koperasi yang tidak pernah disobek. Setiap pengurus menyimpan pembatas bukunya sendiri (offset per grup). Halaman-halaman dibagi ke beberapa buku per kelompok anggota (partisi per kunci), sehingga cerita satu anggota selalu ada di buku yang sama dan terurut.
- **Mnemonik:** **T-P-O-G** → **T**opik, **P**artisi, **O**ffset, **G**rup. "Tiap Partisi Ordernya Ganteng" (urutan terjaga per partisi).
- **Gambar mental:** diagram di 3.2: satu topik dengan tiga partisi, dua grup yang membaca secara mandiri.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Apa itu partisi di Kafka? | Potongan topik; log terurut tersendiri |
| Event mana yang masuk partisi yang sama? | Event dengan kunci yang sama |
| Di mana urutan dijamin? | Hanya di dalam satu partisi |
| Berapa konsumen dalam satu grup yang membaca satu partisi? | Tepat satu |
| Bagaimana dua sistem membaca semua event yang sama? | Pakai consumer group yang berbeda |
| Proses lalu commit menghasilkan jaminan apa? | At-least-once |
| Commit lalu proses menghasilkan jaminan apa? | At-most-once |
| Batas exactly-once Kafka? | Berlaku untuk baca-proses-tulis di dalam Kafka dengan transaksi; efek samping eksternal tetap butuh idempotensi |
| Apa itu consumer lag? | Offset akhir partisi dikurangi offset yang sudah di-commit grup |
| Apa itu event sourcing? | Menyimpan semua event sebagai sumber kebenaran; keadaan dihitung dengan memutar ulang |

## 9. ✅ Key Takeaways

1. Kafka menyimpan event dalam log yang tidak dihapus setelah dibaca; setiap consumer group mencatat offset-nya sendiri.
2. Grup berbeda membaca event yang sama secara mandiri; konsumen dalam satu grup membagi partisi.
3. Urutan hanya terjaga per partisi. Beri kunci pada event yang urutannya penting.
4. Proses lalu commit = at-least-once; commit lalu proses = at-most-once. Konsumen idempotent mengubah at-least-once menjadi "effectively once".
5. Exactly-once Kafka berlaku di dalam Kafka; efek samping di luar tetap butuh idempotensi.
6. Jumlah partisi membatasi paralelisme, dan kunci yang terlalu sedikit membuat partisi timpang.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Topik dengan 4 partisi, grup dengan 6 konsumen. Berapa konsumen yang menganggur?
   a) 0 · b) 2 · c) 4 · d) 6
2. Event "dibayar" untuk pesanan #42 diproses sebelum event "dibuat" untuk pesanan yang sama. Penyebab paling mungkin?
   a) Kafka rusak · b) Event diterbitkan dengan kunci berbeda sehingga masuk partisi berbeda · c) Retensi terlalu pendek · d) Terlalu sedikit konsumen
3. Konsumen meng-commit offset setiap 100 event lalu crash di event ke-250. Dengan at-least-once, berapa event yang diproses ulang?
   a) 0 · b) 50 · c) 100 · d) 250
4. Pernyataan mana yang **benar** tentang exactly-once di Kafka?
   a) Menjamin email tidak terkirim dua kali · b) Menjamin baca-proses-tulis antar-topik Kafka diproses tepat sekali dengan transaksi · c) Aktif otomatis · d) Tidak ada di Kafka
5. Sistem analitik baru ingin membaca event 3 bulan lalu, tetapi retensi topik 7 hari. Apa yang terjadi?
   a) Bisa · b) Hanya bisa membaca 7 hari terakhir · c) Kafka error · d) Event lama diambil dari replika

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Rancang topik untuk aplikasi ojek online: event apa saja, kunci partisi apa untuk masing-masing, berapa partisi, dan grup konsumen apa saja yang membacanya |
| ⭐⭐ Coding / Lab | Kerjakan tantangan ekstra (1.000 kunci, lalu 6 partisi). Tulis skrip yang mendeteksi pelanggan yang event-nya kini tersebar di lebih dari satu partisi |
| ⭐⭐⭐ Desain | Rancang alur "pesanan → gudang → pengiriman → notifikasi" dengan Kafka untuk 5.000 pesanan per detik. Tentukan topik dan kunci, jaminan pengiriman di setiap langkah, cara menangani event yang gagal diproses tanpa menahan partisi, dan cara membangun ulang tabel laporan dari event |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar satu topik dengan 3 partisi, dua consumer group (satu dengan 3 konsumen, satu dengan 1 konsumen), dan tunjukkan offset masing-masing grup. Lalu gambar garis waktu "proses → commit" dan "commit → proses" dengan titik crash, dan tandai event yang ganda atau hilang.

**Debat A vs B:** *Pilihan A:* RabbitMQ (B11). *Pilihan B:* Kafka. Untuk mengirim email konfirmasi pesanan saja, dengan 50 pesanan per menit, mana yang kamu pilih? Bagaimana kalau kebutuhannya berubah menjadi "event pesanan dibaca oleh 5 sistem, termasuk sistem baru di masa depan"? Tulis alasanmu, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-b · 3-b (commit terakhir di event 200) · 4-b · 5-b.

**Debat A vs B (analisis ringkas):** untuk satu tugas (kirim email) dengan volume kecil, RabbitMQ lebih sederhana: retry per pesan dan DLQ bawaan, tanpa mengelola partisi dan offset. Saat event yang sama dibaca 5 sistem, termasuk yang belum ada, Kafka lebih cocok: setiap sistem menjadi grup baru yang bisa membaca dari awal, dan penerbit tidak perlu tahu siapa pembacanya. Banyak perusahaan memakai keduanya: Kafka untuk event bisnis, antrean untuk tugas.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Kunci partisi dipilih dari kebutuhan urutan | |
| Jaminan pengiriman dan idempotensi disebut | |
| Batas exactly-once disebut dengan benar | |
| Penanganan event gagal dan lag disebut | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Jelaskan topic, partition, consumer group | Log per partisi, kunci menentukan partisi, satu konsumen per partisi per grup, grup mandiri | Menyamakan dengan antrean biasa |
| 2 | Bagaimana menjaga urutan event per pesanan? | Kunci = ID pesanan; urutan per partisi; konsumen memproses partisi secara berurutan | "Kafka menjaga urutan global" |
| 3 | Apakah Kafka exactly-once? | Produsen idempotent + transaksi + read_committed untuk Kafka-ke-Kafka; efek eksternal butuh idempotensi | "Ya, aktifkan saja" |
| 4 | Kapan Kafka, kapan RabbitMQ? | Log dan banyak pembaca vs tugas dan retry per pesan | Memilih satu untuk semua kasus |
| 5 | Konsumen tertinggal jauh (lag besar). Apa yang kamu lakukan? | Cek partisi panas, tambah konsumen sampai jumlah partisi, percepat pemrosesan, tambah partisi dengan hati-hati | "Tambah konsumen" tanpa batas |

**Pertanyaan lanjutan ("bagaimana kalau…"):** satu event selalu gagal diproses? Broker mati (replication factor)? Skema event harus berubah?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**I06: Microservices vs Modular Monolith**), kita membahas kapan sistem layak dipecah menjadi beberapa service, dan bagaimana service-service itu bekerja sama, termasuk lewat event seperti di bab ini. Konsep dari bab ini akan kembali di A04 (saga dan outbox di atas event), A07 (stream processing di atas Kafka), dan I12 (menjalankan konsumen di Kubernetes).

- Bacaan primer: [dokumentasi Apache Kafka](https://kafka.apache.org/documentation/), bagian "Introduction" dan "Message Delivery Semantics".
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian "Asynchronism" (tidak membahas Kafka secara khusus)
  → *system-design* (karanpratapsingh): bab "Message Brokers", "Message Queues", "Publish-Subscribe", "Event-Driven Architecture", "Event Sourcing", dan "CQRS"
  → *system-design-101* (ByteByteGo): panduan tentang Kafka, jaminan pengiriman, dan event sourcing
  Karan membahas event sourcing dan CQRS sebagai bab tersendiri; bab ini menempatkannya sebagai Naik Level (BL-34). Beberapa ringkasan populer menyebut Kafka "exactly-once" tanpa batas; bab ini mengikuti dokumentasi resmi tentang batasnya (BL-14). Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (buku harian pengumuman koperasi). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (LinkedIn 2013, transaksi Kafka 2017). (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Exactly-once diverifikasi ke dokumentasi; "effectively once" diajarkan; lab menunjukkan duplikasi. (BL-14)
- [x] Event sourcing & CQRS sebagai Naik Level. (BL-34)
- [x] Kotak Keamanan: autentikasi, ACL, data pribadi dengan retensi panjang. (BL-09)
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
