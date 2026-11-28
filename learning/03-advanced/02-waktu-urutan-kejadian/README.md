# A02 — Waktu & Urutan Kejadian

> **Level:** Advanced · **Estimasi:** ±5 jam · **Prasyarat:** [A01](../01-kekeliruan-sistem-terdistribusi/README.md), [I01](../../02-intermediate/01-replikasi-database/README.md), [I04](../../02-intermediate/04-konsistensi-cap-pacelc/README.md)
> **Status:** 🟠 DRAF. Lab sudah dijalankan penulis di container Linux (Docker 29.9) pada 28-11-2026, tetapi belum diuji di mesin bersih 8 GB dan belum melewati pilot pembaca (BL-21).

**Checklist progres** (centang saat selesai):
- [ ] Tebak dulu
- [ ] Baca teori
- [ ] Kerjakan lab (jam dinding, Lamport, vector clock)
- [ ] Kuis cepat
- [ ] Latihan
- [ ] Flashcard diimpor

---

## 1. 🎯 Tujuan Belajar

A01 menunjukkan bahwa node tidak bisa tahu pasti apakah node lain mati. Bab ini membahas asumsi kedua yang sering keliru: bahwa semua mesin sepakat tentang **jam berapa sekarang** dan **mana yang terjadi lebih dulu**.

Setelah bab ini, kita bisa:
1. **Menjelaskan** mengapa jam dinding (*wall clock*) di mesin berbeda tidak bisa dipakai untuk mengurutkan kejadian, dan beda jam dinding dengan jam monotonik.
2. **Mendefinisikan** relasi *happened-before* dan kejadian bersamaan (*concurrent*).
3. **Menghitung** Lamport clock dan vector clock untuk serangkaian pesan.
4. **Memilih** antara last-write-wins, Lamport, dan vector clock untuk penyelesaian konflik, dan menyebutkan apa yang hilang di masing-masing.
5. **Menjelaskan** garis besar hybrid logical clock dan TrueTime.

## 2. 🤔 Pemanasan: Tebak Dulu

Tiga replika keranjang belanja, `a`, `b`, `c`. Setiap tulisan diberi cap waktu dari jam mesin yang menerimanya, dan saat dua versi bertemu, yang cap waktunya lebih besar menang (*last-write-wins*). Jam mesin `a` tertinggal 500 ms.

1. Klien menulis `v1` di `b`. 300 ms kemudian klien yang sama membaca `v1` dari `a`, lalu menulis `v2` di `a`. Versi mana yang tersisa di ketiga replika?
2. Cap waktu diganti dengan penghitung Lamport. Versi mana yang tersisa?
3. Dua klien menulis `merah` di `a` dan `biru` di `c` pada saat yang sama, tanpa saling tahu. Dengan Lamport, apa hasilnya? Dengan vector clock?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **`v1`.** Cap waktu `v2` dari jam `a` ±200 ms lebih kecil daripada `v1`, padahal `v2` ditulis 300 ms kemudian dan berdasarkan `v1`. Tulisan yang lebih baru hilang tanpa pesan galat. Di lab: persis ini.
2. **`v2`.** `a` sudah melihat `v1` (Lamport 1), jadi `v2` mendapat Lamport 2. Lamport menjaga urutan sebab-akibat.
3. **Lamport:** satu versi dipilih oleh pemecah seri (nama node), yang lain hilang diam-diam. **Vector clock:** `{a:1}` dan `{c:1}` tidak saling mendahului, jadi keduanya disimpan sebagai *sibling* dan konflik dilaporkan ke aplikasi.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Jam Dinding di Setiap Rumah

Di setiap rumah ada jam dinding, dan tidak ada dua jam yang persis sama. Ada yang cepat dua menit, ada yang baterainya lemah. Kalau dua tetangga mencatat "aku menelepon pukul 19.03" dan "aku menerima telepon pukul 19.01", kita tahu jam mereka berbeda, karena telepon pasti diterima **setelah** dilakukan. Urutan sebab-akibat lebih bisa dipercaya daripada angka di jam.

> **Clock skew** adalah selisih jam antara dua mesin. **Clock drift** adalah laju jam yang berbeda dari waktu sebenarnya, sehingga selisihnya terus bertambah sampai disinkronkan ulang (biasanya lewat NTP).

### 3.2 Jam Fisik

