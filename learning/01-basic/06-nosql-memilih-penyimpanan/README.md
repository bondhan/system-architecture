# B06 — Database NoSQL & Memilih Penyimpanan

> **Level:** Basic · **Estimasi:** ±5 jam · **Prasyarat:** [B03](../03-client-server-stateless-stateful/README.md), [B05](../05-database-relasional-indexing/README.md)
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

"NoSQL" adalah nama payung untuk database yang tidak memakai model tabel relasional. Di bawah payung itu ada jenis yang sangat berbeda satu sama lain, dan masing-masing dibuat untuk pola akses tertentu. Memilih penyimpanan berarti mencocokkan pola akses kita dengan pola yang dioptimalkan database itu.

Setelah bab ini, kita bisa:
1. **Membedakan** empat keluarga NoSQL: key-value, document, wide-column, dan graph.
2. **Menjelaskan** apa yang biasanya dikorbankan NoSQL demi skala atau fleksibilitas (JOIN, transaksi lintas data, skema).
3. **Memilih** penyimpanan dari pola akses, dengan daftar pertanyaan yang jelas.
4. **Mengukur** tiga pola akses yang sama di PostgreSQL, MongoDB, dan Redis, lalu membaca hasilnya dengan jujur.

## 2. 🤔 Pemanasan: Tebak Dulu

Tim Bu Sari menyimpan tiga jenis data: **sesi login** (dibaca di setiap request), **profil pelanggan** (nama, beberapa alamat, preferensi yang sering bertambah jenisnya), dan **daftar pertemanan** untuk fitur "teman kamu juga membeli ini". Seorang anggota tim mengusulkan, "Pindahkan semuanya ke NoSQL, pasti lebih cepat."

Tulis jawabanmu sebelum lanjut:
1. Untuk data berukuran ribuan sampai jutaan baris di satu server, apakah NoSQL otomatis lebih cepat daripada PostgreSQL?
2. Jenis data mana yang paling cocok untuk penyimpanan key-value seperti Redis? Mengapa?
3. Apa yang hilang kalau profil pelanggan disimpan di database tanpa skema?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **Tidak otomatis.** Di lab, ketiga database menjawab di bawah 1,3 ms per operasi, dan PostgreSQL justru paling cepat untuk membaca profil. NoSQL unggul pada skala, pola akses, atau model data tertentu, bukan karena labelnya.
2. **Sesi login.** Selalu dicari berdasarkan satu kunci (ID sesi), punya masa berlaku, dan boleh hilang dalam keadaan terburuk. Di lab, Redis sekitar 4 kali lebih cepat daripada dua database lain untuk pola ini.
3. Database tidak lagi menolak data yang salah bentuk. Di lab, salah ketik `emial` diterima MongoDB tanpa protes, sehingga kode yang mencari `email` tidak menemukan akunnya (bagian 7, Langkah 4).

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Satu Lemari untuk Semua Barang

Bayangkan menyimpan semua barang rumah di satu jenis lemari: pakaian, sayur, dokumen penting, dan sepeda. Bisa saja, tetapi sayur cepat busuk tanpa kulkas, dokumen lebih aman di brankas, dan sepeda tidak muat. Setiap jenis barang punya cara penyimpanan yang cocok.

Database relasional adalah lemari serba guna yang sangat baik, dan untuk kebanyakan aplikasi ia pilihan awal yang tepat. Masalah muncul pada pola tertentu: data yang harus dibaca jutaan kali per detik hanya dengan kunci, data yang bentuknya berbeda-beda di setiap baris, data yang terlalu besar untuk satu server, atau data yang isinya hampir seluruhnya hubungan antar-item.

> **NoSQL** ("not only SQL") adalah keluarga database yang tidak memakai model tabel relasional. Banyak di antaranya mengorbankan sebagian fitur relasional, seperti JOIN, transaksi lintas banyak data, atau skema tetap, agar lebih mudah dipecah ke banyak server atau lebih cocok dengan bentuk datanya.

### 3.2 Konsep Inti: Empat Keluarga

