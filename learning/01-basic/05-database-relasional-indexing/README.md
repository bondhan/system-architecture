# B05 — Database Relasional & Indexing

> **Level:** Basic · **Estimasi:** ±5 jam · **Prasyarat:** [B01](../01-cara-berpikir-system-design/README.gaya-hibrida.md), [B04](../04-desain-api-rest/README.md); pernah menulis `SELECT` sederhana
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

Di B03 dan B04, kita memindahkan state dan kunci idempotensi ke database. Database itu kini memikul dua tugas berat: tidak boleh kehilangan atau merusak data, dan harus menjawab cepat walau datanya jutaan baris. Bab ini membahas keduanya.

Setelah bab ini, kita bisa:
1. **Menjelaskan** empat jaminan ACID dan memberi contoh apa yang rusak tanpa masing-masing.
2. **Menjelaskan** cara kerja index B-tree dan mengapa ia mengubah pencarian dari "baca semua" menjadi "lompat ke tempatnya".
3. **Membaca** keluaran `EXPLAIN ANALYZE` dan mengenali *Seq Scan* serta *Index Scan*.
4. **Menentukan** kapan index membantu, kapan tidak (`LIKE '%x%'`, kolom kedua index gabungan), dan berapa biayanya saat menulis.
5. **Menjelaskan** normalisasi secukupnya dan kapan sengaja melanggarnya.

## 2. 🤔 Pemanasan: Tebak Dulu

Tabel `pelanggan` di toko Bu Sari kini berisi **1 juta baris**. Halaman admin punya kolom pencarian email, dan setiap pencarian butuh sekitar 30 ms di database. Kedengarannya cepat, tetapi halaman itu dibuka 200 kali per detik saat jam sibuk.

Tulis jawabanmu sebelum lanjut:
1. Berapa banyak waktu database yang dihabiskan per detik hanya untuk pencarian ini? Apakah satu database sanggup?
2. Setelah index pada kolom `email` ditambahkan, berapa kali lebih cepat menurutmu: 2×, 10×, atau 1.000×?
3. Kalau index secepat itu, mengapa tidak memasang index di semua kolom?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. 200 × 30 ms = **6 detik kerja per detik**. Satu inti CPU hanya punya 1 detik per detik (ingat `1 / S` dari B01), jadi butuh paling tidak 6 inti hanya untuk satu fitur ini, dan pencarian akan mulai mengantre.
2. Di lab, dari sekitar 31 ms menjadi sekitar 0,03 ms: **sekitar 1.000 kali**. Tanpa index, database membaca semua 1 juta baris. Dengan index B-tree, ia hanya menyentuh beberapa halaman (bagian 3.2).
3. Setiap index harus diperbarui setiap kali ada `INSERT`, `UPDATE`, atau `DELETE`, dan setiap index memakan ruang disk dan memori. Di lab, empat index memperlambat penulisan sekitar 15% dan memakan ±120 MB tambahan untuk tabel berukuran ±90 MB.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Apa yang Rusak Tanpa Transaksi dan Index?

Bayangkan buku besar di koperasi desa. Tanpa aturan, bendahara bisa mengurangi saldo Ani lalu pingsan sebelum menambah saldo Budi: uangnya lenyap. Tanpa daftar isi, mencari satu nama di buku setebal 1.000 halaman berarti membaca dari halaman pertama.

Database relasional menjawab keduanya. **Transaksi** memastikan perubahan terjadi utuh atau tidak sama sekali. **Index** adalah daftar isi yang membuat pencarian melompat langsung ke halaman yang tepat.

> **Database relasional** menyimpan data dalam tabel (baris dan kolom) yang saling terhubung lewat kunci, dan dibaca dengan SQL. Contohnya PostgreSQL, MySQL, dan SQL Server.

### 3.2 Konsep Inti

#### ACID: Empat Jaminan Transaksi

