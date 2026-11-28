# I03 — Consistent Hashing

> **Level:** Intermediate · **Estimasi:** ±4 jam · **Prasyarat:** [B07](../../01-basic/07-caching/README.md), [I02](../02-partitioning-sharding/README.md)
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

Di I02 kita melihat bahwa `hash(kunci) mod N` memindahkan ±75% kunci saat N berubah dari 3 ke 4. Untuk database, itu berarti migrasi besar. Untuk cache, itu berarti badai *cache miss*: tiga perempat cache mendadak tidak berguna, dan semua miss itu menghantam database (B07). Consistent hashing adalah cara memetakan kunci ke node sehingga menambah atau mengurangi node hanya memindahkan kunci seperlunya.

Setelah bab ini, kita bisa:
1. **Menjelaskan** mengapa `mod N` memindahkan hampir semua kunci saat N berubah.
2. **Menjelaskan** cara kerja hash ring: kunci dan node dipetakan ke lingkaran yang sama, dan kunci menjadi milik node berikutnya searah jarum jam.
3. **Menjelaskan** fungsi *virtual node* untuk meratakan beban.
4. **Mengimplementasikan** hash ring dan mengukur kerataan serta perpindahan kunci.
5. **Mengukur** miss rate cache Redis sungguhan saat node ditambah atau mati.

## 2. 🤔 Pemanasan: Tebak Dulu

Cache produk toko Bu Sari tersebar di **3 node Redis**, dengan hit ratio 95%. Klien memilih node dengan `hash(kunci) mod 3`. Menjelang flash sale, tim menambah node ke-4 agar cache lebih besar.

Tulis jawabanmu sebelum lanjut:
1. Sesaat setelah node ke-4 aktif, berapa persen pencarian cache yang miss?
2. Apa akibatnya bagi database tepat sebelum flash sale?
3. Dengan consistent hashing, berapa persen yang miss?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **Sekitar 75%.** Hampir semua kunci kini dihitung ke node yang berbeda dari tempat datanya disimpan. Di lab: 15.097 dari 20.000 kunci (75,5%) miss.
2. Beban database naik dari `Q × 0,05` menjadi kira-kira `Q × 0,75`, sekitar **15 kali** lipat (rumus B07), tepat saat trafik sedang naik. Menambah kapasitas cache malah bisa menjatuhkan database.
3. **Sekitar 25%**, yaitu hanya kunci yang memang harus pindah ke node baru. Di lab: 22,3%.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Nomor Antrean yang Diacak Ulang

Bayangkan pembagian loket di kantor pos berdasarkan "nomor KTP dibagi jumlah loket, ambil sisanya". Dengan 3 loket, warga dengan sisa 1 selalu ke loket 1. Saat loket keempat dibuka, rumusnya menjadi "dibagi 4", dan hampir setiap warga tiba-tiba harus pindah loket, termasuk yang loketnya tidak berubah. Petugas di setiap loket kehilangan catatan tentang warga yang biasa mereka layani.

Consistent hashing mengubah aturannya sehingga loket baru hanya mengambil sebagian warga dari loket lain, dan sisanya tetap di loket lamanya.

> **Consistent hashing** adalah skema pemetaan kunci ke node di mana menambah atau menghapus satu node hanya memindahkan sekitar `1/N` kunci, yaitu kunci yang memang harus berpindah ke atau dari node itu. Skema ini diperkenalkan untuk cache web terdistribusi (Karger dkk., 1997).

### 3.2 Konsep Inti

#### Mengapa `mod N` Memindahkan Hampir Semua Kunci

Kunci dengan hash 10 masuk node `10 mod 3 = 1`. Dengan 4 node, ia masuk `10 mod 4 = 2`. Sisa bagi terhadap 3 dan terhadap 4 hampir tidak berhubungan, sehingga sebuah kunci tetap di node yang sama hanya kalau kebetulan. Untuk 3→4 node, hanya sekitar 1/4 kunci yang kebetulan tetap; ±75% berpindah. Secara umum, saat N naik satu, sekitar `N / (N+1)` kunci berpindah: makin banyak node, makin buruk.

#### Hash Ring