| Keluarga | Bentuk data | Cara akses utama | Contoh | Cocok untuk |
|---|---|---|---|---|
| **Key-value** | Kunci → nilai (string, list, set, hash) | `GET kunci`, `SET kunci` | Redis, Memcached, DynamoDB (juga) | Sesi, cache, penghitung, antrean kecil |
| **Document** | Dokumen JSON/BSON bersarang | Cari dokumen berdasarkan ID atau field | MongoDB, Couchbase | Data yang dibaca utuh sebagai satu kesatuan dan bentuknya bervariasi |
| **Wide-column** | Baris dengan kunci partisi dan kolom yang terurut | Ambil rentang baris dalam satu partisi | Cassandra, ScyllaDB, HBase | Tulis sangat banyak, data deret waktu, pesan per kanal |
| **Graph** | Simpul dan sisi (hubungan) | Menelusuri hubungan beberapa langkah | Neo4j, Amazon Neptune | Jejaring sosial, rekomendasi, deteksi penipuan |

```mermaid
flowchart LR
    P{Pola akses utama?} -->|"cari 1 kunci, sangat sering"| KV[Key-value]
    P -->|"baca/tulis satu objek utuh, bentuk bervariasi"| DOC[Document]
    P -->|"tulis masif, baca rentang per partisi"| WC[Wide-column]
    P -->|"telusuri hubungan banyak langkah"| G[Graph]
    P -->|"query beragam, JOIN, transaksi"| SQL[Relasional]
```

#### Apa yang Biasanya Dikorbankan

- **JOIN.** Di document dan wide-column, data yang dibaca bersama disimpan bersama (denormalisasi, B05). Kalau pola baca berubah, bentuk penyimpanan harus diubah juga.
- **Skema yang ditegakkan database.** Database document menerima bentuk apa pun kecuali kita memasang validator. Skemanya pindah ke kode aplikasi.
- **Transaksi lintas banyak item.** Banyak database NoSQL menjamin atomicity hanya untuk satu dokumen atau satu partisi. MongoDB modern dan beberapa lainnya mendukung transaksi lintas dokumen, tetapi dengan biaya dan batasan. Selalu periksa dokumentasinya.
- **Query yang belum direncanakan.** Wide-column dirancang dari query ke tabel ("satu tabel per query"). Query baru sering berarti tabel baru.

#### Yang Didapat

- **Skala horizontal bawaan.** Wide-column dan banyak key-value dirancang untuk dipecah ke banyak server sejak awal (I02, A06).
- **Model yang cocok dengan bentuk data.** Satu dokumen profil berisi alamat dan preferensi dibaca dalam satu langkah, tanpa JOIN.
- **Kecepatan untuk pola sempit.** Redis menyimpan data di memori dan tidak menulis ke disk di setiap operasi secara default, sehingga sangat cepat untuk `GET`/`SET`.

### 3.3 Variasi dan Tradeoff: Pertanyaan untuk Memilih

| Pertanyaan | Kalau jawabannya… | Condong ke |
|---|---|---|
| Bagaimana data paling sering dicari? | Selalu dengan satu kunci | Key-value |
| | Query beragam yang belum semua diketahui | Relasional |
| Apakah data dibaca utuh sebagai satu objek? | Ya, dan bentuknya bervariasi | Document (atau JSONB di PostgreSQL) |
| Berapa besar dan seberapa cepat tumbuh? | Melewati kemampuan satu server, terutama tulis | Wide-column atau database terdistribusi |
| Seberapa penting transaksi lintas data? | Uang, stok, apa pun yang tidak boleh setengah jadi | Relasional |
| Apakah inti datanya hubungan banyak langkah? | "Teman dari teman dari teman", jalur terpendek | Graph |
| Boleh hilang saat server mati? | Ya (cache, sesi) | Redis tanpa persistensi cukup |

