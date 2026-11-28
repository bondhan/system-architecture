# A04 — Distributed Transactions: 2PC, Saga, Outbox, CDC

> **Level:** Advanced · **Estimasi:** Jalur Ringan ±4 jam, Jalur Dalam ±7 jam · **Prasyarat:** [A01](../01-kekeliruan-sistem-terdistribusi/README.md), [A03](../03-konsensus-raft/README.md), [B04](../../01-basic/04-desain-api-rest/README.md) (idempotency), [B11](../../01-basic/11-message-queue-async/README.md), [I06](../../02-intermediate/06-microservices-vs-modular-monolith/README.md)
> **Status:** 🟠 DRAF. Lab sudah dijalankan penulis di container Linux (Docker 29.9) pada 28-11-2026, tetapi belum diuji di mesin bersih 8 GB dan belum melewati pilot pembaca (BL-21).

> 🛤️ **Dua jalur (BL-22).** **Jalur Ringan:** teori, saga dengan kompensasi (naif vs saga, dengan dan tanpa crash), dan demo 2PC dengan `PREPARE TRANSACTION`. Kamu hanya menjalankan lab dan membaca kodenya. **Jalur Dalam:** tambahan outbox vs kirim langsung dengan crash, plus mengubah kode saga. Bagian khusus Jalur Dalam ditandai 🔬.

**Checklist progres** (centang saat selesai):
- [ ] Tebak dulu
- [ ] Baca teori
- [ ] Lab: naif vs saga
- [ ] Lab: 2PC
- [ ] 🔬 Lab: outbox
- [ ] Kuis cepat
- [ ] Latihan
- [ ] Flashcard diimpor

---

## 1. 🎯 Tujuan Belajar

A03 membuat beberapa node sepakat di **satu** grup data. Bab ini membahas masalah yang muncul begitu satu aksi bisnis menyentuh **beberapa** service dengan database masing-masing (I06): bayar di service pembayaran, pesan kursi di service kursi, kirim e-tiket di service notifikasi.

Setelah bab ini, kita bisa:
1. **Menjelaskan** mengapa transaksi database biasa tidak bisa mencakup beberapa service.
2. **Menguraikan** two-phase commit (2PC) dan menunjukkan mengapa ia memblokir saat koordinator mati.
3. **Merancang** saga dengan langkah kompensasi, orkestrasi atau koreografi, dan status yang tersimpan agar bisa pulih setelah crash.
4. **Menjelaskan** masalah *dual write* dan bagaimana transactional outbox serta CDC menyelesaikannya.
5. **Memilih** pola yang sesuai, termasuk pilihan "tidak memecah transaksi sama sekali".

## 2. 🤔 Pemanasan: Tebak Dulu

Toko Bu Sari menjual tiket konser. Ada 10 kursi dan 20 pembeli; setiap kursi diperebutkan dua orang. Alur pemesanan: (1) service bayar memotong saldo, (2) service kursi memesan kursi, (3) service kursi mengirim event ke service notifikasi untuk e-tiket.

1. Versi naif memanggil (1) lalu (2) dan selesai. Berapa pembeli yang uangnya terpotong tanpa mendapat kursi?
2. Versi saga menambahkan kompensasi: kalau (2) gagal, kembalikan uang. Orkestrator crash tepat setelah (1) untuk pesanan ke-5. Apa yang terjadi pada pesanan itu?
3. Service kursi commit ke database lalu crash sebelum mengirim event. Apakah e-tiketnya terkirim?
4. Dua database sudah menyatakan "siap commit" dalam 2PC, lalu koordinator mati. Apa yang terjadi pada baris yang mereka ubah?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **10.** Di lab: 20 pembayaran lunas, 10 kursi terisi, Rp500.000 terpotong tanpa kursi.
2. Orkestrator mencatat status saga di database sebelum setiap langkah. Setelah hidup lagi, ia melanjutkan saga yang terhenti. Di lab: `pemulihan p05: mulai → dibatalkan`. Pembayaran diulang dengan aman (idempotent), kursinya ternyata sudah diambil pesanan lain, jadi uang dikembalikan. Total: 0 pembayaran tanpa kursi.
3. **Tidak**, kalau event dikirim langsung setelah commit (lab: 1 notifikasi hilang). Dengan **outbox**, event ditulis dalam transaksi yang sama dan dikirim belakangan oleh relay: tidak ada yang hilang, tetapi bisa terkirim dua kali (lab: 1 duplikat, dibuang oleh penerima yang idempotent).
4. **Terkunci** sampai koordinator kembali dan memutuskan. Di lab, transaksi lain yang mencoba mengubah saldo yang sama menunggu sampai `lock timeout`, dan transaksi yang menggantung tetap ada **bahkan setelah Postgres di-restart**.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Pindah Rumah Lewat Tiga Toko