| Jenis | Sifat | Pakai untuk |
|---|---|---|
| **Jam dinding** (*time-of-day*) | Bisa disetel maju atau **mundur** oleh NTP, leap second, atau manusia | Menampilkan waktu ke pengguna, cap waktu log |
| **Jam monotonik** | Selalu maju; nilai mutlaknya tidak bermakna antar-mesin | Mengukur durasi dan timeout di satu mesin |

NTP di jaringan biasa memberi akurasi dalam orde milidetik sampai puluhan milidetik; di jaringan yang padat atau lintas benua bisa lebih buruk. *[Medium confidence: angka bergantung pada jaringan dan konfigurasi; ukur di lingkunganmu.]* Artinya, dua tulisan yang berjarak beberapa milidetik di mesin berbeda **tidak bisa** diurutkan dengan jam dinding.

### 3.3 Happened-Before (Lamport, 1978)

Leslie Lamport mendefinisikan relasi **terjadi-sebelum** (→):
1. Di satu proses, kejadian yang lebih dulu → kejadian berikutnya.
2. Mengirim pesan → menerima pesan itu.
3. Transitif: kalau A → B dan B → C, maka A → C.

Kalau A tidak → B dan B tidak → A, keduanya **bersamaan** (*concurrent*): tidak ada yang bisa memengaruhi yang lain, meskipun jam dinding mengatakan salah satunya lebih awal.

### 3.4 Lamport Clock

Setiap node menyimpan penghitung `L`:
- Sebelum setiap kejadian lokal atau pengiriman: `L = L + 1`, dan pesan membawa `L`.
- Saat menerima pesan bercap `m`: `L = max(L, m) + 1`.

Jaminannya satu arah: kalau A → B, maka `L(A) < L(B)`. Kebalikannya **tidak** berlaku: `L(A) < L(B)` tidak berarti A → B; bisa saja bersamaan. Lamport clock memberi urutan total yang konsisten dengan sebab-akibat (dengan pemecah seri nama node), tetapi tidak bisa mendeteksi konflik.

### 3.5 Vector Clock

Setiap versi membawa vektor `{node: penghitung}`. Node yang menulis menaikkan entrinya sendiri, dan konteks dari bacaan sebelumnya ikut dibawa. Membandingkan dua vektor:
- `V1 ≤ V2` di semua entri → V1 terjadi sebelum V2, jadi V2 menggantikan V1.
- Ada entri yang lebih besar di masing-masing → **bersamaan**, jadi simpan keduanya dan minta aplikasi menggabung.

```mermaid
sequenceDiagram
    participant K1 as Klien 1
    participant A as Replika a
    participant B as Replika b
    participant C as Replika c
    K1->>B: tulis v1
    Note over B: v1 {b:1}
    B-->>A: replikasi v1
    K1->>A: baca → v1, konteks {b:1}
    K1->>A: tulis v2 dengan konteks {b:1}
    Note over A: v2 {a:1, b:1} ≥ {b:1} → v2 menggantikan v1
    Note over A,C: Klien lain menulis "merah" di a {a:2,b:1} dan "biru" di c {b:1,c:1} tanpa saling tahu → bersamaan, simpan keduanya
```

Biayanya: vektor tumbuh seiring jumlah node yang menulis, dan aplikasi harus tahu cara menggabung sibling. Amazon Dynamo memakai vector clock untuk keranjang belanja, dan penggabungannya adalah gabungan isi keranjang (A06).

### 3.6 Last-Write-Wins: Sederhana, Tetapi Membuang Data

**Last-write-wins (LWW)** memilih versi dengan cap waktu terbesar. Cassandra memakainya: setiap mutasi diberi cap waktu, dari jam klien atau, kalau klien tidak memberikan, dari jam node koordinator. Dokumentasinya menyatakan kebenaran Cassandra bergantung pada jam ini dan meminta proses sinkronisasi waktu seperti NTP dijalankan. LWW cocok untuk data yang memang boleh ditimpa (status terakhir, profil), dan berbahaya untuk data yang harus digabung (keranjang, penghitung).

### 3.7 Hybrid Logical Clock dan TrueTime (Garis Besar)

