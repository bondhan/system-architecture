# B07 — Caching

> **Level:** Basic · **Estimasi:** ±5 jam · **Prasyarat:** [B05](../05-database-relasional-indexing/README.md), [B06](../06-nosql-memilih-penyimpanan/README.md)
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

Cache menyimpan salinan hasil kerja yang mahal di tempat yang cepat, agar kerja itu tidak perlu diulang. Hampir setiap sistem besar memakai cache di beberapa lapis. Cache juga memunculkan dua masalah baru: salinan yang sudah tidak sesuai dengan aslinya, dan lonjakan beban saat salinan itu hilang.

Setelah bab ini, kita bisa:
1. **Menjelaskan** pola cache-aside, read-through, write-through, write-behind, dan refresh-ahead.
2. **Menghitung** dampak *hit ratio* terhadap beban database dan latency.
3. **Memilih** TTL dan kebijakan pengusiran (*eviction*) seperti LRU.
4. **Mencegah** *cache stampede* dan mengurangi data basi dengan invalidasi saat tulis.
5. **Mengukur** semua hal di atas dengan Redis dan PostgreSQL di lab.

## 2. 🤔 Pemanasan: Tebak Dulu

Halaman produk toko Bu Sari menjalankan query yang butuh **20 ms** di database. Saat flash sale, halaman itu dibuka **800 kali per detik**, dan 80% kunjungan menuju 20 produk yang sedang diskon. Tim menambahkan cache Redis dengan TTL 30 detik.

Tulis jawabanmu sebelum lanjut:
1. Kira-kira berapa query per detik yang masih sampai ke database setelah cache terisi?
2. Tepat saat entri cache produk terlaris kedaluwarsa, 50 orang membuka halaman itu dalam milidetik yang sama. Berapa query yang menghantam database?
3. Admin menurunkan harga sebuah produk. Kapan pembeli melihat harga baru?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. Jauh lebih sedikit. Di lab, dari sekitar **835 query/detik turun menjadi 3 query/detik** setelah cache hangat (hit ratio mendekati 100%). Produk populer hampir selalu ada di cache; yang sampai ke database hanya produk jarang dan entri yang kedaluwarsa.
2. **Hampir 50.** Semua request melihat cache kosong pada saat yang sama, jadi semuanya pergi ke database. Di lab: 29 query dari 50 request. Ini *cache stampede* (bagian 3.2). Dengan kunci pengisian, angkanya turun menjadi 1–2.
3. **Paling lambat 30 detik kemudian**, saat TTL habis, kecuali aplikasi menghapus entri cache saat harga diubah. Di lab, tanpa invalidasi, harga lama terus terlihat.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Mengulang Kerja yang Sama

Bayangkan pelayan warung yang setiap kali ditanya "berapa harga kopi?" berjalan ke gudang untuk membaca daftar harga. Pelayan yang cerdas menulis harga yang paling sering ditanya di papan kecil di meja kasir. Ia hanya ke gudang untuk barang yang jarang ditanya, atau kalau harga di papan sudah terlalu lama dan mungkin berubah.

Itu cache. Database adalah gudang: lengkap dan benar, tetapi lambat dan kapasitasnya terbatas (ingat `1 / S` dari B01). Papan kecil di meja kasir cepat, tetapi kecil dan bisa ketinggalan zaman.

> **Cache** adalah penyimpanan cepat yang berisi salinan data dari sumber yang lebih lambat. **Hit** berarti data ditemukan di cache; **miss** berarti tidak, sehingga harus diambil dari sumber. **Hit ratio** adalah persentase hit dari semua permintaan.

### 3.2 Konsep Inti

#### Lapisan Cache

Cache ada di banyak tempat, dari yang paling dekat pengguna sampai yang paling dekat data:

```mermaid
flowchart LR
    B[Browser cache] --> C[CDN / cache di tepi jaringan<br/>I10] --> R[Reverse proxy cache<br/>B08] --> A[Cache di aplikasi<br/>Redis / memori] --> D[(Database<br/>buffer cache)]
```

