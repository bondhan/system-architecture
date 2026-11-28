# I11 — Search & Indexing

> **Level:** Intermediate · **Estimasi:** ±5 jam · **Prasyarat:** [B05](../../01-basic/05-database-relasional-indexing/README.md), [B06](../../01-basic/06-nosql-memilih-penyimpanan/README.md), [I05](../05-event-driven-kafka/README.md)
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

Di B05 kita melihat bahwa index B-tree tidak membantu `LIKE '%kata%'`. Pencarian produk butuh lebih dari itu: beberapa kata sekaligus, hasil yang diurutkan dari yang paling relevan, toleran terhadap salah ketik, dan tetap cepat untuk jutaan produk. Bab ini membahas struktur data di balik semua mesin pencari, *inverted index*, dan kapan cukup memakai fitur pencarian di database, kapan butuh mesin pencari terpisah.

Setelah bab ini, kita bisa:
1. **Menjelaskan** inverted index dan cara ia menjawab query banyak kata.
2. **Menjelaskan** relevansi (TF-IDF, BM25) dan toleransi salah ketik (*fuzzy*).
3. **Membandingkan** `LIKE`, full-text search PostgreSQL, dan mesin pencari terpisah (OpenSearch/Elasticsearch).
4. **Menjelaskan** *near-real-time*: mengapa dokumen baru tidak langsung bisa dicari.
5. **Merancang** sinkronisasi data dari database ke mesin pencari, dan mengenali biayanya.

## 2. 🤔 Pemanasan: Tebak Dulu

Toko Bu Sari kini punya **200.000 produk**. Pembeli mengetik "sepatu lari hitam" di kotak pencarian. Kode saat ini memakai `WHERE nama ILIKE '%sepatu%' AND ...`.

Tulis jawabanmu sebelum lanjut:
1. Berapa lama query `LIKE` itu, dan apakah index B-tree bisa membantu?
2. Pembeli salah ketik "sepatu lri hitm". Berapa hasil yang ia dapat dengan `LIKE`?
3. Penjual menambah produk baru lalu langsung mencarinya di mesin pencari. Apakah produknya muncul?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. Di lab: ±134 ms, karena database membaca seluruh tabel (B05). Index B-tree tidak membantu pola yang diawali `%`. Full-text search PostgreSQL dengan index GIN menjawab query yang sama dalam ±6 ms.
2. **Nol.** `LIKE` dan full-text PostgreSQL mencocokkan kata persis. OpenSearch dengan *fuzzy matching* tetap menemukan 230 produk yang benar.
3. **Belum, selama kira-kira satu detik.** Mesin pencari seperti OpenSearch membuat dokumen baru bisa dicari setelah *refresh* (bawaan setiap 1 detik). Di lab: 0 hasil segera setelah disimpan, 1 hasil setelah 1,2 detik.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Daftar Isi vs Indeks di Belakang Buku

Daftar isi buku (seperti B-tree) bagus untuk mencari bab berdasarkan judulnya. Untuk mencari semua halaman yang menyebut kata "inflasi", kita memakai **indeks di belakang buku**: daftar kata yang diurutkan, masing-masing dengan nomor halaman tempat kata itu muncul. Tanpa indeks itu, kita harus membaca seluruh buku.

> **Full-text search** adalah pencarian berdasarkan kata-kata di dalam teks, dengan hasil yang diurutkan berdasarkan relevansi. Struktur data utamanya adalah **inverted index**: peta dari setiap kata ke daftar dokumen yang mengandungnya.

### 3.2 Konsep Inti

#### Inverted Index

```mermaid
flowchart LR
    D1["dok 1: sepatu lari hitam ringan"] --> I
    D2["dok 2: sepatu kulit hitam kantor"] --> I
    D5["dok 5: sepatu lari biru"] --> I
    I["inverted index<br/>sepatu → 1, 2, 5<br/>lari → 1, 3, 5<br/>hitam → 1, 2, 4<br/>kulit → 2, 6"] --> Q["query 'sepatu hitam'<br/>= irisan {1,2,5} ∩ {1,2,4} = {1, 2}"]
```