| Huruf | Arti | Apa yang rusak tanpanya | Contoh di lab |
|---|---|---|---|
| **A**tomicity | Semua perubahan dalam satu transaksi terjadi utuh, atau dibatalkan semua | Saldo Ani berkurang, saldo Budi tidak bertambah | `transaksi.py --tanpa-transaksi` kehilangan Rp50.000 |
| **C**onsistency | Transaksi hanya membawa database dari satu keadaan sah ke keadaan sah lain, sesuai aturan (constraint) | Ada pesanan untuk pelanggan yang tidak ada; saldo negatif | `NOT NULL`, `PRIMARY KEY`, `CHECK`, `FOREIGN KEY` |
| **I**solation | Transaksi yang berjalan bersamaan tidak saling mengacaukan | Dua kasir menjual stok terakhir yang sama | Dibahas tuntas di I04 |
| **D**urability | Setelah `COMMIT` berhasil, data tidak hilang walau server mati | Pesanan yang sudah dikonfirmasi lenyap setelah listrik padam | Database menulis ke *write-ahead log* di disk sebelum menjawab `COMMIT` (A05) |

"C" di ACID berbeda dari "C" di teorema CAP. Kita akan membedakannya di I04 (BL-13).

#### Index B-tree: Daftar Isi yang Selalu Terurut

Tanpa index, database melakukan **Seq Scan** (*sequential scan*): membaca setiap baris dan mencocokkannya. Waktunya sebanding dengan jumlah baris.

Index **B-tree** menyimpan nilai kolom dalam keadaan terurut di sebuah pohon yang pendek dan lebar. Setiap simpul berisi ratusan kunci, sehingga pohon untuk jutaan baris biasanya hanya 3–4 tingkat. Mencari satu nilai berarti turun dari akar ke daun, lalu mengikuti penunjuk ke baris aslinya.

```mermaid
flowchart TB
    R["akar: … | pelanggan4 | pelanggan7 | …"] --> A["… pelanggan40 … pelanggan49 …"]
    R --> B["… pelanggan50 … pelanggan59 …"]
    R --> C["… pelanggan70 … pelanggan79 …"]
    B --> L["daun: pelanggan500000@… → baris #500000"]
    L --> T[("tabel pelanggan")]
```

Karena terurut, B-tree juga membantu untuk **rentang** (`BETWEEN`, `>`, `<`), **awalan** (`LIKE 'abc%'`), dan `ORDER BY`. Ia **tidak** membantu untuk pencarian di tengah teks (`LIKE '%abc%'`), karena awal teksnya tidak diketahui sehingga posisinya di urutan tidak bisa ditebak.

#### Index Gabungan dan Aturan Paling Kiri

Index `(kota, dibuat)` diurutkan dulu berdasarkan kota, lalu berdasarkan tanggal di dalam setiap kota, seperti buku telepon yang diurutkan per kota lalu per nama. Index ini membantu:
- `WHERE kota = 'Medan'`
- `WHERE kota = 'Medan' AND dibuat >= '2025-06-01'`

Tetapi hampir tidak membantu `WHERE dibuat >= '2025-06-01'` saja, karena tanggal tersebar di setiap kota. Aturan praktisnya: **index gabungan dipakai dari kolom paling kiri**. Letakkan kolom yang dicari dengan `=` di depan, dan kolom rentang di belakang.

#### Membaca EXPLAIN ANALYZE

`EXPLAIN ANALYZE <query>` menjalankan query dan melaporkan rencana yang dipilih database beserta waktu nyatanya:

```
Index Scan using idx_pelanggan_email on pelanggan  (cost=0.42..8.44 rows=1 width=60)
                                                    (actual time=0.021..0.022 rows=1 loops=1)
  Index Cond: (email = 'pelanggan500000@contoh.id'::text)
Execution Time: 0.035 ms
```

Yang perlu dilihat pertama: **jenis node** (Seq Scan, Index Scan, Bitmap Index Scan), **rows** perkiraan vs aktual (selisih besar berarti statistik usang; jalankan `ANALYZE`), dan **Execution Time**.

#### Normalisasi Secukupnya

**Normalisasi** berarti menyimpan setiap fakta di satu tempat. Nama kota pelanggan disimpan sekali di tabel pelanggan, bukan disalin ke setiap pesanan. Untungnya, perubahan cukup dilakukan sekali dan tidak ada salinan yang saling bertentangan. Ruginya, membaca butuh `JOIN`.