Semakin dekat ke pengguna, semakin hemat RTT (B02), tetapi semakin sulit menghapus salinan yang basi. Bab ini fokus pada cache di aplikasi.

#### Lima Pola Membaca dan Menulis

| Pola | Cara kerja | Keunggulan | Kelemahan |
|---|---|---|---|
| **Cache-aside** (*lazy loading*) | Aplikasi cek cache; kalau miss, baca database lalu simpan ke cache | Sederhana; hanya data yang diminta yang di-cache; cache mati tidak mematikan aplikasi | Miss pertama lambat; data bisa basi sampai TTL habis |
| **Read-through** | Seperti cache-aside, tetapi pengisian dilakukan oleh lapisan cache atau pustaka, bukan oleh kode aplikasi | Kode aplikasi lebih bersih | Butuh pustaka/produk yang mendukung |
| **Write-through** | Setiap tulis ke database juga langsung memperbarui cache | Cache selalu segar untuk data yang ditulis | Tulis lebih lambat; data yang jarang dibaca ikut memenuhi cache |
| **Write-behind** (*write-back*) | Tulis ke cache dulu, ke database belakangan secara berkelompok | Tulis sangat cepat | Data bisa hilang kalau cache mati sebelum sempat ditulis; paling berisiko |
| **Refresh-ahead** | Entri populer diperbarui sebelum TTL-nya habis | Pengguna jarang mengalami miss | Bisa memperbarui data yang tidak lagi diminta; lebih rumit |

Lab ini memakai **cache-aside**, pola yang paling umum:

```mermaid
sequenceDiagram
    participant A as Aplikasi
    participant C as Redis
    participant D as PostgreSQL
    A->>C: GET produk:7
    alt hit
        C-->>A: {"harga": 10007}
    else miss
        C-->>A: (kosong)
        A->>D: SELECT ... WHERE id = 7  (20 ms)
        D-->>A: baris produk
        A->>C: SET produk:7 ... EX 30
    end
```

#### Hit Ratio dan Beban Database

Kalau aplikasi menerima **Q** request per detik dengan hit ratio **h**, database hanya menerima:

```
query ke database per detik = Q × (1 − h)
```

Dengan Q = 800 dan h = 0,9, database menerima 80 query per detik. Dengan h = 0,99, hanya 8. Perhatikan bahwa hit ratio dari 90% ke 99% terdengar kecil, tetapi bebannya turun **10 kali**. Untuk latency rata-rata:

```
latency rata-rata ≈ h × latency_hit + (1 − h) × latency_miss
```

Cache menurunkan latency **rata-rata** dan **median**, tetapi request yang miss tetap lambat. Karena itu p99 sering tidak turun banyak (lihat lab Langkah 3).

#### TTL dan Eviction

- **TTL** (*time to live*, B02) menentukan umur maksimum salinan. TTL panjang: hit ratio tinggi, data bisa basi lebih lama. TTL pendek: data lebih segar, lebih banyak miss.
- **Eviction** terjadi saat memori cache penuh: entri lama harus diusir. **LRU** (*least recently used*) mengusir entri yang paling lama tidak dipakai; **LFU** (*least frequently used*) mengusir yang paling jarang dipakai. Redis di lab dikonfigurasi `maxmemory 32mb` dengan `allkeys-lru`.

#### Cache Stampede (Thundering Herd)

Saat entri populer kedaluwarsa, semua request yang datang bersamaan melihat miss, dan semuanya pergi ke database. Kalau database sedang sibuk, gelombang ini bisa menjatuhkannya, dan saat database lambat, entri cache tidak juga terisi, sehingga gelombang berikutnya datang. Cara mencegahnya:

| Cara | Ide |
|---|---|
| **Kunci pengisian** (*lock*, *lease*) | Hanya satu request yang boleh mengisi ulang; yang lain menunggu sebentar lalu membaca cache. Lab memakai `SET kunci NX EX 5` di Redis |
| **Gabungkan request** (*request coalescing*, *promise*) | Request yang menunggu kunci yang sama berbagi satu hasil pengambilan |
| **TTL dengan sedikit acak** (*jitter*) | Entri yang dibuat bersamaan tidak kedaluwarsa bersamaan |
| **Sajikan yang basi sambil memperbarui** (*stale-while-revalidate*) | Kembalikan salinan lama sebentar, sementara satu proses mengambil yang baru |

#### Invalidasi: Masalah Tersulit

Saat data asli berubah, salinan di cache harus dihapus atau diperbarui. Cara yang paling umum adalah **hapus entri saat tulis** (*delete on write*): setelah `UPDATE` di database berhasil, hapus kunci di cache, dan biarkan baca berikutnya mengisi ulang. Menghapus lebih aman daripada menulis nilai baru ke cache, karena dua penulisan bersamaan bisa tiba di cache dalam urutan terbalik.

Masih ada celah kecil: pembaca yang miss membaca nilai lama dari database, lalu penulis memperbarui dan menghapus cache, lalu pembaca tadi menyimpan nilai lama ke cache. Celah ini nyata di skala besar dan menjadi salah satu alasan Facebook memakai *lease* (bagian 4). Untuk kebanyakan aplikasi, TTL yang wajar membatasi berapa lama salinan basi semacam itu bisa bertahan.

### 3.3 Variasi dan Tradeoff

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **Tanpa cache** | Selalu benar, paling sederhana | Database menanggung semua beban | Beban rendah, data yang wajib segar (saldo) |
| **Cache di memori proses** (dict, LRU lokal) | Tercepat, tanpa jaringan | Tiap instance punya salinan sendiri yang bisa berbeda; hilang saat restart | Data kecil yang jarang berubah (konfigurasi, daftar kategori) |
| **Cache bersama** (Redis, Memcached) | Satu salinan untuk semua instance; cocok dengan server stateless (B03) | Satu RTT jaringan; komponen tambahan yang bisa mati | Default untuk aplikasi web dengan beberapa instance |
| **TTL panjang** | Hit ratio tinggi | Data basi lebih lama | Data yang jarang berubah dan boleh agak lama |
| **TTL pendek + invalidasi saat tulis** | Data cukup segar | Lebih banyak miss; kode tulis lebih rumit | Harga, stok tampilan, profil |

Aturan praktisnya: **cache data yang dibaca jauh lebih sering daripada ditulis, dan yang boleh sedikit basi.** Jangan cache data yang harus selalu benar seketika, seperti saldo yang dipakai untuk memutuskan transaksi.

### 3.4 Angka yang Perlu Diingat

*Hasil satu mesin lab. Di produksi, angka bergantung pada bahasa, jaringan, dan beban.*

| Besaran | Nilai kasar | Asal |
|---|---|---|
| Baca dari Redis di jaringan yang sama | ±0,1–1 ms | B06: ±0,15 ms per tulis + baca |
| Query "mahal" di lab | 20 ms (sengaja, `pg_sleep`) | Lab |
| p50 halaman, 1 klien: tanpa vs dengan cache | ±22 ms → ±1,7 ms | Lab |
| Query ke database: tanpa vs dengan cache hangat | ±835/detik → ±3/detik | Lab, 20 klien |
| Hit ratio 90% → 99% | beban database turun 10× | Rumus Q × (1 − h) |

> 🔎 **Naik Level (opsional):** dua lapis cache (cache lokal di memori proses dengan TTL 1 detik, di depan Redis) bisa menyerap lonjakan pada beberapa kunci yang sangat panas, misalnya satu produk yang sedang viral. Cari istilah "hot key" dan "near cache". Apa yang terjadi pada konsistensi kalau ada 20 instance, masing-masing dengan cache lokalnya?

## 4. 🏭 Contoh Penerapan Nyata

