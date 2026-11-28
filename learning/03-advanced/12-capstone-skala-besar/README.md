# A12 — Capstone: Studi Kasus Skala Besar

> **Level:** Advanced · **Estimasi:** ±10 jam (dua studi kasus + sesi wawancara tiruan) · **Prasyarat:** A01–A11
> **Status:** 🟠 DRAF. Lab sudah dijalankan penulis di container Linux (Docker 29.9) pada 28-11-2026, tetapi belum diuji di mesin bersih 8 GB dan belum melewati pilot pembaca (BL-21).

> 🛤️ **Dua jalur (BL-22).** **Jalur Ringan:** kerjakan bagian 1–9 studi kasus utama dan jalankan lab apa adanya. **Jalur Dalam:** semua bagian, kedua studi kasus, ubah lab, dan bawakan sesi wawancara tiruan 45 menit dengan ADR.

Bab ini memakai [CASE_STUDY_TEMPLATE.md](../../CASE_STUDY_TEMPLATE.md) untuk dua sistem:
- **Studi kasus utama: penjualan tiket konser (flash sale).** Lab mengukur empat strategi penjualan 100 kursi kepada 2.000 pembeli serentak.
- **Studi kasus kedua: ride-hailing (ojek online).** Lab mengukur pencarian pengemudi terdekat dengan geohash (BL-35).
- **Bank studi kasus lanjutan** di bagian akhir: pembayaran, kolaborasi dokumen, video streaming, sinkronisasi file, bursa saham (BL-38).

**Checklist progres:**
- [ ] Tebak dulu (desain kasar tiket dari ingatan, 10 menit)
- [ ] Tiket: requirements, estimasi, desain, bottleneck
- [ ] Lab tiket
- [ ] Ride-hailing: desain + lab geohash
- [ ] Tulis ADR untuk satu keputusan utama
- [ ] Wawancara tiruan 45 menit (definisi selesai Level 3)

---

## 0. 🎯 Tujuan Belajar

Setelah capstone ini, kamu bisa:
1. Menurunkan requirement dan estimasi untuk sistem dengan lonjakan beban ekstrem.
2. Merancang end-to-end dengan memakai konsep Level 3: konsistensi (A03, A04), tail latency dan load shedding (A09), multi-region (A08), observability (A10), keamanan dan biaya (A11).
3. Mempertahankan tiga tradeoff utama dengan angka dari lab.
4. Membawakan sesi desain 45 menit dan menulis ADR untuk keputusan utama.

**Definisi selesai Level 3:** kamu dapat membawakan sesi desain 45 menit untuk sistem besar, menalar failure mode, mengutarakan tradeoff dengan angka, dan menulis ADR.

---

# Studi Kasus Utama: Penjualan Tiket Konser

## 1. 🤔 Tebak Dulu: Gambar Desain Kasarmu
Sebelum membaca, gambar desain sistem penjualan tiket untuk konser 50.000 kursi yang dibuka pukul 10.00, dengan 2 juta orang menunggu. Simpan gambarnya untuk dibandingkan di bagian 8.

Tebak juga: 2.000 pembeli menekan "beli" bersamaan untuk 100 kursi, dan aplikasi membaca kursi kosong lalu menuliskan nama pembeli. Berapa pembeli yang diberi tahu berhasil, dan berapa kursi yang benar-benar terisi?

<details><summary>Buka jawaban</summary>

Di lab: **2.000 pembeli diberi tahu berhasil, tetapi hanya 1–2 kursi terisi.** Semua pembeli membaca "kursi 1 kosong" pada saat hampir bersamaan, lalu saling menimpa. 1.998 orang mengira punya tiket yang tidak ada.

</details>

## 2. Requirements

Pertanyaan klarifikasi untuk "pewawancara":
- Kursi bernomor atau bebas (festival)? Satu orang boleh membeli berapa tiket?
- Berapa lama kursi ditahan selama pembeli membayar?
- Apakah ada presale untuk penggemar terverifikasi? Bagaimana dengan bot?
- Pembayaran lewat gateway pihak ketiga? Berapa lama rata-ratanya?
- Satu negara atau beberapa region?