Aturan praktisnya: **mulai dari PostgreSQL atau database relasional lain kecuali ada pola akses yang jelas tidak cocok.** Banyak database relasional modern juga punya fitur dokumen (JSONB), sehingga satu database bisa melayani dua pola untuk sementara. Tambahkan penyimpanan khusus saat angka di langkah Hitung (B01) menuntutnya, dan ingat bahwa setiap database tambahan berarti backup, pemantauan, dan keahlian tambahan.

### 3.4 Angka yang Perlu Diingat

*Hasil satu mesin lab (5.000 pengguna, semua di satu laptop). Di skala ini semua database cepat; perbedaannya baru terasa saat skala atau polanya ekstrem.*

| Pola | PostgreSQL | MongoDB | Redis |
|---|---|---|---|
| Sesi: tulis + baca per kunci | ±0,64 ms | ±0,66 ms | **±0,15 ms** |
| Baca satu profil lengkap | **±0,12 ms** (JSONB), ±0,14 ms (JOIN) | ±0,48 ms | — |
| Teman dari teman (±400 orang) | **±0,83 ms** | ±1,25 ms | ±1,22 ms (2 perintah) |

> 🔎 **Naik Level (opsional):** cari tahu apa itu *single-table design* di DynamoDB. Kenapa orang menyimpan pelanggan, pesanan, dan item pesanan di **satu** tabel dengan kunci gabungan? Apa yang terjadi kalau tim produk meminta laporan baru yang tidak direncanakan? Bandingkan dengan cara yang sama di PostgreSQL.

## 4. 🏭 Contoh Penerapan Nyata

