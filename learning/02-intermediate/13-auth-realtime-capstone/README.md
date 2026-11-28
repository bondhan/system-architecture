# I13 — Autentikasi/Otorisasi + Real-time + Capstone: Chat & Notifikasi

> **Level:** Intermediate · **Estimasi:** ±7 jam · **Prasyarat:** I01–I12 (terutama [B03](../../01-basic/03-client-server-stateless-stateful/README.md), [I05](../05-event-driven-kafka/README.md), [I08](../08-resilience/README.md))
> **Status:** 🟠 DRAF. Lab sudah dijalankan penulis di container Linux (Docker 29.9) pada 28-11-2026, tetapi belum diuji di mesin bersih 8 GB dan belum melewati pilot pembaca (BL-21).

**Checklist progres** (centang saat selesai):
- [ ] Tebak dulu
- [ ] Baca teori (autentikasi, otorisasi, real-time)
- [ ] Kerjakan capstone (requirement → estimasi → desain → lab)
- [ ] Kuis cepat
- [ ] Latihan
- [ ] Whiteboard drill (definisi selesai Level 2)
- [ ] Flashcard diimpor

---

## 1. 🎯 Tujuan Belajar

Bab penutup Level 2 punya tiga bagian. Bagian A: **siapa** yang memanggil sistem dan **apa** yang boleh ia lakukan (autentikasi dan otorisasi). Bagian B: bagaimana server **mendorong** data ke klien tanpa menunggu ditanya (komunikasi real-time). Bagian C: capstone, merancang sistem chat dan notifikasi yang memakai hampir semua konsep Level 2.

Setelah bab ini, kita bisa:
1. **Membedakan** autentikasi dan otorisasi, serta sesi di server dan token (JWT); menjelaskan OAuth 2.0 dan OpenID Connect secara garis besar.
2. **Menunjukkan** serangan umum terhadap JWT dan cara menolaknya.
3. **Membandingkan** polling, long polling, Server-Sent Events, dan WebSocket.
4. **Menjelaskan** mengapa chat dengan banyak instance butuh pub/sub, dan mengapa pub/sub saja kehilangan pesan saat klien terputus.
5. **Merancang** chat 1:1 dan grup untuk jutaan pengguna, dan menjelaskan bagaimana ia bertahan saat satu komponen mati (definisi selesai Level 2).

## 2. 🤔 Pemanasan: Tebak Dulu

Toko Bu Sari menambah fitur chat antara pembeli dan penjual. Server chat berjalan di **dua instance** di belakang load balancer. Setiap pengguna punya koneksi WebSocket ke salah satu instance.

Tulis jawabanmu sebelum lanjut:
1. Ani tersambung ke instance 1, Budi ke instance 2. Ani mengirim pesan. Apakah Budi menerimanya?
2. Tim menambahkan Redis Pub/Sub agar instance saling meneruskan pesan. Budi kehilangan sinyal 2 detik, dan selama itu Ani mengirim 10 pesan. Apakah Budi menerimanya setelah tersambung lagi?
3. Token login Ani berisi `{"sub": "ani"}`. Seorang penyerang mengubahnya menjadi `{"sub": "budi"}` tanpa menyentuh tanda tangannya. Apakah ia bisa masuk sebagai Budi?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **Tidak**, kalau setiap instance hanya meneruskan pesan ke kliennya sendiri. Koneksi WebSocket adalah state yang menempel di satu instance (B03). Di lab: 0 dari 20 pesan sampai.
2. **Tidak.** Pub/Sub hanya mengirim ke yang sedang mendengarkan; pesan yang lewat saat Budi terputus hilang. Di lab: 10 dari 20 pesan hilang. Dengan Redis Streams (pesan disimpan dengan ID) dan klien yang meminta "pesan sejak ID terakhir", tidak ada yang hilang, tetapi ada duplikat yang harus dibuang klien (lab: 4).
3. **Tidak**, asalkan server memverifikasi tanda tangan dengan benar. Isi JWT bisa dibaca dan diubah siapa pun, tetapi tanda tangannya tidak cocok lagi. Di lab, token yang diubah, token tanpa tanda tangan (`alg: none`), token bertanda tangan rahasia lain, dan token kedaluwarsa semuanya ditolak.

</details>

---

# Bagian A — Autentikasi & Otorisasi

## 3. 📖 Teori

### 3.1 Masalahnya: Kartu Identitas dan Daftar Akses

Di gedung kantor, satpam memeriksa kartu identitasmu (**autentikasi**: siapa kamu). Tetapi kartu itu tidak otomatis membuka ruang server; ada daftar siapa boleh masuk ruang mana (**otorisasi**: apa yang boleh kamu lakukan). Gedung yang memeriksa kartu tetapi tidak memeriksa daftar akses sama bahayanya dengan gedung tanpa satpam.

