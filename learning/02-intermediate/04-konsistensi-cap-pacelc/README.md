# I04 — Konsistensi, CAP & PACELC

> **Level:** Intermediate · **Estimasi:** ±5 jam · **Prasyarat:** [B05](../../01-basic/05-database-relasional-indexing/README.md), [I01](../01-replikasi-database/README.md)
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

"Konsisten" punya beberapa arti yang sering tertukar. Di I01, kita melihat replika yang tertinggal dari primary: itu konsistensi **antar-salinan**. Di B05, ACID punya huruf C yang berarti data mematuhi aturan. Dan di dalam satu database pun, dua transaksi yang berjalan bersamaan bisa saling mengacaukan: itu urusan **isolation**. Bab ini merapikan ketiganya, lalu membahas tradeoff yang sering disebut dengan nama CAP, dan versi yang lebih berguna sehari-hari: PACELC.

Setelah bab ini, kita bisa:
1. **Membedakan** model konsistensi: strong (linearizable), read-your-writes, eventual.
2. **Menjelaskan** CAP dengan benar (pilihan C atau A **saat ada partisi**), dan PACELC (latency vs konsistensi **saat normal**).
3. **Membedakan** "C" di CAP dari "C" di ACID, serta ACID dari BASE.
4. **Menunjukkan** anomali isolation (non-repeatable read, lost update, write skew) dan memilih isolation level atau teknik penguncian yang mencegahnya.
5. **Memilih** tingkat konsistensi per jenis data: stok dan saldo vs jumlah "suka" dan rekomendasi.

## 2. 🤔 Pemanasan: Tebak Dulu

Flash sale: stok sebuah barang tinggal **10**. Sebanyak **50 pembeli** menekan "beli" di detik yang sama. Kode checkout melakukan: baca stok, kalau stok > 0 kurangi satu dan simpan.

Tulis jawabanmu sebelum lanjut:
1. Berapa barang yang terjual? Berapa stok yang tersisa di database?
2. Database memakai transaksi ACID. Bukankah itu sudah mencegah masalah?
3. Tim mengusulkan "buat semuanya SERIALIZABLE saja". Apa harganya?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. Di lab: **50 terjual dari stok 10**, dan stok yang tersisa di database **9**. Semua pembeli membaca stok 10 bersamaan, semuanya menyimpan "9". Setiap penulisan menimpa penulisan sebelumnya (*lost update*).
2. **Tidak dengan isolation default.** PostgreSQL memakai READ COMMITTED secara default, yang tidak mencegah pola baca-lalu-tulis seperti ini. Transaksi menjamin setiap checkout utuh, bukan bahwa checkout-checkout itu tidak saling menimpa (bagian 3.2).
3. Benar, tetapi database akan **menolak** banyak transaksi yang bentrok, dan aplikasi harus mencoba ulang. Di lab: 229 percobaan ulang untuk 50 pembeli. Satu perintah `UPDATE ... SET stok = stok - 1 WHERE stok > 0` menyelesaikan masalah yang sama tanpa satu pun coba ulang.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Tiga Arti "Konsisten"

Bayangkan papan pengumuman jadwal ujian di tiga gedung kampus. **Konsistensi antar-salinan:** apakah ketiga papan menampilkan jadwal yang sama, dan seberapa cepat perubahan di satu papan muncul di papan lain? **Konsistensi aturan:** apakah jadwalnya masuk akal, misalnya tidak ada dua ujian di ruang yang sama pada jam yang sama? **Isolation:** kalau dua petugas mengubah papan yang sama bersamaan, apakah perubahan salah satunya hilang?

Ketiganya disebut "konsistensi" dalam percakapan sehari-hari, tetapi masalah dan solusinya berbeda.

### 3.2 Konsep Inti

#### Model Konsistensi Antar-Salinan