**Discord dan pesan per kanal: MongoDB → Cassandra → ScyllaDB (2017, 2023).** Discord menyimpan pesan chat, yang polanya sangat cocok untuk wide-column: tulis sangat banyak, dan bacaan hampir selalu "pesan terbaru di satu kanal". Pada 2017 mereka menulis bagaimana miliaran pesan disimpan di Cassandra setelah meninggalkan MongoDB. Pada 2023 mereka menulis lanjutannya: pada awal 2022 klaster pesan mereka sudah berisi 177 node Cassandra dengan triliunan pesan. Mereka pindah ke ScyllaDB, database yang kompatibel dengan Cassandra, dan klaster terbesar mereka turun menjadi 72 node. Menurut ringkasan InfoQ, migrasi itu juga menurunkan *tail latency* baca dan tulis.
Pelajaran untuk kita: pilihan keluarga database (wide-column) bertahan selama bertahun-tahun karena cocok dengan pola akses, sementara produk spesifiknya berganti ketika skala berubah.
Sumber: Discord Blog, ["How Discord Stores Trillions of Messages"](https://discord.com/blog/how-discord-stores-trillions-of-messages), 2023, yang merujuk tulisan mereka tahun 2017 "How Discord Stores Billions of Messages". Angka node berasal dari tulisan 2023; ringkasan sekunder: [InfoQ, Juni 2023](https://www.infoq.com/news/2023/06/discord-cassandra-scylladb/). Penjelasan penyebab masalah Cassandra yang beredar di media (mis. *hot partition*, jeda *garbage collection*) belum penulis periksa ke tulisan asli, jadi tidak dicantumkan sebagai fakta.

**Toko Bu Sari (fiktif, dihitung dari lab).** Dengan 2.000 request per detik dan satu pemeriksaan sesi per request, sesi di PostgreSQL memakai sekitar 2.000 × 0,64 ms ≈ 1,3 detik kerja per detik, sedangkan di Redis sekitar 0,3 detik. Memindahkan **sesi** ke Redis masuk akal. Memindahkan **profil** ke MongoDB tidak memberi keuntungan di skala ini, dan malah menambah satu database untuk dirawat.

☁️ **Di cloud:** key-value dan document terkelola misalnya Amazon DynamoDB dan DocumentDB, Google Firestore dan Bigtable (wide-column), Azure Cosmos DB (beberapa model). Redis terkelola: ElastiCache, Memorystore, Azure Cache for Redis. Nama layanan sering berubah; periksa dokumentasi resmi. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Tulis daftar query dulu, baru pilih database.** Untuk wide-column dan key-value, ini wajib. Untuk relasional, ini tetap membantu merancang index.
- **Coba JSONB sebelum menambah database dokumen.** Kalau hanya sebagian kecil data yang bentuknya bervariasi, kolom JSONB di PostgreSQL sering cukup.
- **Pasang validator skema** di database dokumen (MongoDB `$jsonSchema`) untuk field penting. Fleksibel tidak berarti tanpa aturan.
- **Beri TTL** pada data sementara di Redis, dan putuskan kebijakan persistensinya dengan sadar (B03, B07).
- **Hitung biaya operasional.** Setiap database baru butuh backup, pemantauan, peningkatan versi, dan orang yang paham. Satu database yang dipahami lebih baik daripada tiga yang setengah dipahami.
- 🔐 **Kotak Keamanan:** MongoDB dan Redis di lab ini berjalan **tanpa autentikasi** dan hanya terbuka ke `127.0.0.1`. Database tanpa autentikasi yang terbuka ke internet adalah salah satu penyebab kebocoran data yang paling sering. Di produksi: aktifkan autentikasi, batasi jaringan (hanya dari server aplikasi), dan aktifkan enkripsi saat transit. Database NoSQL juga bisa terkena injeksi, misalnya input pengguna berupa objek `{"$ne": null}` yang diteruskan apa adanya ke filter MongoDB. Validasi tipe input sebelum masuk ke query.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "NoSQL lebih cepat daripada SQL" | Bergantung pola dan skala. Di lab, PostgreSQL paling cepat untuk membaca profil |
| "NoSQL tidak punya skema" | Skemanya tetap ada, hanya pindah ke kode aplikasi. Tanpa validator, kesalahan bentuk data lolos diam-diam |
| "NoSQL tidak mendukung transaksi" | Banyak yang mendukung transaksi untuk satu dokumen atau partisi, beberapa juga lintas dokumen. Periksa batasannya, jangan berasumsi |
| "Untuk data sosial pasti butuh graph database" | Hubungan 1–2 langkah biasanya cukup dengan JOIN dan index. Graph database layak saat penelusuran banyak langkah adalah inti produk |
| "Kita perlu database yang bisa skala besar sejak hari pertama" | Kebanyakan aplikasi tidak pernah melewati kemampuan satu database relasional yang dirawat baik. Hitung dulu |
| "Pakai database berbeda untuk setiap service, sejak awal" | Setiap database menambah beban operasional. Pisahkan saat ada alasan yang terukur |

## 7. 🛠️ Hands-on (Python + PostgreSQL + MongoDB + Redis + Docker)

**Skenario:** 5.000 pengguna, masing-masing dengan sekitar 20 teman. Tiga pola akses yang sama diukur di tiga database: sesi berdasarkan kunci, membaca satu profil lengkap, dan "teman dari teman". Lalu kita memasang jebakan salah ketik di skema.
**Prasyarat:** Docker Desktop. Lab memakai sekitar **1,2 GB RAM** dan unduhan image sekitar 1,5 GB (MongoDB besar); jalankan saat koneksi stabil.
**Struktur:** [lab/](lab/) berisi `banding.py` (memuat data dan mengukur), `jebakan.py` (salah ketik skema), `toko.py` (koneksi), dan `smoke_test.py`.

> 🔐 Semua port hanya diterbitkan ke `127.0.0.1`. MongoDB dan Redis di sini tanpa autentikasi; jangan dibuka ke jaringan.
> 📊 **Cara membaca hasil:** setiap pola diulang 500 operasi × 3 putaran setelah pemanasan, dan angkanya median waktu per operasi termasuk perjalanan jaringan di dalam Docker. Perbedaan di bawah 2× pada skala ini jangan dibaca sebagai "database X lebih cepat secara umum".
> Kalau kamu mengubah berkas `.py`, jalankan `docker compose build alat` sebelum menjalankannya lagi. `docker compose run` tidak membangun ulang image sendiri.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Untuk setiap pola (sesi, profil, teman dari teman), urutkan ketiga database dari yang menurutmu paling cepat. Tulis alasannya.

### Langkah 3: Amati
```bash
docker compose run --rm --no-deps alat banding.py
```

| Pola | PostgreSQL (ms/op) | MongoDB (ms/op) | Redis (ms/op) |
|---|---|---|---|
| Sesi (tulis + baca) | | | |
| Profil (JOIN / JSONB) | | | — |
| Teman dari teman | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Pola | PostgreSQL (ms/op) | MongoDB (ms/op) | Redis (ms/op) |
|---|---|---|---|
| Sesi (tulis + baca) | 0,64 | 0,66 | 0,15 |
| Profil (JOIN / JSONB) | 0,14 / 0,12 | 0,48 | — |
| Teman dari teman | 0,83 | 1,25 | 1,22 |

Catatan cara membaca:
- Redis unggul jelas di pola key-value: data di memori, tanpa penulisan ke disk per operasi, dan protokol yang sangat ringan.
- PostgreSQL unggul membaca profil, karena tabelnya kecil dan sudah di memori. Keunggulan model dokumen (tanpa JOIN) baru terasa saat data tersebar di banyak server atau dokumennya kompleks.
- Redis untuk "teman dari teman" butuh **dua** perintah (ambil teman, lalu gabungkan set mereka), jadi membayar dua RTT. PostgreSQL menyelesaikannya dalam satu query.
- Angka MongoDB sebagian dipengaruhi pustaka klien Python; jangan disimpulkan "MongoDB lambat".

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
1. **Salah ketik di skema.**
   ```bash
   docker compose run --rm --no-deps alat jebakan.py
   ```
   Perhatikan tiga baris hasilnya: PostgreSQL, MongoDB tanpa validator, MongoDB dengan validator.
2. **Matikan Redis saat dipakai.** Jalankan `banding.py` lalu di terminal lain `docker compose stop redis`. Apa yang terjadi pada skrip? Bandingkan dengan B03: sesi di Redis berarti Redis kini bagian dari jalur kritis setiap request.
3. **Perkecil memori MongoDB.** Ubah `--wiredTigerCacheSizeGB` di `docker-compose.yml` menjadi `0.01`, lalu `docker compose up -d --wait` dan jalankan `banding.py`. Pola mana yang paling terpengaruh?

### Langkah 5: Refleksi
- Berdasarkan angkamu, data mana yang akan kamu pindahkan dari PostgreSQL, dan mana yang tidak? Gunakan angka, bukan label.
- Apa yang hilang kalau profil disimpan di MongoDB tanpa validator, dan siapa yang akan menemukan masalahnya?
- Pada skala apa (jumlah pengguna, request per detik) kamu mulai mempertimbangkan wide-column untuk pesanan? Hitung kasar seperti di B01.

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** jalankan `banding.py --pengguna 50000`. Pola mana yang berubah paling banyak? Lalu tambahkan index GIN pada kolom `doc` JSONB dan query "pengguna di kota Medan yang notifikasinya aktif". Bandingkan dengan query yang sama di MongoDB setelah membuat index pada `kota` dan `preferensi.notifikasi`.

## 8. 🧠 Cara Mengingat

- **Analogi:** perabot rumah. Kulkas (key-value: ambil cepat, isinya sementara), lemari pakaian dengan laci per orang (document: satu orang satu laci berisi semua barangnya), gudang rak panjang (wide-column: barang masuk terus, diambil per rak), papan tali benang di kantor detektif (graph: semua tentang hubungan). Lemari serba guna (relasional) tetap pilihan pertama untuk kebanyakan barang.
- **Mnemonik:** **K-D-W-G** → **K**unci, **D**okumen, **W**ide-column, **G**raf. "Kulkas, Dompet, Warung, Gosip."
- **Gambar mental:** diagram keputusan di 3.2, mulai dari pertanyaan "pola akses utama?".
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Empat keluarga NoSQL? | Key-value, document, wide-column, graph |
| Pola akses yang cocok untuk key-value? | Selalu dicari dengan satu kunci, sangat sering (sesi, cache) |
| Kapan database dokumen cocok? | Objek dibaca/ditulis utuh dan bentuknya bervariasi |
| Kapan wide-column cocok? | Tulis sangat banyak, baca rentang dalam satu partisi (pesan per kanal, deret waktu) |
| Apa yang biasanya dikorbankan NoSQL? | JOIN, skema yang ditegakkan database, transaksi lintas banyak data |
| "NoSQL tanpa skema" artinya? | Skema pindah ke kode aplikasi; pasang validator untuk field penting |
| Kapan memilih relasional? | Query beragam, JOIN, transaksi untuk uang atau stok, atau saat ragu |
| Biaya tersembunyi database tambahan? | Backup, pemantauan, peningkatan versi, keahlian tim |

## 9. ✅ Key Takeaways

1. NoSQL adalah empat keluarga yang berbeda: key-value, document, wide-column, dan graph, masing-masing untuk pola akses tertentu.
2. Pilih penyimpanan dari pola akses dan angka, bukan dari label. Di skala kecil, semuanya cepat.
3. NoSQL biasanya mengorbankan JOIN, skema yang ditegakkan database, atau transaksi lintas data, demi skala atau kecocokan model.
4. Skema tetap ada di database dokumen; pasang validator agar kesalahan tidak lolos diam-diam.
5. Database relasional (dengan JSONB bila perlu) adalah titik awal yang baik. Tambahkan penyimpanan khusus saat ada pola yang jelas tidak cocok.
6. Setiap database tambahan menambah beban operasional dan titik gagal baru.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Data mana yang paling cocok untuk key-value?
   a) Laporan omzet per kategori per bulan · b) Token reset kata sandi yang berlaku 15 menit · c) Transaksi transfer saldo · d) Riwayat harga dengan query beragam