> **Autentikasi** (*authentication*, AuthN) membuktikan identitas pemanggil. **Otorisasi** (*authorization*, AuthZ) memutuskan apakah identitas itu boleh melakukan aksi tertentu terhadap sumber daya tertentu. Kegagalan otorisasi seperti BOLA (B04) adalah risiko API nomor satu menurut OWASP.

### 3.2 Konsep Inti

#### Sesi di Server vs Token

| | Sesi di server (B03) | Token bertanda tangan (JWT) |
|---|---|---|
| Yang dipegang klien | ID sesi acak di cookie | Token berisi klaim (`sub`, `exp`, peran) dan tanda tangan |
| Server memeriksa dengan | Mencari ID di penyimpanan sesi (Redis/DB) | Memverifikasi tanda tangan dengan kunci, tanpa penyimpanan |
| Mencabut akses | Hapus sesi: langsung berlaku | Sulit sebelum `exp`; butuh daftar token dicabut (state lagi) atau umur token pendek |
| Cocok untuk | Aplikasi web dengan satu domain | Banyak service yang memverifikasi sendiri, klien mobile, API |

**JWT** (*JSON Web Token*) terdiri atas tiga bagian base64: header (algoritma), payload (klaim), dan tanda tangan. Payload **bisa dibaca siapa pun** (tidak terenkripsi); yang dijamin hanya bahwa isinya tidak diubah sejak ditandatangani. Jangan menaruh rahasia di payload.

Kesalahan verifikasi yang umum dan sudah lama dikenal:
- Menerima `alg: none` (token tanpa tanda tangan). Selalu tetapkan daftar algoritma yang diterima di server.
- Tidak memeriksa `exp`.
- Memakai rahasia HMAC yang pendek atau bocor, sehingga siapa pun bisa membuat token sah.
- Kebingungan algoritma (token RS256 diverifikasi seolah HS256 dengan kunci publik sebagai rahasia).

#### OAuth 2.0 dan OpenID Connect (Garis Besar)

- **OAuth 2.0** adalah protokol **otorisasi terdelegasi**: pengguna mengizinkan aplikasi A mengakses sumber daya miliknya di layanan B (misalnya "aplikasi toko boleh membaca kalender Google-mu") tanpa memberikan kata sandinya ke A. Hasilnya *access token* dengan cakupan (*scope*) terbatas.
- **OpenID Connect (OIDC)** menambahkan lapisan **autentikasi** di atas OAuth 2.0: "masuk dengan Google/Apple". Hasilnya *ID token* (biasanya JWT) yang menyatakan siapa penggunanya.
- Alur yang disarankan untuk aplikasi web dan mobile adalah *Authorization Code* dengan **PKCE**. Jangan membangun protokol login sendiri; pakai pustaka atau penyedia identitas yang teruji.

#### Model Otorisasi

| Model | Ide | Contoh |
|---|---|---|
| **RBAC** (*role-based*) | Hak diberikan ke peran; pengguna diberi peran | `admin`, `penjual`, `pembeli` |
| **ABAC / berbasis kepemilikan** | Keputusan dari atribut pengguna, sumber daya, dan konteks | "Penjual hanya boleh mengubah produk miliknya" |
| **Keanggotaan** | Akses berdasarkan relasi | "Hanya anggota ruang chat yang boleh membaca pesan ruang itu" (lab) |

Otorisasi harus diperiksa **di server, untuk setiap aksi**, termasuk di WebSocket: di lab, Citra punya token sah tetapi ditolak masuk ruang `pengurus` karena bukan anggotanya.

---

# Bagian B — Komunikasi Real-time

### 3.3 Empat Cara Server "Memberi Kabar"

| Cara | Cara kerja | Latency pesan | Biaya | Cocok untuk |
|---|---|---|---|---|
| **Polling** | Klien bertanya setiap N detik | Sampai N detik | Banyak request sia-sia | Pembaruan jarang, sederhana |
| **Long polling** | Klien bertanya; server menahan jawaban sampai ada data atau batas waktu | Rendah | Satu request terbuka per klien, dibuka ulang setiap kali | Lingkungan yang tidak mendukung WebSocket |
| **Server-Sent Events (SSE)** | Satu koneksi HTTP panjang; server mengirim aliran event satu arah | Rendah | Satu koneksi per klien | Notifikasi, feed, harga berjalan (server → klien) |
| **WebSocket** | Koneksi dua arah yang dibuka dengan upgrade dari HTTP | Rendah | Satu koneksi per klien; load balancer harus mendukung | Chat, game, kolaborasi (dua arah) |

