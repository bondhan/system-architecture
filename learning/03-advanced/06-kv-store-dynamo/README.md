# A06 — Distributed KV Store (Dynamo-style)

> **Level:** Advanced · **Estimasi:** Jalur Ringan ±4 jam, Jalur Dalam ±7 jam · **Prasyarat:** [I03](../../02-intermediate/03-consistent-hashing/README.md), [I04](../../02-intermediate/04-konsistensi-cap-pacelc/README.md), [A02](../02-waktu-urutan-kejadian/README.md), [A05](../05-storage-engine/README.md)
> **Status:** 🟠 DRAF. Lab sudah dijalankan penulis di container Linux (Docker 29.9) pada 28-11-2026, tetapi belum diuji di mesin bersih 8 GB dan belum melewati pilot pembaca (BL-21).

> 🛤️ **Dua jalur (BL-22).** **Jalur Ringan:** teori, lalu jalankan KV store yang sudah jadi dan ubah R/W, matikan node, dan buat konflik. Tidak perlu menulis kode. **Jalur Dalam:** read repair, lalu tambahkan anti-entropy dengan Merkle tree atau CRDT ke kodenya (±390 baris Go, hanya pustaka standar). Bagian khusus Jalur Dalam ditandai 🔬.

**Checklist progres** (centang saat selesai):
- [ ] Tebak dulu
- [ ] Baca teori
- [ ] Lab: kuorum R/W
- [ ] Lab: node mati dan hinted handoff
- [ ] Lab: konflik dan sibling
- [ ] 🔬 Lab: read repair
- [ ] Kuis cepat
- [ ] Latihan
- [ ] Flashcard diimpor

---

## 1. 🎯 Tujuan Belajar

A03 memilih konsistensi: tanpa mayoritas, tulisan berhenti. Bab ini membahas pilihan sebaliknya: penyimpanan yang **selalu bisa ditulis**, bahkan saat node mati atau jaringan terbelah, dan menyelesaikan konflik belakangan. Ini desain Amazon Dynamo (2007), yang memengaruhi Cassandra, Riak, dan ScyllaDB.

Setelah bab ini, kita bisa:
1. **Menjelaskan** bagaimana consistent hashing, replikasi N, dan daftar preferensi menentukan letak data.
2. **Menghitung** kapan kuorum R + W > N menjamin baca melihat tulisan terakhir, dan mengukur akibatnya kalau tidak.
3. **Menjelaskan** sloppy quorum dan hinted handoff, dan apa yang dikorbankan.
4. **Menjelaskan** sibling dengan vector clock, read repair, dan anti-entropy dengan Merkle tree.
5. **Menyebutkan** ide CRDT sebagai cara menggabung konflik secara otomatis.

## 2. 🤔 Pemanasan: Tebak Dulu

Lima node, setiap kunci disimpan di N = 3 node. Klien memilih berapa node yang harus mengonfirmasi tulisan (W) dan berapa yang harus menjawab baca (R). Setiap replika menyimpan dengan jeda acak 0–30 ms.

1. Dengan R = 1 dan W = 1, klien menulis `v2` lalu langsung membaca. Berapa persen baca yang masih mendapat `v1`?
2. Dengan R = 2 dan W = 2?
3. n4 dan n5 mati. Dengan W = 2, berapa persen tulisan berhasil? Bagaimana kalau tulisan boleh "dititipkan" ke node lain?
4. Dua klien menambah barang berbeda ke keranjang yang sama, dari versi yang sama, lewat node yang berbeda. Apa yang dilihat klien ketiga?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **±60%** di lab (58,5–68,5% dari 200 kunci). Satu replika sudah mengonfirmasi, tetapi baca bisa jatuh ke replika yang belum menyimpan.
2. **0%.** R + W = 4 > N = 3, sehingga setidaknya satu replika yang dibaca pasti ikut menerima tulisan.
3. **Kuorum ketat: 85/100**, karena 15 kunci punya dua replika di n4 dan n5. **Sloppy quorum + hinted handoff: 100/100.** Tulisan dititipkan ke node sehat lain dengan catatan "untuk n4", lalu diteruskan saat n4 hidup lagi (lab: 100/100 kunci lengkap 3 replika 2 detik setelah n4, n5 hidup). Baca tetap gagal untuk 15 kunci itu, karena baca hanya bertanya ke replika aslinya.
4. **Dua versi (sibling):** `[buku+kopi buku+pena]`. Vector clock menunjukkan keduanya bersamaan. Aplikasi menggabung (`buku+kopi+pena`) dan menulis dengan konteks gabungan; setelah itu hanya satu versi tersisa.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Toko yang Tidak Boleh Menolak Pesanan