1. Bayangkan lingkaran berisi semua nilai hash, dari 0 sampai 2³² − 1, yang ujungnya bertemu pangkalnya.
2. Setiap **node** di-hash ke satu posisi di lingkaran.
3. Setiap **kunci** di-hash ke lingkaran yang sama, lalu menjadi milik **node pertama yang dijumpai searah jarum jam**.

```mermaid
flowchart LR
    subgraph "Cincin (searah jarum jam)"
    K1(("kunci A")) --> N1["redis1"]
    K2(("kunci B")) --> N2["redis2"]
    K3(("kunci C")) --> N3["redis3"]
    end
    N4["redis4 (baru)<br/>disisipkan di antara redis3 dan redis1"] -. "mengambil kunci di busur sebelum dirinya" .-> N1
```

Saat **node baru ditambahkan**, ia hanya mengambil kunci di busur antara dirinya dan node sebelumnya. Kunci lain tidak berpindah. Saat **node dihapus**, hanya kunci miliknya yang berpindah ke node berikutnya.

#### Virtual Node

Dengan satu titik per node, panjang busur yang dimiliki tiap node acak, sehingga bebannya sangat timpang. Di lab, dengan 3 node dan satu titik per node, node terberat memegang 64,6% kunci. Solusinya: setiap node fisik ditempatkan di **banyak titik** di lingkaran (*virtual node*, misalnya `redis1#0`, `redis1#1`, …, `redis1#99`). Busur-busur kecil itu rata-rata saling mengimbangi.

| Gambar | Keterangan |
|---|---|
| ![3 node, 3 virtual node](img/cincin-3.svg) | **3 virtual node per node**: busurnya tidak rata, `redis1` memegang 53% kunci |
| ![3 node, 100 virtual node](img/cincin-100.svg) | **100 virtual node per node**: sebaran mendekati sepertiga |

Virtual node juga punya dua keuntungan lain:
- **Kapasitas berbeda:** node yang dua kali lebih besar diberi dua kali lebih banyak titik.
- **Beban pindah tersebar:** saat satu node mati, kunci miliknya tersebar ke **banyak** node lain (karena titik-titiknya bersebelahan dengan titik node yang berbeda-beda), tidak menumpuk di satu tetangga.

### 3.3 Variasi dan Tradeoff

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **`mod N`** | Sangat sederhana, sebaran rata | Hampir semua kunci pindah saat N berubah | N tidak pernah berubah |
| **Shard logis + tabel pemetaan** (I02) | Perpindahan terkendali, tabel bisa diatur manual | Butuh tabel pemetaan yang disebarkan ke semua klien | Database ber-shard |
| **Hash ring dengan virtual node** | Perpindahan ±1/N, tanpa tabel pusat (cukup daftar node) | Sebaran tidak sempurna; makin rata dengan makin banyak vnode (memori dan waktu pencarian sedikit naik) | Cache terdistribusi, Dynamo/Cassandra |
| **Rendezvous hashing** (*highest random weight*) | Perpindahan minimum, tanpa ring | Setiap pencarian menghitung skor untuk semua node | Jumlah node kecil-menengah; GLB (B08) memakai turunannya |
| **Jump consistent hash** | Sangat cepat, hampir tanpa memori | Node hanya bisa ditambah/dikurangi di ujung (bernomor urut) | Sharding dengan nomor bucket tetap |

### 3.4 Angka yang Perlu Diingat

*Hasil lab: 100.000 kunci, 3 node.*

| Besaran | Nilai | Asal |
|---|---|---|
| Kunci pindah saat 3→4 node: `mod N` vs ring | 75,1% vs 22,4% (ideal 25%) | Lab |
| Kunci pindah saat satu dari 3 node dihapus: `mod N` vs ring | 66,8% vs 35,6% (ideal 33%) | Lab |
| Node terberat dibanding rata-rata, 1 / 10 / 100 / 500 vnode | +94% / +45% / +7% / +4% | Lab |
| Miss cache Redis setelah menambah node: `mod N` vs ring | 75,5% vs 22,3% | Lab |