Kamu membeli kulkas: bayar di kasir toko A, minta pengiriman di jasa B, dan pasang di teknisi C. Tidak ada satu pihak yang bisa membatalkan semuanya sekaligus. Kalau B ternyata tidak bisa mengirim, kamu harus meminta uang kembali ke A secara terpisah. Kalau A tidak mencatat bahwa kamu sudah membayar, kamu bisa ditagih dua kali.

Di satu database, `BEGIN ... COMMIT` menjamin semua atau tidak sama sekali (ACID, I04). Begitu data tersebar di beberapa service, jaminan itu hilang. Setiap service hanya bisa menjamin transaksi lokalnya sendiri.

> **Transaksi terdistribusi** adalah satu aksi bisnis yang mengubah data di beberapa sistem yang terpisah, dan harus berakhir konsisten meskipun sebagian langkah gagal, jaringan terputus, atau proses crash di tengah jalan.

### 3.2 Two-Phase Commit (2PC)

Koordinator bertanya ke semua peserta:
1. **Fase prepare:** "Bisakah kamu commit?" Setiap peserta menulis perubahan ke disk, mengunci barisnya, dan menjawab ya atau tidak. Setelah menjawab ya, peserta **tidak boleh lagi** membatalkan sendiri.
2. **Fase commit:** kalau semua menjawab ya, koordinator mencatat keputusan dan memerintahkan semua commit. Kalau ada yang menolak, semua dibatalkan.

```mermaid
sequenceDiagram
    participant K as Koordinator
    participant B as DB bayar
    participant S as DB kursi
    K->>B: PREPARE
    K->>S: PREPARE
    B-->>K: siap (baris terkunci)
    S-->>K: siap (baris terkunci)
    Note over K: koordinator mati di sini
    Note over B,S: peserta tidak tahu harus commit atau rollback,<br/>baris tetap terkunci sampai koordinator kembali
```

Kelemahan 2PC:
- **Memblokir:** peserta yang sudah siap harus menunggu koordinator. Lab menunjukkannya dengan `PREPARE TRANSACTION` di PostgreSQL.
- **Latency:** dua putaran pesan dan penulisan ke disk di setiap peserta.
- **Ketersediaan:** semua peserta harus hidup. Satu yang mati menggagalkan seluruh transaksi.
- **Dukungan terbatas:** broker pesan dan API pihak ketiga umumnya tidak ikut 2PC.

Dokumentasi PostgreSQL sendiri menyatakan bahwa `PREPARE TRANSACTION` tidak dimaksudkan untuk dipakai langsung oleh aplikasi; tujuannya agar *transaction manager* eksternal bisa menjalankan transaksi global. Transaksi yang sudah di-prepare tetap memegang semua kuncinya.

2PC tetap dipakai di dalam sistem yang mengendalikan semua pesertanya, misalnya database terdistribusi yang menggabungkan 2PC dengan konsensus (A03) agar koordinatornya tidak menjadi titik tunggal kegagalan.

### 3.3 Saga

**Saga** adalah urutan transaksi lokal. Setiap langkah punya **kompensasi** yang membatalkan efeknya secara bisnis. Kalau langkah ke-k gagal, jalankan kompensasi langkah k−1 sampai 1. Istilah ini berasal dari makalah Hector Garcia-Molina dan Kenneth Salem, "Sagas", SIGMOD 1987. *[High confidence untuk judul, penulis, dan tahun; halaman ACM tidak bisa dibuka penulis untuk memeriksa ulang.]*