Saat dokumen disimpan, teksnya dipecah menjadi kata (*tokenisasi*), dinormalkan (huruf kecil, kadang dipotong ke kata dasar: *stemming*), lalu setiap kata dicatat dengan daftar dokumennya (*posting list*). Query banyak kata menjadi operasi irisan atau gabungan daftar, yang sangat cepat karena daftarnya terurut.

#### Relevansi: TF-IDF dan BM25

Tidak semua kecocokan sama berharganya. Dua gagasan dasar:
- **TF** (*term frequency*): kata yang muncul lebih sering di sebuah dokumen membuat dokumen itu lebih relevan.
- **IDF** (*inverse document frequency*): kata yang jarang muncul di seluruh koleksi lebih bernilai. "Sepatu" di toko sepatu hampir tidak membedakan apa-apa; "ringan" lebih membedakan.

**BM25** adalah perbaikan TF-IDF yang dipakai bawaan oleh Elasticsearch, OpenSearch, dan Lucene: pengaruh TF dibatasi (kata yang muncul 50 kali tidak 50 kali lebih relevan), dan dokumen panjang tidak diuntungkan hanya karena panjang.

#### Toleransi Salah Ketik dan Biayanya

*Fuzzy matching* menerima kata yang berbeda satu atau dua huruf (jarak edit Levenshtein). Ia menaikkan *recall* (lebih banyak hasil yang benar ditemukan), tetapi juga menambah hasil yang salah. Di lab, query "sepatu lari hitam" dengan fuzzy menghasilkan 2.452 dokumen, bukan 230, karena "lari" berjarak satu huruf dari "dari", kata yang ada di setiap deskripsi. Urutan relevansi tetap menaruh produk yang benar di atas, tetapi ini contoh mengapa fitur pencarian harus diuji dengan query sungguhan.

#### Near-Real-Time

Mesin pencari berbasis Lucene menulis dokumen baru ke buffer di memori, lalu membuatnya bisa dicari saat **refresh** (bawaan setiap 1 detik). Refresh lebih sering berarti data lebih segar dan pengindeksan lebih mahal. Untuk satu request yang harus langsung terlihat, ada opsi `refresh=wait_for` (tunggu sampai refresh berikutnya). Ini bentuk eventual consistency (I04) di dalam satu sistem.

#### Sinkronisasi dari Database

Mesin pencari hampir selalu menjadi **salinan** dari data di database utama, bukan sumber kebenaran. Cara menjaganya tetap sinkron:

| Cara | Ide | Risiko |
|---|---|---|
| **Tulis ganda di aplikasi** | Setelah menyimpan ke database, tulis juga ke mesin pencari | Salah satu gagal → keduanya berbeda tanpa ada yang tahu |
| **Event / CDC** | Perubahan database diterbitkan sebagai event (I05) atau dibaca dari log database (*change data capture*, A04), lalu konsumen memperbarui index | Lag beberapa detik; perlu konsumen idempotent |
| **Index ulang berkala** | Bangun ulang index dari database setiap malam | Data basi sampai jadwal berikutnya; tetap berguna sebagai jaring pengaman |

### 3.3 Variasi dan Tradeoff

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **`LIKE '%x%'`** | Tanpa persiapan | Seq scan; tanpa relevansi; tanpa toleransi salah ketik | Tabel kecil, admin internal |
| **Index trigram (`pg_trgm`)** | Mempercepat `LIKE '%x%'` dan kemiripan string | Index besar; relevansi terbatas | Pencarian nama/kode di database yang sama (B05) |
| **Full-text PostgreSQL** (`tsvector` + GIN) | Satu database, transaksional, cepat untuk kata persis | Relevansi dan fuzzy terbatas; analisis bahasa terbatas | Pencarian sederhana sampai jutaan baris |
| **Mesin pencari terpisah** (OpenSearch, Elasticsearch, Meilisearch, Typesense) | Relevansi kaya, fuzzy, faset, autocomplete, skala horizontal | Komponen dan salinan data tambahan, sinkronisasi, memori besar | Pencarian produk dan konten yang menjadi fitur utama |
| **Index khusus buatan sendiri** | Cocok dengan kebutuhan unik | Mahal dibangun dan dirawat | Skala dan kebutuhan yang sangat khusus (GitHub code search) |

