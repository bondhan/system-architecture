# A05 — Storage Engine Internals: B-Tree vs LSM-Tree

> **Level:** Advanced · **Estimasi:** Jalur Ringan ±3 jam, Jalur Dalam ±6 jam · **Prasyarat:** [B05](../../01-basic/05-database-relasional-indexing/README.md), [B06](../../01-basic/06-nosql-memilih-penyimpanan/README.md), [I01](../../02-intermediate/01-replikasi-database/README.md) (WAL)
> **Status:** 🟠 DRAF. Lab sudah dijalankan penulis di container Linux (Docker 29.9) pada 28-11-2026, tetapi belum diuji di mesin bersih 8 GB dan belum melewati pilot pembaca (BL-21). Angka benchmark sangat bergantung pada disk; yang penting polanya, bukan angkanya.

> 🛤️ **Dua jalur (BL-22).** **Jalur Ringan:** teori, lalu benchmark dua engine nyata, bbolt (B+Tree) dan Pebble (LSM-Tree), dengan beban yang sama. **Jalur Dalam:** jalankan dan ubah LSM mini (±250 baris Go, hanya pustaka standar) dengan WAL, memtable, SSTable, bloom filter, dan kompaksi. Bagian khusus Jalur Dalam ditandai 🔬.

**Checklist progres** (centang saat selesai):
- [ ] Tebak dulu
- [ ] Baca teori
- [ ] Lab Jalur Ringan (benchmark)
- [ ] 🔬 Lab Jalur Dalam (LSM mini)
- [ ] Kuis cepat
- [ ] Latihan
- [ ] Flashcard diimpor

---

## 1. 🎯 Tujuan Belajar

B06 memilih database dari luar: relasional, dokumen, wide-column. Bab ini membuka kapnya. Hampir semua database menyimpan data dengan salah satu dari dua keluarga struktur: **B-Tree** (PostgreSQL, MySQL InnoDB, bbolt) atau **LSM-Tree** (Cassandra, RocksDB, Pebble, ScyllaDB). Pilihan itu menentukan apakah database cepat menulis atau cepat membaca, dan berapa kali lipat data yang benar-benar ditulis ke disk.

Setelah bab ini, kita bisa:
1. **Menjelaskan** cara kerja B-Tree dan LSM-Tree, termasuk WAL, memtable, SSTable, dan kompaksi.
2. **Mendefinisikan** write amplification, read amplification, dan space amplification.
3. **Mengukur** ketiganya pada engine nyata dan menafsirkan hasilnya.
4. **Menjelaskan** peran bloom filter dan tombstone di LSM.
5. **Memilih** engine berdasarkan pola beban: banyak tulis, banyak baca, scan rentang.

## 2. 🤔 Pemanasan: Tebak Dulu

Kita menulis 200.000 kunci acak (16 byte kunci + 100 byte nilai, total ±23 MB) ke dua engine, dengan fsync setiap 1.000 kunci.

1. Engine mana yang lebih cepat menulis: B+Tree (bbolt) atau LSM-Tree (Pebble)? Berapa kali lipat?
2. Untuk data 23 MB, berapa MB yang benar-benar ditulis ke file oleh B+Tree? Oleh LSM?
3. Engine mana yang lebih cepat membaca satu kunci acak?
4. Di LSM dengan 45 SSTable, mencari kunci yang **tidak ada** harus membuka berapa file? Bagaimana kalau ada bloom filter?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **LSM, ±13×** di lab (±886.000 vs ±69.000 kunci/detik). LSM hanya menambahkan ke log dan memori; B+Tree harus mengubah halaman di tempat yang tersebar.
2. **B+Tree: ±760 MB (±33× data).** Setiap batch acak menyentuh ratusan halaman 4 KB yang berbeda, dan bbolt menulis ulang setiap halaman yang berubah. **LSM: ±80 MB (±3,4×)**, sebagian besar dari WAL, flush, dan kompaksi awal. Untuk tulisan **berurutan**, B+Tree hanya ±2,6×.
3. **B+Tree, ±4,7×** (±418.000 vs ±89.000 baca/detik). Satu jalur dari akar ke daun, sementara LSM mungkin memeriksa memtable dan beberapa SSTable. Scan rentang lebih timpang lagi: ±32 juta vs ±7 juta baris/detik.
4. **Tanpa bloom filter: ±26 file** rata-rata (semua SSTable yang rentang kuncinya mencakup kunci itu). **Dengan bloom filter 10 bit/kunci: ±0,4 file**, karena filter bisa memastikan "kunci ini pasti tidak ada di sini" tanpa membaca file.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Buku Catatan Toko