| Model | Janji | Contoh |
|---|---|---|
| **Strong / linearizable** | Setiap bacaan melihat tulisan terbaru yang sudah selesai, seolah-olah hanya ada satu salinan | Membaca dari primary (I01); sistem konsensus (A03) |
| **Read-your-writes** | Kamu selalu melihat tulisanmu sendiri; orang lain mungkin belum | Baca dari primary setelah menulis (I01) |
| **Causal** | Kejadian yang saling bergantung terlihat dalam urutan yang benar (balasan tidak muncul sebelum pesan aslinya) | Fitur komentar; dibahas di A02 |
| **Eventual** | Kalau tulisan berhenti, semua salinan **akhirnya** sama; tanpa janji kapan | Replika asinkron, DNS (B02), cache dengan TTL (B07) |
| **Weak** | Tidak ada janji bahwa bacaan melihat tulisan tertentu | Cache best-effort, statistik kasar |

Makin kuat modelnya, makin banyak koordinasi yang dibutuhkan, sehingga makin lambat dan makin rentan saat jaringan bermasalah.

#### CAP: Pilihan Saat Jaringan Terbelah

Teorema CAP menyatakan bahwa ketika terjadi **partisi jaringan** (sebagian node tidak bisa berkomunikasi dengan sebagian lain), sistem yang datanya tersalin harus memilih:
- **C (consistency, dalam arti linearizable):** menolak sebagian request agar tidak ada yang melihat atau menulis data yang bertentangan, **atau**
- **A (availability):** tetap menjawab semua request di kedua sisi, dengan risiko jawaban yang basi atau tulisan yang bertentangan.

Tiga kesalahpahaman yang paling umum:
1. **"Pilih dua dari tiga."** Partisi bukan pilihan; jaringan pasti kadang gagal. Pilihannya hanya C atau A **saat** partisi terjadi.
2. **"Sistem X adalah CP atau AP."** Kebanyakan database tidak memenuhi definisi formal salah satunya dalam konfigurasi default, dan perilakunya bergantung pengaturan per query. Martin Kleppmann menulis permintaan terbuka agar orang berhenti memberi label seperti itu (bagian 4).
3. **"C di CAP sama dengan C di ACID."** C di CAP berarti linearizability (semua salinan seolah satu). C di ACID berarti data mematuhi aturan (constraint). Dua hal yang sama sekali berbeda.

#### PACELC: Pilihan Sehari-hari

Partisi jarang terjadi. Pilihan yang dihadapi **setiap saat** adalah antara latency dan konsistensi. PACELC merangkum keduanya:

```
Jika ada Partisi (P):  pilih Availability (A) atau Consistency (C)
Else (E), saat normal: pilih Latency (L) atau Consistency (C)
```

Replikasi asinkron di I01 adalah pilihan **EL**: tulis cepat, replika tertinggal. Replikasi sinkron adalah **EC**: konsisten, tetapi setiap tulis membayar RTT ke replika. Untuk replika di benua lain (RTT ±150 ms, B02), pilihan ini menentukan pengalaman pengguna jauh lebih sering daripada partisi.

| Contoh perilaku | Saat partisi | Saat normal |
|---|---|---|
| Primary + replika asinkron, baca dari replika | PA (replika tetap menjawab, mungkin basi) | EL |
| Primary + replika sinkron | PC (tulis berhenti) | EC |
| Dynamo-style dengan quorum kecil (A06) | PA | EL |
| Sistem konsensus (etcd, A03) | PC (sisi minoritas menolak) | EC |

#### ACID vs BASE

| ACID (B05) | BASE |
|---|---|
| **A**tomicity, **C**onsistency (aturan), **I**solation, **D**urability | **B**asically **A**vailable, **S**oft state, **E**ventual consistency |
| Utamakan kebenaran setiap transaksi | Utamakan ketersediaan dan skala; data menjadi benar seiring waktu |
| Database relasional, sistem konsensus | Banyak database NoSQL terdistribusi (B06), cache, sistem berbasis event (I05) |

Keduanya bukan agama. Satu sistem biasanya memakai keduanya: pesanan dan saldo dengan ACID, jumlah "suka" dan rekomendasi dengan BASE.

#### Isolation di Dalam Satu Database

Bahkan dengan satu server, transaksi yang berjalan bersamaan bisa menghasilkan anomali:

| Anomali | Yang terjadi | Contoh di lab |
|---|---|---|
| **Dirty read** | Membaca data yang belum di-COMMIT (dan mungkin dibatalkan) | PostgreSQL tidak pernah mengizinkannya, bahkan di READ UNCOMMITTED |
| **Non-repeatable read** | Membaca baris yang sama dua kali dalam satu transaksi, hasilnya berbeda | READ COMMITTED: 100.000 lalu 70.000 |
| **Lost update** | Dua transaksi baca-ubah-tulis; tulisan salah satunya hilang | Stok 10, terjual 50, sisa 9 |
| **Write skew** | Dua transaksi membaca kondisi yang sama, lalu masing-masing mengubah baris **berbeda**; hasil gabungannya melanggar aturan | Dua dokter jaga sama-sama pulang |

| Level (PostgreSQL) | Dirty read | Non-repeatable read | Lost update (baca-ubah-tulis) | Write skew |
|---|---|---|---|---|
| READ UNCOMMITTED (= READ COMMITTED di PostgreSQL) | Tidak | Bisa | Bisa | Bisa |
| READ COMMITTED (default) | Tidak | Bisa | Bisa | Bisa |
| REPEATABLE READ (*snapshot isolation*) | Tidak | Tidak | Terdeteksi (salah satu ditolak) | **Bisa** |
| SERIALIZABLE | Tidak | Tidak | Tidak | Tidak (salah satu ditolak) |

Tabel ini khusus PostgreSQL; database lain memberi nama yang sama untuk perilaku yang berbeda. Selalu periksa dokumentasi database yang kamu pakai.

Cara mencegah lost update tanpa SERIALIZABLE:
1. **Operasi atomik:** `UPDATE barang SET stok = stok - 1 WHERE id = 1 AND stok > 0`. Database yang membaca dan menulis dalam satu langkah.
2. **Kunci baris:** `SELECT ... FOR UPDATE` lalu `UPDATE`. Transaksi lain menunggu.
3. **Optimistic concurrency:** simpan nomor versi, lalu `UPDATE ... WHERE versi = 7`. Kalau baris yang berubah 0, ada orang lain yang lebih dulu; baca ulang dan coba lagi.

### 3.3 Variasi dan Tradeoff

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **READ COMMITTED + operasi atomik / FOR UPDATE di titik kritis** | Cepat; masalah diselesaikan di tempat yang tepat | Pengembang harus tahu di mana titik kritisnya | Default untuk kebanyakan aplikasi |
| **SERIALIZABLE untuk semua** | Paling aman: database mencegah semua anomali | Banyak transaksi ditolak saat ramai; aplikasi wajib coba ulang | Logika rumit yang sulit dianalisis satu per satu |
| **Eventual consistency** | Cepat, tersedia saat partisi | Pengguna bisa melihat data basi atau bertentangan; aplikasi harus menangani konflik | Hitungan suka, feed, rekomendasi |
| **Strong consistency lintas lokasi** | Semua orang melihat hal yang sama | Setiap tulis membayar RTT antar-lokasi; tidak tersedia saat partisi | Saldo, kepemilikan kursi, kunci terdistribusi |

### 3.4 Angka yang Perlu Diingat

*Hasil satu mesin lab: 50 pembeli serentak, stok 10.*

| Strategi | Terjual | Sisa stok | Coba ulang | Waktu |
|---|---|---|---|---|
| Naif (baca-ubah-tulis, READ COMMITTED) | 50 | 9 | 0 | ±395 ms |
| Operasi atomik | 10 | 0 | 0 | ±360 ms |
| SELECT FOR UPDATE | 10 | 0 | 0 | ±585 ms |
| SERIALIZABLE + coba ulang | 10 | 0 | 229 | ±553 ms |

> 🔎 **Naik Level (opsional):** REPEATABLE READ di PostgreSQL disebut *snapshot isolation*: setiap transaksi melihat potret database saat ia mulai. Ia mencegah non-repeatable read dan mendeteksi dua transaksi yang mengubah **baris yang sama**, tetapi tidak mendeteksi write skew karena barisnya berbeda. SERIALIZABLE di PostgreSQL memakai *Serializable Snapshot Isolation* yang melacak ketergantungan baca-tulis. Cari makalah "Serializable Snapshot Isolation in PostgreSQL" (Ports & Grittner, VLDB 2012) dan pikirkan: mengapa pendekatan ini tidak perlu mengunci baris yang dibaca?