- **Hybrid logical clock (HLC)** menggabungkan jam fisik dan penghitung logis: nilainya dekat dengan jam dinding (bisa dibaca manusia), tetapi tetap menjaga happened-before seperti Lamport. Dipakai di beberapa database terdistribusi seperti CockroachDB. *[Medium confidence untuk contoh pengguna; perlu verifikasi di dokumentasi masing-masing.]*
- **Spanner (Google)** memakai API waktu yang **menyatakan ketidakpastian jam** secara eksplisit: bukan "sekarang pukul X", melainkan "sekarang di antara X dan Y". Transaksi menunggu sampai ketidakpastian lewat sebelum dianggap selesai, sehingga urutan transaksi global bisa dijamin. Sumber: Corbett dkk., "Spanner: Google's Globally-Distributed Database", OSDI 2012.

### 3.8 Kapan Konsep Ini Tidak Perlu Dipikirkan?

Kalau semua tulisan untuk satu data lewat **satu leader** (I01, A03), leader itu yang menentukan urutan dan jam replika tidak penting. Masalah urutan muncul pada replikasi multi-leader atau leaderless (A06, A08), pada log dari banyak service yang ingin diurutkan, dan pada apa pun yang memakai cap waktu untuk memutuskan pemenang.

## 4. 🏭 Contoh Penerapan Nyata