> 🔎 **Naik Level (opsional):** consistent hashing meratakan **jumlah kunci**, bukan **beban**. Satu kunci yang sangat populer (B07: *hot key*) tetap jatuh di satu node. Cari tahu "consistent hashing with bounded loads": node yang sudah melewati batas beban tertentu melewatkan kunci ke node berikutnya. Mengapa batas ini menjaga perpindahan kunci tetap kecil?

## 4. 🏭 Contoh Penerapan Nyata

**Karger dkk. dan cache web (1997).** Istilah consistent hashing berasal dari makalah peneliti MIT yang mencari cara membagi cache web ke banyak server tanpa mengharuskan setiap klien tahu daftar server yang sama dan mutakhir. Dengan consistent hashing, klien yang pandangannya tentang daftar cache sedikit berbeda tetap sebagian besar memilih cache yang sama, dan menambah atau mengurangi cache hanya memindahkan sedikit objek. Makalah yang sama juga membahas cara meredam *hot spot* (objek yang diminta sangat banyak orang sekaligus).
Sumber: David Karger, Eric Lehman, Tom Leighton, Rina Panigrahy, Matthew Levine, Daniel Lewin, ["Consistent Hashing and Random Trees: Distributed Caching Protocols for Relieving Hot Spots on the World Wide Web"](https://cs.brown.edu/courses/csci2950-u/f09/papers/chash97stoc.pdf), STOC 1997, hlm. 654–663.

**Amazon Dynamo dan virtual node (2007).** Dynamo, key-value store internal Amazon yang menjadi inspirasi Cassandra dan Riak, memecah datanya ke banyak node dengan consistent hashing. Untuk mengatasi sebaran yang timpang dan perbedaan kapasitas mesin, setiap node fisik memegang beberapa posisi di ring (virtual node). Saat satu node mati, bebannya tersebar ke banyak node lain, dan node yang lebih kuat bisa diberi lebih banyak posisi. Kita akan membangun versi kecil Dynamo di A06.
Sumber: Giuseppe DeCandia dkk., "Dynamo: Amazon's Highly Available Key-value Store", SOSP 2007, [doi:10.1145/1294261.1294281](https://doi.org/10.1145/1294261.1294281), bagian 4.2 (Partitioning). Penulis membaca rinciannya dari salinan makalah dan materi kuliah yang merujuk bagian itu.

☁️ **Di cloud:** Redis/Memcached terkelola (ElastiCache, Memorystore, Azure Cache for Redis) dalam mode cluster membagi kunci sendiri. Redis Cluster memakai 16.384 *hash slot* tetap yang dipetakan ke node, mirip "shard logis" di I02, bukan hash ring. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Pakai 100–200 virtual node per node** sebagai titik awal; ukur sebarannya.
- **Semua klien harus memakai daftar node dan fungsi hash yang sama.** Klien dengan daftar berbeda akan mencari kunci di node yang salah.
- **Pakai fungsi hash yang stabil** (md5, murmur, xxhash), bukan `hash()` bawaan bahasa yang bisa berbeda antar-proses (Python mengacak `hash()` string di setiap proses).
- **Tambah node saat beban rendah**, walaupun miss-nya hanya ±1/N. Dengan 3 node, itu tetap seperempat cache.
- **Pertimbangkan pemanasan** node baru (salin kunci populer dari node lama) sebelum node itu menerima trafik.
- **Ingat bahwa consistent hashing hanya meratakan kunci**, bukan beban per kunci. Hot key butuh penanganan sendiri (B07).
- 🔐 **Kotak Keamanan:** kalau penyerang tahu fungsi hash dan daftar node, ia bisa memilih kunci yang semuanya jatuh ke satu node (misalnya lewat parameter yang menjadi kunci cache) dan membebani node itu. Untuk layanan publik, pakai hash dengan kunci rahasia (*keyed hash*, misalnya SipHash) bila kunci cache bisa dikendalikan pengguna, dan batasi laju (I09).

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Consistent hashing membuat beban rata" | Tanpa virtual node, beban sangat timpang (lab: satu node 64,6%) |
| "Dengan consistent hashing, menambah node tidak menyebabkan miss" | Tetap ±1/N kunci pindah dan miss (lab: 22%) |
| "`mod N` cukup asal N jarang berubah" | Node cache mati itu sendiri adalah perubahan N. Dengan `mod N`, satu node mati membuat ±2/3 kunci miss (lab: 67%) |
| "Semua klien otomatis setuju" | Klien dengan daftar node yang berbeda memetakan kunci secara berbeda |
| "Consistent hashing menyelesaikan hot key" | Satu kunci populer tetap di satu node |

## 7. 🛠️ Hands-on (Python + Redis + Docker)

**Skenario:** implementasi hash ring (`cincin.py`) diuji tanpa Redis untuk kerataan dan perpindahan kunci, lalu dipakai sebagai klien cache di 4 node Redis sungguhan. Lab juga menggambar ring ke berkas SVG.
**Prasyarat:** Docker Desktop. Lab memakai kurang dari 400 MB RAM.
**Struktur:** [lab/](lab/) berisi `cincin.py` (ring dan `mod N`), `sebaran.py`, `cache_uji.py`, `gambar.py` (menulis ke `lab/hasil/`), dan `smoke_test.py`.

> 🔐 Port Redis tidak diterbitkan ke host. Kalau kamu mengubah berkas `.py`, jalankan `docker compose build alat`.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Tebak: (a) seberapa timpang sebaran ring dengan 1, 10, 100, dan 500 virtual node; (b) persentase kunci yang pindah saat node ke-4 ditambahkan dan saat satu node dihapus, untuk `mod N` dan ring.

### Langkah 3: Amati
```bash
docker compose run --rm --no-deps alat sebaran.py
docker compose run --rm --no-deps alat cache_uji.py --strategi mod --aksi tambah
docker compose run --rm --no-deps alat cache_uji.py --strategi cincin --aksi tambah
docker compose run --rm --no-deps alat gambar.py --vnode 1
docker compose run --rm --no-deps alat gambar.py --vnode 100
```
Buka `lab/hasil/cincin-1.svg` dan `lab/hasil/cincin-100.svg` di browser dan bandingkan.

| Pengukuran | `mod N` | Ring (100 vnode) |
|---|---|---|
| Kunci pindah, 3→4 node | | |
| Kunci pindah, hapus 1 dari 3 node | | |
| Miss cache Redis setelah menambah node | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Pengukuran | `mod N` | Ring (100 vnode) |
|---|---|---|
| Kunci pindah, 3→4 node (ideal 25%) | 75,1% | 22,4% |
| Kunci pindah, hapus 1 dari 3 node (ideal 33%) | 66,8% | 35,6% |
| Miss cache Redis setelah menambah node | 75,5% | 22,3% |

Kerataan ring: node terberat +94% di atas rata-rata dengan 1 vnode, +45% dengan 10, +7% dengan 100, dan +4% dengan 500. `mod N` sendiri sangat rata (+0%); masalahnya hanya saat N berubah.

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
1. **Node cache mati.** Jalankan `cache_uji.py --aksi hapus` untuk kedua strategi. Dengan `mod N`, berapa persen miss saat **satu** node mati? Kunci milik node mana saja yang ikut miss?
2. **Klien yang tidak sepakat.** Ubah `vnode` di salah satu panggilan `Cincin(...)` menjadi 50 (misalnya di `cache_uji.py` saat membaca), bangun ulang, dan ukur miss. Inilah yang terjadi kalau dua versi aplikasi memakai konfigurasi ring berbeda.
3. **Sedikit node, sedikit vnode.** `gambar.py --vnode 1 --node 2`. Berapa sebarannya?

<details><summary>Hasil uji penulis (langkah 1)</summary>

Satu dari 3 node dihapus: `mod N` 67,2% miss (kunci dari ketiga node ikut berpindah), ring 35,2% miss (hanya kunci milik node yang dihapus, ±1/3).

</details>

### Langkah 5: Refleksi
- Mengapa menghapus node dengan ring menghasilkan miss ±35%, bukan 0%? Bisakah dikurangi?
- Untuk cache dengan 50 node, berapa kira-kira miss saat satu node ditambahkan dengan `mod N` dan dengan ring?
- Kapan tabel shard logis (I02) lebih baik daripada ring?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** tambahkan bobot ke `Cincin.tambah(node, bobot)` sehingga node dengan bobot 2 mendapat dua kali lebih banyak virtual node. Ukur sebarannya dengan satu node berbobot 2 dan dua node berbobot 1.

## 8. 🧠 Cara Mengingat

- **Analogi:** kursi di meja bundar. Setiap tamu (kunci) duduk dan dilayani pelayan pertama di sebelah kanannya (searah jarum jam). Pelayan baru yang masuk hanya mengambil alih tamu di antara dirinya dan pelayan sebelumnya. Kalau setiap pelayan berdiri di banyak titik di sekeliling meja (virtual node), pembagian tamunya hampir rata.
- **Mnemonik:** "**Searah jarum jam, ambil yang pertama; banyak titik, banyak rata.**"
- **Gambar mental:** lingkaran dengan titik-titik node berwarna dan kunci-kunci kecil yang berwarna sesuai node di depannya (gambar di 3.2).
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Berapa kunci pindah dengan `mod N` saat 3→4 node? | ±75% |
| Berapa dengan consistent hashing? | ±1/N yang baru, sekitar 25% |
| Bagaimana kunci dipetakan di hash ring? | Ke node pertama searah jarum jam dari posisi hash kunci |
| Apa fungsi virtual node? | Meratakan beban, mendukung kapasitas berbeda, menyebarkan beban saat node mati |
| Apa yang tidak diselesaikan consistent hashing? | Hot key (satu kunci sangat populer) |
| Syarat agar klien konsisten? | Daftar node, jumlah vnode, dan fungsi hash yang sama |
| Siapa yang memperkenalkan consistent hashing? | Karger dkk., MIT, 1997, untuk cache web |
| Sistem terkenal yang memakai ring + virtual node? | Amazon Dynamo (2007), Cassandra |

## 9. ✅ Key Takeaways

1. `hash mod N` memindahkan hampir semua kunci saat N berubah, termasuk saat satu node mati.
2. Consistent hashing memetakan kunci dan node ke lingkaran yang sama; menambah atau menghapus node hanya memindahkan ±1/N kunci.
3. Tanpa virtual node, sebaran sangat timpang. Dengan ratusan virtual node per node, beban mendekati rata.
4. Untuk cache, ini membedakan miss 75% dari miss 25% saat node ditambahkan, dan itu menentukan apakah database selamat.
5. Semua klien harus memakai konfigurasi ring yang sama.
6. Consistent hashing meratakan kunci, bukan beban per kunci; hot key tetap butuh penanganan sendiri.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Cache 10 node dengan `mod N`. Satu node ditambahkan. Kira-kira berapa persen kunci pindah?
   a) 9% · b) 50% · c) 91% · d) 10%
