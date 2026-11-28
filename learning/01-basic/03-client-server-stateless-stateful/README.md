# B03 — Client-Server, Stateless vs Stateful

> **Level:** Basic · **Estimasi:** ±5 jam · **Prasyarat:** [B01](../01-cara-berpikir-system-design/README.gaya-hibrida.md), [B02](../02-jaringan-perjalanan-request/README.md)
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

Di B01 kita melihat bahwa satu server punya batas kapasitas. Jalan keluar yang paling umum adalah menjalankan beberapa server sekaligus. Begitu server lebih dari satu, muncul pertanyaan yang sering terlupakan: data milik pengguna yang sedang aktif, misalnya isi keranjang belanja, disimpan di mana?

Setelah bab ini, kita bisa:
1. **Menjelaskan** model client-server dan apa yang dimaksud dengan *state* (keadaan).
2. **Membedakan** server *stateful* dan *stateless*, beserta akibatnya saat server diperbanyak atau di-restart.
3. **Membandingkan** empat tempat menyimpan sesi: memori server, *sticky session*, penyimpanan bersama (Redis), dan di sisi klien.
4. **Membuktikan** lewat lab bahwa memindahkan state ke Redis membuat server bebas diganti, sekaligus memindahkan risiko ke Redis.

## 2. 🤔 Pemanasan: Tebak Dulu

Toko Bu Sari kini berjalan di **dua server** yang sama persis, dengan pembagi beban di depannya yang mengirim request bergiliran: request pertama ke server A, request kedua ke server B, dan seterusnya. Isi keranjang belanja disimpan di memori server, seperti saat masih satu server.

Tulis jawabanmu sebelum lanjut:
1. Seorang pembeli menambah beras ke keranjang, lalu membuka halaman keranjang. Apa yang ia lihat?
2. Tim memutuskan "pembeli yang sama selalu dikirim ke server yang sama". Masalahnya selesai?
3. Malam ini ada *deploy* versi baru, dan kedua server di-restart. Apa yang terjadi pada keranjang pembeli yang sedang belanja?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **Keranjang kosong.** Penambahan beras dilayani server A dan tersimpan di memori A. Halaman keranjang dilayani server B, yang tidak tahu apa-apa. Di lab, ini terjadi pada 100% pengecekan.
2. **Sebagian.** Selama server itu hidup, keranjang terlihat benar. Tapi pembagian beban jadi tidak rata, dan kalau server itu mati atau di-restart, keranjangnya hilang (bagian 3.3).
3. **Semua keranjang hilang**, karena memori proses ikut terhapus saat proses berhenti. Ini alasan utama orang memindahkan state keluar dari server aplikasi.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Apa yang Rusak Kalau State Menempel di Server?

Bayangkan sebuah bank dengan tiga teller. Kalau setiap teller mencatat saldo nasabah di buku catatannya sendiri, nasabah harus selalu kembali ke teller yang sama. Saat teller itu cuti, nasabah tidak bisa dilayani, dan kalau buku catatannya hilang, saldonya ikut hilang. Bank sungguhan menyimpan saldo di satu buku besar yang bisa dibaca semua teller. Teller mana pun bisa melayani siapa pun.

Server aplikasi bekerja dengan cara yang sama. Selama datanya menempel di satu server, server itu tidak bisa sembarangan diganti, diperbanyak, atau di-restart.

> **State** adalah data yang harus diingat di antara dua request, misalnya siapa yang sedang login, isi keranjang, atau langkah ke berapa dalam sebuah formulir. **Server stateful** menyimpan state itu di dirinya sendiri (memori atau disk lokal). **Server stateless** tidak menyimpan state di antara request; setiap request membawa atau merujuk ke semua yang dibutuhkan, dan state disimpan di tempat lain.

### 3.2 Konsep Inti

#### Model Client-Server