Koneksi yang panjang membawa masalah baru: setiap instance memegang ribuan koneksi (state, B03), load balancer harus meneruskan header `Upgrade` dan tidak memutus koneksi terlalu cepat (B08), dan deploy harus memindahkan koneksi pelan-pelan (connection draining) agar tidak semua klien tersambung ulang bersamaan.

### 3.4 Chat di Banyak Instance

```mermaid
flowchart LR
    A[Ani] -->|WebSocket| C1[chat1]
    B[Budi] -->|WebSocket| C2[chat2]
    C1 -->|"1. simpan (XADD) + siarkan"| R[(Redis Streams + Pub/Sub)]
    R -->|"2. diteruskan"| C2
    C2 -->|3. kirim| B
    B -. "putus lalu sambung ulang: 'sejak ID 1795…-0'" .-> C2
```

1. **Hanya lokal:** instance meneruskan pesan ke kliennya sendiri. Salah begitu ada dua instance.
2. **Pub/Sub:** setiap instance menerbitkan pesan ke kanal bersama dan meneruskan apa pun yang ia terima ke kliennya. Cepat, tetapi *fire-and-forget*: pesan yang lewat saat klien terputus hilang.
3. **Log/stream + pub/sub:** pesan disimpan dulu dengan ID terurut (Redis Streams, Kafka I05, atau database), lalu disiarkan. Klien mengingat ID terakhir yang diterima dan memintanya saat tersambung ulang. Tidak ada yang hilang, tetapi di masa tumpang tindih antara riwayat dan siaran langsung, pesan bisa datang dua kali. Klien membuang duplikat berdasarkan ID (konsumen idempotent, B11).

---

# Bagian C — Capstone: Chat 1:1 & Grup

## 4. 🏗️ Requirement

| Jenis | Requirement |
|---|---|
| Fungsional | Chat 1:1 dan grup (maks. 500 anggota); riwayat pesan; tanda terkirim dan terbaca; notifikasi push saat pengguna offline |
| Non-fungsional | Pesan sampai ke penerima yang online < 500 ms (p95); pesan yang sudah dikonfirmasi tidak hilang; urutan terjaga per percakapan; tersedia 99,9% |
| Di luar cakupan | Panggilan suara/video, enkripsi end-to-end, pencarian riwayat (dibahas sebagai latihan) |

## 5. 🧮 Estimasi (B10)

*Semua angka asumsi latihan.*

| Besaran | Asumsi | Hasil |
|---|---|---|
| Pengguna aktif harian | 10 juta | |
| Pesan per pengguna per hari | 40 | 400 juta pesan/hari ≈ 4.600/detik rata-rata, puncak 5× ≈ 23.000/detik |
| Koneksi bersamaan saat puncak | 20% pengguna aktif | 2 juta koneksi WebSocket |
| Koneksi per instance gateway | 50.000 (asumsi, ukur!) | ±40 instance + cadangan |
| Ukuran pesan | ±300 byte dengan metadata | ±120 GB/hari, ±44 TB/tahun sebelum replikasi |
| Fan-out grup | rata-rata 20 penerima | pengiriman ke klien ±20× jumlah pesan grup |

## 6. 🗂️ Model Data & API

- `pesan (percakapan_id, pesan_id, pengirim, isi, waktu)`, partisi berdasarkan `percakapan_id`, terurut berdasarkan `pesan_id` (ID terurut waktu, B10). Cocok untuk wide-column (B06, Discord) atau tabel ber-shard (I02).
- `anggota (percakapan_id, pengguna_id)` untuk otorisasi dan fan-out.
- `kursor_baca (pengguna_id, percakapan_id, pesan_id_terakhir)` untuk tanda terbaca dan sinkronisasi saat tersambung ulang.

| Endpoint | Fungsi |
|---|---|
| `POST /login` → JWT | Autentikasi (atau OIDC) |
| `WS /ws?token=…` | Kirim dan terima pesan real-time; server memeriksa token dan keanggotaan |
| `GET /v1/percakapan/{id}/pesan?sebelum=…` | Riwayat dengan pagination kursor (B04) |
| `POST /v1/percakapan/{id}/baca {pesan_id}` | Tanda terbaca |

## 7. 🧱 Desain Tingkat Tinggi

