# I01 — Replikasi Database

> **Level:** Intermediate · **Estimasi:** ±5 jam · **Prasyarat:** [B05](../../01-basic/05-database-relasional-indexing/README.md), [B09](../../01-basic/09-scalability-vertical-horizontal/README.md), [B12](../../01-basic/12-observability-capstone-url-shortener/README.md)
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

Di capstone B12, database adalah satu-satunya komponen yang kematiannya langsung membuat sistem gagal. Replikasi menyimpan salinan database yang sama di beberapa server. Salinan itu bisa melayani bacaan dan bisa mengambil alih saat server utama mati. Masalahnya, salinan selalu sedikit terlambat dari aslinya, dan keterlambatan itu punya akibat yang bisa dilihat pengguna.

Setelah bab ini, kita bisa:
1. **Menjelaskan** replikasi leader-follower (primary-replica) dan cara kerjanya lewat aliran WAL.
2. **Mengukur** *replication lag* dan menjelaskan mengapa pengguna bisa tidak melihat tulisannya sendiri.
3. **Menerapkan** tiga cara menjamin *read-your-writes*.
4. **Membandingkan** replikasi asinkron dan sinkron dari sisi kehilangan data dan ketersediaan.
5. **Menjalankan** failover manual dan menjelaskan apa yang hilang serta risikonya (*split-brain*).

## 2. 🤔 Pemanasan: Tebak Dulu

Toko Bu Sari menambah satu **replika** database. Semua tulisan masuk ke primary, dan halaman-halaman baca dilayani replika agar primary tidak terlalu sibuk. Replika biasanya tertinggal hanya **1–2 milidetik**.

Tulis jawabanmu sebelum lanjut:
1. Pelanggan mengubah alamat pengiriman, lalu halaman langsung memuat ulang profilnya dari replika. Seberapa sering ia melihat alamat yang lama?
2. Malam ini primary mati mendadak. Tim menjadikan replika sebagai primary baru. Apakah ada pesanan yang hilang?
3. Untuk menghindari kehilangan itu, tim mengubah replikasi menjadi **sinkron**: primary menunggu replika sebelum mengonfirmasi setiap tulis. Apa yang terjadi saat replika mati?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **Hampir selalu**, kalau bacaan dilakukan tepat setelah tulisan. Di lab, 98% bacaan langsung dari replika belum melihat data yang baru ditulis, walaupun lag-nya hanya ±1,5 ms, karena bacaan berikutnya terjadi lebih cepat dari itu. Lag kecil tetap lag.
2. **Bisa.** Tulisan yang sudah di-COMMIT di primary tetapi belum sampai ke replika hilang. Di lab, saat jalur replikasi terputus, 100 tulisan berhasil di primary, lalu primary dimatikan dan replika dipromosikan: **100 tulisan itu hilang**.
3. **Tulisan berhenti.** Primary menunggu replika yang tidak pernah menjawab. Di lab, setiap INSERT tertahan sampai klien membatalkannya, dan server memperingatkan bahwa transaksi sudah ter-COMMIT di primary tetapi belum tentu tereplikasi. Replikasi sinkron menukar kehilangan data dengan hilangnya ketersediaan tulis.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Satu Buku Besar

Kembali ke analogi koperasi di B05. Kalau buku besar hanya satu dan terbakar, semua catatan hilang. Kalau hanya satu bendahara yang boleh membacanya, antrean anggota yang ingin melihat saldo menjadi panjang. Koperasi yang lebih besar menyalin buku besar setiap hari ke kantor cabang. Anggota bisa melihat saldo di cabang, dan kalau kantor pusat terbakar, cabang bisa mengambil alih. Tapi salinan di cabang selalu sedikit tertinggal: transaksi pagi ini di pusat mungkin belum tercatat di cabang.

> **Replikasi** adalah menyimpan salinan data yang sama di beberapa server. Pada model **leader-follower** (*primary-replica*), semua tulisan masuk ke satu server utama (**primary**), lalu perubahannya dikirim ke satu atau lebih **replika** yang hanya melayani bacaan.

### 3.2 Konsep Inti

#### Cara Kerja: Aliran WAL