| Jenis | Requirement |
|---|---|
| Fungsional | Lihat denah dan ketersediaan; pilih kursi; tahan kursi 10 menit; bayar; terima e-tiket; antrean virtual saat penjualan dibuka; batas 4 tiket per akun |
| Non-fungsional | **Tidak ada kursi terjual dua kali** (konsistensi kuat per kursi); tahan lonjakan 100× beban normal dalam hitungan detik; p99 "tahan kursi" < 1 detik untuk pembeli yang sudah masuk antrean; pembayaran tidak tertagih ganda; adil (urutan antrean dihormati) |
| Di luar cakupan | Penjualan kembali (resale), harga dinamis, pemindaian tiket di pintu |

## 3. Estimasi & Batasan

*Semua angka asumsi latihan. Bandingkan dengan angka nyata Ticketmaster di bagian 9.*

| Besaran | Asumsi | Hitungan | Hasil |
|---|---|---|---|
| Pengguna menunggu saat dibuka | 2 juta | | |
| Request saat pembukaan | 2 juta pengguna × 1 refresh per 2 detik | 2.000.000 / 2 | ±1 juta request/detik di tepi (CDN, antrean) |
| Pembeli yang dilepas ke sistem pemesanan | dibatasi antrean | 2.000 per detik | ±2.000 "tahan kursi"/detik |
| Kursi | 50.000 | | habis dalam ±25–60 detik kalau setiap pembeli berhasil |
| Tulisan database | tahan + bayar + terbit tiket | ±3 tulisan per kursi | ±150.000 tulisan total; puncak ±6.000/detik |
| Storage | 50.000 tiket × 2 KB | | ±100 MB per konser; kecil |

> Rasio baca:tulis saat pembukaan bisa 500:1 (melihat denah vs menahan kursi). Desain harus melindungi database tulis dari lalu lintas baca dan dari pengguna yang belum boleh membeli.

## 4. Model Data & API

```mermaid
erDiagram
    ACARA ||--o{ KURSI : punya
    KURSI ||--o| TAHANAN : "ditahan oleh"
    PESANAN ||--|{ TAHANAN : berisi
    PESANAN ||--o| PEMBAYARAN : dibayar
    PESANAN ||--o{ TIKET : menerbitkan
```

| Endpoint | Input | Output | Catatan |
|---|---|---|---|
| `GET /acara/{id}/denah` | | Status kursi (tersedia/ditahan/terjual) | Dari cache; boleh basi beberapa detik |
| `POST /antrean/{acara}` | token sesi | Posisi antrean, token masuk saat giliran | Token bertanda tangan berumur pendek (I13) |
| `POST /tahan` | token masuk, kursi[] | ID tahanan, kedaluwarsa | Idempotency key; satu transaksi untuk semua kursi; gagal kalau satu pun tidak tersedia |
| `POST /pesanan/{id}/bayar` | ID tahanan, metode | Status | Saga ke gateway pembayaran (A04); idempotency key ke gateway |
| `GET /pesanan/{id}` | | Status, e-tiket | |

Penyimpanan: **PostgreSQL** (atau database relasional terdistribusi) untuk kursi, tahanan, dan pesanan, karena butuh transaksi dan keunikan per kursi; **Redis** untuk antrean virtual dan cache denah; **object storage** untuk PDF e-tiket.

## 5. Desain Tingkat Tinggi

1. **Versi 0:** satu server + satu PostgreSQL. Patah pertama kali karena koneksi database habis dan semua pengguna (termasuk yang hanya refresh) menghantam server yang sama.
2. **Versi 1:** denah dan halaman acara dari **CDN dan cache** (I10, B07); database hanya untuk tulisan.
3. **Versi 2:** **antrean virtual** di depan pemesanan: pengguna mendapat posisi; hanya N per detik yang dilepas dengan token masuk. Inilah load shedding (A09) dengan urutan yang adil.
4. **Versi 3:** **tahan kursi atomik** di database (lab: `UPDATE ... FOR UPDATE SKIP LOCKED` atau kondisi `WHERE pembeli IS NULL`), dengan kedaluwarsa tahanan dan pembersihan berkala.
5. **Versi 4:** **pembayaran sebagai saga** (A04): tahan → bayar → terbitkan; kompensasi = lepas kursi; outbox untuk e-tiket dan notifikasi.
6. **Versi 5:** partisi per acara (I02), deteksi bot dan rate limit per akun (I09), observability dengan SLO untuk "tahan kursi" (A10), dan warm standby di region lain (A08).