**Cloudflare, leap second 1 Januari 2017.** Saat leap second ditambahkan pada tengah malam UTC, jam dinding mundur satu detik. RRDNS, software DNS Cloudflare yang ditulis dengan Go, mengukur waktu jawaban resolver upstream dengan `time.Now().Sub(start)`. Hasilnya menjadi negatif, dan rata-rata yang dihaluskan dari nilai itu akhirnya ikut negatif. Kode pemilihan server lalu memberikan nilai negatif ke `rand.Int63n()`, yang panik untuk argumen negatif. Pada puncaknya sekitar 0,2% kueri DNS ke Cloudflare terdampak, khususnya pelanggan dengan record CNAME, dan kurang dari 1% request HTTP mengalami galat. Cloudflare menyebut akar masalahnya adalah keyakinan bahwa waktu tidak bisa mundur. Perbaikannya mencegah nilai negatif dicatat dalam pemilihan server.
Sumber: ["How and why the leap second affected Cloudflare DNS"](https://blog.cloudflare.com/how-and-why-the-leap-second-affected-cloudflare-dns/), Cloudflare Blog, 1 Januari 2017.

Sejak Go 1.9 (Agustus 2017), paket `time` melacak jam monotonik di setiap nilai `Time`, sehingga menghitung durasi antara dua nilai `Time` aman meskipun jam dinding disetel. Sumber: [catatan rilis Go 1.9](https://go.dev/doc/go1.9), bagian "Transparent Monotonic Time support". *[Medium confidence bahwa perubahan ini dipicu antara lain oleh kasus seperti Cloudflare; catatan rilis tidak menyebutkannya.]*

☁️ **Di cloud:** layanan sinkronisasi waktu terkelola seperti Amazon Time Sync Service dan server NTP internal Google Cloud. Database dengan urutan global: Cloud Spanner. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Ukur durasi dan timeout dengan jam monotonik**, jangan dengan selisih dua cap waktu jam dinding. Di Go, `time.Since(t)` aman kalau `t` berasal dari `time.Now()` di proses yang sama.
- **Jangan memakai cap waktu dari mesin berbeda untuk memutuskan pemenang** kecuali data itu memang boleh ditimpa dan kehilangan sesekali bisa diterima.
- **Satu leader per data** adalah cara termudah mendapatkan urutan.
- **Simpan konteks versi di klien** (ETag, vector clock, nomor versi) dan kirim balik saat menulis; ini juga menjadi dasar optimistic concurrency (B05).
- **Pantau selisih jam** (NTP offset) sebagai metrik dan beri alert kalau melewati ambang.
- **Log terdistribusi:** urutkan dengan trace ID dan span (A10), bukan hanya cap waktu.
- 🔐 **Kotak Keamanan:** banyak pemeriksaan keamanan bergantung pada jam: masa berlaku JWT (`exp`, I13), sertifikat TLS, kode OTP berbasis waktu. Jam yang melenceng bisa membuat token sah ditolak atau token kedaluwarsa diterima. Beri toleransi kecil (*leeway*, misalnya 30–60 detik) dan pastikan semua server tersinkron. Sinkronisasi waktu juga merupakan permukaan serangan; pakai sumber NTP tepercaya.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Semua server memakai NTP, jadi jamnya sama" | Selisih milidetik sampai lebih masih terjadi, dan jam bisa mundur |
| "Cap waktu lebih besar berarti terjadi kemudian" | Hanya kalau berasal dari jam yang sama; di lab, tulisan yang lebih baru kalah |
| "Lamport clock mendeteksi konflik" | Hanya menjaga urutan sebab-akibat; dua tulisan bersamaan tetap diurutkan dan salah satunya dibuang |
| "Vector clock menyelesaikan konflik" | Hanya mendeteksi; aplikasi tetap harus menggabung |
| "Waktu tidak bisa mundur" | Leap second dan koreksi NTP bisa membuatnya mundur (Cloudflare 2017) |

## 7. 🛠️ Hands-on (Go + Docker)

**Skenario:** tiga replika penyimpanan kunci-nilai yang saling mereplikasi secara asinkron (jeda 50 ms). Jam node `a` digeser mundur 500 ms. Kita membandingkan tiga mode penentuan versi:
- `MODE=jam`: last-write-wins dengan jam dinding node.
- `MODE=lamport`: last-write-wins dengan Lamport clock.
- `MODE=vektor`: vector clock; tulisan bersamaan disimpan berdampingan.

**Prasyarat:** Docker Desktop. Go tidak perlu dipasang. Lab memakai kurang dari 100 MB RAM.
**Struktur:** [lab/](lab/) berisi `cmd/node/main.go` (replika dan aturan penggabungan), `cmd/alat/main.go` (skenario), `Dockerfile`, dan `docker-compose.yml`. Tidak ada port yang diterbitkan ke mesin; semua dijalankan lewat `alat`.

> PowerShell: ganti `MODE=nilai docker compose ...` dengan `$env:MODE="nilai"; docker compose ...`.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke      # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Untuk setiap mode, tebak nilai akhir di ketiga replika untuk skenario `kausal` (v1 di `b`, lalu v2 di `a` berdasarkan v1) dan `bersamaan` (`merah` di `a` dan `biru` di `c` tanpa saling tahu).

### Langkah 3: Amati
```bash
for m in jam lamport vektor; do
  MODE=$m docker compose up -d --wait
  docker compose run --rm --no-deps alat kausal
  docker compose run --rm --no-deps alat bersamaan
done
```

| Mode | `kausal`: nilai akhir | `bersamaan`: nilai akhir | Konflik terdeteksi? |
|---|---|---|---|
| jam | | | |
| lamport | | | |
| vektor | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Mode | `kausal`: nilai akhir | `bersamaan`: nilai akhir | Konflik terdeteksi? |
|---|---|---|---|
| jam | `v1` (v2 hilang) | `biru` | Tidak |
| lamport | `v2` | `biru` | Tidak |
| vektor | `v2` | `biru` + `merah` | Ya |

Detail yang tercetak:
- `jam`, kausal: `v1` bercap jam ±58.493, `v2` bercap ±58.295 (lima digit terakhir jam dalam milidetik). `v2` ditulis 300 ms kemudian tetapi capnya ±200 ms lebih kecil karena jam `a` tertinggal 500 ms.
- `jam`, bersamaan: `biru` dari `c` menang karena jam `c` 500 ms di depan jam `a`, bukan karena ditulis lebih akhir.
- `lamport`, bersamaan: kedua tulisan mendapat Lamport 3; pemecah seri nama node (`c` > `a`) memilih `biru`.
- `vektor`, kausal: `v1 {b:1}`, `v2 {a:1 b:1}`; `v2` menggantikan `v1` di semua replika.
- `vektor`, bersamaan: `{a:1}` dan `{c:1}` bersamaan; ketiga replika menyimpan keduanya.
- Ketiga mode selalu konvergen: semua replika berakhir dengan nilai yang sama. Konvergen tidak sama dengan benar.

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
Setelah mengubah kode Go, bangun ulang dengan `docker compose up -d --build --wait` dan `docker compose build alat`.
1. **Jam yang lebih cepat.** `GESER_A=500 MODE=jam docker compose up -d --wait`, lalu buat skenario baru: tulis `v2` di `b` setelah `v1` di `a`. Siapa yang menang, dan apakah benar?
2. **Konteks tidak dikirim.** Di `cmd/alat/main.go`, ubah skenario `kausal` agar menulis `v2` dengan `Konteks{}` kosong. Apa hasilnya di mode `lamport` dan `vektor`? Mengapa klien wajib membawa konteks dari bacaan?
3. **Sibling bertumpuk.** Di mode `vektor`, jalankan `bersamaan` lima kali tanpa reset (hapus panggilan reset di `tunggu`). Berapa sibling yang tersimpan?

### Langkah 5: Refleksi
- Ketiga mode konvergen. Mengapa konvergensi saja tidak cukup?
- Untuk keranjang belanja, profil pengguna, dan saldo rekening, mode mana yang kamu pilih, atau tidak satu pun?
- Mengapa satu leader per data menghilangkan sebagian besar masalah bab ini, dan apa yang dikorbankan?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** tambahkan penyelesaian konflik di mode `vektor`. Klien membaca dua sibling beserta konteks gabungan, menulis nilai gabungan (misalnya `biru+merah`) dengan konteks itu, dan replika harus mengganti kedua sibling dengan satu versi. Lalu implementasikan hybrid logical clock sebagai `MODE=hlc` dan ulangi skenario `kausal` dengan `GESER_A=-500`.

## 8. 🧠 Cara Mengingat

- **Analogi:** jam dinding di setiap rumah berbeda, tetapi telepon pasti diterima setelah dilakukan. Lamport adalah nomor antrean yang selalu dinaikkan melewati nomor terbesar yang pernah kamu lihat. Vector clock adalah buku catatan "versi terakhir yang kudengar dari setiap orang".
- **Mnemonik:** **JLV** → **J**am dinding membuang data, **L**amport menjaga urutan sebab-akibat, **V**ektor mendeteksi bersamaan.
- **Gambar mental:** diagram urutan di 3.5.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Beda jam dinding dan jam monotonik? | Jam dinding bisa mundur dan beda antar-mesin; monotonik selalu maju, untuk durasi |
| Tiga aturan happened-before? | Urutan dalam proses, kirim → terima, transitif |
| Aturan Lamport saat menerima pesan? | `L = max(L, m) + 1` |
| Apa yang tidak bisa dilakukan Lamport clock? | Mendeteksi kejadian bersamaan |
| Kapan dua vector clock bersamaan? | Masing-masing punya entri yang lebih besar dari yang lain |
| Kelemahan last-write-wins? | Membuang tulisan, dan dengan jam melenceng bisa membuang yang lebih baru |
| Ide TrueTime/Spanner? | Waktu dinyatakan sebagai rentang ketidakpastian; transaksi menunggu rentang lewat |

## 9. ✅ Key Takeaways

1. Jam mesin berbeda tidak sepakat dan bisa mundur; jangan mengurutkan kejadian lintas mesin dengan jam dinding.
2. Ukur durasi dengan jam monotonik.
3. Happened-before mendefinisikan urutan yang bisa dipercaya: sebab-akibat lewat pesan.
4. Lamport menjaga urutan sebab-akibat; vector clock juga mendeteksi kejadian bersamaan, dengan biaya ukuran dan penggabungan oleh aplikasi.
5. Last-write-wins sederhana dan selalu konvergen, tetapi membuang data; pakai hanya untuk data yang boleh ditimpa.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Untuk mengukur berapa lama sebuah request berjalan di satu server, pakai…
   a) Jam dinding · b) Jam monotonik · c) Lamport clock · d) NTP