| Langkah | Aksi | Kompensasi |
|---|---|---|
| 1 | Potong saldo | Kembalikan dana |
| 2 | Pesan kursi | (langkah terakhir yang bisa gagal; tidak perlu kompensasi) |
| 3 | Kirim e-tiket | Tidak ada; tidak bisa "tidak mengirim". Taruh langkah yang tidak bisa dibatalkan di akhir |

Dua cara mengoordinasikan saga (BL-37, I06):
- **Orkestrasi:** satu orkestrator memberi tahu setiap peserta apa yang harus dilakukan. Alur terlihat di satu tempat, mudah dipantau (lab).
- **Koreografi:** setiap service menerbitkan event dan service lain bereaksi. Tidak ada pusat, tetapi alur tersebar dan sulit dilacak.

Syarat agar saga benar:
1. **Status saga disimpan** sebelum dan sesudah setiap langkah, agar bisa dilanjutkan setelah crash.
2. **Setiap langkah dan kompensasi idempotent**, karena pemulihan akan mengulangnya. Di lab, debit memakai ID pesanan sebagai kunci (B04): diulang berapa kali pun, saldo hanya terpotong sekali. Refund untuk pembayaran yang tidak ada juga dianggap sukses.
3. **Kompensasi tidak boleh gagal permanen.** Ulangi sampai berhasil; kalau benar-benar tidak bisa, eskalasi ke manusia.

Kelemahan utama: **tidak ada isolasi.** Di antara langkah 1 dan kompensasinya, orang lain bisa melihat saldo yang sudah terpotong. Tanggulangi dengan status perantara yang terlihat (misalnya "menunggu"), *semantic lock*, atau urutan langkah yang mengurangi dampak.

### 3.4 Dual Write dan Transactional Outbox

Service kursi harus melakukan dua hal: commit ke database dan menerbitkan event. Keduanya tidak bisa berada dalam satu transaksi.
- **Commit dulu, lalu kirim:** crash di antaranya → event hilang (lab: 1 e-tiket tidak pernah terkirim).
- **Kirim dulu, lalu commit:** commit gagal → event untuk sesuatu yang tidak pernah terjadi.

**Transactional outbox:** tulis event ke tabel `outbox` di database service itu, **dalam transaksi yang sama** dengan perubahan datanya. Proses terpisah (relay) membaca outbox dan menerbitkan event, lalu menandainya terkirim. Karena relay bisa crash setelah mengirim dan sebelum menandai, pengiriman bersifat **at-least-once**: penerima harus idempotent (B11).

```mermaid
flowchart LR
    S[Service kursi] -->|"1 transaksi: UPDATE kursi + INSERT outbox"| DB[(DB kursi)]
    R[Relay / CDC] -->|"2. baca outbox"| DB
    R -->|"3. kirim event"| N[Notifikasi<br/>buang duplikat per ID]
    R -->|"4. tandai terkirim"| DB
```

**CDC (Change Data Capture)** membaca log transaksi database (WAL di PostgreSQL, binlog di MySQL) dan menerbitkan setiap perubahan sebagai event. Debezium adalah alat CDC yang umum. Dengan CDC, relay tidak perlu mem-polling tabel: setiap baris baru di outbox langsung terbaca dari log. Lab memakai polling setiap 200 ms agar tetap kecil.

### 3.5 Memilih Pola

| Situasi | Pilihan |
|---|---|
| Data bisa tetap di satu database | **Satu transaksi lokal.** Pertimbangkan ulang batas service (I06) |
| Semua peserta database yang mendukung XA, latency tidak kritis, volume rendah | 2PC lewat transaction manager |
| Langkah melibatkan service atau API pihak ketiga | Saga dengan orkestrasi dan status tersimpan |
| Service mengubah data dan menerbitkan event | Outbox + relay atau CDC; penerima idempotent |
| Alur panjang berhari-hari (persetujuan, pengiriman) | Saga di mesin workflow (Temporal, AWS Step Functions) |

## 4. 🏭 Contoh Penerapan Nyata

