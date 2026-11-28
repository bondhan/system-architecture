# I02 — Partitioning & Sharding

> **Level:** Intermediate · **Estimasi:** ±5 jam · **Prasyarat:** [B05](../../01-basic/05-database-relasional-indexing/README.md), [B10](../../01-basic/10-estimasi-kapasitas/README.md), [I01](../01-replikasi-database/README.md)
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

Replikasi (I01) menambah kapasitas baca, tetapi semua tulisan tetap lewat satu primary, dan semua data tetap harus muat di satu server. Saat tulisan atau ukuran data melewati batas itu, data harus dipecah: setiap server memegang **sebagian** data. Memecah data mudah dijelaskan dan sulit dikerjakan dengan baik, karena keputusan "dipecah berdasarkan apa" menentukan query mana yang tetap murah dan mana yang menjadi mahal selamanya.

Setelah bab ini, kita bisa:
1. **Membedakan** partisi vertikal, partisi horizontal (sharding), dan federation.
2. **Membandingkan** sharding berbasis rentang (*range*) dan berbasis hash.
3. **Memilih** kunci shard dari pola query, dan mengenali *hot shard*.
4. **Mengukur** biaya query yang tidak memakai kunci shard (scatter-gather).
5. **Menjelaskan** mengapa `hash mod N` membuat resharding mahal, dan bagaimana shard logis menguranginya.

## 2. 🤔 Pemanasan: Tebak Dulu

Tabel pesanan toko Bu Sari kini berisi 2 miliar baris dan menerima 20.000 tulis per detik, terlalu banyak untuk satu server. Tim memecahnya ke **3 server** berdasarkan `pelanggan_id`. Satu pelanggan, sebuah toko grosir, memegang 20% semua pesanan.

Tulis jawabanmu sebelum lanjut:
1. Kira-kira berapa persen pesanan ada di server yang memegang toko grosir itu?
2. Laporan "omzet per hari untuk seluruh toko" dulu satu query. Sekarang bagaimana?
3. Tahun depan tim menambah server ke-4. Kalau shard dihitung dengan `hash(pelanggan_id) mod jumlah_server`, berapa persen data yang harus dipindahkan?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **Sekitar 46%**, bukan 33%. Satu pelanggan tidak bisa dipecah ke beberapa shard kalau kunci shard-nya `pelanggan_id`, jadi seluruh pesanannya menumpuk di satu server. Hash tidak menolong untuk satu kunci yang sangat besar. Ini *hot shard*.
2. Laporan harus dikirim ke **ketiga** server, lalu hasilnya digabung di aplikasi (*scatter-gather*). Di lab, query satu pelanggan butuh ±0,1 ms, sedangkan laporan omzet ±2,5–2,8 ms dan makin mahal dengan jumlah shard.
3. **Sekitar 75%**, padahal secara teori cukup memindahkan 25% (seperempat data ke server baru). `mod N` mengubah tujuan hampir semua kunci saat N berubah. Dengan 120 shard logis yang dipetakan ke server, angkanya turun ke ±25%.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Satu Lemari Arsip Sudah Penuh

Bayangkan kantor kelurahan dengan satu lemari arsip untuk semua warga. Saat lemari penuh, kelurahan membeli lemari kedua. Sekarang harus diputuskan: lemari mana untuk arsip siapa? Kalau dibagi per huruf awal nama (A–M, N–Z), mencari arsip satu warga tetap cepat, tetapi "semua warga RT 05" harus dicari di kedua lemari. Kalau suatu hari banyak warga bernama berawalan "S", lemari kedua penuh lebih dulu.

> **Partitioning** adalah memecah data menjadi bagian-bagian. **Sharding** (partisi horizontal) adalah memecah **baris** sebuah tabel ke beberapa server, sehingga setiap server (**shard**) memegang sebagian baris dengan skema yang sama. Kolom yang menentukan baris pergi ke shard mana disebut **kunci shard** (*shard key* atau *partition key*).

### 3.2 Konsep Inti

#### Tiga Cara Memecah