Kalau keranjang belanja tidak bisa disimpan karena satu server mati, pembeli pergi. Bagi toko, keranjang yang kadang memunculkan barang yang sudah dihapus lebih baik daripada keranjang yang menolak barang baru. Dynamo dirancang untuk kebutuhan itu: penyimpanan yang "selalu bisa ditulis", yang menerima tulisan di sisi mana pun dari partisi dan menyelesaikan konflik saat dibaca.

> **Dynamo-style KV store** adalah penyimpanan kunci-nilai **leaderless**: tidak ada leader; setiap node bisa menerima baca dan tulis untuk kunci mana pun dan meneruskannya ke replika. Konsistensi diatur per request lewat R dan W.

### 3.2 Letak Data: Cincin dan Daftar Preferensi

- Node dan kunci dipetakan ke cincin hash dengan consistent hashing dan virtual node (I03). Lab memakai 16 virtual node per node.
- Untuk setiap kunci, **daftar preferensi** adalah N node berbeda pertama searah jarum jam dari posisi kunci. Lab: N = 3, misalnya kunci `uji` → `[n3 n2 n5]`.
- Node yang menerima request menjadi **koordinator**: ia meneruskan ke N replika dan menunggu R atau W jawaban.

### 3.3 Kuorum: R + W > N

| Konfigurasi (N = 3) | Jaminan | Pemakaian |
|---|---|---|
| W = 3, R = 1 | Baca cepat; tulis gagal kalau satu replika mati | Banyak baca, tulis jarang |
| W = 1, R = 3 | Tulis cepat; baca gagal kalau satu replika mati | Jarang dipakai |
| W = 2, R = 2 | Seimbang; tahan satu replika mati | Bawaan umum (QUORUM di Cassandra) |
| W = 1, R = 1 | Paling cepat dan tersedia; baca bisa basi | Data yang boleh basi (metrik, cache) |

Kalau R + W > N, kumpulan replika yang ditulis dan yang dibaca pasti beririsan, sehingga baca melihat tulisan terakhir yang sudah dikonfirmasi. Ini **bukan** linearizability penuh: tulisan bersamaan, sloppy quorum, dan jam yang melenceng masih bisa menghasilkan anomali. *[Medium confidence untuk rincian anomali; Kleppmann (DDIA) membahas batas-batas kuorum ini.]*

Cassandra menyebut tingkat konsistensinya sebagai versi dari mekanisme `R + W > N` Dynamo: ONE (satu replika harus menjawab), QUORUM (mayoritas n/2 + 1), ALL (semua replika).

### 3.4 Node Mati: Sloppy Quorum dan Hinted Handoff

**Kuorum ketat:** hanya replika di daftar preferensi yang dihitung. Kalau dua dari tiga mati, W = 2 tidak bisa dipenuhi.

**Sloppy quorum:** kalau replika di daftar preferensi tidak bisa dihubungi, koordinator menulis ke node sehat berikutnya di cincin, beserta **hint** "data ini milik n4". Node penitip menyimpan hint terpisah dan mencoba mengirimkannya ke n4 secara berkala (**hinted handoff**). Ketersediaan tulis naik, tetapi jaminan R + W > N tidak berlaku lagi selama data ada di node penitip.

### 3.5 Konflik: Vector Clock dan Sibling

Karena dua sisi partisi sama-sama boleh menulis, konflik tidak terhindarkan. Setiap versi membawa vector clock (A02):
- Versi baru yang dibuat dari konteks versi lama **menggantikannya**.
- Dua versi yang tidak saling mendahului disimpan berdampingan sebagai **sibling**. Saat dibaca, klien menerima semua sibling dan konteks gabungannya, menggabung nilainya, lalu menulis dengan konteks itu.