## 4. 🏭 Contoh Penerapan Nyata

**Daniel Abadi dan PACELC (2012).** Abadi berargumen bahwa pengaruh CAP terhadap desain database terdistribusi lebih kecil dari yang sering dianggap, dan bahwa tradeoff antara **latency dan konsistensi** saat sistem berjalan normal justru lebih menentukan desain banyak database terkenal. Dari situ ia merumuskan PACELC. Database yang sama bisa memilih ketersediaan saat partisi tetapi konsistensi saat normal, atau sebaliknya, dan label CAP saja tidak menangkapnya.
Sumber: Daniel J. Abadi, ["Consistency Tradeoffs in Modern Distributed Database System Design"](https://cs.umd.edu/~abadi/papers/abadi-pacelc.pdf), IEEE Computer, Februari 2012. Gagasannya pertama kali ditulis Abadi di blognya pada 2010.

**Martin Kleppmann: berhenti melabeli CP atau AP (2015).** Kleppmann, penulis buku *Designing Data-Intensive Applications*, menulis permintaan terbuka agar orang berhenti menyebut database sebagai "CP" atau "AP", menyertai makalahnya "A Critique of the CAP Theorem". Alasannya: definisi formal C (linearizability) dan A (setiap node yang hidup harus menjawab) begitu ketat sehingga banyak database tidak memenuhi keduanya, dan label itu menyembunyikan jaminan yang sebenarnya. Ia menyarankan memakai istilah yang lebih tepat, seperti linearizability, read-your-writes, atau causal consistency, beserta perilaku latency-nya.
Sumber: Martin Kleppmann, ["Please stop calling databases CP or AP"](https://martin.kleppmann.com/2015/05/11/please-stop-calling-databases-cp-or-ap.html), 11 Mei 2015, dan ["A Critique of the CAP Theorem"](https://arxiv.org/abs/1509.05393) (arXiv, 2015).

**Jepsen dan "serializable" PostgreSQL 12.3 (2020).** Jepsen, proyek pengujian keandalan database oleh Kyle Kingsbury, menemukan bahwa mode SERIALIZABLE di PostgreSQL 12.3 dalam kondisi tertentu masih mengizinkan anomali *G2-item* (sebuah transaksi tidak melihat sesuatu yang secara logis terjadi sebelumnya), yang seharusnya tidak mungkin di isolation serializable. Temuan ini dilaporkan ke milis pengembang PostgreSQL dan dibahas terbuka. Pelajaran untuk kita: bahkan database yang matang bisa punya bug di jaminan isolation-nya; pengujian dengan beban serentak, seperti `stok.py`, tetap perlu dilakukan. Periksa catatan rilis PostgreSQL untuk versi yang memperbaikinya.
Sumber: Kyle Kingsbury, ["Jepsen: PostgreSQL 12.3"](https://jepsen.io/analyses/postgresql-12.3), jepsen.io, 2020, dan utas milis pgsql-bugs "Potential G2-item cycles under serializable isolation" (Juni 2020).

☁️ **Di cloud:** layanan database terkelola mendokumentasikan tingkat konsistensinya secara eksplisit, misalnya DynamoDB (eventually consistent vs strongly consistent reads), Cosmos DB (lima tingkat konsistensi), dan Spanner (external consistency). Baca bagian itu sebelum memilih. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Klasifikasikan data berdasarkan kebutuhan konsistensinya**, bukan sistemnya. Stok untuk checkout dan saldo: strong. Profil sendiri: read-your-writes. Jumlah suka dan rekomendasi: eventual.
- **Cari pola baca-ubah-tulis di kode**: `SELECT` lalu hitung di aplikasi lalu `UPDATE` dengan nilai baru. Itu kandidat lost update.
- **Pakai operasi atomik di database** setiap kali bisa (`stok = stok - 1`, `INSERT ... ON CONFLICT`, constraint `CHECK (stok >= 0)`).
- **Kalau memakai SERIALIZABLE atau REPEATABLE READ, selalu siapkan coba ulang** untuk error serialisasi (SQLSTATE 40001).
- **Tegakkan aturan dengan constraint**, misalnya `CHECK (stok >= 0)`. Constraint menangkap bug konkurensi yang lolos dari logika aplikasi.
- **Ucapkan jaminan secara tepat.** Ganti "database kita konsisten" dengan "bacaan profil memakai read-your-writes, bacaan katalog eventual dengan lag di bawah 1 detik".
- 🔐 **Kotak Keamanan:** anomali konkurensi bisa dieksploitasi dengan sengaja. Penyerang mengirim puluhan request serentak untuk menukar voucher sekali pakai, menarik saldo, atau memakai kuota gratis berkali-kali (*race condition attack*). `stok.py --strategi naif` menunjukkan polanya. Lindungi semua operasi yang membatasi "hanya sekali" atau "tidak melebihi" dengan operasi atomik, kunci, atau constraint unik di database, bukan hanya dengan pengecekan di aplikasi.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "CAP: pilih dua dari tiga" | Partisi pasti terjadi; pilihannya C atau A saat partisi. Saat normal, pilihannya latency atau konsistensi (PACELC) |
| "C di CAP sama dengan C di ACID" | CAP: linearizability antar-salinan. ACID: data mematuhi aturan. Berbeda sama sekali |
| "Transaksi ACID mencegah semua masalah konkurensi" | Isolation default (READ COMMITTED) membiarkan lost update dan write skew (lab: 50 terjual dari stok 10) |
| "REPEATABLE READ sudah cukup aman" | Write skew tetap bisa terjadi (lab: kedua dokter pulang) |
| "SERIALIZABLE tidak ada biayanya" | Transaksi bentrok ditolak dan harus dicoba ulang (lab: 229 coba ulang) |
| "Eventual consistency berarti datanya salah" | Datanya benar pada akhirnya; aplikasi harus siap menampilkan data yang sedikit basi |
| "Database X adalah AP" | Perilakunya bergantung konfigurasi dan jenis query; sebut jaminan yang spesifik |

## 7. 🛠️ Hands-on (Python + PostgreSQL + Docker)

**Skenario:** anomali isolation ditunjukkan langkah demi langkah dengan dua transaksi yang saling menyela, lalu flash sale dengan 50 pembeli serentak dan empat strategi, lalu write skew dengan dua dokter jaga.
**Prasyarat:** Docker Desktop. Lab memakai kurang dari 400 MB RAM.
**Struktur:** [lab/](lab/) berisi `anomali.py` (dirty read, non-repeatable read), `stok.py` (lost update dan pencegahannya), `writeskew.py`, dan `smoke_test.py`.

> 🔐 Port database tidak diterbitkan ke host. Kalau kamu mengubah berkas `.py`, jalankan `docker compose build alat`.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Untuk setiap perintah di Langkah 3, tebak hasilnya: apakah anomalinya terjadi, berapa barang terjual, berapa coba ulang, dan apakah aturan dokter jaga terlanggar.

### Langkah 3: Amati
```bash
docker compose run --rm --no-deps alat anomali.py kotor --level read_uncommitted
docker compose run --rm --no-deps alat anomali.py ulang --level read_committed
docker compose run --rm --no-deps alat anomali.py ulang --level repeatable_read
docker compose run --rm --no-deps alat stok.py --strategi naif
docker compose run --rm --no-deps alat stok.py --strategi atomik
docker compose run --rm --no-deps alat stok.py --strategi for-update
docker compose run --rm --no-deps alat stok.py --strategi serializable
docker compose run --rm --no-deps alat writeskew.py --level repeatable_read
docker compose run --rm --no-deps alat writeskew.py --level serializable
```

| Percobaan | Hasilmu |
|---|---|
| Dirty read di READ UNCOMMITTED | |
| Non-repeatable read di READ COMMITTED / REPEATABLE READ | |
| Stok: terjual dan sisa, untuk keempat strategi | |
| Write skew di REPEATABLE READ / SERIALIZABLE | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

- **Dirty read:** tidak terjadi. T1 membaca 100.000 walaupun T2 sudah mengubahnya menjadi 0 tanpa COMMIT. PostgreSQL memperlakukan READ UNCOMMITTED seperti READ COMMITTED.
- **Non-repeatable read:** READ COMMITTED membaca 100.000 lalu 70.000. REPEATABLE READ membaca 100.000 dua kali.
- **Stok (10 barang, 50 pembeli):** naif terjual 50 dan sisa stok 9 (kelebihan jual 40); atomik 10, sisa 0; FOR UPDATE 10, sisa 0 (lebih lambat karena antre kunci); SERIALIZABLE 10, sisa 0, dengan 229 coba ulang.
- **Write skew:** REPEATABLE READ, kedua COMMIT berhasil dan 0 dokter jaga. SERIALIZABLE, T2 ditolak (`could not serialize access due to read/write dependencies among transactions`) dan 1 dokter tetap jaga.

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
1. **Naif di REPEATABLE READ.** Ubah `stok.py` agar strategi `naif` memakai `SET TRANSACTION ISOLATION LEVEL REPEATABLE READ` tanpa coba ulang (hapus `serializable` dari kondisi `if`). Apa yang terjadi? Berapa pembeli yang mendapat error?
2. **Constraint sebagai jaring pengaman.** Tambahkan `CHECK (stok >= 0)` ke tabel `barang` dan ubah strategi naif agar menulis `stok = stok_lama - 1` tanpa memeriksa `stok > 0`. Apakah constraint mencegah stok negatif? Apakah ia mencegah kelebihan jual?
3. **Serangan voucher.** Buat tabel `voucher (kode, terpakai bool)` dan tulis skrip yang menukarkan satu voucher dari 20 thread serentak dengan pola baca-ubah-tulis. Berapa kali voucher "sekali pakai" itu berhasil ditukar? Perbaiki dengan satu `UPDATE ... WHERE terpakai = false RETURNING kode`.

### Langkah 5: Refleksi
- Mengapa strategi naif menyisakan stok 9, bukan 0 atau negatif?
- Di write skew, mengapa REPEATABLE READ tidak mendeteksi masalah, padahal ia mendeteksi dua transaksi yang mengubah stok yang sama?
- Untuk toko Bu Sari, data mana yang butuh strong consistency dan mana yang cukup eventual? Bagaimana I01 (replika) memengaruhi pilihan itu?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** implementasikan strategi kelima, `optimistic`, dengan kolom `versi`: baca stok dan versi, lalu `UPDATE ... SET stok = %s, versi = versi + 1 WHERE id = 1 AND versi = %s`; kalau tidak ada baris yang berubah, baca ulang dan coba lagi. Bandingkan jumlah coba ulang dan waktunya dengan SERIALIZABLE.

## 8. 🧠 Cara Mengingat

- **Analogi:** papan jadwal ujian di tiga gedung. Antar-salinan: apakah ketiga papan sama (eventual vs strong). Aturan: jadwalnya masuk akal (C di ACID). Isolation: dua petugas yang mengubah papan bersamaan tidak saling menghapus.
- **Mnemonik PACELC:** "**Kalau Putus, pilih A atau C; kalau Enak, pilih L atau C.**"
- **Gambar mental:** tabel isolation level × anomali di 3.2, dengan dua sel "Bisa" yang paling berbahaya: lost update di READ COMMITTED dan write skew di REPEATABLE READ.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Apa arti C di CAP? | Linearizability: semua salinan berperilaku seperti satu salinan |
| Apa arti C di ACID? | Data mematuhi aturan (constraint) |
| Apa yang dipilih saat partisi menurut CAP? | Consistency atau availability |
| Apa tambahan PACELC? | Saat normal: latency atau consistency |
| Apa itu eventual consistency? | Semua salinan akhirnya sama kalau tulisan berhenti, tanpa janji kapan |
| Apa itu lost update? | Dua transaksi baca-ubah-tulis; tulisan salah satunya hilang |
| Apa itu write skew? | Dua transaksi membaca kondisi yang sama lalu mengubah baris berbeda; gabungannya melanggar aturan |
| Isolation default PostgreSQL? | READ COMMITTED |
| Tiga cara mencegah lost update tanpa SERIALIZABLE? | Operasi atomik, SELECT FOR UPDATE, optimistic concurrency dengan versi |
| Apa itu BASE? | Basically Available, Soft state, Eventual consistency |

## 9. ✅ Key Takeaways

1. "Konsistensi" punya tiga arti: antar-salinan (strong ↔ eventual), aturan (C di ACID), dan isolation antar-transaksi. Sebut yang mana.
2. CAP berbicara tentang pilihan saat partisi. PACELC menambahkan pilihan sehari-hari antara latency dan konsistensi.
3. Label "CP/AP" menyembunyikan jaminan yang sebenarnya; sebut model konsistensinya secara spesifik.
4. Isolation default (READ COMMITTED) membiarkan lost update; REPEATABLE READ membiarkan write skew.
5. Untuk titik kritis, operasi atomik dan kunci baris sering lebih murah daripada SERIALIZABLE untuk semua.
6. Pilih tingkat konsistensi per jenis data, dan jaga aturan penting dengan constraint di database.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Menurut CAP, saat jaringan antara dua pusat data terputus, sistem harus memilih antara…
   a) Latency dan throughput · b) Consistency dan availability · c) ACID dan BASE · d) Partisi dan replikasi