Klien (browser, aplikasi ponsel, atau service lain) mengirim request. Server memproses dan mengirim jawaban. HTTP sendiri adalah protokol **stateless**: setiap request berdiri sendiri, dan server tidak otomatis ingat request sebelumnya dari klien yang sama. Untuk "mengingat" pengguna, aplikasi menambahkan mekanismenya sendiri, biasanya **cookie** berisi **ID sesi** (*session ID*).

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Server
    participant R as Redis (penyimpanan sesi)
    B->>S: POST /keranjang/tambah?barang=beras
    S->>R: simpan ke keranjang:abc123
    S-->>B: 200 OK, Set-Cookie: sid=abc123
    B->>S: GET /keranjang (Cookie: sid=abc123)
    S->>R: ambil keranjang:abc123
    S-->>B: ["beras"]
```

Perhatikan bahwa server di diagram ini **tidak mengingat apa pun**. Yang ia butuhkan ada di cookie (ID sesi) dan di Redis (isinya). Karena itu, request kedua boleh dilayani server mana pun.

#### Empat Tempat Menyimpan Sesi

```mermaid
flowchart TB
    subgraph A["1. Memori server (stateful)"]
      LB1[LB] --> A1[app1: sesi di memori]
      LB1 --> A2[app2: sesi di memori]
    end
    subgraph B["2. Sticky session (stateful)"]
      LB2[LB: pembeli X selalu ke app1] --> B1[app1]
    end
    subgraph C["3. Penyimpanan bersama (stateless)"]
      LB3[LB] --> C1[app1] & C2[app2]
      C1 & C2 --> R[(Redis)]
    end
    subgraph D["4. Di sisi klien (stateless)"]
      K[cookie/token bertanda tangan] --> LB4[LB] --> D1[app mana pun]
    end