**Debezium: outbox pattern (2019).** Gunnar Morling menulis bahwa sebuah service tidak bisa memiliki satu transaksi yang mencakup database service itu dan Apache Kafka, sehingga data bisa tersimpan di database lokal tanpa pesan yang terkirim ke Kafka. Solusinya adalah tabel "outbox" di database service: dalam transaksi yang sama, sebuah record yang mewakili event yang akan dikirim dimasukkan ke tabel itu, dan proses asinkron memantau tabel untuk entri baru. Artikel itu memakai Debezium untuk membaca log PostgreSQL dan menerbitkan baris outbox ke Kafka.
Sumber: ["Reliable Microservices Data Exchange With the Outbox Pattern"](https://debezium.io/blog/2019/02/19/reliable-microservices-data-exchange-with-the-outbox-pattern/), Debezium Blog, 19 Februari 2019.

**Saga di microservices.io.** Chris Richardson mendefinisikan saga sebagai urutan transaksi lokal yang dikoordinasikan secara andal, di mana perubahan dari langkah yang sudah selesai dibatalkan dengan transaksi kompensasi. Ia membedakan koreografi (setiap transaksi lokal menerbitkan event yang memicu transaksi lokal di service lain) dan orkestrasi (orkestrator memberi tahu peserta transaksi lokal mana yang dijalankan), dan mencatat dua kelemahan: tidak ada isolasi dan tidak ada rollback otomatis.
Sumber: ["Pattern: Saga"](https://microservices.io/patterns/data/saga.html), microservices.io.

**PostgreSQL tentang 2PC.** Dokumentasi `PREPARE TRANSACTION` memperingatkan bahwa transaksi yang di-prepare tetap memegang semua kuncinya, dan menyarankan fitur ini dimatikan (`max_prepared_transactions = 0`) kalau tidak ada transaction manager.
Sumber: [PostgreSQL 16: PREPARE TRANSACTION](https://www.postgresql.org/docs/16/sql-prepare-transaction.html).

☁️ **Di cloud:** mesin workflow untuk saga: AWS Step Functions, Azure Durable Functions, Google Cloud Workflows; CDC terkelola: AWS DMS, Google Datastream, Azure Event Hubs dengan Debezium. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Pertanyaan pertama:** apakah data ini benar-benar harus di service berbeda? Transaksi lokal selalu lebih sederhana.
- **ID pesanan dibuat di awal** dan dibawa ke setiap langkah sebagai idempotency key.
- **Simpan status saga sebelum memanggil langkah berikutnya**, dan jalankan pemulihan berkala untuk saga yang macet.
- **Urutkan langkah:** yang paling mungkin gagal atau bisa dibatalkan di depan; yang tidak bisa dibatalkan (kirim email, transfer ke bank luar) di akhir.
- **Bedakan "gagal" dari "tidak tahu".** Timeout ke service bayar berarti status tidak diketahui (A01); lab membalas `tertunda` dan membiarkan pemulihan menyelesaikannya.
- **Pantau saga yang macet:** jumlah per status dan umur tertua adalah metrik yang berguna (A10).
- 🔐 **Kotak Keamanan:** endpoint kompensasi (refund) adalah sasaran penyalahgunaan. Batasi hanya untuk orkestrator (mTLS atau token service, A11), periksa bahwa pembayaran memang ada dan belum dikembalikan (lab melakukannya dengan `status='lunas'`), dan catat setiap refund untuk audit. Isi outbox bisa berisi data pribadi; perlakukan sama dengan data utama dan hapus setelah terkirim. Kata sandi database di lab ada di `.env.example` dan hanya untuk mesin lokal.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Panggil service berurutan, kalau gagal tampilkan pesan galat" | Langkah yang sudah berhasil tidak batal sendiri (lab naif: Rp500.000 terpotong tanpa kursi) |
| "Saga sama dengan rollback" | Kompensasi adalah aksi bisnis baru; orang lain mungkin sudah melihat efeknya |
| "2PC menjamin konsistensi tanpa masalah" | Konsisten, tetapi memblokir saat koordinator mati dan transaksi menggantung bertahan setelah restart |
| "Kirim event setelah commit sudah aman" | Crash di antaranya menghilangkan event (lab: 1 hilang) |
| "Outbox memberi exactly-once" | At-least-once; penerima tetap harus membuang duplikat (lab: 1 duplikat) |

## 7. 🛠️ Hands-on (Go + PostgreSQL + Docker)

**Skenario:** empat service Go dalam satu binary (`bayar`, `kursi`, `pesanan`, `notifikasi`) dengan database masing-masing di satu server PostgreSQL. 20 pengguna memesan 10 kursi; pengguna 1–10 dan 11–20 memperebutkan kursi yang sama. `CRASH_SETELAH_BAYAR=N` mematikan orkestrator sekali tepat setelah pembayaran ke-N; `CRASH_KIRIM=N` mematikan service kursi sekali di titik pengiriman event. Docker menghidupkan proses yang crash lagi (`restart: unless-stopped`).
**Prasyarat:** Docker Desktop. Go tidak perlu dipasang. Lab memakai kurang dari 400 MB RAM dan tidak menerbitkan port ke mesin.
**Struktur:** [lab/](lab/) berisi `cmd/svc/main.go` (keempat service, saga, pemulihan, relay outbox), `cmd/alat/main.go` (skenario, audit, demo 2PC), `init.sql` (skema), `Dockerfile`, dan `docker-compose.yml`.

> PowerShell: ganti `MODE=saga docker compose ...` dengan `$env:MODE="saga"; docker compose ...`, dan hapus variabelnya (`Remove-Item Env:CRASH_SETELAH_BAYAR`) sebelum percobaan berikutnya.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke      # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Untuk empat kombinasi berikut, tebak jumlah "uang terpotong tanpa kursi": naif, saga, naif + crash, saga + crash.

### Langkah 3: Amati (naif vs saga)
`--force-recreate` membuat container baru sehingga penanda crash dari percobaan sebelumnya hilang.
```bash
MODE=naif docker compose up -d --wait --force-recreate pesanan
docker compose run --rm --no-deps alat jalankan
docker compose run --rm --no-deps alat audit
# ulangi dengan: MODE=saga, lalu MODE=naif CRASH_SETELAH_BAYAR=5, lalu MODE=saga CRASH_SETELAH_BAYAR=5
docker compose logs pesanan | grep -E "CRASH|pemulihan"
```

| Mode | Uang tanpa kursi | Pembayaran lunas | Status saga |
|---|---|---|---|
| naif | | | — |
| saga | | | |
| naif + crash di pesanan ke-5 | | | — |
| saga + crash di pesanan ke-5 | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Mode | Uang tanpa kursi | Pembayaran lunas | Status saga |
|---|---|---|---|
| naif | 10 (Rp500.000) | 20 | — |
| saga | 0 | 10 | selesai=10, dibatalkan=10 |
| naif + crash di pesanan ke-5 | 10 (Rp500.000) | 20 | — |
| saga + crash di pesanan ke-5 | 0 | 10 | selesai=10, dibatalkan=10 |

- Di semua kasus, saldo + pembayaran lunas = Rp2.000.000. Uang tidak hilang dari sistem; di mode naif ia hanya berada di tempat yang salah.
- Saga + crash: klien pesanan p05 menerima "koneksi putus". Log orkestrator: `CRASH: CRASH_SETELAH_BAYAR pada kejadian ke-5`, lalu dua detik kemudian `pemulihan p05: mulai → dibatalkan`. Crash terjadi setelah debit tetapi sebelum status `dibayar` tersimpan, jadi pemulihan mulai lagi dari `mulai`. Debit diulang tanpa memotong saldo kedua kali (idempotent), kursi 5 ternyata sudah diambil p15 selama orkestrator mati, dan uang p05 dikembalikan.
- Naif + crash: p05 terpotong tanpa kursi; kursi 5 jatuh ke p15.

</details>

### Langkah 4: Amati (2PC)
```bash
docker compose run --rm --no-deps alat 2pc siapkan    # fase 1 di dua database, lalu koordinator "mati"
docker compose run --rm --no-deps alat 2pc cek        # transaksi menggantung + coba ubah baris yang sama
docker compose restart db
docker compose run --rm --no-deps alat 2pc cek        # masih ada setelah restart?
docker compose run --rm --no-deps alat 2pc selesai    # koordinator pulih: COMMIT PREPARED
```

<details><summary>Hasil uji penulis</summary>

```
fase 1 selesai: kedua database PREPARED. Koordinator mati sebelum fase 2 (COMMIT).
transaksi yang menggantung (pg_prepared_xacts):
  tiket-u01-bayar di database bayar
  tiket-u01-kursi di database kursi
transaksi lain mengubah saldo u01: menunggu 2001 ms, hasil: ERROR: canceling statement due to lock timeout (SQLSTATE 55P03)
transaksi lain mengubah saldo u02 (baris lain): hasil error=<nil>
-- setelah restart Postgres: kedua transaksi masih menggantung, saldo u01 masih terkunci
fase 2 (koordinator pulih): COMMIT PREPARED. saldo u01 = 50000, kursi 1 = 2pc-u01
```
Baris lain tidak terpengaruh; baris yang disentuh transaksi menggantung tidak bisa diubah siapa pun sampai koordinator memutuskan, bahkan setelah database restart.

</details>

### 🔬 Langkah 5: Amati (kirim langsung vs outbox)
```bash
MODE=saga MODE_EVENT=langsung CRASH_KIRIM=3 docker compose up -d --wait --force-recreate kursi pesanan
docker compose run --rm --no-deps alat jalankan
docker compose run --rm --no-deps alat audit
# ulangi dengan MODE_EVENT=outbox CRASH_KIRIM=3, lalu MODE_EVENT=outbox tanpa crash
```

| Mode event | Notifikasi hilang | Duplikat |
|---|---|---|
| langsung + crash | | |
| outbox + crash | | |
| outbox tanpa crash | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Mode event | Notifikasi hilang | Duplikat |
|---|---|---|
| langsung + crash | 1 | 0 |
| outbox + crash | 0 | 1 |
| outbox tanpa crash | 0 | 0 |

- Langsung: kursi 3 ter-commit, lalu service kursi mati sebelum mengirim event. Saga pemulihan memanggil `/pesan` lagi, yang menjawab "sudah dipesan pesanan ini" (idempotent), sehingga pesanan selesai dengan benar, tetapi tidak ada yang tahu event-nya belum terkirim.
- Outbox: relay mati setelah mengirim event dan sebelum menandainya terkirim. Setelah hidup lagi, relay mengirim ulang. Penerima menyimpan 11 event, 10 unik.
- Selama service kursi mati, beberapa pesanan menerima jawaban `tertunda` dan diselesaikan oleh pemulihan saga. Audit tetap 0 uang tanpa kursi.

</details>

### Langkah 6: 🔥 Rusakkan Sistemnya
Setelah mengubah kode Go, bangun ulang dengan `docker compose up -d --build --wait` dan `docker compose build alat`.
1. **Debit tidak idempotent.** Di `peranBayar`, hapus `ON CONFLICT DO NOTHING` dan pemeriksaan `RowsAffected`, sehingga setiap panggilan memotong saldo. Jalankan saga + crash. Apa yang dilaporkan audit tentang saldo?
2. **Status tidak disimpan.** Di `lanjutkanSaga`, hapus semua `setStatus`. Jalankan saga + crash. Apa yang terjadi pada pesanan p05?
3. 🔬 **Penerima tidak idempotent.** Di `peranNotifikasi`, anggap setiap event di tabel `semua` sebagai e-tiket yang dikirim ke pembeli. Berapa pembeli yang menerima dua e-tiket di mode outbox + crash, dan bagaimana kamu mencegahnya tanpa tabel `unik`?

### Langkah 7: Refleksi
- Mengapa saga + crash tetap konsisten, padahal orkestrator mati di tengah pesanan?
- Di 2PC, siapa yang bisa memutuskan nasib transaksi yang menggantung, dan mengapa peserta tidak boleh memutuskan sendiri?
- Kapan duplikat lebih bisa diterima daripada kehilangan, dan kapan sebaliknya?

### Langkah 8: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra (🔬):** ubah saga menjadi koreografi: service bayar menerbitkan event `dibayar` lewat outbox, service kursi bereaksi dan menerbitkan `kursi_dipesan` atau `kursi_gagal`, dan service bayar mengembalikan dana saat menerima `kursi_gagal`. Bandingkan berapa banyak tempat yang harus kamu periksa untuk mengetahui status satu pesanan.

## 8. 🧠 Cara Mengingat

- **Analogi:** membeli kulkas lewat tiga toko. 2PC: ketiga toko menahan barang dan uang sampai mandor memberi aba-aba; kalau mandor pingsan, semua menunggu. Saga: setiap toko jalan sendiri, dan kalau ada yang gagal kamu meminta uang kembali satu per satu. Outbox: tulis di buku catatan toko bahwa kamu harus menelepon pembeli, lalu kasir menelepon dari buku itu.
- **Mnemonik:** **SIKU** → **S**impan status, **I**dempotent setiap langkah, **K**ompensasi untuk yang bisa dibatalkan, **U**rutkan yang tidak bisa dibatalkan di akhir.
- **Gambar mental:** diagram 2PC di 3.2 dan diagram outbox di 3.4.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Dua fase 2PC? | Prepare (semua berjanji dan mengunci), commit (koordinator memutuskan) |
| Kelemahan utama 2PC? | Memblokir saat koordinator mati; transaksi menggantung memegang kunci |
| Apa itu saga? | Urutan transaksi lokal, masing-masing dengan kompensasi |
| Orkestrasi vs koreografi? | Satu pengatur vs service bereaksi terhadap event satu sama lain |
| Kelemahan saga? | Tidak ada isolasi; kompensasi harus dirancang manual |
| Masalah dual write? | Commit DB dan kirim event tidak bisa atomik; salah satunya bisa hilang |
| Jaminan outbox? | At-least-once; penerima harus idempotent |
| Apa itu CDC? | Membaca log transaksi database dan menerbitkan perubahan sebagai event |

## 9. ✅ Key Takeaways

1. Transaksi lokal tidak mencakup beberapa service; cara terbaik sering kali adalah tidak memecah data yang harus konsisten bersama.
2. 2PC konsisten tetapi memblokir; pakai hanya di dalam sistem yang mengendalikan semua pesertanya.
3. Saga menukar isolasi dengan ketersediaan: simpan status, buat setiap langkah idempotent, dan rancang kompensasi.
4. Commit ke database dan kirim event tidak bisa atomik; outbox (dengan polling atau CDC) memindahkan masalahnya menjadi duplikat yang bisa dibuang.
5. Selalu audit dengan invarian bisnis (saldo + pembayaran = total awal, kursi = pembayaran lunas) untuk membuktikan desainmu benar.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Orkestrator saga crash setelah pembayaran berhasil dan sebelum mencatat statusnya. Saat pulih, ia mengulang pembayaran. Apa syarat agar ini aman?
   a) Tidak ada · b) Debit idempotent per ID pesanan · c) Pakai 2PC · d) Hapus pembayaran lama