**Denormalisasi** sengaja menyalin data demi kecepatan baca, misalnya menyimpan `nama_produk` di tabel `item_pesanan` agar struk lama tetap menampilkan nama saat itu walaupun nama produk berubah. Aturan praktisnya: **mulai dari bentuk ternormalisasi, lalu denormalisasi di tempat yang terbukti lambat atau yang memang butuh salinan historis.**

### 3.3 Variasi dan Tradeoff

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **Tanpa index tambahan** | Penulisan paling cepat, hemat ruang | Pencarian membaca seluruh tabel | Tabel kecil (ratusan sampai beberapa ribu baris) atau jarang dibaca |
| **Index satu kolom** | Pencarian `=` dan rentang pada kolom itu jadi sangat cepat | Setiap penulisan memperbarui index; makan ruang | Kolom yang sering ada di `WHERE` dan punya banyak nilai berbeda |
| **Index gabungan** | Satu index melayani filter beberapa kolom dan pengurutan | Hanya efektif dari kolom paling kiri | Pola query tetap, misalnya "per kota dalam rentang tanggal" |
| **Index khusus teks** (trigram, full-text) | Membantu `LIKE '%x%'` dan pencarian kata | Lebih besar dan lebih lambat diperbarui | Fitur pencarian; untuk skala besar lihat I11 |
| **Terlalu banyak index** | Hampir semua query cepat | Penulisan lambat, memori penuh index, index ganda tak terpakai | Hampir tidak pernah; periksa `pg_stat_user_indexes` |

### 3.4 Angka yang Perlu Diingat

*Hasil satu mesin lab dan perkiraan orde besaran. Ukur di mesinmu sendiri.*

| Besaran | Nilai kasar | Asal |
|---|---|---|
| Seq Scan 1 juta baris kecil (±90 MB) yang sudah di memori | puluhan ms | Lab: ±30 ms |
| Index Scan untuk satu baris | puluhan µs sampai < 1 ms | Lab: ±0,03 ms |
| Tinggi pohon B-tree untuk jutaan baris | 3–4 tingkat | Ratusan kunci per halaman 8 KB |
| Ukuran index satu kolom teks pendek, 1 juta baris | puluhan MB | Lab: 47 MB untuk `email` |
| Perlambatan tulis per index tambahan | beberapa persen sampai puluhan persen | Lab: 1 → 4 index, ±15% lebih lambat |

> 🔎 **Naik Level (opsional):** index yang memuat semua kolom yang diminta query disebut *covering index*. Database bisa menjawab dari index saja tanpa membuka tabel (*Index Only Scan*). Coba buat `CREATE INDEX ON pelanggan (kota, dibuat) INCLUDE (email)`, lalu jalankan `EXPLAIN ANALYZE SELECT email FROM pelanggan WHERE kota = 'Medan' AND dibuat >= '2025-06-01'`. Jenis node apa yang muncul? Lalu cari tahu mengapa *partial index* (`... WHERE status = 'aktif'`) bisa jauh lebih kecil.

## 4. 🏭 Contoh Penerapan Nyata