```mermaid
flowchart LR
    U[Pengguna] --> CDN[CDN: halaman & denah]
    U --> Q[Antrean virtual<br/>Redis + token masuk]
    Q -->|"N per detik"| API[API pemesanan<br/>stateless]
    API -->|"tahan kursi (transaksi)"| DB[(PostgreSQL<br/>dipartisi per acara)]
    API -->|saga| PAY[Gateway pembayaran]
    DB -->|outbox| K[(Log event)]
    K --> T[Penerbit e-tiket] --> S3[(Object storage)]
    K --> N[Notifikasi]
    DB -. "perubahan status kursi" .-> CDN
```

## 6. Desain Detail

| Komponen | Opsi | Pilihan & alasan | Tradeoff |
|---|---|---|---|
| Tahan kursi | (a) baca lalu tulis; (b) kunci baris; (c) satu `UPDATE` bersyarat / `SKIP LOCKED`; (d) penghitung atomik di Redis | **(c)** di database yang menjadi sumber kebenaran, ditambah antrean di depannya (lab) | (d) lebih cepat tetapi butuh sinkronisasi ke database dan penanganan crash |
| Antrean virtual | Langsung ke API; antrean FIFO; undian | **FIFO dengan token bertanda tangan** dan laju pelepasan dari kapasitas terukur | Pengguna menunggu; butuh UI yang jujur tentang posisi |
| Kedaluwarsa tahanan | Job pembersih; TTL di Redis; dicek saat baca | **Kolom `ditahan_sampai`** + job pembersih tiap 10 detik; kursi kedaluwarsa dianggap tersedia saat tahan | Kursi bisa tampak "ditahan" beberapa detik lebih lama |
| Pembayaran | Sinkron di request; saga | **Saga dengan orkestrator** dan idempotency key ke gateway | Pembeli melihat status "diproses" |
| Konsistensi denah | Kuat; eventual | **Eventual** (cache 1–2 detik); kebenaran ditegakkan saat tahan | Pengguna kadang memilih kursi yang ternyata sudah diambil |

## 7. Bottleneck & Kegagalan

| # | Pertanyaan | Jawaban (dampak → deteksi → mitigasi → biaya) |
|---|---|---|
| 1 | API pemesanan mati di tengah penjualan | Tahanan yang sudah ditulis aman di database; klien mencoba ulang dengan idempotency key → deteksi lewat health check dan SLO → instance lain mengambil alih → biaya: kapasitas cadangan N+1 |
| 2 | Apakah database adalah single point of failure? | Ya untuk satu acara → standby sinkron di zona lain (A08), failover otomatis berbasis konsensus (A03) → RPO 0 dalam region → biaya: latency tulis +1–2 ms |
| 3 | Beban naik 10× (konser artis yang lebih besar) | Antrean menyerap; laju pelepasan tetap sesuai kapasitas database; CDN menanggung baca → biaya: waktu tunggu pengguna lebih lama, bukan sistem mati |
| 4 | Replika tertinggal | Denah dari replika/cache boleh basi; **tahan kursi selalu ke primary** (I01) |
| 5 | Gateway pembayaran lambat 30 detik | Saga dengan timeout dan status "diproses"; tahanan diperpanjang selama pembayaran berjalan; circuit breaker (I08) |
| 6 | Bot membeli semua tiket | Verifikasi penggemar sebelum penjualan, rate limit per akun dan per perangkat (I09), batas tiket per akun, deteksi pola |
| 7 | Biaya dipangkas setengah | Kapasitas server pemesanan cukup untuk laju pelepasan antrean; sisanya dari CDN; turunkan laju pelepasan, bukan kebenaran |

## 8. Bandingkan Sumber
Bandingkan gambarmu di bagian 1 dengan desain di bagian 5. Biasanya yang terlewat: antrean virtual (semua orang dibiarkan menghantam database), kedaluwarsa tahanan, dan bot.

🔍 **Bandingkan sumber** (BL-40):
→ *system-design-primer* (donnemartin): tidak punya soal tiket; prinsip cache, antrean, dan replikasi berlaku
→ *system-design* (karanpratapsingh): studi kasus "Uber" untuk bagian ride-hailing; tiket tidak dibahas *[perlu verifikasi]*
→ *system-design-101* (ByteByteGo): panduan tentang desain flash sale / ticketing *[perlu verifikasi]*
Sebagian besar sumber membahas tiket secara konseptual; capstone ini menambahkan pengukuran overselling dan strategi penguncian.