2. Di hash ring, sebuah kunci menjadi milik…
   a) Node dengan hash terkecil · b) Node pertama searah jarum jam dari posisi kunci · c) Node acak · d) Node terdekat ke arah mana pun
3. Mengapa memakai 100 virtual node per node?
   a) Keamanan · b) Meratakan sebaran kunci · c) Agar lebih cepat · d) Menghemat memori
4. Satu kunci menerima 50% semua request. Apa yang terjadi dengan consistent hashing?
   a) Tersebar rata · b) Satu node menanggung beban kunci itu · c) Kunci dipecah otomatis · d) Tidak ada node yang menanggung
5. Dua versi aplikasi memakai jumlah virtual node berbeda. Akibatnya?
   a) Tidak ada · b) Sebagian kunci dicari di node yang salah sehingga miss naik · c) Redis crash · d) Data rusak

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Gambar ring dengan 3 node dan 6 kunci. Tambahkan node ke-4 di posisi tertentu, lalu tandai kunci mana yang pindah dan ke mana |
| ⭐⭐ Coding / Lab | Implementasikan rendezvous hashing (untuk setiap kunci, hitung `hash(kunci + node)` untuk setiap node dan pilih yang terbesar) di `cincin.py`. Ukur sebaran dan perpindahan dengan `sebaran.py`. Bandingkan juga waktu per pencarian dengan ring |
| ⭐⭐⭐ Desain | Rancang cache terdistribusi untuk 200 GB data produk di node Redis 16 GB. Tentukan jumlah node, strategi pemetaan, prosedur menambah node tanpa membebani database (pemanasan, menambah satu per satu), dan penanganan satu node mati saat jam sibuk |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar ring dengan 3 node (masing-masing 2 virtual node), letakkan 8 kunci, lalu tunjukkan apa yang terjadi saat satu node dihapus. Di sampingnya, tulis berapa kunci yang pindah dengan `mod N` untuk kasus yang sama.