Bu Sari punya dua cara mencatat stok:
- **Buku induk terurut abjad (B-Tree).** Setiap perubahan stok dicari halamannya lalu diubah di tempat. Mencari "kopi" cepat, tetapi kalau hari ini ada 1.000 perubahan untuk 1.000 barang berbeda, ia harus membuka dan menulis ulang ratusan halaman.
- **Buku harian + rekap (LSM-Tree).** Setiap perubahan ditulis di baris berikutnya buku harian, tanpa mencari apa pun. Setiap malam, catatan hari itu diurutkan dan disalin ke lembar rekap. Sesekali, beberapa lembar rekap digabung menjadi satu dan catatan yang sudah usang dibuang. Mencatat sangat cepat, tetapi mencari "kopi" bisa berarti membuka beberapa lembar rekap.

### 3.2 B-Tree (dan B+Tree)

- Data disimpan dalam **halaman** berukuran tetap (4–16 KB) yang membentuk pohon: akar → halaman cabang → halaman daun. Di B+Tree, semua data ada di daun dan daun saling terhubung berurutan, sehingga scan rentang efisien.
- Mencari kunci: ikuti satu jalur dari akar, biasanya 3–4 halaman untuk jutaan kunci. Halaman atas hampir selalu ada di cache.
- Menulis: cari halaman daun, ubah, tulis ulang halaman itu. Kalau penuh, pecah halaman (*page split*) dan perbarui induknya.
- Agar aman saat crash, perubahan dicatat dulu di **WAL** (I01), atau, seperti bbolt dan LMDB, halaman yang berubah ditulis ke tempat baru (*copy-on-write*) lalu akar diganti secara atomik.

Biaya yang tersembunyi: mengubah 116 byte berarti menulis ulang satu halaman 4 KB. Tulisan acak yang tersebar di banyak halaman membuat write amplification besar (lab: ±33×). Tulisan berurutan (ID yang terus naik, B10) menumpuk di halaman yang sama dan jauh lebih murah (lab: ±2,6×).

### 3.3 LSM-Tree

```mermaid
flowchart LR
    W[Tulis] --> WAL[(WAL<br/>append-only)]
    W --> M[Memtable<br/>terurut, di memori]
    M -->|penuh → flush| L0[SSTable L0<br/>file terurut, tidak berubah]
    L0 -->|kompaksi| L1[SSTable L1..Ln<br/>digabung, versi lama & tombstone dibuang]
    R[Baca] --> M
    R -. "terbaru dulu,<br/>bloom filter melewati file" .-> L0
    R -.-> L1
```

1. **Tulis:** tambahkan ke WAL (berurutan, murah), lalu masukkan ke **memtable** di memori.
2. **Flush:** saat memtable penuh, tulis isinya terurut ke file baru, **SSTable** (*Sorted String Table*). SSTable tidak pernah diubah setelah ditulis.
3. **Hapus:** tulis **tombstone**, penanda bahwa kunci itu sudah dihapus. Data lama tetap ada di SSTable lama sampai kompaksi.
4. **Baca:** periksa memtable, lalu SSTable dari yang terbaru. Versi pertama yang ditemukan adalah yang berlaku.
5. **Bloom filter:** setiap SSTable punya struktur kecil yang menjawab "pasti tidak ada" atau "mungkin ada". Dengan ±10 bit per kunci, peluang salah sekitar 1%. *[Medium confidence untuk angka 1%; ini aturan praktis yang umum dikutip untuk 10 bit dan beberapa fungsi hash.]*
6. **Kompaksi:** gabungkan beberapa SSTable menjadi satu, simpan versi terbaru, buang versi lama dan tombstone. Ini menulis ulang data, jadi menambah write amplification, tetapi mengurangi jumlah file yang harus diperiksa saat baca dan ruang disk.