2. Kode: `stok = SELECT stok; if stok > 0: UPDATE stok = stok_lama - 1`. Di READ COMMITTED dengan banyak pembeli serentak, anomali yang terjadi?
   a) Dirty read · b) Lost update · c) Tidak ada · d) Phantom delete
3. Mana yang **paling tepat** menggambarkan replikasi asinkron dengan baca dari replika dalam istilah PACELC?
   a) PC/EC · b) PA/EL · c) PC/EL · d) Tidak bisa dipetakan
4. Write skew dicegah di PostgreSQL oleh…
   a) READ COMMITTED · b) REPEATABLE READ · c) SERIALIZABLE · d) READ UNCOMMITTED
5. Data mana yang paling cocok dengan eventual consistency?
   a) Saldo dompet · b) Kepemilikan kursi pesawat · c) Jumlah "suka" di sebuah foto · d) Stok untuk checkout

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Untuk aplikasi pemesanan tiket bioskop, daftar enam jenis data dan tentukan model konsistensi yang dibutuhkan masing-masing (strong, read-your-writes, eventual), dengan alasan |
| ⭐⭐ Coding / Lab | Kerjakan Langkah 4.3 (serangan voucher) dan tantangan ekstra (optimistic concurrency). Laporkan jumlah penukaran ganda sebelum dan sesudah perbaikan |
| ⭐⭐⭐ Desain | Rancang sistem pemesanan kursi konser untuk 100.000 orang yang berebut 5.000 kursi dalam 1 menit, dengan database di satu region dan replika baca di region lain. Tentukan di mana strong consistency wajib, di mana eventual cukup, bagaimana mencegah satu kursi terjual dua kali, dan apa yang terjadi saat region replika terputus |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, tulis rumus PACELC, gambar tabel isolation level × anomali untuk PostgreSQL, lalu gambar garis waktu dua transaksi yang menghasilkan lost update dan dua transaksi yang menghasilkan write skew.