| Cara | Yang dipecah | Contoh | Kapan |
|---|---|---|---|
| **Partisi vertikal / federation** | Tabel atau fungsi ke database berbeda | Database `pengguna`, database `pesanan`, database `katalog` | Langkah pertama yang murah; setiap kelompok tabel punya bebannya sendiri |
| **Sharding (horizontal)** | Baris satu tabel ke beberapa server | Pesanan pelanggan 1–1000 di shard 0, dst. | Satu tabel terlalu besar atau terlalu sering ditulis untuk satu server |
| **Partisi di dalam satu server** | Baris ke beberapa tabel fisik di server yang sama | Partisi per bulan di PostgreSQL (`PARTITION BY RANGE`) | Memudahkan penghapusan data lama dan query per rentang, tanpa menambah kapasitas |

Federation (partisi vertikal) memecah berdasarkan **fungsi**, sehingga JOIN antar-fungsi (misalnya pesanan dengan katalog) pindah ke aplikasi. Sharding memecah berdasarkan **baris**, sehingga query yang tidak memakai kunci shard harus bertanya ke semua shard.

#### Range vs Hash

| | **Range** | **Hash** |
|---|---|---|
| Aturan | Rentang nilai kunci → shard (1–1000 → shard 0) | `hash(kunci) mod N` → shard |
| Query rentang (`pelanggan_id BETWEEN 100 AND 200`) | Murah, satu shard | Mahal, semua shard |
| Sebaran beban | Bisa timpang kalau kunci naik terus (ID baru, waktu): semua tulisan baru jatuh di shard terakhir | Rata untuk banyak kunci kecil |
| Menambah shard | Pecah satu rentang menjadi dua | Dengan `mod N`, hampir semua kunci berpindah (lihat bawah) |
| Satu kunci yang sangat besar | Tetap di satu shard | Tetap di satu shard |

#### Memilih Kunci Shard

Kunci shard yang baik:
1. **Ada di hampir setiap query yang sering**, sehingga query itu cukup ke satu shard.
2. **Punya banyak nilai berbeda** dan tidak ada nilai yang terlalu besar.
3. **Mengelompokkan data yang dibaca bersama.** Notion memakai ID workspace, sehingga semua blok satu workspace ada di shard yang sama (bagian 4).
4. **Tidak naik terus**, kalau memakai range. Kunci yang naik terus (waktu, ID berurutan) membuat satu shard menerima semua tulisan baru.

Tidak ada kunci yang membuat **semua** query murah. Pilih untuk query yang paling sering dan paling penting, lalu tangani sisanya dengan cara lain: scatter-gather, tabel ringkasan, atau salinan data dengan kunci berbeda (indeks global).

#### Scatter-Gather

Query tanpa kunci shard dikirim ke semua shard (*scatter*), lalu hasilnya digabung (*gather*). Biayanya naik dengan jumlah shard, dan latency-nya ditentukan shard **paling lambat** (A09). Penggabungan juga tidak selalu mudah: `SUM` dan `COUNT` bisa dijumlahkan, tetapi rata-rata, median, `ORDER BY ... LIMIT`, dan JOIN antar-shard butuh kerja tambahan di aplikasi.

#### Resharding dan Shard Logis

Dengan `shard = hash(kunci) mod N`, mengubah N dari 3 ke 4 mengubah tujuan sebagian besar kunci, sebab sisa bagi sebuah angka terhadap 3 dan terhadap 4 hampir tidak berhubungan. Secara teori, menambah server ke-4 hanya perlu memindahkan seperempat data.

Solusi umum: buat **banyak shard logis** sejak awal (misalnya 120 atau 480), petakan setiap kunci ke shard logis dengan `hash mod 120` (angka ini tidak pernah berubah), lalu petakan shard logis ke server fisik dengan sebuah tabel. Menambah server berarti memindahkan **sebagian shard logis** utuh ke server baru, bukan menghitung ulang semua kunci. Angka seperti 120 atau 480 dipilih karena habis dibagi banyak angka, sehingga mudah dibagi rata ke 3, 4, 5, 6, 8, … server. Teknik lain, *consistent hashing*, dibahas di I03.