**Uber dan biaya index saat menulis (2016).** Uber menulis alasan mereka memindahkan banyak beban dari PostgreSQL ke MySQL. Salah satu alasan utamanya adalah *write amplification*: di PostgreSQL (versi 9.2 yang mereka pakai), setiap index menunjuk langsung ke lokasi fisik baris di disk. Karena PostgreSQL memperbarui baris dengan menulis versi baru di lokasi baru, perubahan satu kolom bisa memaksa **semua** index di tabel itu ikut diperbarui, dan perubahan itu juga ikut dikirim ke replika. Untuk tabel dengan banyak index dan banyak update, biaya tulisnya membengkak. Tulisan itu juga mencatat bahwa analisisnya berbasis rilis yang sudah agak lama; fitur PostgreSQL seperti HOT (*heap-only tuples*) bisa mengurangi masalah ini pada kasus tertentu, jadi periksa versi terbaru sebelum menarik kesimpulan yang sama.
Pelajaran untuk kita: index tidak gratis. Biayanya dibayar di setiap penulisan, dan seberapa besar biaya itu bergantung pada cara kerja storage engine (A05).
Sumber: Evan Klitzke, ["Why Uber Engineering Switched from Postgres to MySQL"](https://www.uber.com/blog/postgres-to-mysql-migration/), Uber Engineering Blog, 26 Juli 2016. Ringkasan dan tanggapan: [InfoQ, Agustus 2016](https://www.infoq.com/news/2016/08/Uber-Engineering-Postgres-MySQL).

**Halaman admin Bu Sari (fiktif, dihitung dari lab).** Pencarian email 200 kali per detik × 31 ms = 6,2 detik CPU database per detik. Setelah index: 200 × 0,03 ms = 6 ms per detik. Satu baris `CREATE INDEX` menghemat paling tidak lima inti CPU. Ini contoh mengapa langkah "Hitung" dari B01 harus dilakukan sebelum membeli server database yang lebih besar.

☁️ **Di cloud:** PostgreSQL terkelola tersedia sebagai Amazon RDS/Aurora, Cloud SQL (GCP), dan Azure Database for PostgreSQL. Index tetap tanggung jawab kita; layanan terkelola hanya mengurus server, backup, dan pembaruan versi. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Ukur dulu dengan `EXPLAIN ANALYZE`**, baru pasang index. Tebakan sering salah, misalnya database memilih Seq Scan karena tabelnya kecil, dan itu benar.
- **Pasang index sesuai query, bukan sesuai kolom.** Lihat query yang paling sering atau paling lambat (di PostgreSQL: ekstensi `pg_stat_statements`), lalu rancang index untuk query itu.
- **Hapus index yang tidak dipakai.** Lab membuat dua index pada `email`; database hanya memakai salah satunya, dan yang lain memakan 47 MB serta memperlambat setiap tulis. `pg_stat_user_indexes.idx_scan = 0` adalah petunjuk.
- **Di tabel besar yang sedang dipakai, buat index dengan `CREATE INDEX CONCURRENTLY`** agar penulisan tidak terkunci selama index dibuat.
- **Jalankan `ANALYZE` setelah memuat banyak data**, agar database tahu sebaran datanya dan memilih rencana yang benar.
- **Pakai constraint.** `NOT NULL`, `UNIQUE`, `CHECK (jumlah > 0)`, dan `FOREIGN KEY` menjaga konsistensi di tempat yang tidak bisa dilewati kode aplikasi mana pun.
- 🔐 **Kotak Keamanan:** jangan pernah merangkai input pengguna langsung ke dalam teks SQL (`"... WHERE email = '" + input + "'"`). Itu membuka **SQL injection**, yang memungkinkan penyerang membaca atau menghapus seluruh tabel. Selalu pakai parameter (`cur.execute("... WHERE email = %s", (input,))`), seperti semua skrip di lab ini. Kata sandi database di lab hanya untuk mesin lokal; di produksi, simpan di penyimpan rahasia (A11).

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Index selalu membuat query lebih cepat" | Untuk tabel kecil atau query yang mengambil sebagian besar baris, Seq Scan bisa lebih cepat, dan database akan memilihnya |
| "Index gabungan `(a, b)` sama dengan dua index `a` dan `b`" | Ia hampir tidak membantu filter pada `b` saja (lab Q5) |
| "`LIKE '%kata%'` bisa dipercepat dengan index biasa" | B-tree hanya membantu awalan. Butuh index trigram atau mesin pencari (I11) |
| "Pasang index di semua kolom supaya aman" | Setiap index memperlambat penulisan dan memakan memori |
| "Normalisasi penuh selalu benar" | Ia mencegah data ganda, tetapi kadang kita perlu salinan sengaja, misalnya harga saat transaksi terjadi |
| "Kalau `COMMIT` berhasil, data pasti aman di replika" | Durability berlaku di server itu. Replikasi punya jaminannya sendiri (I01) |

## 7. 🛠️ Hands-on (Python + PostgreSQL + Docker)

**Skenario:** tabel `pelanggan` berisi 1 juta baris. Kita mengukur lima query tanpa index, memasang index, mengukur lagi, lalu membayar harganya di sisi tulis. Terakhir, kita melihat Atomicity menyelamatkan uang.
**Prasyarat:** Docker Desktop. Lab memakai sekitar 700 MB RAM (PostgreSQL dibatasi 512 MB) dan ±300 MB disk.
**Struktur:** [lab/](lab/) berisi `isi.py` (memuat data), `ukur.py` (menjalankan query dengan `EXPLAIN ANALYZE`), `index.py` (pasang/hapus index), `tulis.py` (mengukur kecepatan `INSERT`), `transaksi.py` (demo ACID), dan `smoke_test.py`.

> 🔐 Port PostgreSQL hanya diterbitkan ke `127.0.0.1`, dan kata sandinya hanya untuk lab. Kamu bisa menyambung dengan klien SQL favoritmu ke `localhost:5432` (pengguna `lab`, sandi `lab`, database `toko`).
> 📊 **Cara membaca hasil:** `ukur.py` mengulang tiap query 5 kali setelah pemanasan dan melaporkan median waktu eksekusi di dalam database (tanpa waktu jaringan). Perhatikan rasio dan jenis rencana.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
docker compose run --rm --no-deps alat isi.py            # memuat 1 juta baris (±5–30 detik)
```

### Langkah 2: Prediksi (tulis dulu!)
Lihat lima query di `ukur.py` dan tiga index di `index.py`. Untuk setiap query, tebak: setelah index dipasang, apakah ia jadi jauh lebih cepat, sedikit lebih cepat, atau sama saja?

### Langkah 3: Amati
```bash
docker compose run --rm --no-deps alat ukur.py
docker compose run --rm --no-deps alat tulis.py
docker compose run --rm --no-deps alat index.py pasang
docker compose run --rm --no-deps alat ukur.py
docker compose run --rm --no-deps alat tulis.py
```

| Query | Tanpa index (ms) | Rencana | Dengan index (ms) | Rencana |
|---|---|---|---|---|
| Q1 cari 1 email | | | | |
| Q2 email diawali | | | | |
| Q3 nama mengandung | | | | |
| Q4 kota + rentang waktu | | | | |
| Q5 rentang waktu saja | | | | |
| `INSERT` (baris/detik) | | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Query | Tanpa index (ms) | Rencana | Dengan index (ms) | Rencana |
|---|---|---|---|---|
| Q1 cari 1 email | 30,7 | Seq Scan | 0,03 | Index Scan |
| Q2 email diawali | 36,8 | Seq Scan | 0,04 | Index Scan (`text_pattern_ops`) |
| Q3 nama mengandung | 43,4 | Seq Scan | 45,6 | Seq Scan |
| Q4 kota + rentang waktu | 37,7 | Seq Scan | 1,0 | Bitmap Index Scan (`kota, dibuat`) |
| Q5 rentang waktu saja | 32,8 | Seq Scan | 28,4 | Seq Scan |
| `INSERT` (baris/detik) | 11.198 (1 index) | | 9.562 (4 index) | |

Tiga hal yang patut dicatat:
1. Q3 dan Q5 tidak terbantu sama sekali, sesuai teori di 3.2.
2. Q1 memakai index `email_pola`, bukan `email` biasa. Index `text_pattern_ops` juga melayani pencarian `=`, sehingga index `idx_pelanggan_email` (47 MB) **tidak pernah dipakai**. Itu biaya tanpa manfaat.
3. Penulisan turun sekitar 15%. `tulis.py` mengirim satu `INSERT` per request, jadi sebagian besar waktunya habis di bolak-balik jaringan (B02); pada penulisan massal, selisih karena index lebih terasa.

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
1. **Transfer yang terputus.** Jalankan dua perintah ini dan bandingkan total saldo:
   ```bash
   docker compose run --rm --no-deps alat transaksi.py --tanpa-transaksi
   docker compose run --rm --no-deps alat transaksi.py
   ```
2. **Statistik yang menyesatkan.** Hapus 900.000 baris tanpa `ANALYZE`, lalu lihat perkiraan `rows` di rencana:
   ```bash
   docker compose exec db psql -U lab -d toko -c "DELETE FROM pelanggan WHERE id > 100000"
   docker compose exec db psql -U lab -d toko -c "EXPLAIN SELECT * FROM pelanggan WHERE kota = 'Medan'"
   docker compose exec db psql -U lab -d toko -c "ANALYZE pelanggan"
   docker compose exec db psql -U lab -d toko -c "EXPLAIN SELECT * FROM pelanggan WHERE kota = 'Medan'"
   ```
   (PostgreSQL punya *autovacuum* yang menjalankan `ANALYZE` otomatis setelah beberapa saat, jadi lakukan langkah ini dengan cepat.) Muat ulang data dengan `isi.py` setelahnya.
3. **Index yang sia-sia.** Hapus `idx_pelanggan_email_pola` saja (`docker compose exec db psql -U lab -d toko -c "DROP INDEX idx_pelanggan_email_pola"`) lalu jalankan `ukur.py`. Index mana yang sekarang dipakai Q1, dan apa yang terjadi pada Q2?
   <details><summary>Yang penulis lihat</summary>

   Q1 berpindah ke `idx_pelanggan_email` (0,06 ms), tetapi Q2 kembali ke Seq Scan (±32 ms). Database di image ini memakai *collation* (aturan urutan huruf) bahasa Inggris, dan dengan collation seperti itu index B-tree biasa tidak bisa dipakai untuk `LIKE 'awalan%'`. Opsi `text_pattern_ops` membuat index yang membandingkan byte demi byte sehingga awalan bisa dicari. Jadi kedua index memang berguna untuk pola query yang berbeda, tetapi cukup **satu**: `text_pattern_ops` melayani `=` dan awalan sekaligus. Ini contoh mengapa index dirancang dari daftar query, lalu diperiksa ulang dengan `EXPLAIN`.

   </details>

### Langkah 5: Refleksi
- Mengapa Q4 cepat tetapi Q5 tidak, padahal keduanya memakai kolom `dibuat` yang sama-sama ada di index?
- Di aplikasi yang 95% kerjanya membaca, apakah perlambatan tulis 15% layak dibayar? Bagaimana dengan sistem pencatat sensor yang 99% kerjanya menulis?
- Pada `transaksi.py --tanpa-transaksi`, siapa yang harus memperbaiki saldo Ani dan Budi, dan bagaimana ia tahu?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** buat index yang membuat Q3 cepat. Petunjuk: `CREATE EXTENSION pg_trgm;` lalu `CREATE INDEX ON pelanggan USING gin (nama gin_trgm_ops);`. Ukur waktu Q3, ukuran index, dan kecepatan `tulis.py` sesudahnya.

## 8. 🧠 Cara Mengingat

- **Analogi:** index adalah daftar isi buku telepon. Kalau buku diurutkan per kota lalu per nama, mencari "Budi di Medan" cepat, tetapi mencari "semua Budi di seluruh Indonesia" tetap harus membuka setiap bagian kota.
- **Mnemonik ACID:** **A**tau semua **A**tau tidak sama sekali, **C**ocok aturan, **I**ndividu tidak saling ganggu, **D**isimpan permanen.
- **Gambar mental:** pohon tiga tingkat di 3.2, dengan panah dari daun ke satu baris tabel; di sebelahnya, tanda silang untuk `LIKE '%x%'`.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Apa arti Atomicity? | Semua perubahan dalam transaksi terjadi utuh atau dibatalkan semua |
| Apa yang dijamin Durability? | Setelah COMMIT berhasil, data tidak hilang walau server mati |
| Apa itu Seq Scan? | Membaca seluruh tabel baris demi baris |
| Mengapa B-tree cepat? | Terurut dan pendek (3–4 tingkat), jadi pencarian hanya menyentuh sedikit halaman |
| Query mana yang tidak terbantu B-tree biasa? | `LIKE '%x%'`, fungsi pada kolom (mis. `lower(email)`) tanpa index ekspresi |
| Aturan paling kiri pada index gabungan? | Index `(a, b)` efektif untuk filter `a` atau `a` + `b`, hampir tidak untuk `b` saja |
| Apa biaya index? | Memperlambat INSERT/UPDATE/DELETE dan memakan ruang disk serta memori |
| Apa yang dilakukan EXPLAIN ANALYZE? | Menjalankan query dan menunjukkan rencana serta waktu nyatanya |
| Bagaimana mencegah SQL injection? | Selalu pakai parameter query, jangan merangkai input ke teks SQL |

## 9. ✅ Key Takeaways

1. Transaksi ACID mencegah data setengah jadi, data yang melanggar aturan, saling ganggu antar-transaksi, dan data yang hilang setelah COMMIT.
2. Tanpa index, database membaca seluruh tabel. Index B-tree membuat pencarian satu nilai sekitar seribu kali lebih cepat pada sejuta baris.
3. B-tree membantu `=`, rentang, awalan, dan pengurutan. Ia tidak membantu pencarian di tengah teks.
4. Index gabungan bekerja dari kolom paling kiri.
5. Setiap index dibayar di setiap penulisan. Pasang index untuk query nyata, dan hapus yang tidak dipakai.
6. Ukur dengan `EXPLAIN ANALYZE` sebelum dan sesudah mengubah apa pun.
7. Selalu pakai parameter query untuk mencegah SQL injection.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Transfer saldo: kurangi A, lalu tambah B. Server crash di antara keduanya. Jaminan ACID mana yang mencegah uang lenyap?
   a) Atomicity · b) Consistency · c) Isolation · d) Durability
2. Ada index `(kota, dibuat)`. Query mana yang **paling** terbantu?
   a) `WHERE dibuat > '2025-01-01'` · b) `WHERE kota = 'Bandung' AND dibuat > '2025-01-01'` · c) `WHERE nama = 'Ani'` · d) `WHERE email LIKE '%gmail%'`
3. Tabel berisi 200 baris. `EXPLAIN` menunjukkan Seq Scan walaupun ada index. Penjelasan paling masuk akal?
   a) Index rusak · b) Untuk tabel sekecil itu, membaca semua lebih murah daripada lewat index · c) Database salah · d) Perlu restart
4. Setelah memasang 6 index baru, laporan masuk bahwa proses impor data harian jadi jauh lebih lambat. Penyebab paling mungkin?
   a) Jaringan · b) Setiap INSERT kini memperbarui 6 index tambahan · c) Statistik usang · d) Durability
5. Kode mana yang aman dari SQL injection?
   a) `f"SELECT * FROM t WHERE id = {id}"` · b) `"SELECT * FROM t WHERE id = " + id` · c) `cur.execute("SELECT * FROM t WHERE id = %s", (id,))` · d) `"... WHERE id = '%s'" % id`

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Untuk tabel `pesanan(id, pelanggan_id, status, dibuat, total)`, tulis index yang tepat untuk tiga query: pesanan milik satu pelanggan terbaru dulu; semua pesanan berstatus `menunggu` lebih dari 1 jam; total omzet per hari bulan ini. Jelaskan urutan kolomnya |
| ⭐⭐ Coding / Lab | Ubah `tulis.py` agar memakai `COPY` atau `executemany` dalam satu transaksi besar. Ukur ulang baris/detik dengan 1 dan 4 index. Apakah selisih karena index kini lebih terlihat? Mengapa? |
| ⭐⭐⭐ Desain | Rancang skema dan index untuk "riwayat harga produk" di marketplace: 2 juta produk, harga berubah rata-rata sekali per minggu, halaman produk menampilkan grafik harga 90 hari, dan tim analitik menghitung rata-rata harga per kategori per bulan. Sebutkan bagian yang ternormalisasi dan bagian yang sengaja didenormalisasi |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar B-tree tiga tingkat untuk kolom `email`, lalu tunjukkan jalur pencarian `pelanggan500000@contoh.id`. Di sampingnya, tulis tiga jenis query yang terbantu dan dua yang tidak.

**Debat A vs B:** *Pilihan A:* tambahkan index trigram agar pencarian nama `LIKE '%x%'` cepat. *Pilihan B:* pasang mesin pencari terpisah (I11). Untuk toko dengan 1 juta pelanggan dan pencarian admin 5 kali per menit, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-a · 2-b · 3-b · 4-b · 5-c.

**Latihan ⭐ (contoh):** `(pelanggan_id, dibuat DESC)`; `(status, dibuat)` (atau partial index `WHERE status = 'menunggu'`); `(dibuat)` atau tidak perlu index jika laporan bulanan jarang dan bisa memakai tabel ringkasan. Kolom `=` di depan, kolom rentang di belakang.

**Debat A vs B (analisis ringkas):** 5 pencarian per menit itu sangat ringan. Index trigram (A) memakai database yang sudah ada, tanpa komponen baru dan tanpa sinkronisasi data. Mesin pencari terpisah (B) baru layak saat butuh relevansi, toleransi salah ketik, atau beban pencarian tinggi. Di sini A cukup, dengan catatan bahwa index trigram memperlambat penulisan dan perlu diukur.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Index dirancang dari query, bukan dari kolom | |
| Urutan kolom index gabungan beralasan | |
| Menyebut biaya tulis dan ruang | |
| Menyebut cara mengukur (`EXPLAIN ANALYZE`) | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Jelaskan ACID dengan contoh | Satu contoh per huruf, terutama transfer saldo untuk A dan stok terakhir untuk I | Menghafal kepanjangan tanpa contoh |
| 2 | Query lambat di produksi. Langkah-langkahmu? | Temukan query (`pg_stat_statements`), `EXPLAIN ANALYZE`, cek Seq Scan dan perkiraan rows, rancang index, uji, ukur dampak tulis | Langsung menambah index atau server tanpa mengukur |
| 3 | Bagaimana cara kerja index B-tree? | Pohon terurut dan pendek, pencarian log(n), rentang dan awalan, penunjuk ke baris | "Index itu seperti cache" |
| 4 | Kapan index tidak membantu atau merugikan? | Tabel kecil, selektivitas rendah, `LIKE '%x%'`, fungsi pada kolom, beban tulis tinggi | "Index selalu membantu" |
| 5 | Normalisasi atau denormalisasi? | Mulai ternormalisasi; denormalisasi terukur untuk baca berat atau data historis; jaga konsistensi salinan | Memilih satu secara mutlak |

**Pertanyaan lanjutan ("bagaimana kalau…"):** tabel tumbuh jadi 2 miliar baris (I02)? Beban baca 10× (I01, B07)? Index baru harus dibuat di tabel produksi tanpa downtime?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**B06: Database NoSQL & Memilih Penyimpanan**), kita melihat jenis database lain dan kapan ia lebih cocok daripada database relasional. Konsep dari bab ini akan kembali di I01 (replikasi), I02 (sharding saat satu database tidak cukup), I04 (isolation dan anomali), dan A05 (B-tree vs LSM-tree di dalam storage engine).

- Bacaan primer: dokumentasi PostgreSQL bab [Indexes](https://www.postgresql.org/docs/16/indexes.html) dan [Using EXPLAIN](https://www.postgresql.org/docs/16/using-explain.html).
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian "Relational database management system (RDBMS)", termasuk ACID, federation, denormalisasi, dan "SQL tuning"
  → *system-design* (karanpratapsingh): bab "SQL databases", "ACID and BASE", "Indexes", dan "Normalization and Denormalization"
  → *system-design-101* (ByteByteGo): kategori "Database and storage"
  Primer membahas tuning dari sisi skala; Karan memberi definisi yang rapi. Bab ini membuktikan lewat lab bahwa index juga punya biaya dan bisa sia-sia. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (buku besar koperasi, buku telepon). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Uber 2016), dengan catatan usang. (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Kotak Keamanan: SQL injection. (BL-09)
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