### 3.4 Angka yang Perlu Diingat

*Hasil satu mesin lab: 200.000 produk, OpenSearch satu node dengan heap 512 MB.*

| Query | LIKE | Full-text PostgreSQL | OpenSearch |
|---|---|---|---|
| "sepatu lari hitam" | 134 ms, 230 hasil | 6 ms, 230 hasil | 30 ms, 2.452 hasil (fuzzy) |
| "sepatu lri hitm" (salah ketik) | 267 ms, 0 hasil | 0,7 ms, 0 hasil | 15 ms, 230 hasil |
| "kulit" (satu kata umum) | 132 ms, 19.961 hasil | 29 ms, 19.961 hasil | 7,5 ms, 19.961 hasil |
| Memuat 200.000 dokumen | — | 4 s (termasuk index GIN) | 9 s |
| Memori terpakai | — | ±140 MB | ±930 MB |

> 🔎 **Naik Level (opsional): autocomplete dan top-K (BL-38).** Saran saat mengetik ("sep" → "sepatu lari", "sepatu kulit") butuh struktur yang cepat untuk awalan, misalnya *trie* atau index *edge n-gram*, dan biasanya diurutkan berdasarkan popularitas query. Daftar "pencarian terpopuler" adalah masalah *top-K*: menghitung K item tersering dari aliran data yang sangat besar, sering dengan struktur perkiraan seperti *Count-Min Sketch*. Coba rancang: dari log pencarian 10 juta query per hari, bagaimana menghasilkan 10 saran teratas untuk setiap awalan 1–3 huruf, diperbarui setiap jam?

## 4. 🏭 Contoh Penerapan Nyata