2. Dalam 2PC, peserta sudah menjawab "siap" lalu koordinator hilang. Peserta sebaiknya…
   a) Commit sendiri · b) Rollback sendiri · c) Menunggu keputusan koordinator · d) Restart
3. Service menyimpan pesanan lalu menerbitkan event ke Kafka. Pola yang mencegah event hilang?
   a) Retry di klien · b) Transactional outbox · c) Cache · d) Load balancer
4. Langkah "kirim email konfirmasi" sebaiknya ditempatkan…
   a) Pertama · b) Di tengah · c) Terakhir, setelah semua langkah yang bisa gagal · d) Tidak penting
5. Mengapa penerima event dari outbox harus idempotent?
   a) Relay bisa mengirim ulang setelah crash · b) Kafka selalu menggandakan · c) Untuk keamanan · d) Tidak harus

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Untuk pemesanan hotel + tiket pesawat + sewa mobil, tulis langkah saga, kompensasi masing-masing, dan urutan terbaik. Mana yang tidak punya kompensasi yang sempurna (misalnya tiket non-refundable)? |
| ⭐⭐ Coding / Lab | Kerjakan "Rusakkan Sistemnya" nomor 1 dan 2, lalu kembalikan. 🔬 Ganti relay polling dengan `LISTEN/NOTIFY` PostgreSQL dan ukur latency dari commit sampai notifikasi diterima |
| ⭐⭐⭐ Desain | Rancang transfer antar-bank internal toko (saldo pembeli → saldo penjual) yang melewati dua service ledger. Sertakan ID transaksi, status, kompensasi, audit invarian harian, dan apa yang terjadi kalau kompensasi gagal tiga hari berturut-turut |