### 3.3 Variasi dan Tradeoff

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **Belum sharding** (scale up + replika) | Paling sederhana; JOIN dan transaksi tetap mudah | Ada batas atas | Kebanyakan aplikasi; tunda selama angka mengizinkan (B09) |
| **Federation** | Murah; tanpa mengubah tiap query | Hanya menunda; satu tabel besar tetap di satu server | Langkah pertama |
| **Sharding di aplikasi** | Kendali penuh | Setiap kode akses data harus tahu kunci shard; migrasi rumit | Tim dengan kebutuhan jelas (Notion) |
| **Lapisan proxy sharding** (Vitess, Citus, proxy buatan sendiri) | Aplikasi hampir tidak berubah | Komponen tambahan; tidak semua query didukung | Banyak layanan memakai database yang sama (Figma) |
| **Database terdistribusi** (Cassandra, CockroachDB, DynamoDB) | Sharding bawaan | Model data dan konsistensi berbeda dari relasional biasa | Skala sangat besar sejak awal (B06, A06) |

Biaya sharding yang sering terlupakan: transaksi lintas shard (A04), keunikan global (ID unik, B10), backup yang konsisten di semua shard, perubahan skema di banyak server, dan alat operasional yang harus tahu topologi.

### 3.4 Angka yang Perlu Diingat

*Hasil satu mesin lab, 3 shard, 30.000 pesanan.*

| Besaran | Nilai | Asal |
|---|---|---|
| Sebaran hash tanpa hot key | ±32% / 33% / 35% | Lab |
| Shard yang memegang pelanggan 20% | ±46% | Lab (hash dan range) |
| Query satu pelanggan dengan kunci shard | ±0,1 ms | Lab |
| Query berdasarkan ID pesanan (bukan kunci shard), 3 shard paralel | ±0,55 ms | Lab |
| Omzet per hari, scatter-gather 3 shard | ±2,5–2,8 ms | Lab |
| Kunci berpindah, `mod N`: 3→4 / 4→5 / 10→11 | 75% / 80% / 91% | Lab |
| Sama, 120 shard logis | 25% / 20% / 8% | Lab |

> 🔎 **Naik Level (opsional):** bagaimana memecah satu pelanggan raksasa? Salah satu cara adalah kunci gabungan, misalnya `(pelanggan_id, bulan)`, khusus untuk pelanggan besar, dengan tabel kecil yang mencatat pelanggan mana yang "dipecah". Pikirkan apa yang terjadi pada query "semua pesanan pelanggan #1" setelahnya.

## 4. 🏭 Contoh Penerapan Nyata