## 9. 🏭 Contoh Nyata

| Perusahaan | Kejadian / keputusan desain | Angka | Sumber (tahun) |
|---|---|---|---|
| Ticketmaster | Presale *The Eras Tour* dengan Verified Fan untuk menyaring bot; 1,5 juta orang diberi kode, 2 juta masuk daftar tunggu | 3,5 juta pra-registrasi; 3,5 miliar total request sistem (4× puncak sebelumnya); ±15% interaksi mengalami masalah; >2 juta tiket terjual 15 Nov 2022 | ["Taylor Swift \| The Eras Tour Onsale Explained"](https://business.ticketmaster.com/business-solutions/taylor-swift-the-eras-tour-onsale-explained/), Ticketmaster, 19 Nov 2022 |
| PostgreSQL | `SKIP LOCKED` melewati baris yang tidak bisa langsung dikunci; dokumentasinya menyebut ini tidak cocok untuk kerja umum karena memberi pandangan data yang tidak konsisten, tetapi bisa dipakai untuk menghindari kontensi pada tabel mirip antrean | | [PostgreSQL 16: SELECT, The Locking Clause](https://www.postgresql.org/docs/16/sql-select.html#SQL-FOR-UPDATE-SHARE) *[dibaca lewat ringkasan; periksa teks asli]* |

Ticketmaster menyebut serangan bot dan penggemar tanpa kode sebagai pendorong lalu lintas yang belum pernah terjadi. Pelajarannya untuk desain: antrean dan verifikasi di depan sistem pemesanan bukan fitur tambahan, melainkan bagian inti kapasitas.

## 10. 🛠️ Hands-on: 2.000 Pembeli, 100 Kursi

**Skenario:** tabel `kursi` berisi 100 kursi. 2.000 goroutine (pembeli) menunggu sinyal lalu menekan "beli" bersamaan. Empat strategi:
- `naif`: `SELECT` kursi kosong pertama, lalu `UPDATE ... WHERE id = $2` tanpa syarat.
- `kunci`: transaksi dengan `SELECT ... FOR UPDATE` pada kursi kosong pertama, lalu `UPDATE`.
- `skip`: satu pernyataan `UPDATE ... WHERE id = (SELECT ... FOR UPDATE SKIP LOCKED) RETURNING id`.
- `antrean`: `skip`, ditambah gerbang yang hanya membiarkan 20 pembeli menyentuh database bersamaan dan menolak langsung setelah kursi diketahui habis.

**Prasyarat:** Docker Desktop. Go tidak perlu dipasang. Lab memakai kurang dari 400 MB RAM dan tidak menerbitkan port. Pool koneksi: 50.
**Struktur:** [lab/](lab/) berisi `cmd/alat/main.go` (tiket dan ojek), `init.sql`, `Dockerfile`, dan `docker-compose.yml`.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke      # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)

| Strategi | Diberi tahu berhasil | Kursi terisi | Dijual ganda | p99 | Kueri ke database |
|---|---|---|---|---|---|
| naif | | | | | |
| kunci | | | | | |
| skip | | | | | |
| antrean | | | | | |

### Langkah 3: Ukur
```bash
for s in naif kunci skip antrean; do docker compose run --rm --no-deps alat tiket $s; done
```

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

Dua percobaan:

| Strategi | Diberi tahu berhasil | Kursi terisi | Dijual ganda | Selesai | p99 | Kueri |
|---|---|---|---|---|---|---|
| naif | 2.000 / 2.000 | 1 / 2 | 1.999 / 1.998 | ±880 ms | 843 / 862 ms | 4.000 |
| kunci | 100 / 100 | 100 / 100 | 0 | ±230 ms | 203 / 228 ms | 2.100 |
| skip | 100 / 100 | 100 / 100 | 0 | ±200 ms | 184–191 ms | 3.900 |
| antrean | 100 / 100 | 100 / 100 | 0 | 50–62 ms | 47 / 56 ms | 154 / 272 |

Pengamatan:
- `naif` adalah kegagalan terburuk: tidak ada galat, semua pembeli senang, dan sistem berbohong kepada 1.998 orang. Tes fungsional satu pengguna tidak akan pernah menemukannya.
- `kunci` dan `skip` sama-sama benar dan latency-nya mirip di skala ini. `kunci` memakai lebih sedikit kueri karena pembeli yang tidak mendapat baris langsung dianggap gagal, sedangkan lab `skip` memeriksa sisa kursi untuk menyalakan tanda "habis". Penulis memperkirakan `kunci` bisa salah melaporkan "habis" saat kursi masih ada (baris yang dikunci dievaluasi ulang setelah dilepas), tetapi itu **tidak teramati** di dua percobaan ini.
- `antrean` ±4× lebih cepat dan memakai ±15–25× lebih sedikit kueri: begitu kursi habis, 1.900 pembeli ditolak tanpa menyentuh database. Di sistem nyata, ini peran antrean virtual dan cache "sudah habis".

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
Setelah mengubah kode, jalankan `docker compose build alat` lagi.
1. **Isolasi yang lebih ketat.** Bungkus strategi `naif` dalam transaksi `SERIALIZABLE` (B05, I04) dan ulangi. Berapa kursi terisi, dan berapa pembeli mendapat galat serialisasi yang harus dicoba ulang?
2. **Pool kecil.** Ubah `pool(50)` menjadi `pool(5)`. Bagaimana p99 strategi `skip` dan `antrean` berubah?
3. **Tahanan kedaluwarsa.** Tambahkan kolom `ditahan_sampai` dan job yang melepas tahanan lewat 5 detik. Simulasikan 30% pembeli tidak membayar. Berapa kursi akhirnya terjual setelah tiga putaran?

### Langkah 5: Refleksi
- Mengapa strategi `naif` lolos semua tes fungsional?
- Di mana kebenaran ditegakkan di desainmu, dan di mana kamu menerima data basi?
- Bagaimana kamu memilih laju pelepasan antrean (pembeli per detik) dengan angka dari A09?

---

# Studi Kasus Kedua: Ride-Hailing (Ojek Online)

## Requirements & Estimasi (ringkas)

| Jenis | Requirement |
|---|---|
| Fungsional | Pengemudi mengirim lokasi tiap 4 detik; penumpang meminta perjalanan; sistem mencari pengemudi terdekat yang tersedia dan menawarkan; pelacakan real-time; tarif dan pembayaran |
| Non-fungsional | Pencocokan < 2 detik; satu pengemudi tidak boleh diberi dua penumpang sekaligus; tahan satu zona mati; data lokasi pribadi dilindungi |

| Besaran | Asumsi | Hasil |
|---|---|---|
| Pengemudi aktif saat puncak di satu kota | 100.000 | |
| Pembaruan lokasi | 100.000 / 4 detik | 25.000 tulisan/detik (kecil per tulisan, sangat sering) |
| Permintaan perjalanan | 2.000 per menit saat puncak | ±33/detik, masing-masing mencari pengemudi terdekat |
| Lokasi terkini | 100.000 × ±100 byte | ±10 MB: muat di memori |

## Desain Inti

```mermaid
flowchart LR
    D[Aplikasi pengemudi] -->|"lokasi tiap 4 s"| G[Gateway WebSocket<br/>I13]
    G --> L[Layanan lokasi<br/>indeks geohash di memori,<br/>dipartisi per wilayah]
    P[Aplikasi penumpang] --> M[Layanan pencocokan]
    M -->|"cari terdekat: sel + 8 tetangga"| L
    M -->|"tawarkan, kunci pengemudi (lease)"| S[(Status pengemudi<br/>konsisten per pengemudi)]
    M --> T[Perjalanan & tarif<br/>(saga pembayaran, A04)]
    L -->|stream| A[Analitik: permintaan per sel<br/>(A07)]
```

- **Indeks spasial:** lokasi terkini disimpan di memori, diindeks dengan geohash (I13, Naik Level). Partisi per prefiks geohash (I02); kota besar dibagi beberapa partisi.
- **Pencocokan:** cari kandidat di sel penumpang dan 8 tetangga, urutkan dengan jarak (atau perkiraan waktu tempuh), tawarkan ke satu pengemudi dengan **lease** beberapa detik agar pengemudi yang sama tidak ditawarkan ke dua penumpang (A01, A03).
- **Lokasi bersifat sementara:** kehilangan beberapa pembaruan tidak masalah (pembaruan berikutnya datang 4 detik lagi), sehingga cocok disimpan di memori dengan replikasi asinkron; riwayat perjalanan disimpan tahan lama.
- **Kotak Keamanan:** lokasi real-time adalah data pribadi yang sensitif. Simpan resolusi tinggi hanya selama perjalanan, kaburkan untuk analitik, dan batasi siapa yang boleh mengaksesnya (A11).

## Contoh Nyata

**Uber H3 (2018).** Uber membuat H3, indeks spasial hierarkis berbentuk heksagon, untuk mengoptimalkan harga dan dispatch perjalanan. Heksagon dipilih karena jarak dari pusat ke semua tetangganya sama (persegi punya dua jarak, segitiga tiga), dan karena meminimalkan galat kuantisasi saat pengguna bergerak melintasi kota.
Sumber: ["H3: Uber's Hexagonal Hierarchical Spatial Index"](https://www.uber.com/blog/h3/), Uber Engineering, 27 Juni 2018.

## Hands-on: Pengemudi Terdekat dengan Geohash

10.000 pengemudi tersebar acak di kotak kira-kira seluas Jakarta (±32 × 33 km). Untuk 500 titik penumpang acak, cari 5 pengemudi terdekat dengan: brute force (semua pengemudi), geohash presisi 6 hanya di sel penumpang, dan geohash di sel penumpang + 8 tetangga.
```bash
docker compose run --rm --no-deps alat ojek
```

<details><summary>Hasil uji penulis</summary>

```
10000 pengemudi di area ±32 × 33 km; sel geohash presisi 6 ≈ 0.61 × 1.21 km; contoh Monas: qqguyg
  metode                           kandidat diperiksa     hasil = brute force      waktu per kueri
  brute force (semua pengemudi)       10000 rata-rata      100.0%                    17215.5 µs
  geohash: sel sendiri saja               7 rata-rata       11.6% (96 kueri dapat < 5 pengemudi)      7.3 µs
  geohash: sel + 8 tetangga              64 rata-rata      100.0%                       68.2 µs
```
- Sel sendiri saja sangat cepat tetapi hanya 11,6% hasilnya benar: pengemudi terdekat sering berada di sel sebelah, dan 96 kueri bahkan tidak mendapat 5 pengemudi.
- Sel + 8 tetangga memeriksa ±64 kandidat (bukan 10.000) dan, di kepadatan ini, selalu sama dengan brute force, ±250× lebih cepat. Brute force di lab sengaja naif (mengurutkan semua pengemudi).
- Hasil 100% bergantung pada kepadatan: di daerah sepi, 5 pengemudi terdekat bisa lebih jauh dari satu cincin sel. Sistem nyata memperluas pencarian (presisi lebih kecil atau cincin kedua) sampai cukup kandidat, dan memakai waktu tempuh, bukan jarak garis lurus.

</details>

**🔥 Rusakkan:** ubah jumlah pengemudi menjadi 500. Seberapa sering sel + 8 tetangga berbeda dari brute force? Tambahkan perluasan otomatis ke presisi 5 kalau kandidat kurang dari 20, lalu ukur lagi.

---

## 11. 📝 Latihan

| Tingkat | Soal |
|---|---|
| ⭐⭐ | Tiket: tambahkan "pilih kursi bernomor di denah" (bukan kursi pertama yang kosong). Bagian desain mana yang berubah, dan bagaimana menangani dua orang yang memilih kursi yang sama? |
| ⭐⭐ | Ride-hailing: tambahkan perjalanan bersama (dua penumpang searah). Komponen mana yang berubah? |
| ⭐⭐⭐ | Tiket untuk tur dunia: 5 region, penjualan dibuka bersamaan per kota. Gambar ulang dengan penempatan data per acara di region terdekat, hitung ulang biaya (A11), dan tulis ADR untuk keputusan "satu database global vs database per region" |

**Whiteboard drill 10 menit:** gambar ulang desain tiket di bagian 5 dari ingatan, lalu cocokkan.

### Bank Studi Kasus Lanjutan (BL-38)
Untuk latihan sesi 45 menit berikutnya. Setiap kasus: konsep utama dan pertanyaan yang biasanya menentukan desain.

| Sistem | Konsep utama | Pertanyaan penentu |
|---|---|---|
| **Sistem pembayaran** | Idempotency (B04), saga & outbox (A04), ledger double-entry, rekonsiliasi, konsistensi kuat | Bagaimana menjamin tidak ada pembayaran ganda saat gateway timeout? |
| **Kolaborasi dokumen (ala Google Docs)** | Operational Transformation atau CRDT (A06), WebSocket (I13), urutan kejadian (A02) | Dua orang mengetik di posisi yang sama secara bersamaan: hasilnya? |
| **Video streaming** | Object storage & CDN (I10), transcoding pipeline (A07), adaptive bitrate, biaya egress (A11) | Berapa biaya CDN per jam tontonan, dan bagaimana menurunkannya? |
| **Sinkronisasi file (ala Dropbox)** | Chunking & deduplikasi, metadata vs blok, konflik (A02), notifikasi perubahan | Laptop offline seminggu lalu tersambung: apa yang disinkronkan dan bagaimana konfliknya? |
| **Bursa saham (opsional)** | Order book di memori, urutan total (A03), latency mikrodetik, audit | Mengapa matching engine biasanya satu thread per instrumen? |

## 12. 🎤 Wawancara Tiruan

Skrip 45 menit: klarifikasi 5 menit → estimasi 5 → desain tingkat tinggi 10 → desain detail 15 → bottleneck 10. Rekam dirimu atau minta teman menjadi pewawancara dengan pertanyaan dari bagian 7. Setelahnya, tulis ADR untuk satu keputusan utama memakai format di A11 ([contoh](../11-keamanan-biaya-keputusan/contoh-adr-0001-arsitektur-toko.md)).

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai | Catatan |
|---|:-:|---|
| Mengajukan pertanyaan klarifikasi | | |
| Estimasi masuk akal & asumsi dinyatakan | | |
| Desain dimulai sederhana, berkembang bertahap | | |
| Tradeoff disebut dengan angka (lab, estimasi, biaya) | | |
| Kegagalan & bottleneck diantisipasi | | |
| Komunikasi jelas dan terstruktur | | |
| ADR ditulis untuk keputusan utama | | |

Skor 11–14: definisi selesai Level 3 tercapai. Di bawah itu, ulangi dengan kasus lain dari bank studi kasus minggu depan.

## 13. ✅ Key Takeaways
1. Kebenaran ditegakkan di satu tempat (transaksi database per kursi, lease per pengemudi); sisanya boleh basi.
2. Strategi naif yang lolos tes fungsional bisa menjual satu kursi kepada 2.000 orang; uji konkurensi wajib.
3. Antrean dan penolakan dini melindungi sumber kebenaran dan memberi latency terbaik (lab: ±4× lebih cepat, ±15–25× lebih sedikit kueri).
4. Bot dan lalu lintas tanpa izin bisa menjadi beban terbesar; verifikasi dan rate limit adalah bagian kapasitas.
5. Indeks spasial mengubah pencarian 10.000 kandidat menjadi ±64, asal tetangga sel ikut diperiksa.
6. Setiap keputusan besar ditulis sebagai ADR dengan angka dan pemicu peninjauan.

## 14. 🔗 Lanjut Belajar
- Bab konsep terkait: A03 (lease, konsensus), A04 (saga), A08 (multi-region), A09 (antrean, load shedding), A10 (SLO), A11 (biaya, ADR), I13 (WebSocket, geohash).
- Sumber primer: [Ticketmaster: The Eras Tour Onsale Explained](https://business.ticketmaster.com/business-solutions/taylor-swift-the-eras-tour-onsale-explained/) (2022); [Uber H3](https://www.uber.com/blog/h3/) (2018); [PostgreSQL 16: SELECT locking clause](https://www.postgresql.org/docs/16/sql-select.html#SQL-FOR-UPDATE-SHARE).
- Kurikulum selesai. Langkah berikutnya: kerjakan satu kasus per minggu dari bank studi kasus, dan catat pertanyaan terbuka di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi berasal dari kehidupan sehari-hari. (BL-25) *Capstone memakai cerita konser dan ojek langsung.*
- [x] Istilah Inggris dijelaskan saat pertama muncul dan masuk `GLOSSARY.md`. (BL-03)
- [x] Setiap contoh perusahaan punya sumber primer + tahun (Ticketmaster 2022, Uber 2018). (BL-06)
- [x] Geohash dipakai di studi kasus ride-hailing. (BL-35)
- [x] Bank studi kasus Advanced (Dropbox, bursa saham opsional). (BL-38)
- [x] Jalur Ringan dan Jalur Dalam. (BL-22)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Lab Go (BL-01) dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