```mermaid
flowchart LR
    U[Klien] -->|WebSocket| LB[LB L4/L7] --> GW[Gateway WebSocket<br/>×40, memegang koneksi]
    GW -->|kirim pesan| MS[Service pesan]
    MS -->|"1. simpan (ID terurut)"| DB[(Penyimpanan pesan<br/>dipartisi per percakapan)]
    MS -->|2. event| K[(Log event<br/>Kafka / Streams)]
    K --> FO[Fan-out: cari gateway<br/>tempat penerima tersambung]
    FO --> GW
    K --> NP[Notifikasi push<br/>untuk yang offline]
    GW -. "lokasi koneksi" .-> PR[(Presence:<br/>pengguna → gateway)]
```

## 8. 🔧 Desain Detail

| Komponen | Pilihan & alasan | Tradeoff |
|---|---|---|
| Koneksi | WebSocket di gateway khusus yang hanya memegang koneksi (stateful), dipisah dari logika (stateless) | Deploy gateway harus memindahkan koneksi bertahap |
| Urutan | ID pesan terurut per percakapan; semua pesan satu percakapan lewat satu partisi (I05) | Percakapan yang sangat aktif menjadi partisi panas |
| Ketahanan pesan | Simpan dulu, baru siarkan; klien mengonfirmasi dengan ID dan meminta yang terlewat saat tersambung ulang | Duplikat saat tumpang tindih; klien membuang berdasarkan ID |
| Fan-out | Event ke penerima; peta presence menunjukkan gateway mana yang memegang koneksi mereka | Grup besar memperbanyak kiriman; batasi ukuran grup atau pakai fan-out saat baca |
| Offline | Notifikasi push lewat layanan platform (APNs/FCM) dari konsumen event yang sama | Push bisa terlambat atau hilang; riwayat tetap sumber kebenaran |
| Autentikasi | Token berumur pendek, diperiksa saat koneksi dibuka dan diperbarui berkala | Token yang dicabut tetap berlaku sampai koneksi diperiksa ulang |

## 9. 🔥 Bottleneck & Kegagalan

| # | Pertanyaan | Jawaban |
|---|---|---|
| 1 | Satu gateway mati dengan 50.000 koneksi | Klien tersambung ulang (dengan jeda acak, I08) ke gateway lain dan meminta pesan sejak ID terakhir; tidak ada pesan hilang karena pesan disimpan sebelum disiarkan (lab: mode stream) |
| 2 | Redis/Kafka untuk siaran mati | Pesan tetap tersimpan di database; pengiriman real-time tertunda; klien mendapatkannya saat sinkronisasi berikutnya |
| 3 | Beban naik 10× | Tambah gateway (koneksi) dan partisi log; penyimpanan pesan di-shard per percakapan (I02) |
| 4 | Replika penyimpanan tertinggal | Riwayat dibaca dari replika bisa tertinggal; pesan milik sendiri dibaca dari primary atau dari ID yang sudah diterima (I01) |
| 5 | Anggaran dipangkas setengah | Kurangi retensi riwayat di penyimpanan cepat, pindahkan yang lama ke penyimpanan murah; turunkan frekuensi presence |

## 10. 🏭 Contoh Penerapan Nyata