**Debat A vs B:** *Pilihan A:* semua transaksi di SERIALIZABLE dengan coba ulang otomatis di lapisan akses data. *Pilihan B:* READ COMMITTED dengan operasi atomik dan `FOR UPDATE` di titik kritis yang diidentifikasi tim. Untuk aplikasi toko dengan tim 6 orang yang sering berganti anggota, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-b · 3-b · 4-c · 5-c.

**Latihan ⭐⭐⭐ (kerangka kunci):** kepemilikan kursi: strong, di primary, dengan `UPDATE kursi SET pemilik = %s WHERE id = %s AND pemilik IS NULL` atau constraint unik (satu baris per kursi). Peta kursi yang tampil di layar: eventual (dari replika atau cache), dengan peringatan "kursi mungkin sudah dipesan" saat diklik. Antrean masuk (B11) untuk membatasi berapa orang yang boleh mencoba checkout bersamaan. Saat region replika terputus: tampilan peta bisa basi (PA), tetapi pemesanan tetap ke primary; kalau primary tidak terjangkau dari region itu, pemesanan di sana ditolak (PC untuk kursi).

**Debat A vs B (analisis ringkas):** A melindungi dari titik kritis yang terlupakan, yang penting untuk tim yang sering berganti anggota, dengan biaya lebih banyak penolakan saat ramai dan kewajiban coba ulang yang benar (termasuk efek samping di luar database yang tidak boleh terulang). B lebih cepat dan bisa diprediksi, tetapi bergantung pada pengetahuan tim tentang semua titik kritis. Jawaban yang baik sering kombinasi: B sebagai default, SERIALIZABLE untuk modul dengan logika aturan yang rumit, dan constraint database sebagai jaring pengaman untuk keduanya.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Membedakan tiga arti konsistensi | |
| Memakai CAP/PACELC dengan benar | |
| Menyebut anomali spesifik dan pencegahannya | |
| Memilih konsistensi per jenis data | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Jelaskan teorema CAP | Saat partisi, pilih C (linearizable) atau A; partisi bukan pilihan; sebut PACELC | "Pilih dua dari tiga" |
| 2 | Bagaimana mencegah stok terjual melebihi persediaan? | Operasi atomik dengan kondisi, FOR UPDATE, optimistic versioning, constraint; jelaskan mengapa READ COMMITTED saja tidak cukup | "Pakai transaksi" tanpa menyebut isolation |
| 3 | Apa beda REPEATABLE READ dan SERIALIZABLE? | Snapshot isolation vs serializable; write skew; coba ulang | Tidak tahu write skew |
| 4 | Kapan eventual consistency bisa diterima? | Data yang boleh basi sebentar dan tidak dipakai untuk keputusan tulis; contoh konkret | "Tidak pernah" atau "selalu" |
| 5 | Apa beda C di ACID dan C di CAP? | Aturan/constraint vs linearizability | Menganggapnya sama |