PostgreSQL menulis setiap perubahan ke **WAL** (*write-ahead log*) sebelum menerapkannya ke tabel (B05, Durability). Replikasi streaming mengirim isi WAL itu ke replika, yang menerapkannya ke salinan datanya sendiri.

```mermaid
sequenceDiagram
    participant K as Klien
    participant P as Primary
    participant R as Replika
    K->>P: INSERT ... ; COMMIT
    P->>P: tulis ke WAL (disk)
    alt asinkron
        P-->>K: COMMIT berhasil
        P->>R: kirim WAL (sesaat kemudian)
    else sinkron
        P->>R: kirim WAL
        R-->>P: WAL sudah ditulis ke disk
        P-->>K: COMMIT berhasil
    end
    R->>R: terapkan WAL ke tabel → data terlihat di replika
```

**Replication lag** adalah jarak antara keadaan primary dan replika, diukur dalam waktu atau posisi WAL. Lag bisa kecil (milidetik) saat semuanya normal, dan bisa membesar sampai menit saat replika sibuk, jaringan lambat, atau ada transaksi besar.

#### Akibat Lag: Read-Your-Writes

Jaminan **read-your-writes** berarti pengguna selalu melihat tulisannya sendiri. Replikasi asinkron tidak memberi jaminan ini kalau bacaan dikirim ke replika. Tiga cara memperbaikinya:

| Cara | Ide | Harga |
|---|---|---|
| **Baca dari primary setelah menulis** | Untuk pengguna yang baru menulis, kirim bacaannya ke primary selama beberapa detik (atau selamanya untuk data milik sendiri, seperti profil) | Sebagian bacaan kembali membebani primary |
| **Tunggu posisi WAL** | Setelah menulis, catat posisi WAL di primary; sebelum membaca dari replika, tunggu sampai replika mencapai posisi itu | Bacaan menunggu selama lag; butuh dukungan di aplikasi |
| **Replikasi sinkron dengan "remote apply"** | Primary baru mengonfirmasi setelah replika **menerapkan** perubahan | Setiap tulis membayar RTT ke replika, dan tulisan berhenti saat replika mati |

Perhatikan bahwa replikasi sinkron di PostgreSQL secara default (`synchronous_commit = on`) menunggu replika **menulis WAL ke disk**, bukan **menerapkannya**. Jadi replikasi sinkron biasa mencegah kehilangan data, tetapi belum menjamin read-your-writes dari replika. Untuk itu butuh `synchronous_commit = remote_apply`.

#### Asinkron vs Sinkron

| | Asinkron | Sinkron |
|---|---|---|
| COMMIT menunggu replika? | Tidak | Ya |
| Latency tulis | Tidak bertambah | Bertambah ±1 RTT ke replika (lab: 0,7 ms vs 1,3 ms per tulis di satu mesin) |
| Saat primary mati | Tulisan yang belum terkirim **hilang** | Tidak ada tulisan ter-COMMIT yang hilang |
| Saat replika mati | Primary tetap menerima tulisan | Tulisan **berhenti** sampai replika kembali atau mode diubah |
| Kompromi umum | — | *Semi-sinkron*: menunggu paling tidak satu dari beberapa replika, dengan batas waktu |

#### Failover dan Split-Brain

**Failover** adalah menjadikan replika sebagai primary baru saat primary lama mati (di PostgreSQL: `SELECT pg_promote()`). Langkah yang sering terlupakan:

1. **Pastikan primary lama benar-benar mati** atau terisolasi. Kalau ia hidup lagi dan masih menerima tulisan, ada dua primary bersamaan. Ini **split-brain**: dua riwayat data yang berbeda dan tidak bisa digabung otomatis (A01).
2. **Arahkan aplikasi ke primary baru**: DNS, IP virtual, atau layanan penemuan (*service discovery*).
3. **Hitung yang hilang.** Pada replikasi asinkron, ada jendela tulisan yang hilang. Di lab, primary baru melanjutkan ID dari 221, padahal primary lama sudah memakai ID 221–320 untuk data yang hilang. Kalau primary lama hidup lagi, ID yang sama menunjuk ke data berbeda.
4. **Bangun ulang primary lama sebagai replika** dari primary baru, jangan dihidupkan begitu saja.