```

1. **Memori server.** Paling sederhana dan paling cepat. Hanya benar kalau servernya cuma satu, dan hilang saat restart.
2. **Sticky session** (*session affinity*). Pembagi beban mengirim pembeli yang sama ke server yang sama, misalnya berdasarkan IP atau cookie. Keranjang terlihat benar, tetapi state masih menempel di server.
3. **Penyimpanan bersama.** Semua server membaca dan menulis sesi ke satu tempat, biasanya Redis atau database. Server jadi stateless. State pindah ke Redis, jadi Redis yang sekarang harus dijaga.
4. **Di sisi klien.** Isi sesi (atau buktinya) disimpan di cookie atau token yang ditandatangani server sehingga tidak bisa dipalsukan, misalnya JWT. Server tidak menyimpan apa pun. Ukurannya terbatas, dan sulit "mencabut" sesi sebelum kedaluwarsa. Kita bahas di I13.

### 3.3 Variasi dan Tradeoff

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **Memori server** | Paling cepat, tanpa komponen tambahan | Salah begitu server lebih dari satu; hilang saat restart atau deploy | Satu server, data yang boleh hilang |
| **Sticky session** | Tidak perlu mengubah kode aplikasi | Beban tidak rata (satu IP kantor bisa berisi ratusan pengguna); data hilang saat server mati; server tidak bisa dikurangi dengan tenang | Solusi sementara saat migrasi aplikasi lama |
| **Penyimpanan bersama** (Redis, database) | Server bebas ditambah, dikurangi, di-restart; beban rata | Tambah 1 panggilan jaringan per request; Redis jadi titik gagal baru dan perlu dijaga | Default untuk aplikasi web dengan beberapa server |
| **Di sisi klien** (cookie bertanda tangan, JWT) | Tidak ada penyimpanan di server sama sekali | Ukuran terbatas (cookie ±4 KB); sulit mencabut sesi; isi harus dianggap bisa dibaca bila tidak dienkripsi | Data sesi kecil: identitas, peran, bahasa pilihan |

Aturan praktisnya: **jadikan server aplikasi stateless, lalu pilih dengan sadar di mana state tinggal dan bagaimana tempat itu dijaga.** State tidak pernah hilang dari sistem; kita hanya memindahkannya ke tempat yang lebih mudah dirawat.

### 3.4 Angka yang Perlu Diingat

*Perkiraan orde besaran. Ukur di lingkunganmu sendiri.*

| Besaran | Nilai kasar | Catatan |
|---|---|---|
| Membaca dari memori proses | jauh di bawah 1 µs | Tanpa jaringan |
| Satu panggilan ke Redis di jaringan yang sama | sekitar 0,1–1 ms | 1 RTT jaringan lokal (B02) |
| Ukuran maksimum satu cookie di browser | sekitar 4 KB | Batas praktis yang umum di browser |
| Memori untuk 1 juta sesi × 1 KB | sekitar 1 GB | Aritmetika: 10⁶ × 10³ byte |

> 🔎 **Naik Level (opsional):** sebagian sistem sengaja stateful karena alasan kuat: database, server game multipemain, dan koneksi WebSocket yang terbuka lama (I13). Untuk sistem seperti itu, pertanyaannya berubah dari "bagaimana menghapus state" menjadi "bagaimana memindahkan state saat server diganti". Cari istilah "connection draining" dan pikirkan bagaimana server chat bisa di-deploy tanpa memutus semua pengguna sekaligus.

## 4. 🏭 Contoh Penerapan Nyata

**The Twelve-Factor App (2011).** Metodologi Twelve-Factor, yang ditulis oleh pengembang di Heroku untuk aplikasi web di platform cloud, menjadikan stateless sebagai aturan: proses aplikasi harus *stateless and share-nothing*, dan data yang perlu bertahan disimpan di *backing service* seperti database. Dokumen itu menyebut sticky session sebagai pelanggaran yang tidak boleh diandalkan, dan menyarankan penyimpanan dengan kedaluwarsa otomatis seperti Memcached atau Redis untuk sesi. Alasannya praktis: platform seperti Heroku bebas mematikan dan menjalankan ulang proses kapan saja.
Sumber: ["VI. Processes"](https://12factor.net/processes), The Twelve-Factor App, 12factor.net (versi awal 2011; halaman terus diperbarui).

**Canva dan state di memori gateway (2026).** Canva memeriksa apakah sebuah sesi sudah dicabut (*revoked*, misalnya setelah pengguna logout dari semua perangkat) pada setiap request. Agar cepat dan andal, daftar pencabutan itu disimpan di memori setiap gateway. Ketika Canva tumbuh, memuat daftar itu ke memori setiap kali gateway baru dijalankan saat deploy menjadi bottleneck, sehingga mereka merancang ulang cara cache itu diisi. Ini sisi lain dari tradeoff di 3.3: state di memori memang cepat, tetapi setiap instance baru harus mengisinya dulu sebelum siap, dan biaya itu dibayar di setiap deploy.
Sumber: Llew Vallis, ["Session revocations at scale"](https://canva.dev/blog/engineering/session-revocations-at-scale), Canva Engineering Blog, 22 Juli 2026.

☁️ **Di cloud:** penyimpanan sesi bersama biasanya memakai Redis terkelola (ElastiCache di AWS, Memorystore di GCP, Azure Cache for Redis). Load balancer terkelola juga menyediakan opsi sticky session, lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Tes stateless paling mudah:** "Kalau server ini saya matikan sekarang dan diganti yang baru, apakah ada pengguna yang kehilangan sesuatu?" Kalau jawabannya ya, server itu stateful.
- **Jangan simpan berkas unggahan di disk lokal server.** Itu state juga. Simpan di object storage (I10).
- **Beri setiap sesi TTL.** Sesi tanpa kedaluwarsa menumpuk sampai memori Redis penuh.
- **Bedakan state yang boleh hilang dari yang tidak.** Keranjang belanja yang hilang membuat kesal; pesanan yang hilang membuat rugi. Pesanan masuk database dengan jaminan *durability* (B05), bukan cuma ke Redis.
- **Pakai sticky session hanya sebagai jembatan.** Ia berguna saat memindahkan aplikasi lama ke banyak server, tetapi catat utang teknisnya.
- 🔐 **Kotak Keamanan:** ID sesi setara dengan kunci rumah: siapa pun yang memegangnya bisa berpura-pura menjadi pengguna itu. Buat ID secara acak dan panjang (lab memakai `secrets.token_urlsafe`), kirim hanya lewat HTTPS (atribut cookie `Secure`), tandai `HttpOnly` agar tidak bisa dibaca JavaScript, dan ganti ID sesi setelah login untuk mencegah *session fixation*. Jangan pernah memakai ID berurutan seperti 1, 2, 3.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Aplikasi kita stateless karena tidak memakai database" | Variabel global, cache lokal, dan berkas di disk lokal juga state |
| "Sticky session menyelesaikan masalah sesi" | Ia menyembunyikan masalah selama server hidup. Saat server mati atau di-deploy, sesinya tetap hilang |
| "Pindah ke Redis berarti state sudah aman" | State pindah tempat. Kalau Redis mati tanpa persistensi atau replikasi, semua sesi hilang sekaligus (lab Langkah 4) |
| "Stateless berarti aplikasi tidak punya data" | Aplikasi tetap punya data. Bedanya, data itu tidak tinggal di proses server aplikasi |
| "JWT selalu lebih baik daripada sesi di server" | JWT menghapus penyimpanan di server, tetapi sulit dicabut sebelum kedaluwarsa. Pilih sesuai kebutuhan (I13) |

## 7. 🛠️ Hands-on (Python + Docker)

**Skenario:** layanan keranjang belanja berjalan di dua instance (`app1`, `app2`) di belakang Nginx sebagai pembagi beban. Kita membandingkan tiga cara menyimpan sesi lalu sengaja merusak sistemnya.
**Prasyarat:** Docker Desktop (lab memakai kurang dari 400 MB RAM).
**Struktur:** [lab/](lab/) berisi `app.py` (layanan), `nginx.conf` (bergiliran) dan `nginx-sticky.conf` (sticky berdasarkan IP), `uji.py` (simulasi 20 pembeli), dan `smoke_test.py`.

```mermaid
flowchart LR
    U[uji.py: 20 pembeli] --> LB[Nginx :8080]
    LB --> A1[app1] & A2[app2]
    A1 & A2 -. SESSION_STORE=redis .-> R[(Redis)]