### 3.4 Tiga Amplification

Definisi dari panduan tuning RocksDB:

| Ukuran | Definisi | B-Tree | LSM-Tree |
|---|---|---|---|
| **Write amplification** | Rasio byte yang ditulis ke storage terhadap byte yang ditulis ke database | Tinggi untuk tulisan acak (halaman penuh untuk perubahan kecil) | Sedang; naik seiring jumlah level kompaksi |
| **Read amplification** | Jumlah pembacaan disk per kueri | Rendah (satu jalur pohon) | Lebih tinggi (beberapa SSTable); bloom filter dan kompaksi menurunkannya |
| **Space amplification** | Rasio ukuran file di disk terhadap ukuran data | Sedang (halaman tidak penuh, fragmentasi) | Bergantung pada versi lama yang belum terkompaksi; kompresi sering membantu |

Tidak ada engine yang menang di ketiganya; setiap desain memilih dua dari tiga. *[Medium confidence: ini disebut "RUM conjecture" dalam literatur riset; perlu verifikasi sumber primer.]*

### 3.5 Kapan Memakai yang Mana

| Pola beban | Cenderung cocok |
|---|---|
| Banyak tulis (event, log, metrik, IoT, pesan chat) | LSM-Tree (Cassandra, ScyllaDB, RocksDB, Pebble) |
| Banyak baca titik dan rentang, transaksi OLTP | B-Tree (PostgreSQL, MySQL InnoDB) |
| Data kecil di satu proses, baca dominan | B+Tree tertanam (bbolt, LMDB, SQLite) |
| Tulis acak dengan kunci UUIDv4 di B-Tree | Pertimbangkan ID terurut waktu (B10) agar tulisan berurutan |

### 3.6 Kapan Konsep Ini Tidak Perlu Dipikirkan?

Untuk kebanyakan aplikasi, engine sudah dipilih bersama database-nya dan bekerja baik dengan pengaturan default. Konsep ini menjadi penting saat beban tulis sangat tinggi, saat disk (atau biaya IOPS cloud) menjadi bottleneck, saat memilih database untuk data yang tumbuh cepat, atau saat menafsirkan metrik seperti "kompaksi tertinggal" dan "write stall".

## 4. 🏭 Contoh Penerapan Nyata