2. Node A punya L = 5 dan menerima pesan dengan L = 9. L baru A?
   a) 6 · b) 9 · c) 10 · d) 14
3. Vector clock `{a:2, b:1}` dan `{a:1, b:2}`…
   a) Yang pertama lebih baru · b) Yang kedua lebih baru · c) Bersamaan · d) Sama
4. Cassandra memakai last-write-wins. Apa yang paling perlu dipastikan?
   a) Jam semua node tersinkron · b) Vector clock aktif · c) Hanya satu node · d) Tidak ada
5. Mengapa lab mode `jam` kehilangan `v2`?
   a) Replikasi gagal · b) Jam `a` tertinggal sehingga cap `v2` lebih kecil · c) Bug Docker · d) `v2` ditulis lebih dulu

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Tiga proses bertukar lima pesan (gambar sendiri). Hitung Lamport clock dan vector clock untuk setiap kejadian, lalu tandai pasangan yang bersamaan |
| ⭐⭐ Coding / Lab | Kerjakan tantangan ekstra (penggabungan sibling dan `MODE=hlc`). Tunjukkan bahwa HLC menjaga skenario `kausal` dengan nilai yang dekat dengan jam dinding |
| ⭐⭐⭐ Desain | Aplikasi catatan yang bisa diedit offline di HP dan laptop, lalu disinkronkan. Rancang penyimpanan versi dan penyelesaian konflik: apa yang disimpan di setiap perangkat, bagaimana konflik ditampilkan ke pengguna, dan apa yang terjadi kalau jam HP disetel salah |