```

> 🔐 Port hanya diterbitkan ke `127.0.0.1`.
> PowerShell: ganti `VAR=nilai docker compose ...` dengan `$env:VAR="nilai"; docker compose ...`, lalu hapus variabelnya (`Remove-Item Env:VAR`) sebelum skenario berikutnya.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
`uji.py` menjalankan 20 pembeli. Setiap pembeli menambah 5 barang satu per satu dan mengecek keranjang setelah setiap penambahan, jadi ada 100 pengecekan. Untuk tiap skenario di Langkah 3, tebak berapa persen pengecekan yang menunjukkan keranjang salah.

### Langkah 3: Amati
```bash
# A. sesi di memori, Nginx bergiliran
docker compose run --rm --no-deps alat uji.py

# B. sesi di memori, sticky session
LB_CONF=nginx-sticky.conf docker compose up -d --wait
docker compose run --rm --no-deps alat uji.py

# C. sesi di Redis, Nginx bergiliran
SESSION_STORE=redis docker compose up -d --wait
docker compose run --rm --no-deps alat uji.py
```

| Skenario | Keranjang salah | `tambah` dilayani oleh | `lihat` dilayani oleh |
|---|---|---|---|
| A. memori, bergiliran | | | |
| B. memori, sticky | | | |
| C. Redis, bergiliran | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Skenario | Keranjang salah | `tambah` dilayani oleh | `lihat` dilayani oleh |
|---|---|---|---|
| A. memori, bergiliran | 100% | app1: 100 | app2: 100 |
| B. memori, sticky | 0% | app2: 100 | app2: 100 |
| C. Redis, bergiliran | 0% | app1: 100 | app2: 100 |

Di skenario A, angkanya 100% karena pola request-nya sangat teratur: setiap `tambah` jatuh ke app1 dan setiap `lihat` jatuh ke app2. Di dunia nyata, request dari banyak pengguna bercampur, jadi kesalahannya acak, sekitar separuh untuk dua server. Itu justru lebih buruk, karena bug yang muncul acak lebih sulit dilacak daripada bug yang selalu muncul.

Di skenario B, semua pembeli dikirim ke satu server karena semuanya datang dari IP yang sama (container `alat`). Ini contoh nyata kelemahan sticky berbasis IP: beban tidak terbagi.

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
`uji.py --tahap isi` mengisi keranjang 20 pembeli lalu menyimpan cookie mereka. `uji.py --tahap cek` membuka kembali keranjang dengan cookie yang sama. Di antaranya, kita merusak sesuatu.

1. **Deploy saat memakai sticky session.**
   ```bash
   LB_CONF=nginx-sticky.conf docker compose up -d --wait
   docker compose run --rm --no-deps alat uji.py --tahap isi
   docker compose restart app1 app2
   docker compose run --rm --no-deps alat uji.py --tahap cek
   ```
2. **Deploy saat memakai Redis.** Ulangi dengan `SESSION_STORE=redis` (pakai `nginx.conf` biasa).
3. **Redis mati mendadak.** Masih dengan `SESSION_STORE=redis`, isi keranjang, lalu matikan Redis secara paksa dan hidupkan lagi:
   ```bash
   docker compose run --rm --no-deps alat uji.py --tahap isi
   docker compose kill redis
   SESSION_STORE=redis docker compose up -d --wait
   docker compose run --rm --no-deps alat uji.py --tahap cek
   ```
   Lalu coba versi "sopan": ganti `kill redis` dengan `restart redis`. Apakah hasilnya sama?

| Kerusakan | Keranjang masih utuh (dari 20) |
|---|---|
| 1. Restart app, sticky + memori | |
| 2. Restart app, Redis | |
| 3a. Redis di-`kill` | |
| 3b. Redis di-`restart` | |

<details><summary>Hasil uji penulis</summary>

| Kerusakan | Keranjang masih utuh (dari 20) |
|---|---|
| 1. Restart app, sticky + memori | 0 |
| 2. Restart app, Redis | 20 |
| 3a. Redis di-`kill` | 0 |
| 3b. Redis di-`restart` | 20 |

Perbedaan 3a dan 3b: dengan konfigurasi bawaannya, Redis menyimpan salinan data ke disk (*snapshot*) saat dimatikan dengan sopan, lalu memuatnya lagi saat hidup. Saat di-`kill`, ia tidak sempat menyimpan, sehingga data sejak snapshot terakhir hilang. Server aplikasi kita sudah stateless, tetapi state-nya kini bergantung pada konfigurasi persistensi dan replikasi Redis (B07, I01).

</details>

### Langkah 5: Refleksi
- Mengapa skenario C tetap benar padahal `tambah` dan `lihat` dilayani server yang berbeda?
- Apa yang sebenarnya kita beli dengan Redis, dan apa harganya? Sebut satu biaya performa dan satu risiko baru.
- Sticky session di skenario B memberi hasil yang sama benar dengan Redis. Dalam keadaan apa saja keduanya berbeda?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** ubah `nginx-sticky.conf` agar sticky berdasarkan cookie `sid`, bukan IP (petunjuk: `hash $cookie_sid consistent;`). Jalankan skenario B lagi. Apakah beban sekarang terbagi ke dua instance? Mengapa pembeli pertama tetap bisa salah?

## 8. 🧠 Cara Mengingat

- **Analogi:** teller bank. Teller yang mencatat saldo di buku sendiri itu stateful: nasabah terikat padanya. Teller yang membaca buku besar bersama itu stateless: siapa pun bisa melayani siapa pun. Buku besarnya tetap harus dijaga.
- **Mnemonik:** "**Server ternak, bukan hewan peliharaan.**" Hewan peliharaan punya nama dan dirawat satu per satu. Ternak bisa diganti tanpa drama. Server stateless itu ternak.
- **Gambar mental:** dua kotak app tanpa isi, panah ke satu silinder Redis, dan sebuah cookie kecil di tangan pengguna.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Apa itu state? | Data yang harus diingat di antara dua request (login, keranjang, langkah formulir) |
| Apa beda server stateful dan stateless? | Stateful menyimpan state di dirinya; stateless tidak, sehingga request boleh dilayani server mana pun |
| Mengapa HTTP disebut stateless? | Setiap request berdiri sendiri; server tidak otomatis ingat request sebelumnya |
| Apa itu sticky session dan kelemahannya? | LB mengirim pengguna yang sama ke server yang sama. Beban tidak rata dan sesi hilang saat server mati |
| Empat tempat menyimpan sesi? | Memori server, sticky session, penyimpanan bersama (Redis/DB), sisi klien (cookie/token bertanda tangan) |
| Apa risiko baru setelah sesi dipindah ke Redis? | Redis jadi titik gagal tunggal; perlu persistensi atau replikasi dan TTL |
| Tiga atribut cookie sesi yang aman? | `Secure`, `HttpOnly`, `SameSite`, plus ID acak yang panjang |

## 9. ✅ Key Takeaways

1. State adalah data yang harus diingat antar-request. HTTP tidak mengingatnya, jadi aplikasi memakai cookie berisi ID sesi.
2. Server stateful terikat pada penggunanya, sehingga sulit diperbanyak, diganti, dan di-restart.
3. Sticky session menyembunyikan masalah selama server hidup, tetapi tidak menyelamatkan data saat server mati.
4. Server stateless dengan penyimpanan sesi bersama adalah default yang sehat untuk aplikasi web dengan beberapa server.
5. State tidak hilang, hanya pindah. Tempat barunya (Redis, database) harus dijaga dengan TTL, persistensi, dan replikasi.
6. ID sesi adalah kunci: buat acak dan panjang, kirim lewat HTTPS, tandai `HttpOnly`.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Mana yang membuat server **stateful**?
   a) Membaca konfigurasi dari variabel lingkungan · b) Menyimpan isi keranjang di variabel global · c) Membaca sesi dari Redis · d) Memvalidasi token bertanda tangan
2. Dua server dengan sticky session berbasis IP. 300 karyawan satu kantor memakai aplikasi lewat satu IP publik. Apa yang terjadi?
   a) Beban terbagi rata · b) Semua karyawan itu jatuh ke satu server · c) Sesi hilang · d) Tidak ada pengaruh
3. Sesi disimpan di Redis tanpa persistensi dan tanpa replika. Redis crash. Akibatnya?
   a) Tidak ada · b) Hanya sesi di satu server yang hilang · c) Semua sesi hilang dan semua pengguna harus login ulang · d) Server aplikasi crash permanen
4. Kelemahan utama menyimpan sesi lengkap di cookie bertanda tangan?
   a) Lambat · b) Ukuran terbatas dan sulit dicabut sebelum kedaluwarsa · c) Butuh Redis · d) Tidak bisa dipakai dengan HTTPS
5. Atribut cookie mana yang mencegah JavaScript di halaman membaca ID sesi?
   a) `Secure` · b) `HttpOnly` · c) `SameSite` · d) `Path`

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Daftar lima jenis state di aplikasi toko online (login, keranjang, unggahan foto, dsb.). Untuk tiap jenis, tentukan tempat penyimpanannya dan apakah boleh hilang |
| ⭐⭐ Coding / Lab | Tambahkan endpoint `POST /logout` yang menghapus sesi. Uji bahwa setelah logout, cookie lama tidak lagi menunjukkan isi keranjang, baik di mode memori maupun Redis |
| ⭐⭐⭐ Desain | Aplikasi internal lama menyimpan sesi dan berkas unggahan di disk lokal satu server. Kamu diminta menjalankannya di tiga server tanpa downtime. Tulis rencana migrasi bertahap, termasuk di mana sticky session boleh dipakai sementara dan kapan dicabut |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar empat cara menyimpan sesi (memori, sticky, Redis, sisi klien). Di bawah tiap gambar, tulis satu keunggulan, satu kelemahan, dan apa yang terjadi saat satu server mati.

**Debat A vs B:** *Pilihan A:* simpan sesi di Redis. *Pilihan B:* simpan sesi di cookie bertanda tangan (JWT). Untuk toko online yang ingin pengguna bisa "logout dari semua perangkat", mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-b · 3-c · 4-b · 5-b.

**Latihan ⭐⭐⭐ (kerangka kunci):** (1) Pindahkan unggahan ke object storage bersama. (2) Pindahkan sesi ke Redis atau database dengan TTL. (3) Selama langkah 2 belum selesai, nyalakan sticky session agar tiga server bisa dipakai. (4) Setelah semua sesi baru masuk Redis dan sesi lama sudah kedaluwarsa, matikan sticky. (5) Uji dengan me-restart satu server saat ada pengguna aktif.

**Debat A vs B (analisis ringkas):** "logout dari semua perangkat" berarti server harus bisa membatalkan sesi kapan saja. Dengan Redis (A), cukup hapus kuncinya. Dengan JWT (B), token tetap sah sampai kedaluwarsa kecuali server menyimpan daftar token yang dicabut, dan daftar itu adalah state lagi, persis yang dibahas Canva di bagian 4. Untuk kebutuhan ini, A biasanya lebih sederhana. B unggul bila layanan sangat tersebar dan pencabutan instan tidak dibutuhkan.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Menyebut di mana state tinggal setelah perubahan | |
| Menyebut apa yang terjadi saat komponen mati | |
| Menyebut biaya (latency, operasional) | |
| Menyebut aspek keamanan sesi | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Apa itu layanan stateless dan mengapa penting untuk scaling? | Tidak menyimpan state antar-request di proses; request bisa ke instance mana pun; instance bisa ditambah, dikurangi, di-restart | "Stateless berarti tidak punya database" |
| 2 | Bagaimana menyimpan sesi pengguna untuk 10 server web? | Penyimpanan bersama (Redis) dengan TTL, atau token bertanda tangan; sebut tradeoff masing-masing | Langsung sticky session tanpa menyebut kelemahannya |
| 3 | Apa kelemahan sticky session? | Beban tidak rata, sesi hilang saat server mati, sulit mengurangi server, deploy mengganggu pengguna | Menganggapnya solusi permanen |
| 4 | Redis penyimpan sesi kita mati. Apa dampaknya dan bagaimana mencegahnya? | Semua pengguna logout. Persistensi, replika dengan failover, dan rencana degradasi | Tidak menyadari Redis jadi titik gagal tunggal |
| 5 | Kapan stateful justru tepat? | Database, koneksi panjang (WebSocket, game), cache lokal yang boleh hilang; dengan strategi draining dan pemulihan | "Tidak pernah" |

**Pertanyaan lanjutan ("bagaimana kalau…"):** pengguna 10×? Redis penuh memorinya? Aplikasi berjalan di dua region dengan Redis masing-masing?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**B04: Desain API (REST)**), kita merancang bentuk request dan response yang dikirim klien ke server stateless ini, termasuk bagaimana membuat request aman diulang. Konsep dari bab ini akan kembali di B07 (Redis sebagai cache), B08 (load balancer dan sticky session), I01 (replikasi untuk menjaga state), dan I13 (JWT dan WebSocket).

- Bacaan primer: [The Twelve-Factor App](https://12factor.net/), terutama bagian VI (Processes) dan IX (Disposability).
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian "Load balancer" (menyebut session persistence) dan "Application layer"
  → *system-design* (karanpratapsingh): bab tentang load balancing dan bagian sticky session di dalamnya
  → *system-design-101* (ByteByteGo): kategori tentang session, cookie, JWT, dan token
  Sumber-sumber ini membahas sesi dari sisi load balancer atau autentikasi. Bab ini membahasnya sebagai keputusan di mana state tinggal, dan menunjukkan lewat lab bahwa state hanya pindah tempat. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (teller bank, ternak). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Twelve-Factor 2011, Canva 2026). (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