**Debat A vs B:** *Pilihan A:* Redis Cluster dengan 16.384 hash slot tetap. *Pilihan B:* beberapa Redis terpisah dengan consistent hashing di sisi klien. Untuk tim kecil yang butuh cache 50 GB, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-c (10/11 ≈ 91%) · 2-b · 3-b · 4-b · 5-b.

**Debat A vs B (analisis ringkas):** A memindahkan logika pemetaan ke server: semua klien otomatis sepakat karena cluster memberi tahu slot mana di node mana, dan perpindahan slot bisa dilakukan bertahap. Harganya: klien harus mendukung mode cluster, dan perintah yang melibatkan banyak kunci hanya bisa dilakukan kalau kunci-kunci itu berada di slot yang sama. B sederhana dan tidak butuh fitur khusus di server, tetapi setiap klien (di setiap bahasa dan versi aplikasi) harus memakai ring yang identik. Untuk tim kecil, A biasanya lebih aman karena menghapus risiko "klien tidak sepakat". Jawaban yang menyebut risiko itu bernilai lebih tinggi.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Menghitung perpindahan kunci dengan benar | |
| Menyebut virtual node dan kerataan | |
| Menyebut dampak ke database (miss) | |
| Menyebut konsistensi konfigurasi klien | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Apa masalah `hash mod N` untuk cache terdistribusi? | Perubahan N memindahkan ±N/(N+1) kunci; badai miss; termasuk saat satu node mati | Tidak melihat masalahnya |
| 2 | Jelaskan consistent hashing | Ring, posisi node dan kunci, searah jarum jam, perpindahan ±1/N | Hanya menyebut nama tanpa mekanisme |
| 3 | Mengapa perlu virtual node? | Sebaran timpang tanpa vnode; kapasitas berbeda; penyebaran beban saat node mati | "Agar lebih cepat" |
| 4 | Sistem apa yang memakai consistent hashing? | Dynamo, Cassandra, cache klien Memcached; Redis Cluster memakai slot tetap | Salah menyebut Redis Cluster memakai ring |
| 5 | Bagaimana menangani hot key? | Replikasi kunci panas ke beberapa node, cache lokal, pecah kunci, bounded loads | "Consistent hashing sudah menyelesaikannya" |