**Notion: 480 shard logis di 32 database (2021).** Notion menjalankan satu database PostgreSQL besar sampai tekanan terhadapnya, termasuk proses VACUUM yang tersendat dan risiko *transaction ID wraparound*, memaksa mereka memecahnya. Mereka memakai **ID workspace** sebagai kunci partisi, karena setiap blok milik tepat satu workspace, dan memecah semua tabel yang terhubung ke tabel `block`. Hasilnya **480 shard logis yang tersebar merata di 32 database fisik** (15 shard logis per database, masing-masing sebagai schema PostgreSQL). Angka 480 dipilih karena habis dibagi banyak angka, sehingga jumlah server bisa tumbuh dari 32 ke 40 ke 48. Migrasinya mengikuti empat langkah: tulis ganda ke lama dan baru, isi data lama (*backfill*), verifikasi, lalu pindah. Pelajaran pertama yang mereka tulis: **shard lebih awal**, sebelum database terlalu tertekan untuk menanggung beban migrasinya sendiri.
Sumber: Garrett Fidalgo, ["Herding elephants: Lessons learned from sharding Postgres at Notion"](https://www.notion.com/blog/sharding-postgres-at-notion), Notion Blog, 6 Oktober 2021.

**Figma: partisi vertikal dulu, lalu sharding horizontal (2024).** Database Figma tumbuh hampir 100 kali sejak 2020. Mereka mulai dari satu PostgreSQL di instance AWS fisik terbesar, lalu sampai akhir 2022 menambah cache, replika baca, dan selusin database yang dipartisi **vertikal**. Setelah itu mereka memecah secara horizontal. Tabel yang berhubungan dikelompokkan dalam "colo" (*colocation*) yang memakai kunci shard dan tata letak fisik yang sama, sehingga JOIN dan transaksi tetap bisa dilakukan kalau dibatasi pada satu kunci shard. Mereka membangun **DBProxy**, layanan Go di antara aplikasi dan PgBouncer, yang mem-parse query dan mengarahkannya ke shard yang tepat. Sharding dilakukan **logis dulu** (aplikasi berperilaku seolah-olah data sudah dipecah, memakai view, dan diuji bertahap) sebelum data benar-benar dipindahkan secara **fisik**. Kunci shard mereka di-hash (misalnya UserID, FileID, OrgID) untuk menghindari titik panas dari ID yang berurutan.
Sumber: Sammy Steele, ["How Figma's databases team lived to tell the scale"](https://www.figma.com/blog/how-figmas-databases-team-lived-to-tell-the-scale/), Figma Blog, 14 Maret 2024.

☁️ **Di cloud:** PostgreSQL dengan sharding terkelola misalnya Azure Cosmos DB for PostgreSQL (Citus); MySQL dengan Vitess tersedia di beberapa layanan terkelola; database dengan partisi bawaan: DynamoDB, Cloud Spanner, Cosmos DB. Nama dan fitur sering berubah; periksa dokumentasi resmi. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Tunda sharding selama angka mengizinkan.** Scale up, replika, cache, dan partisi vertikal jauh lebih murah (B09, I01, B07).
- **Tapi jangan menunggu sampai database sekarat.** Migrasi sharding sendiri butuh kapasitas cadangan (pelajaran Notion).
- **Daftar query dulu, baru pilih kunci shard.** Hitung berapa persen query yang cukup ke satu shard.
- **Buat shard logis jauh lebih banyak dari server** sejak awal.
- **Masukkan informasi shard ke ID** (seperti Instagram di B10) agar ID saja cukup untuk tahu shard-nya.
- **Pantau ukuran dan beban per shard**, bukan hanya total. Hot shard terlihat sebagai satu shard yang jauh di atas rata-rata.
- 🔐 **Kotak Keamanan:** pada aplikasi multi-tenant (banyak pelanggan bisnis), kunci shard sering sama dengan ID tenant, sehingga query yang lupa memfilter tenant bisa membaca data tenant lain yang kebetulan berada di shard yang sama. Pastikan setiap query membawa ID tenant dan diperiksa di lapisan akses data, bukan hanya di UI (B04: BOLA; A11: multi-tenancy). Backup dan akses administratif juga harus dikelola per shard dengan aturan yang sama.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Hash membuat beban selalu rata" | Hash meratakan banyak kunci kecil. Satu kunci besar tetap di satu shard (lab: 46%) |
| "Sharding mempercepat semua query" | Query dengan kunci shard tetap cepat; query lain menjadi scatter-gather yang makin mahal |
| "Tambah shard kapan saja dengan mudah" | Dengan `mod N`, 75–90% data berpindah. Rencanakan shard logis sejak awal |
| "Kunci shard bisa diganti nanti" | Mengganti kunci shard berarti memindahkan hampir semua data. Ini keputusan paling mahal untuk diubah |
| "Range sharding pada waktu itu wajar" | Semua tulisan baru jatuh di shard terakhir; shard lain menganggur |
| "Sharding menggantikan replikasi" | Setiap shard tetap butuh replika untuk ketahanan (I01) |

## 7. 🛠️ Hands-on (Python + PostgreSQL + Docker)

**Skenario:** tiga shard PostgreSQL dan router sharding di sisi aplikasi (`shard.py`). Kita memuat 30.000 pesanan dari 3.000 pelanggan, satu di antaranya memegang 20% pesanan, dengan strategi range dan hash. Lalu kita membandingkan biaya query dan menghitung biaya resharding.
**Prasyarat:** Docker Desktop. Lab memakai sekitar 600 MB RAM.
**Struktur:** [lab/](lab/) berisi `shard.py` (router), `muat.py` (memuat dan menampilkan sebaran), `query.py` (query satu shard vs scatter-gather), `reshard.py` (perhitungan kunci yang berpindah), dan `smoke_test.py`.

```mermaid
flowchart LR
    A[aplikasi + shard.py] -->|"hash(pelanggan_id) mod 3"| S0[(shard0)] & S1[(shard1)] & S2[(shard2)]
```

> 🔐 Port database tidak diterbitkan ke host. Kalau kamu mengubah berkas `.py`, jalankan `docker compose build alat`.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Tebak sebaran pesanan per shard untuk range dan hash, dengan dan tanpa pelanggan besar. Tebak juga urutan biaya keempat query di `query.py`, dan persentase kunci yang berpindah saat 3→4 shard.

### Langkah 3: Amati
```bash
docker compose run --rm --no-deps alat muat.py --strategi range
docker compose run --rm --no-deps alat query.py --strategi range
docker compose run --rm --no-deps alat muat.py --strategi hash
docker compose run --rm --no-deps alat query.py --strategi hash
docker compose run --rm --no-deps alat muat.py --strategi hash --grosir-persen 0
docker compose run --rm --no-deps alat reshard.py --dari 3 --ke 4
docker compose run --rm --no-deps alat reshard.py --dari 10 --ke 11
```

| Skenario | shard0 | shard1 | shard2 |
|---|---|---|---|
| Range, pelanggan besar 20% | | | |
| Hash, pelanggan besar 20% | | | |
| Hash, tanpa pelanggan besar | | | |

| Query (hash) | ms | Shard yang disentuh |
|---|---|---|
| Pesanan satu pelanggan, dengan kunci shard | | |
| Pesanan satu pelanggan, ditanya ke semua shard | | |
| Cari pesanan berdasarkan ID | | |
| Omzet per hari | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Skenario | shard0 | shard1 | shard2 |
|---|---|---|---|
| Range, pelanggan besar 20% | 46,6% | 27,0% | 26,4% |
| Hash, pelanggan besar 20% | 25,5% | 46,0% | 28,5% |
| Hash, tanpa pelanggan besar | 31,8% | 33,3% | 34,9% |

| Query (hash) | ms | Shard yang disentuh |
|---|---|---|
| Pesanan satu pelanggan, dengan kunci shard | 0,14 | 1 |
| Pesanan satu pelanggan, ditanya ke semua shard | 0,64 | 3 (berurutan) |
| Cari pesanan berdasarkan ID | 0,55 | 3 (paralel) |
| Omzet per hari | 2,84 | 3 (paralel + gabung) |

Resharding `mod N`: 3→4 memindahkan 75,2% kunci, 4→5 80,1%, 10→11 91,0%. Dengan 120 shard logis: 24,8%, 19,8%, 8,1%. Pada 10→11, 120 tidak habis dibagi 11, sehingga satu server mendapat sedikit lebih sedikit; inilah alasan Notion memilih angka yang habis dibagi banyak angka.

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
1. **Satu shard mati.** `docker compose stop shard1`, lalu jalankan `query.py`. Query mana yang masih jalan, dan mana yang gagal? Apa artinya bagi laporan "omzet per hari"?
2. **Kunci yang naik terus.** Ubah `muat.py` agar pelanggan baru (ID 2.501–3.000) memegang 60% pesanan, lalu muat dengan `--strategi range`. Shard mana yang menanggung beban, dan apa analoginya untuk sharding berdasarkan waktu?
3. **Lupa kunci shard.** Tulis query yang mencari semua pesanan dengan `total > 400000` dan ukur waktunya. Bagaimana kalau ada 100 shard?

### Langkah 5: Refleksi
- Untuk aplikasi chat grup, apa kunci shard yang kamu pilih untuk tabel pesan? Query apa yang menjadi mahal?
- Mengapa hash tidak menolong toko grosir? Apa saja pilihan untuk menanganinya?
- Mengapa Notion dan Figma sama-sama melakukan langkah bertahap (tulis ganda, view logis) alih-alih memindahkan data dalam satu malam?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** ubah `shard.py` agar memakai 120 shard logis dengan tabel pemetaan ke 3 server, lalu tambahkan shard ke-4 (`shard3` di `docker-compose.yml`) dan tulis skrip yang memindahkan hanya shard logis yang berpindah. Hitung berapa baris yang benar-benar dipindahkan.

## 8. 🧠 Cara Mengingat

- **Analogi:** lemari arsip kelurahan. Dibagi per huruf awal (range) atau per nomor undian (hash). Arsip satu warga mudah dicari; "semua warga RT 05" harus dicari di semua lemari. Keluarga besar dengan arsip setebal satu lemari tetap memenuhi lemari itu, bagaimanapun cara membaginya.
- **Mnemonik kunci shard yang baik:** **S-B-K-N** → **S**ering dipakai di query, **B**anyak nilai, **K**elompokkan data yang dibaca bersama, **N**aik-terus dihindari (untuk range).
- **Gambar mental:** tiga silinder shard dengan satu yang lebih tinggi bertanda "hot", dan panah scatter-gather ke ketiganya.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Beda partisi vertikal, sharding, dan partisi di dalam satu server? | Tabel/fungsi ke database berbeda; baris ke server berbeda; baris ke tabel fisik berbeda di server yang sama |
| Kelebihan range sharding? | Query rentang murah, satu shard |
| Kelemahan range sharding? | Timpang untuk kunci yang naik terus |
| Kelebihan hash sharding? | Sebaran rata untuk banyak kunci kecil |
| Apa itu hot shard? | Shard yang menanggung beban jauh di atas rata-rata, sering karena satu kunci besar |
| Apa itu scatter-gather? | Query dikirim ke semua shard lalu hasilnya digabung |
| Mengapa `mod N` mahal saat menambah shard? | Hampir semua kunci berpindah tujuan (3→4: ±75%) |
| Apa solusinya? | Banyak shard logis yang dipetakan ke server, atau consistent hashing (I03) |
| Pelajaran utama Notion? | Shard lebih awal, sebelum database terlalu tertekan |

## 9. ✅ Key Takeaways

1. Sharding memecah baris ke beberapa server untuk menambah kapasitas tulis dan ukuran data, sesuatu yang tidak bisa dilakukan replikasi.
2. Kunci shard adalah keputusan termahal untuk diubah. Pilih dari pola query yang paling sering.
3. Range memudahkan query rentang tetapi rawan timpang; hash meratakan banyak kunci kecil tetapi tidak menolong satu kunci besar.
4. Query tanpa kunci shard menjadi scatter-gather yang makin mahal seiring jumlah shard.
5. `hash mod N` memindahkan hampir semua data saat N berubah. Buat banyak shard logis sejak awal.
6. Tunda sharding selama scale up, replika, cache, dan partisi vertikal masih cukup, tetapi jangan menunggu sampai database sekarat.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Query paling sering di aplikasi adalah "semua catatan milik satu pengguna". Kunci shard terbaik?
   a) ID catatan · b) ID pengguna · c) Tanggal dibuat · d) Kategori catatan