Failover otomatis (dengan alat seperti Patroni untuk PostgreSQL atau orchestrator untuk MySQL) mempercepat langkah ini, tetapi harus bisa membedakan "primary mati" dari "jaringan ke primary putus". Itu masalah yang sulit (A01, A03).

#### Replikasi Bukan Backup

Replika menyalin **semua** perubahan, termasuk yang salah. `DELETE FROM pesanan` tanpa `WHERE` di primary juga terjadi di replika dalam milidetik. Backup (salinan pada titik waktu tertentu, dengan riwayat) tetap wajib, dan harus diuji dengan benar-benar memulihkannya.

### 3.3 Variasi dan Tradeoff

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **Leader-follower asinkron** | Tulis cepat; replika mati tidak mengganggu | Lag; kehilangan data saat failover | Default; skala baca dan siaga |
| **Leader-follower sinkron / semi-sinkron** | Tidak kehilangan tulisan ter-COMMIT | Tulis lebih lambat; ketersediaan tulis bergantung replika | Data uang, pesanan |
| **Replika tertunda** (*delayed replica*) | Jendela untuk menyelamatkan diri dari kesalahan manusia | Tidak berguna untuk baca biasa | Perlindungan tambahan di samping backup |
| **Multi-leader** | Tulis di beberapa lokasi | Konflik tulisan bersamaan harus diselesaikan | Multi-region (A08) |
| **Leaderless** (quorum) | Tidak ada failover; toleran node mati | Konsistensi diatur lewat R/W quorum, lebih rumit | Dynamo-style (A06) |

### 3.4 Angka yang Perlu Diingat

*Hasil satu mesin lab; di jaringan sungguhan, lag dan biaya sinkron sebanding dengan RTT ke replika (B02).*

| Besaran | Nilai | Asal |
|---|---|---|
| Lag normal di satu mesin | ±1,5 ms (median), maks ±24 ms | Lab |
| Bacaan langsung dari replika setelah tulis yang belum melihat data | 98% | Lab: bacaan lebih cepat dari lag |
| Waktu per "ubah lalu lihat": naif / baca primary / tunggu WAL | 0,9 / 0,7 / 2,4 ms | Lab, tanpa tunda |
| Sama, dengan replika tertunda 500 ms | 1,0 / 1,3 / 503 ms | Lab |
| Tulisan hilang saat failover asinkron setelah jalur terputus | semua yang ditulis selama putus (lab: 100) | Lab |

> 🔎 **Naik Level (opsional):** cari tahu apa itu *replication slot* di PostgreSQL. Slot mencegah primary menghapus WAL yang belum diterima replika. Apa untungnya, dan apa yang terjadi pada disk primary kalau replika mati berhari-hari sementara slot-nya masih ada? Ini contoh bagaimana fitur keamanan data bisa menjadi penyebab gangguan.

## 4. 🏭 Contoh Penerapan Nyata