**CockroachDB mengganti RocksDB dengan Pebble (2020).** Peter Mattis menulis bahwa CockroachDB sebelumnya bergantung pada RocksDB, yang kode sumbernya tumbuh menjadi lebih dari 350 ribu baris. Alasan membangun Pebble antara lain bug serius di RocksDB, hambatan antara Go dan C++ (termasuk biaya melintasi batas Cgo), dan kendali yang lebih besar atas fitur yang dibutuhkan CockroachDB. Pebble disebut sebagai penyimpanan kunci-nilai LSM yang terinspirasi dan kompatibel dengan RocksDB, dengan mekanisme dan heuristik kompaksi yang mirip.
Sumber: ["Introducing Pebble: A RocksDB-inspired key-value store written in Go"](https://www.cockroachlabs.com/blog/pebble-rocksdb-kv-store/), Cockroach Labs, 15 September 2020.

**bbolt.** Fork dari Bolt milik Ben Johnson, yang API-nya terinspirasi LMDB. Seluruh database adalah satu file di disk. Sumber: [README bbolt](https://github.com/etcd-io/bbolt). bbolt adalah backend penyimpanan etcd (A03). *[High confidence dari pengetahuan umum; README yang dibaca penulis tidak menyatakannya secara eksplisit.]*

**Definisi amplification.** Sumber: [RocksDB Tuning Guide](https://github.com/facebook/rocksdb/wiki/RocksDB-Tuning-Guide), bagian "Amplification factors".

☁️ **Di cloud:** jarang dipilih langsung, tetapi menentukan biaya. Penyimpanan berbasis LSM terkelola: Amazon Keyspaces (kompatibel Cassandra), Bigtable. IOPS dan throughput disk (misalnya volume EBS gp3) dibayar per unit, sehingga write amplification berpengaruh langsung ke tagihan. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Kunci berurutan untuk B-Tree.** UUIDv4 acak membuat tulisan tersebar dan halaman sering pecah; UUIDv7 atau Snowflake ID (B10) mengurangi keduanya.
- **Batch tulisan.** Lab memakai 1.000 kunci per transaksi; satu fsync per kunci akan jauh lebih lambat di kedua engine.
- **Pantau kompaksi di LSM.** Kompaksi yang tertinggal menumpuk file L0, memperlambat baca, dan akhirnya membuat engine memperlambat tulisan (*write stall*).
- **Hapus massal di LSM itu mahal.** Tombstone harus dibaca dan dibuang lewat kompaksi; pakai TTL atau hapus per rentang kalau tersedia.
- **Ukur di disk yang sama dengan produksi.** Angka di SSD lokal, disk jaringan cloud, dan laptop bisa berbeda berkali-kali lipat.
- 🔐 **Kotak Keamanan:** data yang "dihapus" belum tentu hilang dari disk. Di LSM, nilai lama tetap ada di SSTable sampai kompaksi; di B-Tree, halaman lama bisa tersisa di ruang kosong file. Untuk data pribadi yang wajib dihapus (permintaan hapus akun, regulasi perlindungan data), jangan mengandalkan `DELETE` saja: pakai enkripsi per pengguna yang kuncinya bisa dimusnahkan (*crypto-shredding*), atau pastikan kompaksi berjalan, dan perhatikan juga backup serta replika (A08).

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "LSM selalu lebih cepat" | Lebih cepat menulis; lebih lambat membaca dan scan (lab: ±4,7× lebih lambat baca acak) |
| "Menulis 100 byte berarti 100 byte ke disk" | B+Tree acak di lab: ±33× |
| "Delete langsung mengosongkan disk" | LSM menulis tombstone; ruang kembali setelah kompaksi |
| "Kompaksi itu pemborosan" | Tanpanya, baca memeriksa makin banyak file dan disk terus membengkak |
| "Bloom filter menjamin kunci ada" | Hanya menjamin "pasti tidak ada"; "mungkin ada" bisa salah |

## 7. 🛠️ Hands-on (Go + Docker)

**Prasyarat:** Docker Desktop. Go tidak perlu dipasang. Lab memakai kurang dari 300 MB RAM dan ±400 MB disk di volume Docker, dan tidak menjalankan service atau port apa pun.
**Struktur:** [lab/](lab/) berisi `cmd/bench/main.go` (benchmark bbolt vs Pebble), `cmd/minilsm/main.go` (🔬 LSM mini), `Dockerfile`, dan `docker-compose.yml` (satu container `alat` dengan volume data).

### Jalur Ringan: bbolt vs Pebble

Beban yang sama untuk setiap engine: 200.000 kunci baru acak, 200.000 penimpaan acak, 200.000 kunci baru berurutan (total 400.000 kunci hidup), lalu 50.000 baca acak dan 200 scan rentang masing-masing 1.000 baris. Byte yang ditulis diukur dari `wchar` di `/proc/self/io`: semua byte yang diserahkan proses ke `write()`, termasuk dari thread kompaksi latar belakang Pebble. `pebble-kompaksi` sama dengan `pebble`, ditambah kompaksi penuh sebelum baca.

#### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose build alat
docker compose run --rm alat minilsm         # harus diakhiri: smoke test LULUS
```

#### Langkah 2: Prediksi (tulis dulu!)
Isi tabel di Langkah 3 dengan tebakanmu, terutama kolom "× data logis".

#### Langkah 3: Amati
```bash
docker compose run --rm alat bench bbolt
docker compose run --rm alat bench pebble
docker compose run --rm alat bench pebble-kompaksi
```

| Ukuran | bbolt (B+Tree) | Pebble (LSM) | Pebble + kompaksi |
|---|---|---|---|
| Tulis acak (kunci/detik; × data logis) | | | |
| Timpa acak | | | |
| Tulis berurutan | | | |
| Baca acak (baca/detik) | | | |
| Scan rentang (baris/detik) | | | |
| Ukuran di disk | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Ukuran | bbolt (B+Tree) | Pebble (LSM) | Pebble + kompaksi |
|---|---|---|---|
| Tulis acak | ±69.000/s; 760 MB (32,8×) | ±886.000/s; 80 MB (3,4×) | ±839.000/s; 83 MB (3,6×) |
| Timpa acak | ±60.000/s; 876 MB (37,8×) | ±808.000/s; 104 MB (4,5×) | ±791.000/s; 109 MB (4,7×) |
| Tulis berurutan | ±502.000/s; 61 MB (2,6×) | ±1.037.000/s; 73 MB (3,1×) | ±901.000/s; 77 MB (3,3×) |
| Baca acak | ±418.000/s | ±89.000/s | ±120.000/s |
| Scan rentang | ±32 juta baris/s | ±6,9 juta baris/s | ±8,1 juta baris/s |
| Ukuran di disk | 101 MB | 61 MB total; SSTable 51,6 MB (L0=18, L6=6) | 61 MB total; SSTable 48,7 MB (L6=12) |

Data hidup: 400.000 kunci × 116 byte = 46,4 MB. Data logis per fase: 23,2 MB.

Pengamatan:
- B+Tree membayar mahal untuk tulisan **acak** (±33–38×), tetapi murah untuk tulisan **berurutan** (±2,6×). Dengan 1.000 kunci acak per batch, hampir setiap kunci jatuh di halaman 4 KB yang berbeda.
- LSM menulis ±3–5× data logis dengan kecepatan ±13× lebih tinggi untuk tulisan acak, karena semua tulisan berurutan (WAL dan SSTable).
- Kompaksi penuh memindahkan semua file ke L6, menurunkan jumlah SSTable dari 24 ke 12 dan menaikkan baca acak ±35%. Baca acak LSM tetap jauh di bawah B+Tree.
- Ukuran total Pebble termasuk file WAL. bbolt menyimpan halaman kosong dan ruang cadangan di file tunggalnya (±2,2× data hidup).
- Angka di mesinmu akan berbeda, terutama di Docker Desktop Mac/Windows yang memakai disk virtual. Bandingkan rasionya, bukan angka mutlaknya.

</details>

### 🔬 Jalur Dalam: LSM Mini

`minilsm` menulis 20.000 produk, 20.000 pembaruan acak, dan 5.000 penghapusan (tombstone) dengan memtable 1.000 kunci, lalu mengukur berapa SSTable yang dibaca per `Get`, menjalankan kompaksi, menghitung write amplification, dan menguji pemulihan dari WAL setelah "crash".

#### Langkah 1: Amati
```bash
docker compose run --rm alat minilsm
```

<details><summary>Hasil uji penulis</summary>

```
setelah 45.000 operasi (4.6 MB logis): 45 SSTable, 4.6 MB di disk
  baca kunci yang ada                            1.20 SSTable dibaca per Get
  baca kunci yang tidak ada, dengan bloom filter 0.41 SSTable dibaca per Get
  baca kunci yang tidak ada, TANPA bloom filter  25.95 SSTable dibaca per Get
kompaksi: menulis 1.8 MB, sekarang 1 SSTable, 1.8 MB di disk
  baca kunci yang ada setelah kompaksi           0.99 SSTable dibaca per Get
write amplification total (WAL + flush + kompaksi): 11.1 MB ditulis untuk 4.6 MB logis = 2.4×
crash sebelum flush: 300 dari 300 kunci pulih dari WAL
smoke test LULUS
```
- Bloom filter 10 bit/kunci menurunkan pembacaan file untuk kunci yang tidak ada dari ±26 ke ±0,4 per `Get`.
- Kompaksi membuang versi lama dan tombstone: 4,6 MB menjadi 1,8 MB (space amplification ±2,5× sebelum kompaksi).
- Nilai di bawah 1,0 setelah kompaksi berarti sebagian kunci yang dicari sudah dihapus dan dilewati bloom filter.

</details>

#### Langkah 2: 🔥 Rusakkan Sistemnya
Setelah mengubah kode, jalankan `docker compose build alat` lagi.
1. **Tanpa WAL.** Di `Put`, hapus penulisan ke `l.wal`. Berapa dari 300 kunci yang pulih setelah crash?
2. **Bloom filter kecil.** Ubah `bitBloom` menjadi `2 * 1024` (±2 bit/kunci). Berapa SSTable yang dibaca untuk kunci yang tidak ada?
3. **Urutan baca salah.** Di `Get`, baca SSTable dari yang **terlama** dulu. Apa yang terjadi pada kunci yang diperbarui atau dihapus?

#### Langkah 3: Refleksi
- Mengapa B+Tree menulis ±33× untuk tulisan acak, tetapi hanya ±2,6× untuk tulisan berurutan?
- Kalau aplikasimu 90% baca dan 10% tulis, engine mana yang kamu pilih? Bagaimana kalau 90% tulis?
- Kompaksi menambah write amplification. Mengapa tetap dilakukan?

#### Langkah 4: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra (🔬):** tambahkan *leveled compaction* sederhana: L0 menampung SSTable hasil flush; saat ada 4 file di L0, gabungkan ke L1; saat L1 melebihi 10× ukuran L0, gabungkan ke L2. Ukur ulang write amplification dan bandingkan dengan kompaksi penuh di lab.

## 8. 🧠 Cara Mengingat

- **Analogi:** buku induk terurut (B-Tree) vs buku harian + rekap malam (LSM).
- **Mnemonik:** **TBR** → LSM murah **T**ulis, B-Tree murah **B**aca, keduanya bayar **R**uang dengan cara berbeda.
- **Gambar mental:** diagram LSM di 3.3.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Urutan tulis di LSM? | WAL → memtable → flush ke SSTable → kompaksi |
| Apa itu SSTable? | File terurut yang tidak pernah diubah setelah ditulis |
| Apa itu tombstone? | Penanda hapus; data lama dibuang saat kompaksi |
| Fungsi bloom filter? | Menjawab "pasti tidak ada" agar SSTable bisa dilewati |
| Definisi write amplification? | Byte yang ditulis ke storage dibagi byte yang ditulis ke database |
| Mengapa B-Tree mahal untuk tulisan acak? | Setiap perubahan kecil menulis ulang satu halaman penuh di tempat yang tersebar |
| Mengapa LSM lebih lambat membaca? | Mungkin memeriksa memtable dan beberapa SSTable |

## 9. ✅ Key Takeaways

1. B-Tree mengubah halaman di tempat: baca cepat, tulisan acak mahal.
2. LSM-Tree menambah ke log lalu menggabung belakangan: tulis cepat, baca dan ruang dibayar lewat kompaksi.
3. Write, read, dan space amplification saling tukar; ukur ketiganya untuk bebanmu.
4. Bloom filter dan kompaksi adalah alasan LSM bisa membaca dengan cepat.
5. Pola kunci (acak vs berurutan) sering lebih berpengaruh daripada pilihan engine.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Sistem metrik menulis 500.000 titik data per detik dan jarang membaca. Engine yang cocok?
   a) B-Tree · b) LSM-Tree · c) Keduanya sama · d) Tidak perlu engine
2. Di LSM, kunci yang dihapus…
   a) Langsung hilang dari disk · b) Ditandai tombstone dan dibuang saat kompaksi · c) Tidak bisa dihapus · d) Dipindah ke WAL
3. Bloom filter menjawab "mungkin ada". Artinya…
   a) Kunci pasti ada · b) Kunci mungkin ada; file harus dibaca · c) Kunci pasti tidak ada · d) Filter rusak
4. Tabel PostgreSQL dengan primary key UUIDv4 lambat saat insert massal. Perbaikan yang paling langsung?
   a) Ganti ke LSM · b) Pakai ID terurut waktu (UUIDv7/Snowflake) · c) Tambah index · d) Matikan WAL
5. Tanpa WAL, LSM kehilangan…
   a) SSTable · b) Isi memtable yang belum di-flush saat crash · c) Bloom filter · d) Tidak ada

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Gambar isi memtable, SSTable, dan hasil kompaksi untuk urutan operasi: put(a,1), put(b,2), flush, put(a,3), delete(b), flush, compact |
| ⭐⭐ Coding / Lab | Ubah `bench` agar kunci tulis acak memakai UUIDv7-style (8 byte waktu + 8 byte acak) dan ukur ulang bbolt. Seberapa dekat hasilnya dengan tulis berurutan? 🔬 Kerjakan "Rusakkan Sistemnya" 1–3 |
| ⭐⭐⭐ Desain | Layanan riwayat chat (I13) menyimpan 400 juta pesan per hari dan membaca 50 pesan terakhir per percakapan. Pilih engine dan desain kunci (partisi + urutan), lalu jelaskan dampaknya pada write, read, dan space amplification |

**Debat A vs B:** *Pilihan A:* PostgreSQL (B-Tree) untuk log aktivitas pengguna, 20.000 tulisan/detik, retensi 90 hari. *Pilihan B:* Cassandra/ScyllaDB (LSM). Mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-b · 3-b · 4-b · 5-b.

**Debat A vs B (analisis ringkas):** 20.000 tulisan/detik dengan kunci berurutan waktu masih bisa ditangani PostgreSQL yang dipartisi per hari (I02), dan menghapus 90 hari cukup dengan `DROP` partisi lama, tanpa tombstone. B unggul kalau beban tumbuh jauh lebih besar, data harus tersebar di banyak node, atau tim sudah mengoperasikannya, dengan TTL bawaan dan kompaksi berbasis waktu. Kalau tim kecil dan beban ini sudah dekat batas, A dengan partisi waktu sering lebih murah dioperasikan; ukur dulu.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Cara kerja B-Tree dan LSM dijelaskan | |
| Tiga amplification didefinisikan dan diukur | |
| Bloom filter, tombstone, kompaksi dipahami | |
| Pilihan engine sesuai beban | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Mengapa Cassandra cepat menulis? | LSM: WAL + memtable, tulisan berurutan, kompaksi belakangan | "Karena NoSQL" |
| 2 | Bandingkan B-Tree dan LSM-Tree | Struktur, tiga amplification, pola beban yang cocok | Hanya "LSM lebih cepat" |
| 3 | Apa itu write amplification dan mengapa penting? | Definisi, dampak ke umur SSD dan biaya IOPS | Tidak tahu |
| 4 | Mengapa UUID acak buruk sebagai primary key di MySQL/PostgreSQL? | Tulisan tersebar, page split, cache buruk; UUIDv7 | "Tidak ada masalah" |

**Pertanyaan lanjutan ("bagaimana kalau…"):** kompaksi tertinggal saat beban puncak? SSD hampir penuh? Pembacaan didominasi kunci yang tidak ada?

## 12. 🔗 Lanjut Belajar

Bab berikutnya, **A06: Distributed KV Store (Dynamo-style)**, menaruh engine seperti ini di setiap node lalu menyebarkan data ke banyak node dengan quorum, hinted handoff, dan anti-entropy, memakai consistent hashing (I03) dan vector clock (A02).

- Bacaan primer: [RocksDB Tuning Guide](https://github.com/facebook/rocksdb/wiki/RocksDB-Tuning-Guide); [Introducing Pebble](https://www.cockroachlabs.com/blog/pebble-rocksdb-kv-store/) (Cockroach Labs, 2020); [bbolt](https://github.com/etcd-io/bbolt).
- Makalah: O'Neil dkk., "The Log-Structured Merge-Tree (LSM-Tree)", *Acta Informatica*, 1996. *[Medium confidence untuk detail bibliografi; halaman penerbit tidak bisa dibuka penulis.]*
- Buku: Martin Kleppmann, *Designing Data-Intensive Applications*, bagian "Storage and Retrieval". *[High confidence untuk topik; nomor bab perlu dicek di edisimu.]*
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian NoSQL (key-value, wide column) secara singkat
  → *system-design* (karanpratapsingh): bagian "Databases and DBMS", "SQL vs NoSQL", dan "Indexes"
  → *system-design-101* (ByteByteGo): panduan tentang struktur data di database (B-Tree, LSM, skiplist) *[perlu verifikasi]*
  Bab ini lebih dalam dari ketiganya dengan benchmark terukur dan LSM mini. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (buku induk vs buku harian + rekap). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Pebble 2020, README bbolt, RocksDB Tuning Guide). (BL-06)
- [x] Jalur Ringan dan Jalur Dalam. (BL-22)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Kotak Keamanan: data terhapus yang masih ada di disk. (BL-09)
- [x] Lab Go (BL-01) dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