2. Sharding range berdasarkan tanggal pesanan. Apa masalah utamanya?
   a) Query rentang mahal · b) Semua tulisan baru jatuh di satu shard · c) Tidak bisa dibackup · d) Tidak ada
3. Hash sharding ke 8 shard. Query "pesanan dengan nomor resi X" (resi bukan kunci shard). Berapa shard yang disentuh?
   a) 1 · b) 2 · c) 8 · d) 0
4. Mengapa Notion memilih 480 shard logis?
   a) Angka keberuntungan · b) Habis dibagi banyak angka, mudah dibagi rata ke berbagai jumlah server · c) Batas PostgreSQL · d) Jumlah pelanggan
5. Langkah pertama yang paling murah sebelum sharding horizontal?
   a) Ganti database · b) Partisi vertikal / federation, replika, dan cache · c) Pecah semua tabel · d) Tulis ulang aplikasi

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Untuk marketplace (penjual, produk, pesanan, ulasan), tentukan tabel mana yang tidak perlu di-shard, mana yang di-shard, dan dengan kunci apa. Sebut tiga query yang menjadi scatter-gather |
| ⭐⭐ Coding / Lab | Kerjakan tantangan ekstra (120 shard logis + shard ke-4). Laporkan jumlah baris yang berpindah dibanding `mod N` |
| ⭐⭐⭐ Desain | Rancang migrasi dari satu database pesanan (2 miliar baris, 20.000 tulis/detik) ke database ber-shard tanpa downtime lebih dari 5 menit. Pakai langkah tulis ganda, backfill, verifikasi, dan perpindahan. Tentukan cara membatalkan (rollback) di setiap langkah |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar router sharding dengan tiga shard, lalu tunjukkan jalur query dengan kunci shard dan tanpa kunci shard. Di sampingnya, gambar pemetaan 12 shard logis ke 3 lalu 4 server.