Cassandra memilih jalan lain: last-write-wins dengan cap waktu (A02), lebih sederhana dan tanpa sibling, dengan risiko tulisan hilang.

### 3.6 Replika yang Tertinggal: Read Repair dan Anti-Entropy

- **Read repair:** setelah baca, koordinator membandingkan jawaban semua replika dan mengirim versi terbaru ke yang tertinggal. Hanya memperbaiki kunci yang **dibaca**.
- **Anti-entropy dengan Merkle tree:** setiap replika menghitung pohon hash atas rentang kuncinya. Dua replika membandingkan akar pohon; kalau berbeda, turun ke cabang yang berbeda saja, sehingga perbedaan ditemukan tanpa mengirim semua data. Memperbaiki kunci yang **tidak pernah** dibaca.

```mermaid
flowchart TB
    A["akar: hash(H12, H34)"] --> B["H12: hash(H1, H2)"]
    A --> C["H34: hash(H3, H4)"]
    B --> D["H1: kunci a–f"]
    B --> E["H2: kunci g–m"]
    C --> F["H3: kunci n–s"]
    C --> G["H4: kunci t–z ← berbeda"]
```

### 3.7 CRDT: Konflik yang Tergabung Sendiri

**CRDT** (*Conflict-free Replicated Data Type*) adalah struktur data yang penggabungannya selalu bisa dilakukan otomatis dan hasilnya sama di semua replika, apa pun urutan pesannya. Contoh:
- **G-Counter:** setiap node punya penghitung sendiri; nilai = jumlah semua; gabung = ambil maksimum per node. Cocok untuk jumlah "suka".
- **OR-Set:** setiap penambahan diberi tanda unik, dan penghapusan hanya menghapus tanda yang sudah terlihat. Cocok untuk keranjang: barang yang ditambah bersamaan dengan penghapusan tidak hilang.

Riak dan Redis Enterprise (Active-Active) menyediakan tipe data CRDT. *[Medium confidence; periksa dokumentasi versi yang dipakai.]*

### 3.8 Kapan Dipakai, Kapan Tidak

**Cocok:** data yang harus selalu bisa ditulis dan konfliknya bisa digabung atau boleh last-write-wins: keranjang, sesi, preferensi, data perangkat IoT, riwayat aktivitas.
**Tidak cocok:** saldo, stok yang tidak boleh minus, keunikan (username), atau apa pun yang butuh "hanya satu yang menang" pada saat itu juga. Pakai konsensus (A03) atau database dengan transaksi.

## 4. 🏭 Contoh Penerapan Nyata