**Slack: gateway dan channel server (2023).** Slack menjelaskan arsitektur pesan real-time mereka yang dibangun dengan beberapa jenis service: *Channel Server* yang menyimpan riwayat channel di memori dan masing-masing bertanggung jawab atas sebagian channel lewat **consistent hashing** (I03), *Gateway Server* yang menyimpan informasi pengguna dan langganan WebSocket mereka serta menjadi perantara antara klien dan Channel Server, dan service lain untuk admin dan presence. Pesan dikirim ke Channel Server pemilik channel, lalu disiarkan ke setiap Gateway Server yang punya klien berlangganan channel itu, yang kemudian meneruskannya lewat WebSocket.
Sumber: ["Real-time Messaging"](https://slack.engineering/real-time-messaging/), Slack Engineering, 2023; ringkasan [InfoQ, April 2023](https://www.infoq.com/news/2023/04/real-time-messaging-slack/).

**Standar autentikasi.** OAuth 2.0 didefinisikan dalam [RFC 6749](https://www.rfc-editor.org/rfc/rfc6749) (2012), JWT dalam [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519) (2015), dan praktik terbaik keamanan JWT dalam [RFC 8725](https://www.rfc-editor.org/rfc/rfc8725) (2020), termasuk peringatan tentang `alg: none` dan kebingungan algoritma yang diuji di lab.

☁️ **Di cloud:** penyedia identitas terkelola: Amazon Cognito, Google Identity Platform / Firebase Auth, Microsoft Entra ID; WebSocket terkelola: API Gateway WebSocket APIs (AWS), Azure Web PubSub; push notification: Amazon SNS, Firebase Cloud Messaging. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 11. 💡 Tips & Trik

- **Jangan membangun login sendiri** untuk produksi; pakai OIDC dan pustaka yang teruji.
- **Saat memverifikasi JWT, selalu tetapkan algoritma**, periksa `exp`, `iss`, dan `aud`, dan pakai kunci yang panjang dan tersimpan aman.
- **Umur access token pendek** (menit), dengan refresh token yang bisa dicabut.
- **Periksa otorisasi di setiap aksi**, termasuk di dalam koneksi WebSocket yang sudah terbuka.
- **Pisahkan gateway koneksi (stateful) dari logika (stateless).**
- **Simpan pesan sebelum menyiarkannya**, beri ID terurut, dan biarkan klien meminta yang terlewat.
- **Klien tersambung ulang dengan backoff + jitter** agar gateway yang baru hidup tidak diserbu (I08).
- 🔐 **Kotak Keamanan:** rahasia JWT di lab ada di `.env.example` dan hanya untuk mesin lokal. Di produksi: simpan di penyimpan rahasia (A11), putar berkala, dan pertimbangkan tanda tangan asimetris (RS256/ES256) agar service yang hanya memverifikasi tidak memegang kunci penanda tangan. Jangan menaruh token di URL di produksi (lab melakukannya demi kesederhanaan): URL tercatat di log proxy dan riwayat browser. Kirim token di header atau pesan pertama setelah koneksi terbuka. Kata sandi di `umum.py` disimpan polos hanya untuk contoh; di produksi, simpan hash dengan algoritma khusus kata sandi (bcrypt, scrypt, Argon2).

## 12. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "JWT terenkripsi" | Payload hanya base64; siapa pun bisa membacanya (lab menampilkannya) |
| "Kalau sudah login, boleh mengakses apa saja" | Autentikasi ≠ otorisasi; periksa hak untuk setiap sumber daya |
| "JWT lebih aman dari sesi" | Keduanya aman kalau dipakai benar; JWT sulit dicabut sebelum kedaluwarsa |
| "Pub/Sub cukup untuk chat" | Pesan hilang saat klien terputus (lab: 10 dari 20) |
| "Menyimpan pesan membuat pengiriman tepat sekali" | Saat tersambung ulang, riwayat dan siaran langsung bisa tumpang tindih (lab: 4 duplikat); klien harus membuang berdasarkan ID |
| "WebSocket sama saja dengan HTTP biasa bagi load balancer" | Butuh header Upgrade, batas waktu panjang, dan perhatian saat deploy |

## 13. 🛠️ Hands-on (Python + WebSocket + Redis + JWT + Docker)

**Skenario:** dua instance server chat (`chat1`, `chat2`) dengan login JWT dan WebSocket. Kita menguji serangan terhadap token, lalu membandingkan tiga mode penyampaian pesan antar-instance: `lokal`, `pubsub`, dan `stream` (Redis Streams dengan permintaan "sejak ID terakhir").
**Prasyarat:** Docker Desktop. Lab memakai kurang dari 400 MB RAM.
**Struktur:** [lab/](lab/) berisi `chat.py` (server login + WebSocket), `umum.py` (rahasia, pengguna, keanggotaan ruang), `alat_chat.py`, `uji_auth.py`, `uji_chat.py`, `uji_putus.py`, `nginx.conf` (gateway dengan dukungan WebSocket), dan `smoke_test.py`.

> 🔐 Hanya gateway yang diterbitkan, ke `127.0.0.1:8080`. Rahasia JWT dan kata sandi contoh hanya untuk lab.
> PowerShell: ganti `MODE=nilai docker compose ...` dengan `$env:MODE="nilai"; docker compose ...`.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build
docker compose build alat
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Untuk setiap baris `uji_auth.py`, tebak: diterima atau ditolak, dan mengapa. Untuk setiap mode, tebak jumlah pesan yang diterima Budi di `uji_chat.py` dan jumlah yang hilang serta ganda di `uji_putus.py`.

### Langkah 3: Amati
```bash
docker compose run --rm --no-deps alat uji_auth.py
for m in lokal pubsub stream; do
  MODE=$m docker compose up -d
  docker compose run --rm --no-deps alat uji_chat.py
  docker compose run --rm --no-deps alat uji_putus.py
done
```

| Mode | Budi menerima (dari 20) | Latency median | Hilang saat putus | Duplikat |
|---|---|---|---|---|
| lokal | | | | |
| pubsub | | | | |
| stream | | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

**Autentikasi/otorisasi:** sandi salah → 401; token sah → diterima; isi token diubah → ditolak (`4001 token tidak sah`); `alg: none` → ditolak; tanda tangan rahasia lain → ditolak; token kedaluwarsa → ditolak (`4001 token kedaluwarsa`); Citra (token sah) masuk ruang `pengurus` → ditolak (`4003 bukan anggota ruang`). Isi token Ani terbaca sebagai `{'sub': 'ani', 'exp': …}` tanpa kunci apa pun.

| Mode | Budi menerima (dari 20) | Latency median | Hilang saat putus | Duplikat |
|---|---|---|---|---|
| lokal | 0 | — | 20 | 0 |
| pubsub | 20 | ±1,0 ms | 10 | 0 |
| stream | 20 | ±1,3 ms | 0 | 4 |

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
1. **Instance mati.** Dengan `MODE=stream`, jalankan `uji_chat.py` lalu `docker compose stop chat2` di tengahnya. Apa yang terjadi pada Budi? Ubah `uji_putus.py` agar tersambung ulang ke `chat1` (bukan `chat2`) dengan `sejak`. Apakah pesan yang terlewat tetap didapat?
2. **Rahasia bocor.** Siapa pun yang tahu `JWT_RAHASIA` bisa membuat token untuk pengguna mana pun. Tulis skrip kecil yang membuat token untuk `budi` dengan rahasia dari `.env.example`, lalu pakai di `uji_chat.py`. Apa pelajarannya untuk penyimpanan rahasia?
3. **Redis mati.** Dengan `MODE=pubsub`, `docker compose stop redis`, lalu jalankan `uji_chat.py`. Apa yang terjadi pada pesan, dan apa yang terjadi pada server chat?

### Langkah 5: Refleksi
- Mengapa mode `stream` menghasilkan duplikat, dan mengapa itu lebih baik daripada kehilangan pesan?
- Di mana otorisasi diperiksa di lab, dan apa yang terjadi kalau Ani dikeluarkan dari ruang saat koneksinya masih terbuka?
- Bagaimana desain di bagian 7 bertahan saat satu gateway, Redis, atau satu replika database mati?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** tambahkan tanda terbaca: klien mengirim `{"baca": "<ID>"}`, server menyimpan kursor baca per pengguna per ruang di Redis, dan menyiarkan event "dibaca" ke anggota lain. Lalu tambahkan endpoint SSE `/notifikasi` yang mengalirkan pesan baru untuk pengguna yang tidak membuka ruang chat.

> 🔎 **Naik Level (BL-35): geohash & quadtree.** Fitur seperti "penjual terdekat" atau "pengemudi ojek di sekitarmu" butuh mencari titik di sekitar sebuah lokasi. **Geohash** mengubah koordinat menjadi string, misalnya `qqguyg` untuk kawasan Monas di Jakarta, di mana awalan yang sama berarti kotak wilayah yang sama, sehingga pencarian sekitar menjadi pencarian awalan dan bisa memakai index biasa. **Quadtree** membagi peta menjadi empat kotak secara berulang; kotak padat dibagi lagi, kotak sepi dibiarkan besar, sehingga setiap kotak berisi jumlah titik yang mirip. Coba: implementasikan geohash sederhana di Python, lalu cari 10 penjual terdekat dengan memeriksa kotak geohash pengguna dan 8 tetangganya. Mengapa titik di dekat batas kotak butuh pemeriksaan tetangga? Konsep ini dipakai lagi di Level 3 untuk studi kasus ride-hailing (A12).

## 14. 🧠 Cara Mengingat

- **Analogi:** kartu identitas (autentikasi) dan daftar akses ruangan (otorisasi). Untuk chat: kantor pos dengan papan pengumuman. Pub/Sub adalah pengeras suara: yang tidak sedang di ruangan tidak mendengar. Stream adalah papan pengumuman bernomor: yang baru datang membaca dari nomor terakhir yang ia ingat.
- **Mnemonik:** **SIAP** → **S**impan dulu, **I**D terurut, **A**mbil sejak ID terakhir, **P**ilah duplikat.
- **Gambar mental:** diagram di 3.4 dan desain tingkat tinggi di bagian 7.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Beda autentikasi dan otorisasi? | Siapa kamu vs apa yang boleh kamu lakukan |
| Apakah payload JWT rahasia? | Tidak; hanya base64. Tanda tangan menjamin tidak diubah |
| Tiga serangan JWT yang harus ditolak? | `alg: none`, tanda tangan dari kunci lain/kebingungan algoritma, token kedaluwarsa |
| Beda OAuth 2.0 dan OIDC? | Otorisasi terdelegasi vs autentikasi di atasnya |
| Kapan SSE, kapan WebSocket? | SSE untuk server → klien; WebSocket untuk dua arah |
| Mengapa chat multi-instance butuh pub/sub? | Koneksi menempel di satu instance; pesan harus diteruskan antar-instance |
| Kelemahan pub/sub untuk chat? | Pesan hilang saat klien terputus |
| Bagaimana tidak kehilangan pesan saat tersambung ulang? | Simpan dengan ID terurut, klien meminta "sejak ID terakhir", buang duplikat |

## 15. ✅ Key Takeaways

1. Autentikasi membuktikan identitas; otorisasi memutuskan hak. Periksa otorisasi untuk setiap aksi, di server.
2. JWT bisa dibaca siapa pun; keamanannya bergantung pada verifikasi tanda tangan yang benar, algoritma yang ditetapkan, dan rahasia yang terjaga.
3. Pakai OIDC dan pustaka teruji untuk login, bukan protokol buatan sendiri.
4. WebSocket dan SSE membuat server bisa mendorong data, dengan biaya koneksi panjang yang stateful.
5. Chat multi-instance butuh pub/sub, dan pesan yang tidak boleh hilang butuh penyimpanan ber-ID plus sinkronisasi saat tersambung ulang.
6. Desain Level 2 bertahan karena setiap komponen yang mati punya jalan pulih: tersambung ulang, riwayat sebagai sumber kebenaran, dan konsumen idempotent.

## 16. 📝 Latihan

### Kuis Cepat (5 soal)
1. Penyerang mengubah payload JWT dari `"peran": "pembeli"` menjadi `"peran": "admin"`. Apa yang terjadi di server yang benar?
   a) Ia menjadi admin · b) Token ditolak karena tanda tangan tidak cocok · c) Token diterima sebagai pembeli · d) Server crash