**Pertanyaan lanjutan ("bagaimana kalau…"):** 1.000 node? Node dengan kapasitas berbeda-beda? Klien di bahasa pemrograman lain?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**I04: Konsistensi, CAP & PACELC**), kita membahas apa yang terjadi saat data tersebar dan tersalin di banyak node: sejauh mana semua node melihat data yang sama, dan apa yang harus dikorbankan. Konsep dari bab ini akan kembali di B08 (rendezvous hashing di GLB), I09 (rate limiter terdistribusi), dan A06 (KV store gaya Dynamo dengan ring, replikasi, dan quorum).

- Bacaan primer: makalah Karger dkk. (1997) bagian 1–2, dan makalah Dynamo (2007) bagian 4.2.
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): consistent hashing disebut di bagian cache dan dirujuk ke bacaan luar
  → *system-design* (karanpratapsingh): bab "Consistent Hashing"
  → *system-design-101* (ByteByteGo): panduan tentang consistent hashing
  Karan dan SD101 membahasnya sebagai bab tersendiri, sejalan dengan bab ini; Primer hanya menyinggungnya. Bab ini menambahkan pengukuran miss cache sungguhan dan catatan bahwa Redis Cluster memakai slot tetap, bukan ring. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (loket kantor pos, meja bundar). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Karger 1997, Dynamo 2007). (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan. Diagram SVG dibuat dari lab.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