**Amazon Dynamo (SOSP 2007).** Makalah "Dynamo: Amazon's Highly Available Key-Value Store" oleh Giuseppe DeCandia, Deniz Hastorun, Madan Jampani, Gunavardhan Kakulapati, Avinash Lakshman, Alex Pilchin, Swami Sivasubramanian, Peter Vosshall, dan Werner Vogels dipresentasikan di SOSP ke-21, Oktober 2007. Contoh kebutuhannya: pelanggan harus tetap bisa melihat dan menambah barang ke keranjang bahkan saat disk gagal. Dynamo menargetkan penyimpanan yang "always writeable". Tabel teknik dalam makalah itu memetakan: partisi dengan consistent hashing, kegagalan sementara dengan sloppy quorum dan hinted handoff, versi dengan vector clock yang direkonsiliasi saat baca, dan pemulihan dari kegagalan permanen dengan anti-entropy memakai Merkle tree.
Sumber: ["Amazon's Dynamo"](https://www.allthingsdistributed.com/2007/10/amazons_dynamo.html), Werner Vogels, All Things Distributed, 2 Oktober 2007 (berisi makalah lengkap).

**Cassandra.** Dokumentasi arsitekturnya menyebut tingkat konsistensi per operasi (ONE, QUORUM, ALL) sebagai versi dari `R + W > N` Dynamo; hinted handoff di jalur tulis dan read repair di jalur baca sebagai teknik best-effort; dan anti-entropy repair dengan Merkle tree. Bedanya dengan Dynamo: Cassandra memakai last-write-wins, bukan vector clock.
Sumber: [Apache Cassandra: Dynamo](https://cassandra.apache.org/doc/latest/cassandra/architecture/dynamo.html).

**Dynamo ≠ DynamoDB.** DynamoDB, layanan terkelola yang diluncurkan 2012, dijelaskan dalam makalah "Amazon DynamoDB: A Scalable, Predictably Performant, and Fully Managed NoSQL Database Service" (USENIX ATC 2022). Desainnya berbeda dari Dynamo 2007. *[Medium confidence bahwa DynamoDB memakai replikasi berbasis leader (Multi-Paxos) per partisi; abstrak yang dibaca penulis tidak menyebutkannya, isi makalah perlu diperiksa.]* Sumber: [USENIX ATC '22](https://www.usenix.org/conference/atc22/presentation/elhemali).

☁️ **Di cloud:** Amazon Keyspaces (kompatibel Cassandra), Azure Cosmos DB (dengan tingkat konsistensi yang bisa dipilih), DataStax Astra. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Pilih R dan W per jenis data**, bukan satu untuk semua. Riwayat tontonan boleh R = W = 1; profil pengguna mungkin R = W = 2.
- **Kuorum di satu region, bukan lintas benua**, kalau latency penting (A08). Cassandra punya LOCAL_QUORUM untuk ini.
- **Rancang penggabungan sejak awal.** Kalau tidak tahu cara menggabung dua versi, berarti data itu tidak cocok untuk penyimpanan leaderless.
- **Jalankan repair berkala.** Read repair saja tidak cukup untuk data yang jarang dibaca; tombstone yang tidak tersebar sebelum kedaluwarsa bisa membangkitkan data yang sudah dihapus.
- **Pantau hint yang menumpuk.** Banyak hint berarti ada node yang lama mati; hint juga punya batas umur.
- 🔐 **Kotak Keamanan:** di desain leaderless, setiap node menerima tulisan dari node lain, jadi lalu lintas internal harus diautentikasi dan dienkripsi (mTLS, A11); node jahat bisa menyebarkan data palsu lewat read repair dan hinted handoff. Endpoint `/mati`, `/reset`, dan `/internal/*` di lab tidak diautentikasi dan tidak diterbitkan ke mesin; jangan menirunya di produksi.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Eventual consistency berarti datanya sering salah" | Dengan R + W > N, baca setelah tulis yang dikonfirmasi tidak basi (lab: 0%); yang dikorbankan adalah ketersediaan |
| "R = W = 1 cukup karena replikasi cepat" | Lab: ±60% baca basi dengan jeda replika 0–30 ms |
| "Sloppy quorum menjaga jaminan kuorum" | Menaikkan ketersediaan tulis, tetapi baca dari replika asli bisa tidak melihat data yang dititipkan |
| "Read repair memperbaiki semua replika" | Hanya kunci yang dibaca; perlu anti-entropy |
| "DynamoDB adalah Dynamo" | Desainnya berbeda; jangan menyamakan perilaku konsistensinya |

## 7. 🛠️ Hands-on (Go + Docker)

**Skenario:** lima node KV gaya Dynamo, N = 3, semua dengan kode yang sama. Setiap request memilih `w` dan `r`; `sloppy=1` mengaktifkan hinted handoff; `rr=1` mengaktifkan read repair. `JITTER_MS` membuat setiap replika menunda penyimpanan secara acak agar replika tidak selalu sinkron.
**Prasyarat:** Docker Desktop. Go tidak perlu dipasang. Lab memakai kurang dari 200 MB RAM dan tidak menerbitkan port ke mesin.
**Struktur:** [lab/](lab/) berisi `cmd/kv/main.go` (node: cincin, koordinator, kuorum, sibling, hint, read repair), `cmd/alat/main.go` (eksperimen), `Dockerfile`, dan `docker-compose.yml`.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke      # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Isi kolom "baca nilai lama" untuk enam konfigurasi R/W di tabel Langkah 3, lalu tebak hasil `gagal` dan `konflik`.

### Langkah 3: Amati
```bash
docker compose run --rm --no-deps alat kuorum
docker compose run --rm --no-deps alat gagal
docker compose run --rm --no-deps alat konflik
```
`kuorum`: untuk setiap kunci, tulis `v1` dengan W = 3, tulis `v2` dari koordinator lain dengan konteks `v1` dan W pilihan, lalu langsung baca dari koordinator ketiga dengan R pilihan.

| R | W | R + W > N? | Baca nilai lama | Median tulis | Median baca |
|---|---|---|---|---|---|
| 1 | 1 | | | | |
| 1 | 2 | | | | |
| 2 | 1 | | | | |
| 2 | 2 | | | | |
| 1 | 3 | | | | |
| 3 | 1 | | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

Dua kali percobaan (200 kunci per konfigurasi, `JITTER_MS=30`):

| R | W | R + W > N? | Baca nilai lama | Median tulis | Median baca |
|---|---|---|---|---|---|
| 1 | 1 | tidak | 58,5–68,5% | ±7 ms | ±0,4 ms |
| 1 | 2 | tidak | 29,0–35,5% | ±16 ms | ±0,4 ms |
| 2 | 1 | tidak | 29,0–31,5% | ±7 ms | ±0,5 ms |
| 2 | 2 | ya | 0% | ±15 ms | ±0,5 ms |
| 1 | 3 | ya | 0% | ±25 ms | ±0,4 ms |
| 3 | 1 | ya | 0% | ±7 ms | ±0,7 ms |

`gagal` (n4 dan n5 mati; 15 dari 100 kunci punya dua replika di n4 + n5):
```
kuorum ketat                     tulis berhasil  85/100, baca berhasil  85/100
sloppy quorum + hinted handoff   tulis berhasil 100/100, baca berhasil  85/100
n4, n5 hidup lagi; 2 detik kemudian kunci sloppy dengan 3 replika lengkap: 100/100 (hint terkirim)
```

`konflik`:
```
dua klien menambah barang berbeda dari versi yang sama → baca R=3: [buku+kopi buku+pena]
klien menggabung dan menulis dengan konteks gabungan → baca R=3: [buku+kopi+pena]
```

Pengamatan:
- Median tulis naik seiring W karena koordinator menunggu replika yang lebih lambat (jitter 0–30 ms): W = 1 ±7 ms, W = 2 ±15 ms, W = 3 ±25 ms. Baca di lab tidak memakai jitter, jadi R hampir tidak memengaruhi latency baca.
- Sloppy quorum menyelamatkan 15 tulisan, tetapi tidak 15 baca: baca hanya ke replika asli. Itu harga dari menaikkan ketersediaan tulis.
- Sebelum perbaikan kode, penulis menemukan bug di alat uji: konteks tidak terbawa saat menulis dari koordinator lain, sehingga `buku` lama ikut muncul sebagai sibling. Tanpa konteks, setiap tulisan dianggap bersamaan.

</details>

### 🔬 Langkah 4: Read Repair
```bash
docker compose run --rm --no-deps alat perbaikan
```
n2 dimatikan, kunci-kunci yang replikanya termasuk n2 ditulis dengan W = 2, lalu n2 dihidupkan lagi tanpa hinted handoff. Berapa kunci yang punya 3 replika lengkap sebelum dan sesudah satu kali baca?

<details><summary>Hasil uji penulis</summary>

```
tanpa read repair    129 kunci milik n2 (ditulis saat n2 mati): lengkap 3 replika sebelum baca 0, sesudah satu kali baca 0
dengan read repair   129 kunci milik n2 (ditulis saat n2 mati): lengkap 3 replika sebelum baca 0, sesudah satu kali baca 129
```
Tanpa hinted handoff dan tanpa read repair, n2 tidak pernah mendapatkan data yang terlewat. Read repair memperbaiki semuanya karena di eksperimen ini setiap kunci dibaca sekali; kunci yang tidak pernah dibaca akan tetap tertinggal.

</details>

### Langkah 5: 🔥 Rusakkan Sistemnya
Setelah mengubah kode atau variabel, jalankan `docker compose up -d --build --wait` dan `docker compose build alat` lagi.
1. **Replika lebih lambat.** `JITTER_MS=200 docker compose up -d --wait`, lalu ulangi `kuorum`. Bagaimana persentase baca basi dan latency tulis berubah?
2. **Kuorum yang tidak beririsan.** Di `cmd/kv/main.go`, ubah `get` agar membaca dari node **berikutnya** setelah daftar preferensi (`urutanNode(kunci)[N:]`). Apa yang terjadi pada R = W = 2?
3. 🔬 **Tanpa vector clock.** Ganti `gabung` dengan "versi terakhir yang tiba menang". Ulangi `konflik`. Barang mana yang hilang?

### Langkah 6: Refleksi
- Mengapa R = 3, W = 1 tidak pernah basi di lab, padahal tulisannya hanya menunggu satu replika?
- Kapan kamu memilih sloppy quorum, dan data apa yang tidak boleh memakainya?
- Mengapa sistem leaderless butuh read repair **dan** anti-entropy?

### Langkah 7: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra (🔬):** (1) Tambahkan anti-entropy: setiap 5 detik, setiap node membangun Merkle tree sederhana (hash per 16 ember kunci, lalu hash akar) untuk kunci yang ia replika bersama setiap peer, membandingkan akar, dan bertukar hanya ember yang berbeda. Ukur berapa kunci dikirim dibanding mengirim semua. (2) Ganti nilai keranjang dengan OR-Set CRDT sehingga `konflik` tidak lagi butuh penggabungan oleh klien.

## 8. 🧠 Cara Mengingat

- **Analogi:** toko yang tidak boleh menolak pesanan; titipan ke tetangga saat pemilik rumah pergi (hinted handoff); membandingkan daftar isi buku sebelum membandingkan setiap halaman (Merkle tree).
- **Mnemonik:** **RWN** → **R** + **W** > **N** agar baca melihat tulisan.
- **Gambar mental:** cincin dengan daftar preferensi 3 node, dan pohon Merkle di 3.6.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Kapan baca pasti melihat tulisan terakhir yang dikonfirmasi? | R + W > N (dengan kuorum ketat) |
| Apa itu daftar preferensi? | N node berbeda pertama searah jarum jam dari posisi kunci di cincin |
| Apa itu sloppy quorum? | Menghitung node sehat di luar daftar preferensi saat replika asli mati |
| Fungsi hinted handoff? | Node penitip meneruskan data ke replika asli saat ia hidup lagi |
| Read repair vs anti-entropy? | Memperbaiki kunci yang dibaca vs membandingkan semua data di latar belakang |
| Fungsi Merkle tree? | Menemukan perbedaan antar-replika tanpa mengirim semua data |
| Apa itu CRDT? | Struktur data yang penggabungannya otomatis dan hasilnya sama di semua replika |

## 9. ✅ Key Takeaways

1. Dynamo memilih ketersediaan: setiap node bisa menerima tulisan, konflik diselesaikan belakangan.
2. R + W > N membuat baca melihat tulisan yang dikonfirmasi; R dan W bisa dipilih per request.
3. Sloppy quorum dan hinted handoff menaikkan ketersediaan tulis dengan melonggarkan jaminan kuorum.
4. Vector clock mendeteksi konflik; aplikasi atau CRDT menggabungnya.
5. Replika yang tertinggal butuh read repair untuk data panas dan anti-entropy (Merkle tree) untuk sisanya.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. N = 5. Kombinasi R/W mana yang menjamin baca melihat tulisan terakhir?
   a) R=2, W=2 · b) R=3, W=3 · c) R=1, W=4 · d) R=2, W=3