2. Fitur "harga saham berjalan" yang hanya mengalir dari server ke klien. Pilihan paling sederhana?
   a) WebSocket · b) Server-Sent Events · c) Polling tiap 100 ms · d) Email
3. Chat memakai Redis Pub/Sub saja. Pengguna masuk terowongan 30 detik. Pesan selama itu…
   a) Diterima saat keluar terowongan · b) Hilang · c) Diulang otomatis oleh Redis · d) Disimpan di browser
4. Pengguna dikeluarkan dari grup chat, tetapi koneksi WebSocket-nya masih terbuka. Apa yang harus dilakukan server?
   a) Tidak ada · b) Periksa keanggotaan saat mengirim pesan berikutnya dan/atau putuskan koneksi untuk ruang itu · c) Tunggu token kedaluwarsa · d) Hapus akun
5. "Masuk dengan Google" memakai…
   a) OAuth 2.0 saja · b) OpenID Connect (di atas OAuth 2.0) · c) Basic Auth · d) Cookie pihak ketiga

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Untuk toko Bu Sari, rancang model otorisasi: peran apa saja, hak apa per peran, dan aturan kepemilikan apa yang tidak bisa dinyatakan dengan peran saja |
| ⭐⭐ Coding / Lab | Kerjakan tantangan ekstra (tanda terbaca + SSE notifikasi). Lalu pindahkan token dari URL ke pesan pertama setelah koneksi terbuka, dan ukur ulang `uji_auth.py` |
| ⭐⭐⭐ Desain | Rancang sistem notifikasi untuk 5 juta pengguna yang menerima notifikasi pesanan, promo, dan chat, lewat push, email, dan dalam aplikasi. Sertakan preferensi pengguna, pembatasan laju per pengguna (I09), penyimpanan dan pengiriman ulang, dan apa yang terjadi saat penyedia push lambat (I08) |