**Pertanyaan lanjutan ("bagaimana kalau…"):** database di dua region? Setiap transaksi butuh 50 ms RTT ke primary? Satu baris (stok barang viral) menjadi rebutan ribuan transaksi per detik?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**I05: Event-Driven & Message Broker (Kafka)**), kita masuk ke sistem yang sengaja memakai eventual consistency: service-service yang saling memberi tahu lewat event. Konsep dari bab ini akan kembali di A02 (urutan kejadian dan causal consistency), A03 (konsensus untuk strong consistency antar-node), A04 (transaksi lintas service), dan A06 (quorum dan konsistensi yang bisa diatur).

- Bacaan primer: dokumentasi PostgreSQL bab [Transaction Isolation](https://www.postgresql.org/docs/16/transaction-iso.html).
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian "CAP theorem" dan "Consistency patterns" (weak, eventual, strong)
  → *system-design* (karanpratapsingh): bab "ACID and BASE consistency models", "CAP theorem", dan "PACELC theorem"
  → *system-design-101* (ByteByteGo): panduan tentang CAP, isolation level, dan model konsistensi
  Primer masih menjelaskan CAP dengan kerangka "pilih CP atau AP", yang dikritik Kleppmann (bagian 4). Karan sudah membahas PACELC. Bab ini menambahkan anomali isolation yang bisa diukur di satu database, karena di situlah kebanyakan bug konsistensi terjadi dalam praktik. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (papan jadwal ujian, dokter jaga). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Abadi 2012, Kleppmann 2015, Jepsen 2020). (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] PACELC sebagai materi utama; C CAP vs C ACID dibedakan; baris mitos di tabel. (BL-13)
- [x] Weak/eventual/strong, ACID vs BASE, isolation level dan anomali. (BL-33)
- [x] Kotak Keamanan: race condition attack. (BL-09)
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