2. Dengan N = 3, W = 3, satu replika mati. Tulisan…
   a) Berhasil · b) Gagal (kecuali sloppy quorum) · c) Ditunda selamanya · d) Menjadi sibling
3. Dua klien menulis kunci yang sama secara bersamaan di store gaya Dynamo dengan vector clock. Hasilnya?
   a) Yang kedua menang · b) Dua sibling · c) Galat · d) Yang pertama menang
4. Data yang jarang dibaca tertinggal di satu replika. Mekanisme yang memperbaikinya?
   a) Read repair · b) Anti-entropy dengan Merkle tree · c) Hinted handoff · d) Kuorum
5. Data mana yang **tidak** cocok untuk penyimpanan leaderless dengan sibling?
   a) Keranjang · b) Riwayat tontonan · c) Saldo rekening yang tidak boleh minus · d) Preferensi tema

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Untuk N = 3 dan lima node, gambar cincin dengan 2 virtual node per node, tentukan daftar preferensi tiga kunci, lalu tunjukkan ke mana tulisan dititipkan kalau satu replika mati |
| ⭐⭐ Coding / Lab | Kerjakan "Rusakkan Sistemnya" nomor 1 dan 2. 🔬 Kerjakan tantangan ekstra anti-entropy |
| ⭐⭐⭐ Desain | Rancang penyimpanan keranjang untuk toko dengan 3 region (A08). Tentukan N per region, tingkat konsistensi baca/tulis, cara menggabung sibling (atau CRDT), dan apa yang terjadi saat satu region terputus 10 menit |