**Facebook dan lease di Memcache (2013).** Facebook menjalankan Memcached sebagai cache di depan MySQL dalam skala yang sangat besar. Makalah mereka menjelaskan dua masalah yang juga kita temui di lab: *stale set* (klien menulis nilai lama ke cache setelah nilai itu sudah diubah) dan *thundering herd* (banyak klien mengisi ulang kunci populer yang baru dihapus). Solusinya adalah **lease**: saat miss, cache memberi satu klien sebuah token. Hanya pemegang token yang boleh mengisi ulang, sehingga hanya klien pertama yang miss yang bertanya ke database. Kalau kunci dihapus selama lease berjalan, tokennya batal dan penulisan yang terlambat ditolak. Makalah yang sama juga mencatat bahwa desain mereka masih mengizinkan pembacaan data basi dalam beberapa situasi, sebagai tradeoff demi kinerja.
Sumber: Rajesh Nishtala dkk., ["Scaling Memcache at Facebook"](https://www.usenix.org/conference/nsdi13/technical-sessions/presentation/nishtala), USENIX NSDI 2013, bagian 3.2.1 tentang lease.

**Instagram dan cache berisi promise (2019).** Saat Instagram menyalakan klaster baru, cache-nya masih kosong, dan semua request langsung menghantam layanan di belakangnya, sebuah thundering herd. Solusi mereka adalah menyimpan **promise** (janji hasil yang sedang dihitung) di cache, alih-alih hanya menyimpan nilai yang sudah jadi. Request kedua dan seterusnya untuk kunci yang sama menunggu promise yang sama, sehingga layanan di belakang hanya dipanggil sekali per kunci. Ini bentuk *request coalescing* dari tabel di 3.2.
Sumber: Nick Cooper, ["Thundering Herds & Promises"](https://instagram-engineering.com/thundering-herds-promises-82191c8af57d), Instagram Engineering, April 2019.

☁️ **Di cloud:** Redis/Memcached terkelola: Amazon ElastiCache, Google Memorystore, Azure Cache for Redis. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Ukur hit ratio sejak hari pertama.** Cache dengan hit ratio 30% hampir hanya menambah satu RTT ke setiap request.
- **Beri setiap kunci TTL**, juga kunci yang "tidak pernah berubah". Itu jaring pengaman untuk bug invalidasi.
- **Tambahkan sedikit acak pada TTL** (misalnya 30 detik ± 10%) agar entri yang dibuat bersamaan tidak kedaluwarsa bersamaan.
- **Nama kunci yang jelas dan berversi**, misalnya `produk:v2:7`. Saat bentuk data berubah, naikkan versinya dan biarkan kunci lama kedaluwarsa sendiri.
- **Aplikasi harus tetap jalan saat cache mati**, walaupun lebih lambat. Bungkus akses cache dengan timeout pendek dan tangani error sebagai miss.
- **Jangan cache error atau hasil kosong dengan TTL panjang.** Kalau perlu (misalnya untuk menahan serangan ke ID yang tidak ada), pakai TTL sangat pendek.
- 🔐 **Kotak Keamanan:** jangan menyimpan data milik satu pengguna di kunci yang bisa terbaca pengguna lain, misalnya meng-cache halaman "profil saya" dengan kunci `/profil` tanpa ID pengguna. Kesalahan kunci cache seperti ini pernah membuat pengguna melihat data orang lain. Untuk cache HTTP di proxy dan CDN, tandai respons pribadi dengan `Cache-Control: private` atau `no-store`. Redis di lab tanpa autentikasi dan hanya bisa diakses dari jaringan Docker.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Pasang cache, semua jadi cepat" | Median turun, tetapi request yang miss tetap lambat. Di lab, p99 hampir tidak berubah |
| "Hit ratio 90% sudah bagus" | Bergantung beban. Dari 90% ke 99%, beban database turun 10× |
| "Cache bisa dipakai sebagai database" | Cache boleh hilang kapan saja (eviction, restart). Data yang tidak boleh hilang harus ada di sumber yang tahan lama |
| "Cukup update cache saat data berubah" | Dua penulisan bersamaan bisa tiba terbalik. Menghapus kunci lebih aman, dan TTL tetap dibutuhkan |
| "Stampede hanya masalah perusahaan besar" | Lab menunjukkan 50 request serentak sudah cukup menghasilkan 29 query sekaligus |
| "Cache mati berarti aplikasi mati" | Aplikasi yang dirancang baik tetap jalan (lebih lambat). Pastikan database sanggup menerima beban penuh untuk sementara, atau batasi bebannya (I08) |

## 7. 🛠️ Hands-on (Python + PostgreSQL + Redis + Docker)

**Skenario:** layanan halaman produk dengan query sengaja lambat (20 ms). Kita mengukur dengan dan tanpa cache-aside, mengubah TTL, memicu cache stampede, lalu membuat data basi.
**Prasyarat:** Docker Desktop. Lab memakai sekitar 500 MB RAM.
**Struktur:** [lab/](lab/) berisi `app.py` (layanan), `beban.py` (load test dengan pola 80/20), `serbu.py` (stampede), `basi.py` (data basi), dan `smoke_test.py`.

> 🔐 Port aplikasi hanya diterbitkan ke `127.0.0.1`; database dan Redis tidak diterbitkan sama sekali.
> 📊 **Cara membaca hasil:** bandingkan arah dan rasio. Layanan dan pengukurnya ditulis dengan Python sederhana, jadi pada 20 klien, server Python sendiri menjadi bottleneck. Itu sebabnya lab juga mengukur dengan 1 klien.
> PowerShell: ganti `VAR=nilai docker compose ...` dengan `$env:VAR="nilai"; docker compose ...`, dan hapus variabel sebelum skenario berikutnya.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Dengan rumus `Q × (1 − h)`, perkirakan query database per detik setelah cache hangat. Lalu perkirakan p50 dan p99 dengan 1 klien, dengan dan tanpa cache.

### Langkah 3: Amati
```bash
docker compose run --rm --no-deps alat beban.py                       # tanpa cache, 20 klien
docker compose run --rm --no-deps alat beban.py --klien 1 --durasi 5  # tanpa cache, 1 klien
CACHE=aside docker compose up -d --wait
docker compose run --rm --no-deps alat beban.py                       # cache dingin
docker compose run --rm --no-deps alat beban.py                       # cache hangat
docker compose run --rm --no-deps alat beban.py --klien 1 --durasi 5
CACHE=aside TTL=1 docker compose up -d --wait
docker compose run --rm --no-deps alat beban.py                       # TTL sangat pendek
```

| Skenario | rps | p50 | p99 | Hit ratio | Query DB/detik |
|---|---|---|---|---|---|
| Tanpa cache, 20 klien | | | | — | |
| Tanpa cache, 1 klien | | | | — | |
| Cache-aside TTL 30, dingin | | | | | |
| Cache-aside TTL 30, hangat | | | | | |
| Cache-aside TTL 30, 1 klien | | | | | |
| Cache-aside TTL 1 | | | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Skenario | rps | p50 | p99 | Hit ratio | Query DB/detik |
|---|---|---|---|---|---|
| Tanpa cache, 20 klien | 835 | 23,0 ms | 34,9 ms | — | 835 |
| Tanpa cache, 1 klien | 45 | 22,4 ms | 23,6 ms | — | 45 |
| Cache-aside TTL 30, dingin | 1045 | 16,8 ms | 45,6 ms | 90% | 105 |
| Cache-aside TTL 30, hangat | 1140 | 17,0 ms | 27,5 ms | 100% | 3 |
| Cache-aside TTL 30, 1 klien | 310 | 1,6 ms | 24,0 ms | 93% | 22 |
| Cache-aside TTL 1 | 986 | 16,0 ms | 45,8 ms | 79% | 203 |

Yang paling berubah adalah **beban database**: dari 835 menjadi 3 query per detik. Dengan 20 klien, latency hanya turun sedikit karena server Python sendiri yang menjadi bottleneck; ini pengingat dari B01 bahwa memperbaiki satu bagian memindahkan bottleneck ke bagian lain. Dengan 1 klien, p50 turun dari 22 ms ke 1,7 ms, sedangkan p99 tetap sekitar 24 ms karena request yang miss tetap membayar query 20 ms.

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
1. **Cache stampede.** 50 request serentak ke produk yang entri cache-nya baru dihapus:
   ```bash
   CACHE=aside docker compose up -d --wait
   docker compose run --rm --no-deps alat serbu.py
   CACHE=aside LINDUNG=kunci docker compose up -d --wait
   docker compose run --rm --no-deps alat serbu.py
   ```
2. **Data basi.** Ubah harga lalu baca lagi, tanpa dan dengan hapus-saat-tulis:
   ```bash
   CACHE=aside TTL=5 docker compose up -d --wait
   docker compose run --rm --no-deps alat basi.py
   CACHE=aside TTL=5 HAPUS_SAAT_TULIS=ya docker compose up -d --wait
   docker compose run --rm --no-deps alat basi.py
   ```
3. **Cache mati.** Dengan `CACHE=aside`, jalankan `beban.py`, lalu di terminal lain `docker compose stop redis`. Apa yang terjadi pada kolom error? Bandingkan dengan Tips di bagian 5. Hidupkan lagi dengan `docker compose start redis`.

| Kerusakan | Hasil |
|---|---|
| Stampede tanpa perlindungan (query DB dari 50 request) | |
| Stampede dengan kunci | |
| Harga terbaca setelah diubah, tanpa invalidasi | |
| Harga terbaca setelah diubah, dengan invalidasi | |
| Error saat Redis mati | |

<details><summary>Hasil uji penulis</summary>

- Stampede tanpa perlindungan: **29 query** dari 50 request. Dengan kunci: **2 query**.
- Tanpa invalidasi: harga lama terus terbaca (`hit`) sampai TTL 5 detik habis. Dengan invalidasi: baca pertama setelah perubahan adalah `miss` dan sudah menunjukkan harga baru.
- Saat Redis mati, `app.py` di lab **tidak** menangani error Redis, sehingga request gagal. Ini disengaja untuk latihan ⭐⭐ di bagian 10.

</details>

### Langkah 5: Refleksi
- Mengapa stampede tanpa perlindungan menghasilkan 29 query, bukan tepat 50 atau tepat 1?
- Untuk data harga, mana yang lebih penting: TTL pendek atau invalidasi saat tulis? Kapan keduanya dibutuhkan?
- Setelah cache dipasang, bottleneck pindah ke server aplikasi. Apa langkah berikutnya menurut B03 dan B08?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** tambahkan *jitter* pada TTL di `app.py` (misalnya `TTL * random.uniform(0.9, 1.1)`), lalu buat skrip yang mengisi 1.000 produk sekaligus dan memantau berapa query per detik yang terjadi tepat saat TTL pertama habis, dengan dan tanpa jitter.

## 8. 🧠 Cara Mengingat

- **Analogi:** papan harga di meja kasir. Lihat papan dulu (hit). Kalau tidak ada, ke gudang lalu tulis di papan (miss + isi). Harga di papan dihapus kalau sudah terlalu lama (TTL) atau kalau pemilik mengubah harga (invalidasi). Kalau 50 pelanggan bertanya barang yang sama tepat saat papannya dihapus, cukup satu pelayan yang ke gudang (kunci).
- **Mnemonik pola:** **A-R-T-B-R** → Aside, Read-through, write-Through, write-Behind, Refresh-ahead.
- **Gambar mental:** diagram urutan cache-aside di 3.2, ditambah rumus `Q × (1 − h)` di sebelahnya.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Apa itu cache-aside? | Aplikasi cek cache; jika miss, baca database lalu simpan ke cache |
| Rumus beban database dengan cache? | Q × (1 − h) |
| Mengapa hit ratio 90% → 99% penting? | Beban database turun 10× |
| Mengapa p99 tidak banyak turun dengan cache? | Request yang miss tetap membayar latency penuh database |
| Apa itu cache stampede? | Banyak request serentak mengisi ulang kunci yang sama setelah miss, membanjiri database |
| Tiga cara mencegah stampede? | Kunci/lease pengisian, gabungkan request (promise), TTL dengan jitter (juga stale-while-revalidate) |
| Mengapa hapus kunci lebih aman daripada menulis nilai baru saat update? | Penulisan bersamaan bisa tiba terbalik di cache |
| Risiko write-behind? | Data hilang jika cache mati sebelum ditulis ke database |
| Apa itu LRU? | Kebijakan eviction yang mengusir entri paling lama tidak dipakai |

## 9. ✅ Key Takeaways

1. Cache menyimpan salinan hasil yang mahal di tempat cepat. Cache-aside adalah pola paling umum.
2. Beban database dengan cache adalah Q × (1 − h). Kenaikan kecil hit ratio bisa berarti penurunan beban yang besar.
3. Cache menurunkan median latency, tetapi request yang miss tetap lambat, jadi p99 sering tidak berubah banyak.
4. Setiap entri butuh TTL. Data yang sering berubah butuh invalidasi saat tulis.
5. Cache stampede bisa menjatuhkan database. Cegah dengan kunci pengisian, penggabungan request, atau jitter TTL.
6. Cache boleh hilang; aplikasi harus tetap jalan tanpanya.
7. Jangan cache data yang harus selalu benar seketika, dan jangan biarkan kunci cache bocor antar-pengguna.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Aplikasi menerima 2.000 request/detik, hit ratio 95%. Berapa query ke database per detik?
   a) 1.900 · b) 100 · c) 95 · d) 20