2. Aplikasi IoT menerima 500.000 pembacaan sensor per detik, dan setiap layar menampilkan data satu sensor dalam rentang waktu tertentu. Keluarga mana yang paling cocok?
   a) Graph · b) Wide-column · c) Key-value tanpa persistensi · d) Document tanpa index
3. Mengapa salah ketik nama field bisa lolos di MongoDB?
   a) MongoDB rusak · b) Tanpa validator, database dokumen menerima bentuk apa pun · c) Karena memakai JSON · d) Karena tidak ada index
4. Fitur "teman dari teman" (2 langkah) untuk 1 juta pengguna di aplikasi baru. Langkah paling bijak?
   a) Langsung graph database · b) Coba dulu dengan tabel pertemanan + index di database yang ada, ukur · c) Simpan semua di cookie · d) Pakai wide-column
5. Mana yang **bukan** biaya menambah database baru?
   a) Backup · b) Pemantauan · c) Keahlian tim · d) Query jadi otomatis lebih cepat

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Untuk aplikasi ojek online, daftar lima jenis data (lokasi pengemudi, riwayat perjalanan, pembayaran, ulasan, sesi). Pilih keluarga penyimpanan untuk masing-masing dan beri satu alasan berbasis pola akses |
| ⭐⭐ Coding / Lab | Tambahkan pola keempat di `banding.py`: "10 pesanan terbaru milik satu pengguna" di PostgreSQL (dengan index yang tepat) dan di MongoDB (koleksi pesanan dengan index). Ukur dan jelaskan hasilnya |
| ⭐⭐⭐ Desain | Rancang penyimpanan untuk fitur chat grup dengan 2 juta pengguna aktif harian, rata-rata 40 pesan per pengguna per hari, dan tampilan "50 pesan terakhir di grup ini". Hitung volume tulis per detik dan ukuran data per tahun, lalu pilih keluarga penyimpanan dan rancang kunci partisinya |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar tabel empat keluarga NoSQL (bentuk data, akses utama, contoh, cocok untuk), lalu gambar diagram keputusan dari "pola akses utama?".