**Debat A vs B:** *Pilihan A:* gabungkan service bayar dan kursi ke satu database dengan satu transaksi lokal. *Pilihan B:* pertahankan dua service dengan saga. Untuk toko tiket dengan 3 developer, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-c · 3-b · 4-c · 5-a.

**Debat A vs B (analisis ringkas):** Dengan 3 developer, A hampir selalu lebih tepat: satu transaksi `BEGIN ... COMMIT` memberi semua-atau-tidak tanpa orkestrator, pemulihan, kompensasi, atau audit tambahan, dan modular monolith (I06) tetap bisa memisahkan kode. B layak saat pembayaran memang ditangani pihak lain (payment gateway), saat tim dan beban harus dipisah, atau saat regulasi mengharuskan data pembayaran di sistem terpisah. Saat langkahnya melibatkan pihak ketiga, saga tidak bisa dihindari.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Menjelaskan mengapa transaksi lokal tidak cukup | |
| 2PC dan masalah pemblokiran | |
| Saga dengan status tersimpan, idempotency, dan kompensasi | |
| Dual write dan outbox | |
| Memilih pola sesuai konteks | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Bagaimana menjaga konsistensi pesanan dan pembayaran di dua service? | Saga (orkestrasi), status tersimpan, idempotency key, kompensasi, audit | "Pakai transaksi" tanpa sadar lintas DB |
| 2 | Mengapa tidak pakai 2PC? | Memblokir, latency, ketersediaan, dukungan broker/API terbatas | "2PC tidak pernah dipakai" |
| 3 | Bagaimana menerbitkan event secara andal? | Outbox + relay/CDC, at-least-once, konsumen idempotent | "Kirim setelah commit" |
| 4 | Saga gagal di tengah dan kompensasi juga gagal. Lalu? | Ulangi dengan backoff, antrean saga macet, alert, intervensi manusia | Tidak memikirkan kasus ini |