**GitLab.com, Januari 2017: replikasi yang tertinggal, lalu data terhapus.** Lonjakan beban (sebagian karena spam) membuat replika database GitLab.com tertinggal jauh dari primary sehingga harus disalin ulang. Saat berusaha membangun ulang replika, seorang engineer menghapus direktori data dengan maksud membersihkan replika, tetapi perintah itu berjalan di server **primary**. Sebagian besar data hilang. Mekanisme backup yang mereka kira berjalan ternyata tidak menghasilkan backup yang bisa dipakai, dan pemulihan akhirnya memakai snapshot yang dibuat sekitar enam jam sebelumnya. Perubahan data (proyek, komentar, akun, issue) antara 17.20 dan 00.00 UTC tanggal 31 Januari hilang. GitLab menerbitkan postmortem terbuka yang sangat rinci.
Pelajaran untuk kita: replika bukan backup, prosedur membangun ulang replika adalah operasi berbahaya, dan backup yang belum pernah dipulihkan belum terbukti ada.
Sumber: ["Postmortem of database outage of January 31"](https://about.gitlab.com/blog/postmortem-of-database-outage-of-january-31/), GitLab Blog, 10 Februari 2017.

**GitHub dan failover MySQL (2018).** GitHub menjalankan MySQL dengan primary dan banyak replika di beberapa pusat data. Mereka menulis bagaimana mengganti mekanisme lama berbasis DNS dan IP virtual dengan **orchestrator** (mendeteksi primary yang mati dan menjalankan failover), **Consul** (memberi tahu aplikasi siapa primary yang baru), dan load balancer GLB (B08), dengan tujuan waktu gangguan yang singkat dan toleran terhadap terisolasinya satu pusat data. Dalam presentasi pendampingnya, mereka menyebut memakai replikasi **semi-sinkron** dengan batas waktu 500 ms, sehingga ada replika yang dijamin paling mutakhir untuk dipilih saat failover.
Sumber: ["MySQL High Availability at GitHub"](https://github.blog/2018-06-20-mysql-high-availability-at-github/), GitHub Blog, 20 Juni 2018; slide Shlomi Noach, ["MySQL High Availability at GitHub"](https://speakerdeck.com/shlominoach/mysql-high-availability-at-github) (2018). Detail semi-sinkron diambil dari slide; penulis belum membaca teks lengkap tulisan blognya.

☁️ **Di cloud:** replika baca dan failover terkelola tersedia di Amazon RDS/Aurora (read replica, Multi-AZ), Cloud SQL (read replica, high availability), dan Azure Database for PostgreSQL (read replica, zone-redundant HA). Periksa apakah replika siaga di layanan itu sinkron atau asinkron, karena itu menentukan apa yang hilang saat failover. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Pantau lag sebagai metrik** (`pg_stat_replication.replay_lag`) dan pasang alarm. Lag yang naik pelan-pelan adalah tanda replika tidak sanggup mengikuti.
- **Kirim bacaan milik pengguna sendiri ke primary**, dan bacaan umum (katalog, halaman publik) ke replika. Itu cara paling sederhana menghindari masalah read-your-writes.
- **Jangan kirim bacaan yang menentukan keputusan tulis ke replika**, misalnya "cek stok, lalu kurangi stok". Bacaan itu harus dari primary, di dalam transaksi yang sama (I04).
- **Latih failover secara berkala**, di jam kerja, dengan langkah tertulis. Failover pertama sebaiknya tidak terjadi saat insiden.
- **Pagari primary lama** (*fencing*) sebelum mempromosikan replika: matikan, putuskan jaringannya, atau cabut aksesnya.
- **Uji backup dengan memulihkannya.** Jadwalkan pemulihan rutin ke server terpisah dan bandingkan isinya.
- 🔐 **Kotak Keamanan:** pengguna replikasi (`replikator` di lab) bisa membaca seluruh isi database lewat aliran WAL. Beri kata sandi kuat, batasi alamat yang boleh tersambung di `pg_hba.conf`, dan enkripsi jalur replikasi (TLS) saat replika berada di jaringan lain. Replika berisi data yang sama sensitifnya dengan primary; amankan dan backup dengan aturan yang sama.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Lag 1 ms tidak berarti apa-apa" | Bacaan yang terjadi dalam 1 ms setelah tulis tetap melihat data lama. Di lab: 98% |
| "Replikasi sinkron menjamin replika selalu terbaru untuk dibaca" | Default PostgreSQL menunggu WAL ditulis ke disk replika, belum diterapkan. Read-your-writes butuh `remote_apply` |
| "Replika adalah backup" | Replika ikut menyalin kesalahan, termasuk penghapusan data |
| "Failover cukup menekan tombol promote" | Primary lama harus dipagari, aplikasi harus diarahkan ulang, dan kehilangan data harus dihitung |
| "Lebih banyak replika berarti tulis lebih cepat" | Replika hanya menambah kapasitas **baca**. Semua tulis tetap lewat satu primary; skala tulis butuh sharding (I02) |
| "Membatalkan query yang tertahan membatalkan COMMIT" | Pada replikasi sinkron, COMMIT sudah terjadi di primary; pembatalan hanya berhenti menunggu replika (lab Langkah 4) |

## 7. 🛠️ Hands-on (Python + PostgreSQL + Toxiproxy + Docker)

**Skenario:** satu primary dan satu replika PostgreSQL 16 dengan replikasi streaming. Jalur replikasi lewat Toxiproxy agar bisa diputus. Kita mengukur lag, menguji tiga cara read-your-writes, menjalankan failover asinkron, lalu melihat apa yang terjadi pada replikasi sinkron saat replika tidak terjangkau.
**Prasyarat:** Docker Desktop. Lab memakai sekitar 600 MB RAM.
**Struktur:** [lab/](lab/) berisi `init-primary.sh` (pengguna replikasi), `replika-entrypoint.sh` (salinan awal dengan `pg_basebackup`), `toxiproxy.json`, serta skrip Python: `cek.py` (peran dan status), `lag.py`, `ryw.py`, `tulis.py`, `mode.py` (sinkron/asinkron), `jaringan.py` (putus/sambung), dan `smoke_test.py`.

```mermaid
flowchart LR
    A[alat: skrip Python] -->|tulis| P[(primary)]
    A -->|baca| R[(replika)]
    P -- WAL --> T[Toxiproxy<br/>bisa diputus] -- WAL --> R
```

> 🔐 Port database tidak diterbitkan ke host sama sekali. Kata sandi di `.env.example` hanya untuk lab.
> Kalau kamu mengubah berkas `.py`, jalankan `docker compose build alat` sebelum menjalankannya lagi.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
docker compose run --rm --no-deps alat cek.py
```

### Langkah 2: Prediksi (tulis dulu!)
Tebak: (a) persentase bacaan langsung dari replika yang belum melihat tulisan baru, (b) waktu per "ubah lalu lihat" untuk ketiga mode `ryw.py`, dengan dan tanpa replika tertunda 500 ms, (c) jumlah tulisan yang hilang di Langkah 4.1.

### Langkah 3: Amati (lag dan read-your-writes)
```bash
docker compose run --rm --no-deps alat lag.py
docker compose run --rm --no-deps alat ryw.py --mode naif
docker compose run --rm --no-deps alat ryw.py --mode primary
docker compose run --rm --no-deps alat ryw.py --mode lsn

# replika sengaja menerapkan WAL 500 ms terlambat (meniru replika yang sibuk atau jauh)
TUNDA_REPLIKA=500ms docker compose up -d --wait
docker compose run --rm --no-deps alat lag.py --tulis 20
docker compose run --rm --no-deps alat ryw.py --mode naif --ulang 30
docker compose run --rm --no-deps alat ryw.py --mode primary --ulang 30
docker compose run --rm --no-deps alat ryw.py --mode lsn --ulang 30
docker compose up -d --wait     # kembalikan tanpa tunda
```

| Mode | Melihat data lama (tanpa tunda) | ms per ubah+lihat | Melihat data lama (tunda 500 ms) | ms per ubah+lihat |
|---|---|---|---|---|
| naif (baca replika) | | | | |
| baca primary setelah tulis | | | | |
| tunggu posisi WAL | | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

`lag.py` tanpa tunda: 197 dari 200 bacaan langsung (98%) belum melihat data; data muncul setelah median 1,5 ms (maks 23,7 ms). Dengan tunda 500 ms: 20 dari 20, median 500,5 ms.

| Mode | Melihat data lama (tanpa tunda) | ms per ubah+lihat | Melihat data lama (tunda 500 ms) | ms per ubah+lihat |
|---|---|---|---|---|
| naif (baca replika) | 94/100 | 0,9 | 30/30 | 1,0 |
| baca primary setelah tulis | 0/100 | 0,7 | 0/30 | 1,3 |
| tunggu posisi WAL | 0/100 | 2,4 | 0/30 | 502,8 |

Mode "tunggu WAL" benar, tetapi pengguna ikut menanggung lag. Mode "baca primary" benar dan cepat, dengan harga beban baca kembali ke primary.

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
1. **Failover asinkron dengan jalur yang sempat putus.**
   ```bash
   docker compose run --rm --no-deps alat jaringan.py putus
   docker compose run --rm --no-deps alat tulis.py --baris 100 --label saat-putus
   docker compose run --rm --no-deps alat cek.py
   docker compose kill primary
   docker compose exec replika psql -U lab -d toko -c "SELECT pg_promote()"
   docker compose run --rm --no-deps alat cek.py
   docker compose run --rm --no-deps alat tulis.py --host replika --baris 5 --label setelah-promote
   ```
   Bandingkan `baris` dan `id_maks` primary lama (sebelum dimatikan) dengan primary baru. ID berapa yang dipakai tulisan pertama setelah promote?
2. **Replikasi sinkron saat replika tidak terjangkau.** Mulai dari awal:
   ```bash
   docker compose down -v && docker compose up -d --wait
   docker compose run --rm --no-deps alat mode.py sinkron
   docker compose run --rm --no-deps alat tulis.py --baris 300 --label sinkron
   docker compose run --rm --no-deps alat mode.py asinkron
   docker compose run --rm --no-deps alat tulis.py --baris 300 --label asinkron
   docker compose run --rm --no-deps alat mode.py sinkron
   docker compose run --rm --no-deps alat jaringan.py putus
   docker compose run --rm --no-deps alat tulis.py --baris 5 --label sinkron-putus
   docker compose run --rm --no-deps alat cek.py
   docker compose run --rm --no-deps alat jaringan.py sambung
   docker compose run --rm --no-deps alat cek.py
   ```

<details><summary>Hasil uji penulis</summary>

**1. Failover asinkron.** Selama jalur putus, 100 tulisan berhasil di primary (`baris=320`), sedangkan replika berhenti di `baris=220`. Setelah primary dimatikan dan replika dipromosikan, primary baru berisi 220 baris: **100 tulisan ter-COMMIT hilang**. Tulisan baru setelah promote memakai ID mulai 221, ID yang di primary lama sudah dipakai untuk data lain. Kalau primary lama dihidupkan lagi tanpa dibangun ulang, ada dua versi "pesanan 221".

**2. Sinkron.** Tanpa gangguan, 300 tulis sinkron butuh ±0,4 s dan 300 tulis asinkron ±0,2 s di satu mesin. Setelah jalur diputus, setiap INSERT **tertahan** sampai klien membatalkannya setelah 3 detik, dan server mengirim `WARNING: canceling wait for synchronous replication due to user request`. `cek.py` menunjukkan 2 baris di primary dan 0 di replika: transaksi yang "dibatalkan" itu sudah ter-COMMIT di primary. Setelah jalur disambung, replika menyusul dan kedua server berisi 2 baris.

</details>

### Langkah 5: Refleksi
- Dari Langkah 4.1, berapa **RPO** (*recovery point objective*: berapa banyak data yang boleh hilang) sistem asinkron ini? Apa yang menentukannya?
- Di Langkah 4.2, apa yang dilihat pengguna checkout saat replika mati di mode sinkron? Bandingkan dengan Langkah 4.1. Mana yang lebih buruk untuk toko? Untuk bank?
- Mengapa tulisan yang "dibatalkan" di Langkah 4.2 tetap ada di primary? Apa bahayanya bagi klien yang mengira tulisannya gagal lalu mencoba lagi (B04)?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** tambahkan replika kedua (`replika2`) dan atur `synchronous_standby_names = 'ANY 1 (replika, replika2)'`. Putuskan jalur ke salah satu replika saja. Apakah tulisan masih berjalan? Inilah bentuk semi-sinkron yang dipakai banyak sistem produksi.

## 8. 🧠 Cara Mengingat

- **Analogi:** buku besar di kantor pusat dan salinannya di kantor cabang. Cabang melayani pertanyaan saldo, tetapi selalu sedikit tertinggal. Kalau pusat terbakar, cabang mengambil alih, dan transaksi yang belum sempat disalin hilang. Kalau setiap transaksi harus ditunggu sampai cabang mencatatnya (sinkron), pusat berhenti bertransaksi saat telepon ke cabang putus.
- **Mnemonik:** **L-R-F** → **L**ag selalu ada, **R**ead-your-writes harus dirancang, **F**ailover menghitung yang hilang.
- **Gambar mental:** diagram urutan asinkron vs sinkron di 3.2, dengan tanda silang di panah WAL ke replika.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Apa itu replikasi leader-follower? | Semua tulis ke primary, perubahan dikirim ke replika yang melayani baca |
| Apa itu replication lag? | Jarak (waktu/posisi WAL) antara primary dan replika |
| Tiga cara menjamin read-your-writes? | Baca dari primary setelah tulis; tunggu posisi WAL; sinkron dengan remote_apply |
| Asinkron: apa yang hilang saat failover? | Tulisan ter-COMMIT yang belum sampai ke replika |
| Sinkron: apa yang terjadi saat replika mati? | Tulisan berhenti (tertahan) sampai replika kembali atau mode diubah |
| Apa itu split-brain? | Dua server sama-sama menjadi primary dan menerima tulisan |
| Mengapa replika bukan backup? | Replika ikut menyalin kesalahan seperti penghapusan data |
| Apa yang ditambah replika: kapasitas baca atau tulis? | Hanya baca |
| Apa itu RPO? | Berapa banyak data (dalam waktu) yang boleh hilang saat bencana |

## 9. ✅ Key Takeaways

1. Replikasi leader-follower mengirim WAL dari primary ke replika. Replika menambah kapasitas baca dan menyediakan siaga, bukan kapasitas tulis.
2. Lag selalu ada. Bacaan langsung dari replika setelah tulis hampir pasti melihat data lama.
3. Read-your-writes harus dirancang: baca dari primary untuk data milik sendiri, atau tunggu posisi WAL.
4. Asinkron: tulis cepat dan tahan replika mati, tetapi kehilangan data saat failover. Sinkron: tidak kehilangan data, tetapi tulisan berhenti saat replika mati.
5. Failover yang benar memagari primary lama, mengarahkan ulang aplikasi, dan menghitung data yang hilang. Split-brain adalah risiko terbesar.
6. Replika bukan backup. Backup yang belum pernah dipulihkan belum terbukti ada.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Tim menambah 3 replika agar proses impor data (tulis) lebih cepat. Hasilnya?
   a) 4× lebih cepat · b) Tidak lebih cepat; semua tulis tetap lewat primary · c) 3× lebih cepat · d) Lebih lambat 3×
2. Halaman "pesanan saya" dibaca dari replika. Pengguna baru checkout dan tidak melihat pesanannya. Perbaikan paling sederhana?
   a) Tambah replika · b) Baca "pesanan saya" dari primary · c) Matikan replikasi · d) Naikkan RAM replika
3. Replikasi asinkron, primary mati. RPO-nya ditentukan oleh…
   a) Jumlah replika · b) Lag replika saat primary mati · c) Kecepatan CPU · d) Ukuran disk
4. Replikasi sinkron dengan satu replika. Replika mati karena disk penuh. Apa yang terjadi?
   a) Primary tetap menerima tulis · b) Tulis di primary tertahan · c) Replika otomatis menjadi primary · d) Data hilang
5. Seorang admin tidak sengaja menjalankan `DROP TABLE pesanan` di primary. Mana yang menyelamatkan data?
   a) Replika sinkron · b) Replika asinkron · c) Backup point-in-time atau replika tertunda · d) Failover

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Untuk toko Bu Sari, kelompokkan bacaan berikut ke primary atau replika, beserta alasannya: halaman produk, keranjang, "pesanan saya", laporan omzet harian, cek stok saat checkout, profil setelah diubah |
| ⭐⭐ Coding / Lab | Kerjakan tantangan ekstra (dua replika, `ANY 1`). Ukur waktu 300 tulis sinkron dengan satu dan dua replika sehat, lalu dengan satu replika terputus |
| ⭐⭐⭐ Desain | Rancang prosedur failover tertulis untuk database pesanan dengan primary di Jakarta dan replika di Surabaya (RTT ±15 ms). Tentukan mode replikasi, siapa yang memutuskan failover, cara memagari primary lama, cara mengarahkan aplikasi, dan target RPO serta RTO (*recovery time objective*: berapa lama boleh mati) |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar primary dengan dua replika, aliran WAL, dan klien yang menulis lalu membaca. Tandai di mana read-your-writes bisa gagal, lalu gambar langkah failover beserta titik split-brain.

**Debat A vs B:** *Pilihan A:* replikasi asinkron dengan failover otomatis dalam 30 detik. *Pilihan B:* replikasi sinkron ke satu replika, failover manual. Untuk database saldo dompet digital, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-b · 3-b · 4-b · 5-c.

**Latihan ⭐ (contoh):** halaman produk → replika (boleh sedikit basi). Keranjang → di Redis atau primary (B03). "Pesanan saya" dan profil setelah diubah → primary (read-your-writes). Laporan omzet → replika (berat, boleh tertinggal beberapa detik). Cek stok saat checkout → primary, di dalam transaksi yang sama dengan pengurangan stok (I04).

**Debat A vs B (analisis ringkas):** untuk saldo, kehilangan transaksi yang sudah dikonfirmasi ke pengguna hampir tidak bisa diterima, jadi A (asinkron) berisiko langsung. B tidak kehilangan data, tetapi satu replika yang mati menghentikan semua transaksi, dan failover manual memperpanjang gangguan. Jawaban terbaik biasanya kombinasi: semi-sinkron ke paling tidak satu dari dua replika (`ANY 1`), failover otomatis yang hanya memilih replika yang terbukti mutakhir, dan pemagaran primary lama. Itu pola yang mirip dengan GitHub di bagian 4.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Membedakan apa yang hilang (data) vs apa yang berhenti (ketersediaan) | |
| Menyebut read-your-writes dan cara menanganinya | |
| Menyebut split-brain dan pemagaran | |
| Menyebut backup terpisah dari replika | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Bagaimana menskalakan bacaan database? | Replika baca, cache (B07), dan akibatnya: lag, read-your-writes, routing baca | "Tambah replika" tanpa menyebut lag |
| 2 | Apa beda replikasi sinkron dan asinkron? | Kapan COMMIT dikonfirmasi; kehilangan data vs ketersediaan tulis; semi-sinkron | Menganggap sinkron selalu lebih baik |
| 3 | Pengguna mengeluh tidak melihat perubahannya. Mengapa? | Bacaan dari replika yang tertinggal; solusi read-your-writes | Menyalahkan cache browser saja |
| 4 | Jelaskan langkah failover database | Deteksi, pagari primary lama, promosikan replika paling mutakhir, arahkan klien, bangun ulang primary lama | Hanya "promote replika" |
| 5 | Apakah replika menggantikan backup? | Tidak: kesalahan tereplikasi; butuh backup point-in-time dan uji pemulihan | "Ya, kita punya replika" |

**Pertanyaan lanjutan ("bagaimana kalau…"):** replika di region lain dengan RTT 150 ms? Lag tiba-tiba 10 menit? Primary lama hidup lagi setelah failover?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**I02: Partitioning & Sharding**), kita menghadapi batas yang tidak bisa diatasi replikasi: kapasitas **tulis** dan ukuran data yang melampaui satu server. Konsep dari bab ini akan kembali di I04 (tingkat konsistensi dan isolation), A01 (partisi jaringan dan split-brain), A03 (konsensus untuk memilih leader dengan aman), dan A08 (replikasi antar-region, RPO dan RTO).

- Bacaan primer: dokumentasi PostgreSQL bab [High Availability, Load Balancing, and Replication](https://www.postgresql.org/docs/16/high-availability.html), terutama bagian streaming replication dan synchronous replication.
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian "Master-slave replication" dan "Master-master replication"
  → *system-design* (karanpratapsingh): bab "Database Replication"
  → *system-design-101* (ByteByteGo): panduan tentang replikasi database dan failover
  Sumber-sumber ini menjelaskan topologi dan kelebihan/kekurangannya. Bab ini mengukur lag, menunjukkan data yang benar-benar hilang saat failover asinkron, dan menunjukkan bahwa pembatalan pada replikasi sinkron tidak membatalkan COMMIT. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (buku besar pusat dan cabang). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (GitLab 2017, GitHub 2018); detail dari slide ditandai. (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Kotak Keamanan: pengguna replikasi, enkripsi jalur. (BL-09)
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