2. Hit latency 1 ms, miss latency 50 ms, hit ratio 90%. Latency rata-rata kira-kira?
   a) 1 ms · b) 5,9 ms · c) 45 ms · d) 50 ms
3. Pola mana yang paling berisiko kehilangan data?
   a) Cache-aside · b) Write-through · c) Write-behind · d) Read-through
4. Ribuan entri cache dibuat bersamaan saat aplikasi start, semuanya dengan TTL tepat 60 detik. Apa risikonya, dan solusinya?
   a) Tidak ada · b) Semua kedaluwarsa bersamaan; tambahkan jitter · c) Memori penuh; pakai LFU · d) Data basi; hapus TTL
5. Data mana yang **paling tidak** cocok untuk di-cache dengan TTL 5 menit?
   a) Daftar kategori produk · b) Halaman artikel blog · c) Saldo rekening untuk memutuskan transfer · d) Foto profil

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Untuk aplikasi berita, tentukan data mana yang di-cache, di lapisan mana (browser, CDN, Redis), dengan TTL berapa, dan bagaimana invalidasinya saat artikel dikoreksi |
| ⭐⭐ Coding / Lab | Ubah `app.py` agar error Redis diperlakukan sebagai miss (dengan timeout pendek). Ulangi Langkah 4.3. Lalu pikirkan: apakah database sanggup menerima beban penuh saat Redis mati? Ukur dengan `beban.py` |
| ⭐⭐⭐ Desain | Rancang cache untuk halaman produk marketplace dengan 10 juta produk, 50.000 request/detik saat puncak, dan harga yang bisa diubah penjual kapan saja. Hitung kebutuhan memori cache (asumsikan ukuran per produk), hit ratio yang dibutuhkan agar database cukup 2.000 query/detik, dan rancang invalidasi serta perlindungan stampede |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar diagram cache-aside (hit dan miss), tulis rumus beban database, lalu gambar skenario stampede dan satu cara mencegahnya.