**Debat A vs B:** *Pilihan A:* last-write-wins dengan jam server tersinkron NTP. *Pilihan B:* vector clock dengan sibling. Untuk keranjang belanja toko online, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-c · 3-c · 4-a · 5-b.

**Debat A vs B (analisis ringkas):** Untuk keranjang, kehilangan barang yang sudah ditambahkan pengguna merugikan penjualan, jadi B (atau struktur data yang bisa digabung otomatis seperti CRDT, A06) lebih tepat; penggabungannya adalah gabungan isi keranjang, dengan risiko barang yang sudah dihapus muncul lagi. A jauh lebih sederhana dan cukup kalau keranjang disimpan di satu leader per pengguna, karena tidak ada tulisan bersamaan dari replika berbeda.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Jam dinding vs monotonik dibedakan | |
| Happened-before dan bersamaan didefinisikan dengan benar | |
| Lamport dan vector clock dihitung dengan benar | |
| Pilihan penyelesaian konflik sesuai jenis data | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Bagaimana mengurutkan kejadian dari banyak server? | Jam tidak tepercaya; happened-before, Lamport/vector clock, atau satu leader/log | "Pakai timestamp" |
| 2 | Apa beda Lamport dan vector clock? | Urutan konsisten sebab-akibat vs deteksi bersamaan; biaya ukuran | Menganggap sama |
| 3 | Bagaimana Spanner menjamin urutan global? | Waktu dengan rentang ketidakpastian, menunggu sebelum commit | Tidak tahu sama sekali (boleh di level junior) |
| 4 | Apa risiko last-write-wins? | Kehilangan tulisan, jam melenceng membuang yang lebih baru | "Tidak ada risiko" |

**Pertanyaan lanjutan ("bagaimana kalau…"):** jumlah node ribuan (vector clock membengkak)? Klien offline berhari-hari? Leap second?

## 12. 🔗 Lanjut Belajar

Bab berikutnya, **A03: Konsensus (Raft)**, menyelesaikan masalah A01 dan A02 sekaligus: sekelompok node memilih satu leader dengan aman, dan leader itu menentukan urutan semua tulisan dalam satu log.

- Bacaan primer: Leslie Lamport, "Time, Clocks, and the Ordering of Events in a Distributed System", *Communications of the ACM*, 1978 *[High confidence untuk judul, jurnal, dan tahun; tautan resmi belum diperiksa penulis]*; Corbett dkk., ["Spanner: Google's Globally-Distributed Database"](https://research.google/pubs/spanner-googles-globally-distributed-database-2/), OSDI 2012; [dokumentasi arsitektur Cassandra: Dynamo](https://cassandra.apache.org/doc/latest/cassandra/architecture/dynamo.html).
- Buku: Martin Kleppmann, *Designing Data-Intensive Applications*, bagian "Unreliable Clocks" dan "Detecting Concurrent Writes". *[High confidence bahwa topik ini dibahas; nomor bab dan halaman perlu dicek di edisi yang kamu pegang.]*
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): tidak membahas jam logis secara khusus; bagian konsistensi dan replikasi master-master relevan
  → *system-design* (karanpratapsingh): bagian konsistensi dan replikasi database
  → *system-design-101* (ByteByteGo): panduan tentang konsistensi dan sinkronisasi data
  Sumber-sumber ini jarang membahas Lamport dan vector clock secara mendalam; bab ini mengisi celah itu dengan percobaan yang terukur. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (jam dinding di setiap rumah, telepon). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Cloudflare 2017, Go 1.9, Spanner 2012, dokumentasi Cassandra). (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Kotak Keamanan: jam dan validasi token/sertifikat. (BL-09)
- [x] Lab Go (BL-01) dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