**Whiteboard Drill (15 menit, definisi selesai Level 2):** tanpa melihat catatan, gambar desain chat di bagian 7, tulis estimasi koneksi dan pesan per detik, lalu jelaskan secara lisan apa yang terjadi saat (a) satu gateway mati, (b) log event mati, (c) replika database tertinggal. Sebutkan juga kapan kamu memilih konsistensi dan kapan ketersediaan (I04) untuk pesan, tanda terbaca, dan presence.

**Debat A vs B:** *Pilihan A:* sesi di server (Redis). *Pilihan B:* JWT berumur 15 menit dengan refresh token. Untuk aplikasi toko dengan web, aplikasi mobile, dan 6 service internal yang perlu tahu identitas pengguna, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-b · 3-b · 4-b · 5-b.

**Whiteboard (kerangka kunci):** (a) klien tersambung ulang dengan jeda acak ke gateway lain, meminta pesan sejak ID terakhir; presence diperbarui. (b) Pesan tetap tersimpan di database; siaran dan push tertunda; klien menyusul saat sinkronisasi. (c) Riwayat dari replika bisa tertinggal; pesan sendiri dan pesan sejak ID terakhir dibaca dari primary. Konsistensi: urutan pesan per percakapan dan "pesan yang dikonfirmasi tidak hilang" (kuat); tanda terbaca dan presence boleh eventual.