**GitHub membangun mesin pencari kode sendiri (2023).** GitHub menulis bahwa saat pertama memakai Elasticsearch untuk pencarian kode, mengindeks seluruh kode di GitHub (sekitar 8 juta repositori saat itu) butuh berbulan-bulan, dan bahwa produk pencarian teks umum tidak berhasil baik untuk pencarian kode. Mereka membangun mesin sendiri, Blackbird, dengan jenis inverted index khusus, **ngram index**, yang berguna untuk mencari potongan string di dalam isi berkas. Pencarian kode berbeda dari pencarian kata: tanda baca penting, tidak ada *stemming*, dan pengguna mencari ekspresi reguler.
Pelajaran untuk kita: inverted index adalah konsep umum, tetapi cara memecah teks menjadi "kata" harus cocok dengan apa yang dicari pengguna.
Sumber: Timothy Clem, ["The technology behind GitHub's new code search"](https://github.blog/2023-02-06-the-technology-behind-githubs-new-code-search/), GitHub Blog, 6 Februari 2023.

**Wikipedia dan CirrusSearch.** Pencarian di Wikipedia dan proyek Wikimedia lain dijalankan oleh ekstensi MediaWiki bernama CirrusSearch, yang memakai OpenSearch (sebelumnya Elasticsearch) sebagai mesin pencarinya. Ekstensi itu menggantikan pencarian bawaan MediaWiki yang berbasis database.
Sumber: halaman [Extension:CirrusSearch](https://www.mediawiki.org/wiki/Extension:CirrusSearch) dan [Wikimedia Search Platform](https://www.mediawiki.org/wiki/Wikimedia_Search_Platform) di mediawiki.org (diakses November 2026). Versi yang didukung berubah seiring rilis MediaWiki; periksa halaman resminya.

☁️ **Di cloud:** Amazon OpenSearch Service, Elastic Cloud (tersedia di beberapa cloud), Azure AI Search. Untuk PostgreSQL terkelola, full-text search dan `pg_trgm` biasanya tersedia tanpa layanan tambahan. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Coba full-text PostgreSQL dulu.** Untuk banyak aplikasi, `tsvector` + GIN sudah cukup cepat dan tidak menambah komponen.
- **Pindah ke mesin pencari terpisah** saat butuh relevansi yang bisa diatur, fuzzy, faset (filter dengan jumlah per kategori), autocomplete, atau skala yang melampaui database.
- **Perlakukan index pencarian sebagai salinan** yang bisa dibangun ulang dari database kapan saja.
- **Sinkronkan lewat event atau CDC**, bukan tulis ganda di aplikasi, dan siapkan index ulang berkala sebagai jaring pengaman.
- **Uji relevansi dengan query sungguhan** dari log pencarian. Fitur seperti fuzzy bisa menambah hasil yang mengganggu (lab: "lari" cocok dengan "dari").
- **Atur analyzer sesuai bahasa** (kata dasar bahasa Indonesia, sinonim seperti "hp" = "ponsel").
- **Pantau memori.** Mesin pencari berbasis JVM butuh heap dan cache filesystem yang cukup; di lab, satu node kecil sudah memakai ±930 MB.
- 🔐 **Kotak Keamanan:** OpenSearch di lab berjalan tanpa autentikasi (`DISABLE_SECURITY_PLUGIN`). Klaster Elasticsearch/OpenSearch yang terbuka ke internet tanpa autentikasi adalah penyebab kebocoran data yang sangat sering. Aktifkan autentikasi dan TLS, jangan pernah buka port 9200 ke publik, dan jangan memasukkan data yang tidak perlu dicari (nomor telepon, alamat lengkap) ke index pencarian. Jangan biarkan input pengguna menjadi query DSL mentah; susun query di server dan batasi jenis query yang boleh.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Pakai `LIKE` saja, tambah index nanti" | B-tree tidak membantu `%x%`. Butuh trigram, full-text, atau mesin pencari |
| "Mesin pencari bisa menjadi database utama" | Ia salinan yang eventual dan bisa dibangun ulang; transaksi dan sumber kebenaran tetap di database |
| "Dokumen langsung bisa dicari setelah disimpan" | Near-real-time: ada jeda sampai refresh (bawaan ±1 detik) |
| "Fuzzy selalu lebih baik" | Fuzzy menambah hasil yang salah; uji dengan query sungguhan |
| "Hasil pencarian cukup diurutkan berdasarkan tanggal" | Relevansi (BM25, popularitas, ketersediaan) menentukan apakah pembeli menemukan yang dicari |
| "Tulis ganda ke database dan mesin pencari itu aman" | Kalau salah satu gagal, keduanya berbeda diam-diam; pakai event/CDC dan rekonsiliasi |

## 7. 🛠️ Hands-on (Python + PostgreSQL + OpenSearch + Docker)

**Skenario:** 200.000 produk dimuat ke PostgreSQL (dengan kolom `tsvector` dan index GIN) dan ke OpenSearch. Kita membandingkan tiga cara mencari, menguji salah ketik, melihat near-real-time, dan membangun inverted index mini dengan tangan.
**Prasyarat:** Docker Desktop. Lab memakai sekitar **1,6 GB RAM** dan unduhan image OpenSearch ±2,4 GB. Kalau mesinmu tidak sanggup, baca hasil uji penulis di bawah dan kerjakan `indeks_mini.py` saja (cukup PostgreSQL atau bahkan tanpa Docker) (BL-19).
**Struktur:** [lab/](lab/) berisi `muat.py`, `cari.py`, `nrt.py`, `indeks_mini.py`, `umum.py`, dan `smoke_test.py`.

> 🔐 Tidak ada port yang diterbitkan ke host. OpenSearch berjalan tanpa autentikasi hanya karena terkurung di jaringan Docker.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --wait            # OpenSearch butuh 30–90 detik untuk siap
docker compose build alat
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
docker compose run --rm --no-deps alat indeks_mini.py
```

### Langkah 2: Prediksi (tulis dulu!)
Tebak waktu dan jumlah hasil untuk ketiga cara mencari pada tiga query di Langkah 3, dan hasil `nrt.py`.

### Langkah 3: Amati
```bash
docker compose run --rm --no-deps alat muat.py
docker compose run --rm --no-deps alat cari.py "sepatu lari hitam"
docker compose run --rm --no-deps alat cari.py "sepatu lri hitm"
docker compose run --rm --no-deps alat cari.py "kulit"
docker compose run --rm --no-deps alat nrt.py
```

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

Lihat tabel di bagian 3.4. Tambahan:
- Ketiga cara menaruh produk yang benar di urutan teratas untuk "sepatu lari hitam", tetapi OpenSearch dengan fuzzy menemukan 2.452 dokumen karena "lari" juga cocok dengan "dari" di setiap deskripsi.
- Untuk "kulit" yang muncul di hampir 20.000 produk, full-text PostgreSQL melambat (29 ms) karena harus mengurutkan banyak hasil berdasarkan relevansi, sedangkan OpenSearch tetap cepat (7,5 ms).
- `nrt.py`: 0 hasil segera setelah disimpan, 1 hasil setelah 1,2 detik, dan 1 hasil langsung dengan `refresh=wait_for`.

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
1. **Fuzzy yang berlebihan.** Di `cari.py`, ubah `"operator": "and"` menjadi `"or"`. Berapa hasil untuk "sepatu lari hitam" sekarang, dan apakah urutan teratas masih benar?
2. **Data tidak sinkron.** Ubah nama satu produk langsung di PostgreSQL (`docker compose exec db psql -U lab -d toko -c "UPDATE produk SET nama = 'Sepatu lari hitam DISKON' WHERE id = 1"`), lalu cari "diskon" dengan `cari.py`. Mana yang menemukannya? Apa yang dibutuhkan agar OpenSearch ikut berubah?
3. **Memori sempit.** Ubah `OPENSEARCH_JAVA_OPTS` menjadi `-Xms128m -Xmx128m` dan `mem_limit` menjadi `400m`, lalu muat 200.000 produk. Apa yang terjadi?

### Langkah 5: Refleksi
- Kapan kamu cukup memakai full-text PostgreSQL, dan kapan mesin pencari terpisah layak dengan biaya memori dan sinkronisasinya?
- Mengapa near-real-time bukan masalah untuk pencarian produk, tetapi bisa membingungkan penjual yang baru saja menambah produk?
- Bagaimana kamu menjaga index pencarian tetap sinkron dengan database tanpa tulis ganda di aplikasi?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** tambahkan pencarian berfaset di OpenSearch: untuk query "sepatu", kembalikan juga jumlah hasil per warna dan per merek (*aggregation*). Lalu tambahkan boost agar produk yang lebih banyak terjual muncul lebih atas (`function_score` dengan field `terjual`). Bandingkan urutan sebelum dan sesudah.

## 8. 🧠 Cara Mengingat

- **Analogi:** indeks di belakang buku. Setiap kata punya daftar halaman. Mencari dua kata berarti mencari halaman yang ada di kedua daftar. Kata yang jarang (IDF tinggi) lebih membantu menemukan halaman yang tepat daripada kata yang ada di setiap halaman.
- **Mnemonik:** **T-N-I-R** → **T**okenisasi, **N**ormalisasi, **I**nverted index, **R**anking (BM25).
- **Gambar mental:** tabel kata → daftar dokumen di 3.2, dan irisan dua daftar untuk query dua kata.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Apa itu inverted index? | Peta dari setiap kata ke daftar dokumen yang mengandungnya |
| Mengapa B-tree tidak membantu `LIKE '%x%'`? | Awal teks tidak diketahui, jadi posisi di urutan tidak bisa ditebak |
| Apa arti TF dan IDF? | Seberapa sering kata muncul di dokumen; seberapa jarang kata muncul di seluruh koleksi |
| Algoritma relevansi bawaan Elasticsearch/OpenSearch? | BM25 |
| Apa harga fuzzy matching? | Hasil salah bertambah (lab: "lari" cocok "dari") |
| Apa itu near-real-time? | Dokumen baru bisa dicari setelah refresh (bawaan ±1 detik) |
| Siapa sumber kebenaran: database atau mesin pencari? | Database; mesin pencari adalah salinan yang bisa dibangun ulang |
| Cara sinkronisasi yang disarankan? | Event atau CDC, plus index ulang berkala |

## 9. ✅ Key Takeaways

1. Inverted index memetakan kata ke dokumen dan membuat pencarian banyak kata sangat cepat.
2. Relevansi (BM25) menentukan urutan; fuzzy menaikkan recall dengan harga hasil yang salah.
3. Full-text PostgreSQL dengan GIN sering cukup; mesin pencari terpisah layak saat relevansi, fuzzy, faset, dan skala menjadi kebutuhan utama.
4. Mesin pencari bersifat near-real-time dan merupakan salinan data, bukan sumber kebenaran.
5. Sinkronkan lewat event/CDC dan siapkan index ulang sebagai jaring pengaman.
6. Cara memecah teks menjadi token harus cocok dengan apa yang dicari pengguna (pelajaran GitHub).

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Dokumen 1: "kopi susu", dokumen 2: "kopi hitam", dokumen 3: "teh susu". Query "kopi susu" dengan operator AND menghasilkan…
   a) 1, 2, 3 · b) 1 · c) 1, 2 · d) 3
2. Kata mana yang punya IDF tertinggi di toko sepatu?
   a) "sepatu" · b) "dan" · c) "anti-air" · d) "warna"
3. Penjual menyimpan produk baru dan langsung mencarinya, tetapi tidak muncul. Penyebab paling mungkin?
   a) Data hilang · b) Near-real-time: belum terjadi refresh · c) Fuzzy salah · d) Database rusak
4. Cara paling aman menjaga index pencarian sinkron dengan database?
   a) Tulis ganda di setiap endpoint · b) Event/CDC dengan konsumen idempotent, plus index ulang berkala · c) Tidak perlu disinkronkan · d) Mesin pencari sebagai satu-satunya penyimpanan
5. Untuk 50.000 artikel blog dan pencarian sederhana, pilihan awal yang paling masuk akal?
   a) Klaster Elasticsearch tiga node · b) Full-text PostgreSQL dengan index GIN · c) `LIKE '%x%'` · d) Mesin pencari buatan sendiri

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Bangun dengan tangan inverted index untuk 8 judul produk pilihanmu. Jawab query "kaos hitam" dan "kaos OR celana", lalu urutkan hasilnya dengan IDF |
| ⭐⭐ Coding / Lab | Tulis konsumen yang membaca perubahan produk (misalnya dari tabel `perubahan` yang diisi trigger, atau dari Kafka di I05) dan memperbarui OpenSearch. Ulangi Langkah 4.2 dan ukur jeda sampai perubahan bisa dicari |
| ⭐⭐⭐ Desain | Rancang pencarian untuk marketplace dengan 50 juta produk, 2.000 query per detik, autocomplete, filter faset, dan pembaruan stok yang sering. Tentukan apa yang masuk index, cara sinkronisasi, jumlah shard dan replika (I02, I01), dan bagaimana menangani produk yang stoknya habis |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar alur dari tabel produk di PostgreSQL ke index OpenSearch (lewat event/CDC), lalu gambar inverted index kecil dan jawab satu query dua kata.

**Debat A vs B:** *Pilihan A:* tetap di full-text PostgreSQL. *Pilihan B:* tambah OpenSearch. Untuk toko dengan 200.000 produk, pencarian sebagai fitur utama, dan banyak keluhan "salah ketik tidak ketemu", mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-c · 3-b · 4-b · 5-b.

**Debat A vs B (analisis ringkas):** keluhan salah ketik adalah kebutuhan yang tidak dipenuhi full-text PostgreSQL (lab: 0 hasil), sedangkan OpenSearch menanganinya (230 hasil). Ditambah pencarian sebagai fitur utama, B layak dengan biaya: satu komponen yang butuh ±1 GB memori, sinkronisasi lewat event, dan pengujian relevansi. Alternatif tengah yang patut disebut: `pg_trgm` untuk kemiripan kata di PostgreSQL, sebagai langkah sebelum B kalau anggaran sangat terbatas.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Menjelaskan inverted index dan relevansi | |
| Memilih alat berdasarkan kebutuhan terukur | |
| Menyebut sinkronisasi dan near-real-time | |
| Menyebut biaya (memori, operasional) | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Bagaimana mesin pencari bekerja? | Tokenisasi, normalisasi, inverted index, irisan posting list, ranking BM25 | "Seperti database dengan index" |
| 2 | Kapan memakai Elasticsearch/OpenSearch? | Relevansi, fuzzy, faset, autocomplete, skala; biaya salinan dan sinkronisasi | Untuk semua pencarian, sejak awal |
| 3 | Bagaimana menjaga index tetap sinkron dengan database? | Event/CDC, konsumen idempotent, index ulang, rekonsiliasi | Tulis ganda tanpa penanganan kegagalan |
| 4 | Mengapa dokumen baru tidak langsung muncul? | Near-real-time, refresh interval, `refresh=wait_for` | Tidak tahu |
| 5 | Bagaimana mendesain autocomplete? | Prefix index/trie, popularitas, cache, latency di bawah 100 ms | Query LIKE ke database |

**Pertanyaan lanjutan ("bagaimana kalau…"):** query 10×? Satu node pencarian mati? Pembeli mencari dengan bahasa daerah atau singkatan?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**I12: Orkestrasi Container & Kubernetes Dasar**), kita belajar menjalankan banyak service seperti di bab-bab Level 2 ini secara otomatis: penjadwalan, pemulihan, dan scaling. Konsep dari bab ini akan kembali di A04 (CDC untuk sinkronisasi), A05 (struktur penyimpanan di bawah index: LSM, segmen), dan A07 (pipeline data dan top-K).

- Bacaan primer: dokumentasi PostgreSQL bab [Full Text Search](https://www.postgresql.org/docs/16/textsearch.html) dan dokumentasi OpenSearch tentang [query full-text](https://opensearch.org/docs/latest/query-dsl/full-text/index/).
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): pencarian disinggung di soal desain (mis. "Design a search engine" dirujuk ke bacaan luar)
  → *system-design* (karanpratapsingh): pencarian muncul di studi kasus (misalnya Twitter); tidak ada bab khusus
  → *system-design-101* (ByteByteGo): panduan tentang Elasticsearch, inverted index, dan pencarian
  Ketiga sumber membahas pencarian dengan dangkal atau sebagai bagian studi kasus. Bab ini menambahkan perbandingan terukur LIKE vs full-text vs mesin pencari, dan biaya fuzzy yang jarang dibahas. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (indeks di belakang buku). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (GitHub 2023, Wikimedia diakses 2026). (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Top-K dan autocomplete sebagai Naik Level. (BL-38)
- [x] Kotak Keamanan: klaster tanpa autentikasi, data sensitif di index, query DSL dari pengguna. (BL-09)
- [x] Lab berat: kebutuhan RAM ditulis, heap dibatasi, hasil terekam tersedia. (BL-19)
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