**Debat A vs B:** *Pilihan A:* TTL 5 menit tanpa invalidasi. *Pilihan B:* TTL 1 jam dengan hapus-saat-tulis. Untuk halaman produk yang harganya diubah penjual rata-rata sekali sehari, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b (2.000 × 0,05) · 2-b (0,9 × 1 + 0,1 × 50 = 5,9) · 3-c · 4-b · 5-c.

**Latihan ⭐⭐⭐ (kerangka kunci):** 2.000 / 50.000 = 4% miss, jadi hit ratio ≥ 96%. Kalau popularitas mengikuti pola 80/20, cukup cache produk populer, bukan 10 juta. Misalnya 1 juta produk teratas × 2 KB = 2 GB, plus cadangan. Invalidasi: hapus kunci setelah penjual mengubah harga; TTL sebagai jaring pengaman. Stampede: kunci pengisian atau request coalescing, plus jitter TTL. Sebut juga apa yang terjadi saat Redis mati.

**Debat A vs B (analisis ringkas):** B memberi hit ratio lebih tinggi dan harga yang segar segera setelah diubah, asalkan semua jalur penulisan harga menghapus kunci. A lebih sederhana dan tidak butuh kode invalidasi, tetapi harga bisa salah sampai 5 menit dan hit ratio lebih rendah. Untuk harga, harga yang salah bisa berarti kerugian atau keluhan, jadi B biasanya lebih tepat. Jawaban yang menyebut risiko "jalur tulis yang lupa menghapus kunci" bernilai lebih tinggi.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Menghitung beban dengan hit ratio | |
| Menyebut TTL dan invalidasi | |
| Menyebut stampede dan pencegahannya | |
| Menyebut perilaku saat cache mati | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Jelaskan cache-aside dan kapan memakainya | Alur hit/miss, TTL, cache boleh hilang; cocok untuk baca jauh lebih sering daripada tulis | Menganggap cache selalu benar |
| 2 | Bagaimana menjaga cache tetap konsisten dengan database? | Hapus saat tulis, TTL sebagai jaring pengaman, sadar celah race; lease atau versi untuk skala besar | "Update cache dan database bersamaan, pasti konsisten" |
| 3 | Apa itu cache stampede dan bagaimana mencegahnya? | Definisi, kunci/lease, request coalescing, jitter, stale-while-revalidate | Tidak mengenal masalahnya |
| 4 | Redis cache mati. Apa yang terjadi? | Aplikasi jatuh ke database; database bisa kewalahan; timeout pendek, degradasi, batas beban, cache hangat ulang | "Tidak apa-apa" tanpa menghitung beban database |
| 5 | Data apa yang tidak boleh di-cache? | Yang harus benar seketika untuk keputusan (saldo, stok untuk checkout), data pribadi tanpa kunci per pengguna | "Semua bisa di-cache" |