**Debat A vs B:** *Pilihan A:* shard tabel pesanan berdasarkan `pelanggan_id`. *Pilihan B:* berdasarkan `toko_id` (penjual). Untuk marketplace di mana pembeli melihat riwayat pesanannya dan penjual melihat pesanan masuk, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-b · 3-c · 4-b · 5-b.

**Debat A vs B (analisis ringkas):** kedua sisi sama-sama sering dipakai, jadi tidak ada kunci yang membuat keduanya murah. Pilihan yang umum: shard utama berdasarkan sisi yang paling sering atau paling penting, lalu simpan **salinan** pesanan (atau indeks ringkas) yang di-shard berdasarkan kunci lainnya, diperbarui secara asinkron (B11, A04). Perhatikan juga hot shard: penjual besar (seperti toko grosir di lab) membuat B lebih rawan timpang daripada A. Jawaban yang menyebut salinan dengan kunci berbeda dan risiko penjual besar bernilai lebih tinggi.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Kunci shard dipilih dari daftar query | |
| Menyebut hot shard dan penanganannya | |
| Menyebut query yang menjadi scatter-gather | |
| Menyebut rencana resharding (shard logis) | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Kapan perlu sharding? | Saat tulis atau ukuran data melampaui satu server setelah scale up, replika, cache, partisi vertikal; dengan angka | "Sejak awal, agar scalable" |
| 2 | Bagaimana memilih kunci shard? | Dari pola query; kardinalitas tinggi; kelompokkan data yang dibaca bersama; hindari kunci naik terus untuk range | Memilih ID acak tanpa melihat query |
| 3 | Apa itu hot shard dan bagaimana mengatasinya? | Satu kunci atau rentang terlalu besar; pecah kunci besar, kunci gabungan, cache, pindahkan shard logis | Tidak mengenal masalahnya |
| 4 | Bagaimana menambah shard tanpa memindahkan semua data? | Shard logis yang dipetakan ke server, atau consistent hashing | `mod N` tanpa menyadari biayanya |
| 5 | Apa yang menjadi sulit setelah sharding? | JOIN dan transaksi lintas shard, ID unik global, backup konsisten, perubahan skema, laporan | "Tidak ada" |