**Pertanyaan lanjutan ("bagaimana kalau…"):** dua saga berebut kursi yang sama? Pembayaran lewat gateway pihak ketiga yang lambat 30 detik? Event harus berurutan per pesanan?

## 12. 🔗 Lanjut Belajar

Bab berikutnya, **A05: Storage Engine Internals**, turun satu lapis ke bawah: bagaimana sebuah database menyimpan data di disk (B-Tree, LSM-Tree, WAL), termasuk log yang dibaca CDC.

- Bacaan primer: [Debezium: outbox pattern](https://debezium.io/blog/2019/02/19/reliable-microservices-data-exchange-with-the-outbox-pattern/) (2019); [microservices.io: Saga](https://microservices.io/patterns/data/saga.html); [PostgreSQL 16: PREPARE TRANSACTION](https://www.postgresql.org/docs/16/sql-prepare-transaction.html).
- Makalah: Hector Garcia-Molina & Kenneth Salem, "Sagas", SIGMOD 1987.
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): tidak membahas saga secara khusus; bagian konsistensi dan asynchronism
  → *system-design* (karanpratapsingh): bab "Distributed Transactions", "Two-phase commit", dan "Sagas" *[perlu verifikasi judul bagian]*
  → *system-design-101* (ByteByteGo): panduan tentang 2PC, saga, dan pembayaran *[perlu verifikasi]*
  Bab ini menambahkan percobaan crash yang terukur dan demo 2PC yang memperlihatkan kunci yang menggantung. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (membeli kulkas lewat tiga toko). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Debezium 2019, microservices.io, dokumentasi PostgreSQL 16). (BL-06)
- [x] Jalur Ringan dan Jalur Dalam. (BL-22)
- [x] Orkestrasi vs koreografi. (BL-37)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Kotak Keamanan: endpoint refund, data pribadi di outbox. (BL-09)
- [x] Lab Go (BL-01) dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