**Pertanyaan lanjutan ("bagaimana kalau…"):** satu kunci sangat panas (hot key) membuat satu node Redis kewalahan? Cache harus dibagi ke 10 node (I03)? Cache di dua region?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**B08: Load Balancer & Reverse Proxy**), kita membagi beban ke beberapa server aplikasi, langkah alami setelah cache memindahkan bottleneck ke server aplikasi. Konsep dari bab ini akan kembali di I03 (consistent hashing untuk cache dengan banyak node), I08 (melindungi database saat cache mati), dan I10 (CDN sebagai cache di tepi jaringan).

- Bacaan primer: makalah ["Scaling Memcache at Facebook"](https://www.usenix.org/conference/nsdi13/technical-sessions/presentation/nishtala) (NSDI 2013), bagian 3.
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian "Cache" (cache-aside, write-through, write-behind, refresh-ahead)
  → *system-design* (karanpratapsingh): bab "Caching" (strategi, eviction, invalidation)
  → *system-design-101* (ByteByteGo): kategori "Caching & performance" (strategi cache, masalah cache)
  Ketiganya memuat daftar pola yang mirip. Bab ini menekankan beban database dengan rumus hit ratio dan membuktikan stampede serta data basi di lab. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (papan harga di meja kasir). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Facebook NSDI 2013, Instagram 2019). (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Kotak Keamanan: kunci cache yang bocor antar-pengguna. (BL-09)
- [x] Write-behind dan refresh-ahead tercakup (COVERAGE).
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