**Debat A vs B:** *Pilihan A:* simpan profil pelanggan di MongoDB karena preferensinya sering bertambah jenis. *Pilihan B:* tetap di PostgreSQL dengan kolom `preferensi JSONB`. Untuk toko dengan 200.000 pelanggan dan tim dua orang, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-b · 3-b · 4-b · 5-d.

**Latihan ⭐⭐⭐ (kerangka kunci):** 2 juta × 40 = 80 juta pesan per hari ≈ 930 pesan per detik rata-rata, puncak mungkin 5–10× (asumsi). Dengan ±1 KB per pesan, ±80 GB per hari atau ±29 TB per tahun sebelum replikasi. Pola "N pesan terakhir per grup" cocok untuk wide-column dengan kunci partisi `grup_id` (ditambah ember waktu seperti bulan agar partisi grup yang sangat aktif tidak tumbuh tanpa batas) dan kolom pengurut `waktu`/`id pesan`. Inilah pola Discord.

**Debat A vs B (analisis ringkas):** untuk 200.000 pelanggan dan tim dua orang, B lebih masuk akal: satu database, transaksi dengan pesanan tetap mudah, dan JSONB sudah menangani preferensi yang bervariasi. A menambah satu sistem untuk dirawat tanpa keuntungan terukur di skala ini. A mulai menarik jika sebagian besar data memang berbentuk dokumen dan tim sudah ahli MongoDB.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Pilihan berdasarkan pola akses, bukan label | |
| Menyebut apa yang dikorbankan | |
| Menyebut biaya operasional | |
| Memakai angka (volume, latensi) | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | SQL atau NoSQL untuk sistem X? | Mulai dari pola akses, kebutuhan transaksi, skala tulis/baca, bentuk data; sebut apa yang dikorbankan | "NoSQL karena lebih cepat dan bisa skala" |
| 2 | Jelaskan beda key-value, document, wide-column, graph | Bentuk data, akses utama, satu contoh produk dan satu kasus | Menyamakan semuanya sebagai "NoSQL" |
| 3 | Mengapa Discord memakai wide-column untuk pesan? | Tulis masif, baca "pesan terbaru per kanal" dalam satu partisi, skala horizontal | Tidak menyebut pola akses |
| 4 | Apa risiko database tanpa skema? | Data salah bentuk lolos, skema pindah ke kode, migrasi data lama; validator sebagai mitigasi | "Tidak ada risiko, lebih fleksibel" |
| 5 | Kapan memakai lebih dari satu database dalam satu sistem? | Saat ada pola yang jelas tidak cocok (sesi di Redis, pencarian di mesin pencari); sebut biaya sinkronisasi dan operasional | Satu database per service tanpa alasan |