**Pertanyaan lanjutan ("bagaimana kalau…"):** satu shard mati? Satu tenant tumbuh 100×? Butuh laporan lintas semua shard setiap jam?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**I03: Consistent Hashing**), kita melihat cara lain menambah dan mengurangi node tanpa memindahkan sebagian besar data, terutama untuk cache terdistribusi. Konsep dari bab ini akan kembali di B10 (ID yang membawa nomor shard), A04 (transaksi lintas shard: 2PC, saga), A06 (key-value store yang memecah datanya sendiri), dan A07 (laporan lintas shard lewat pipeline data).

- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian "Federation", "Sharding", dan "Denormalization"
  → *system-design* (karanpratapsingh): bab "Sharding" dan "Database Federation"
  → *system-design-101* (ByteByteGo): panduan tentang sharding dan partisi database
  Primer membahas federation dan sharding sebagai dua teknik terpisah, sejalan dengan bab ini. Bab ini menambahkan pengukuran hot shard dan biaya resharding `mod N`, serta dua migrasi nyata yang menunjukkan bahwa langkah bertahap jauh lebih penting daripada algoritma. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (lemari arsip kelurahan). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Notion 2021, Figma 2024), diverifikasi ke teks asli. (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Federation disebut (COVERAGE).
- [x] Kotak Keamanan: isolasi tenant. (BL-09)
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