**Debat A vs B:** *Pilihan A:* keranjang di store gaya Dynamo dengan W = 1, R = 1, dan OR-Set CRDT. *Pilihan B:* keranjang di PostgreSQL primary dengan replika. Untuk toko dengan 50 juta pengguna di 3 region, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b (3 + 3 = 6 > 5; pilihan lain ≤ 5) · 2-b · 3-b · 4-b · 5-c.

**Debat A vs B (analisis ringkas):** A menulis di region terdekat dan tetap bisa menerima tulisan saat region lain terputus, dengan CRDT yang menggabung otomatis; risikonya kompleksitas operasional dan barang yang muncul lagi dalam kasus tertentu. B lebih sederhana dan konsisten, tetapi tulisan dari region jauh menempuh latency lintas region ke primary dan berhenti saat primary tidak terjangkau. Untuk keranjang dengan 3 region, A atau database multi-region terkelola masuk akal; untuk checkout dan pembayaran, tetap pakai transaksi konsisten (A04).

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Daftar preferensi dan kuorum dijelaskan | |
| R + W > N dan batasnya | |
| Sloppy quorum dan hinted handoff | |
| Sibling, read repair, anti-entropy | |
| Memilih data yang cocok untuk leaderless | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Rancang distributed key-value store | Partisi (consistent hashing), replikasi N, kuorum R/W, versi, kegagalan, repair | Satu server Redis |
| 2 | Jelaskan R + W > N | Irisan replika tulis dan baca; contoh angka; batasnya | Hafalan tanpa alasan |
| 3 | Bagaimana menangani node yang mati sementara? | Sloppy quorum, hinted handoff, read repair, anti-entropy | "Tunggu sampai hidup" |
| 4 | Bagaimana menyelesaikan konflik? | Vector clock + sibling, LWW, CRDT; pilih sesuai data | Selalu LWW tanpa menyebut risikonya |