**Pertanyaan lanjutan ("bagaimana kalau…"):** data tumbuh 100×? Butuh laporan analitik dari data di wide-column? Redis mati di tengah jam sibuk?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**B07: Caching**), kita memakai Redis untuk tugas yang paling sering diberikan kepadanya: menyimpan salinan data agar database tidak kewalahan. Konsep dari bab ini akan kembali di I02 (sharding), I04 (ACID vs BASE), I11 (mesin pencari sebagai penyimpanan khusus), dan A06 (membangun key-value store terdistribusi sendiri).

- Bacaan primer: dokumentasi MongoDB tentang [schema validation](https://www.mongodb.com/docs/manual/core/schema-validation/), dan dokumentasi PostgreSQL tentang [tipe JSON](https://www.postgresql.org/docs/16/datatype-json.html).
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian "NoSQL" (key-value, document, wide column, graph) dan "SQL or NoSQL"
  → *system-design* (karanpratapsingh): bab "NoSQL databases" dan "SQL vs NoSQL databases"
  → *system-design-101* (ByteByteGo): kategori "Database and storage" dan studi kasus Discord
  Ketiganya punya tabel "kapan SQL, kapan NoSQL". Bab ini menambahkan pengukuran yang menunjukkan bahwa di skala kecil perbedaannya kecil, dan bahwa biaya operasional ikut dihitung. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (lemari, kulkas, gudang). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Discord 2023, merujuk 2017); angka sekunder tidak dipakai. (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Kotak Keamanan: database tanpa autentikasi, injeksi NoSQL. (BL-09)
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