**Debat A vs B (analisis ringkas):** B memudahkan 6 service memverifikasi identitas tanpa memanggil penyimpanan sesi di setiap request, dan cocok untuk aplikasi mobile; umur 15 menit membatasi akibat token yang dicuri, dan refresh token yang disimpan di server bisa dicabut. A lebih sederhana untuk web satu domain dan mencabut akses langsung berlaku. Banyak sistem memakai keduanya: sesi di gateway/BFF untuk browser, token berumur pendek untuk komunikasi ke service internal.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Autentikasi dan otorisasi dibedakan dan diperiksa di server | |
| Pilihan real-time sesuai arah komunikasi | |
| Pesan tidak hilang: simpan, ID, sinkronisasi, deduplikasi | |
| Perilaku saat komponen mati dijelaskan | |
| Estimasi koneksi dan pesan dengan asumsi | |

</details>

## 17. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Rancang WhatsApp/chat | Requirement, estimasi koneksi, gateway WebSocket, simpan-lalu-siarkan, ID terurut, fan-out, presence, push, kegagalan | Hanya "pakai WebSocket" |
| 2 | Sesi atau JWT? | Pencabutan, verifikasi tanpa state, umur token, refresh token | "JWT selalu lebih baik" |
| 3 | Bagaimana memverifikasi JWT dengan aman? | Algoritma ditetapkan, exp/iss/aud, kunci kuat, rotasi kunci | Tidak tahu `alg: none` |
| 4 | Polling, SSE, atau WebSocket? | Arah komunikasi, frekuensi, dukungan infrastruktur, biaya koneksi | Selalu WebSocket |
| 5 | Bagaimana tidak kehilangan pesan saat pengguna offline? | Penyimpanan sebagai sumber kebenaran, kursor per pengguna, push, sinkronisasi saat online | "Pub/Sub menyimpannya" |

**Pertanyaan lanjutan ("bagaimana kalau…"):** grup 100.000 anggota? Enkripsi end-to-end? Pengguna punya 5 perangkat sekaligus?

## 18. 🔗 Lanjut Belajar

**Definisi selesai Level 2:** kamu dapat mendesain chat/news feed/notifikasi untuk jutaan pengguna, menjelaskan kapan memilih konsistensi vs ketersediaan, dan menunjukkan bagaimana sistem bertahan saat satu komponen mati. Kalau belum, ulangi Whiteboard Drill minggu depan sebelum lanjut.

Level 3 dimulai dengan **A01: Delapan Kekeliruan Sistem Terdistribusi & Failure Model**: apa yang sebenarnya bisa salah di jaringan dan mesin, yang menjadi dasar semua jaminan di Level 2. Konsep dari bab ini akan kembali di A02 (urutan pesan dan jam logis), A08 (chat lintas region), A11 (keamanan: rahasia, zero trust, multi-tenancy), dan A12 (capstone; studi kasus ride-hailing memakai geohash).

- Bacaan primer: [RFC 8725](https://www.rfc-editor.org/rfc/rfc8725) (JWT Best Current Practices), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), dan [MDN: WebSockets API](https://developer.mozilla.org/en-US/docs/Web/API/WebSockets_API).
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): soal desain yang dirujuk ke luar (chat) dan bagian keamanan singkat
  → *system-design* (karanpratapsingh): studi kasus "WhatsApp", serta bab "OAuth 2.0 and OpenID Connect (OIDC)", "Single Sign-On (SSO)", dan "Long polling, WebSockets, Server-Sent Events (SSE)"
  → *system-design-101* (ByteByteGo): panduan tentang JWT, OAuth, sesi vs token, dan desain chat
  Karan membahas WhatsApp dengan kerangka yang mirip bagian C. Bab ini menambahkan pengujian serangan JWT dan pengukuran kehilangan pesan pub/sub vs stream. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (kartu identitas dan daftar akses, pengeras suara vs papan bernomor). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Slack 2023; RFC 6749, 7519, 8725). (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Capstone mengikuti kerangka [CASE_STUDY_TEMPLATE.md](../../CASE_STUDY_TEMPLATE.md). (BL-39)
- [x] Geohash & quadtree sebagai Naik Level. (BL-35)
- [x] Kotak Keamanan: rahasia JWT, token di URL, hash kata sandi. (BL-09)
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