**Pertanyaan lanjutan ("bagaimana kalau…"):** satu kunci sangat panas? Node ditambah (rebalancing)? Penghapusan dan tombstone yang belum tersebar?

## 12. 🔗 Lanjut Belajar

Bab berikutnya, **A07: Stream Processing & Data Pipeline**, beralih dari menyimpan data ke memproses aliran event secara terus-menerus: windowing, waktu event vs waktu proses (A02), dan exactly-once.

- Bacaan primer: [makalah Dynamo](https://www.allthingsdistributed.com/2007/10/amazons_dynamo.html) (SOSP 2007); [Apache Cassandra: Dynamo](https://cassandra.apache.org/doc/latest/cassandra/architecture/dynamo.html); [makalah DynamoDB](https://www.usenix.org/conference/atc22/presentation/elhemali) (USENIX ATC 2022).
- Buku: Martin Kleppmann, *Designing Data-Intensive Applications*, bagian "Leaderless Replication". *[High confidence untuk topik; nomor bab perlu dicek di edisimu.]*
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian key-value store, NoSQL, dan konsistensi
  → *system-design* (karanpratapsingh): bagian "Consistent Hashing", "Database Replication", dan "CAP Theorem"
  → *system-design-101* (ByteByteGo): panduan tentang desain key-value store *[perlu verifikasi]*
  Bab ini menambahkan pengukuran baca basi per konfigurasi R/W, hinted handoff, dan read repair yang bisa diulang. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (toko yang tidak boleh menolak pesanan, titipan ke tetangga). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Dynamo 2007, dokumentasi Cassandra, DynamoDB 2022). (BL-06)
- [x] Jalur Ringan dan Jalur Dalam. (BL-22)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Kotak Keamanan: lalu lintas antar-node, endpoint internal. (BL-09)
- [x] Lab Go (BL-01) dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
