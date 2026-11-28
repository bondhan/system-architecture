# A01 — Delapan Kekeliruan Sistem Terdistribusi & Failure Model

> **Level:** Advanced · **Estimasi:** ±5 jam · **Prasyarat:** Level 2 selesai (terutama [I01](../../02-intermediate/01-replikasi-database/README.md), [I04](../../02-intermediate/04-konsistensi-cap-pacelc/README.md), [I08](../../02-intermediate/08-resilience/README.md))
> **Status:** 🟠 DRAF. Lab sudah dijalankan penulis di container Linux (Docker 29.9) pada 28-11-2026, tetapi belum diuji di mesin bersih 8 GB dan belum melewati pilot pembaca (BL-21).

**Checklist progres** (centang saat selesai):
- [ ] Tebak dulu
- [ ] Baca teori
- [ ] Kerjakan lab (partisi dan "lambat tapi hidup")
- [ ] Kuis cepat
- [ ] Latihan
- [ ] Flashcard diimpor

---

## 1. 🎯 Tujuan Belajar

Level 2 membangun sistem dari replika, antrean, dan banyak service. Semuanya berasumsi kita tahu kapan sebuah komponen "mati". Bab ini membongkar asumsi itu.

Setelah bab ini, kita bisa:
1. **Menyebutkan** delapan kekeliruan sistem terdistribusi dan contoh akibat masing-masing.
2. **Membedakan** model kegagalan: crash-stop, crash-recovery, omission, timing, dan Byzantine.
3. **Menjelaskan** mengapa node lain tidak bisa membedakan "mati", "lambat", dan "terputus".
4. **Menunjukkan** bagaimana split-brain terjadi, dan mengapa "mayoritas dari yang aku lihat" belum cukup untuk mencegahnya.
5. **Merancang** detektor kegagalan dengan timeout yang masuk akal dan menyadari tradeoff-nya.

## 2. 🤔 Pemanasan: Tebak Dulu

Tiga server `a`, `b`, `c` saling mem-ping setiap 200 ms. Server dianggap mati kalau tidak menjawab selama 1 detik. Leader adalah server hidup dengan nama terkecil, jadi `a` adalah leader. Klien menulis data hanya ke leader.

1. Kabel jaringan `a` ke `b` dan `c` putus, tetapi `a` masih hidup dan klien di sisinya masih bisa menulis. Berapa leader yang ada selama 5 detik berikutnya?
2. Aturan ditambah: "jadilah leader hanya kalau kamu melihat mayoritas (≥ 2 dari 3) node hidup". Berapa leader sekarang?
3. Kabel tidak putus. Hanya jawaban `a` untuk `b` yang lambat 1,5 detik. Dengan aturan mayoritas, berapa leader?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **Dua.** `a` hanya melihat dirinya, jadi ia leader. `b` dan `c` melihat `a` mati, jadi `b` leader. Di lab: dua leader selama ±3,75 dari 5 detik, dan `b` menerima 75 tulisan yang tidak dimiliki `a`.
2. **Hampir selalu satu**, tetapi ada jendela singkat dengan dua leader: `a` baru mundur setelah 1 detik tidak melihat siapa pun, sementara `b` sudah naik. Di lab: ±150 ms dengan dua leader, dan `a` sempat menerima 18 tulisan.
3. **Dua, lagi.** `b` melihat `{b, c}` (mayoritas) dan menganggap dirinya leader. `a` dan `c` melihat semua node hidup dan sepakat `a` leader. Setiap node melihat mayoritas yang berbeda. Di lab: dua leader selama ±3,9 dari 5 detik. Mencegah ini butuh pemungutan suara dengan nomor masa jabatan (term), yang dibahas di A03 (Raft).

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Telepon yang Tidak Diangkat

Kamu menelepon temanmu dan tidak diangkat. Apakah ia sakit? Sedang di jalan tanpa sinyal? HP-nya mati? Atau ia mengangkat, tetapi suaranya tidak sampai ke kamu? Dari sisimu, semua kemungkinan itu terlihat sama: **diam**. Kamu hanya bisa menunggu sebentar lalu memutuskan, dan keputusanmu bisa salah.

Sistem terdistribusi hidup dengan masalah ini di setiap request. Satu-satunya informasi yang dimiliki sebuah node tentang node lain adalah pesan yang sampai atau tidak sampai.

> **Sistem terdistribusi** adalah sekumpulan komputer yang bekerja sama lewat jaringan dan bisa gagal **sebagian** (*partial failure*): satu bagian mati atau terputus sementara bagian lain terus berjalan dan tidak tahu pasti apa yang terjadi.

### 3.2 Delapan Kekeliruan

Daftar ini berasal dari Sun Microsystems: L. Peter Deutsch menyusun tujuh pada 1994 (empat di antaranya sudah dicatat Bill Joy dan Dave Lyon), dan James Gosling menambahkan yang kedelapan sekitar 1997. *[Medium confidence: berdasarkan artikel Wikipedia "Fallacies of distributed computing"; tulisan asli Deutsch belum ditemukan penulis.]*

| # | Kekeliruan | Akibat kalau dipercaya | Bab terkait |
|---|---|---|---|
| 1 | Jaringan andal | Request hilang tanpa retry, atau retry tanpa idempotency menggandakan pembayaran | B04, I08 |
| 2 | Latency nol | Memanggil service lain 50 kali dalam satu request; antarmuka "chatty" | B02, I07 |
| 3 | Bandwidth tak terbatas | Mengirim seluruh objek padahal butuh satu kolom; replikasi lintas region tersendat | I10, A08 |
| 4 | Jaringan aman | Lalu lintas internal tanpa enkripsi dan tanpa autentikasi | I13, A11 |
| 5 | Topologi tidak berubah | Alamat IP di-hardcode; pod pindah dan semuanya rusak | I12 |
| 6 | Hanya ada satu administrator | Perubahan firewall tim lain memutus service-mu tanpa pemberitahuan | A10 |
| 7 | Biaya transport nol | Serialisasi dan biaya data keluar cloud diabaikan | I07, A11 |
| 8 | Jaringan homogen | Klien lama, versi protokol berbeda, MTU berbeda | I07 |

### 3.3 Model Kegagalan

Model kegagalan adalah asumsi tentang **cara** sebuah komponen boleh gagal. Algoritma yang benar untuk satu model bisa salah untuk model lain.

| Model | Perilaku | Contoh |
|---|---|---|
| **Crash-stop** | Node berhenti dan tidak pernah kembali | Mesin terbakar |
| **Crash-recovery** | Node berhenti lalu hidup lagi; memori hilang, disk mungkin tersisa | Restart karena OOM; harus membaca WAL (I01) |
| **Omission** | Sebagian pesan tidak terkirim atau tidak diterima | Paket hilang, antrean penuh, firewall |
| **Timing** | Jawaban benar tetapi terlambat melewati batas | GC pause 2 detik, disk lambat, jaringan padat |
| **Byzantine** | Node berbohong atau mengirim data salah, sengaja atau karena bug | Memori rusak, node diretas; relevan di blockchain |

Sebagian besar sistem di bab ini dan Raft (A03) berasumsi **crash-recovery tanpa Byzantine**: node bisa mati, hidup lagi, dan pesan bisa hilang atau terlambat, tetapi node tidak berbohong.

### 3.4 Mati, Lambat, atau Terputus?

Dalam jaringan **asinkron** tidak ada batas atas waktu pengiriman pesan. Akibatnya, tidak ada detektor kegagalan yang selalu benar. Setiap timeout adalah tebakan:
- **Timeout pendek:** cepat mendeteksi node yang benar-benar mati, tetapi node yang hanya lambat dianggap mati (*false positive*). Failover yang tidak perlu menambah beban dan bisa menciptakan dua leader.
- **Timeout panjang:** jarang salah, tetapi selama menunggu, sistem tidak melayani.

Praktik umum: timeout sedikit di atas latency p99 yang terukur (A09), beberapa kali gagal berturut-turut sebelum memutuskan, dan detektor yang menghitung kecurigaan secara bertahap (*phi accrual failure detector*, dipakai Cassandra dan Akka) daripada ya/tidak.

### 3.5 Split-Brain

**Split-brain** terjadi saat dua bagian klaster sama-sama yakin dirinya pemimpin dan menerima tulisan. Ketika jaringan pulih, ada dua versi data yang bercabang. Salah satunya harus dibuang atau digabung secara manual.

```mermaid
flowchart LR
    subgraph S1["Sisi 1"]
        A["a: aku leader<br/>(hanya melihat diri sendiri)"]
    end
    subgraph S2["Sisi 2"]
        B["b: aku leader<br/>(melihat b, c)"]
        C["c: leader = b"]
    end
    KA[Klien di sisi 1] --> A
    KB[Klien di sisi 2] --> B
    A -. "partisi jaringan" .- B
```

Tiga pertahanan yang dibahas di Level 3:
1. **Kuorum:** hanya sisi dengan mayoritas yang boleh bertindak. Sisi minoritas menolak tulisan (pilih konsistensi, I04). Lab menunjukkan ini mengurangi masalah, tetapi kuorum yang dihitung dari "pandanganku sendiri" masih bisa menghasilkan dua mayoritas yang berbeda.
2. **Pemungutan suara dengan term:** node menjadi leader hanya setelah mayoritas **memberikan suara** untuknya pada term tertentu, dan setiap node hanya memberikan satu suara per term (Raft, A03).
3. **Fencing token:** setiap leader mendapat nomor yang terus naik; penyimpanan menolak tulisan dengan nomor lama. Leader lama yang belum sadar dirinya diganti tidak bisa merusak data.

### 3.6 Kapan Konsep Ini Tidak Perlu Dipikirkan?

Aplikasi dengan satu database dan beberapa server stateless di depannya jarang menghadapi split-brain, karena hanya database yang memegang kebenaran. Masalah ini muncul begitu ada **lebih dari satu node yang boleh memutuskan**: failover database otomatis, leader election, cache terdistribusi, atau replikasi multi-region. Jangan membangun detektor kegagalan sendiri kalau bisa memakai etcd, ZooKeeper, atau layanan terkelola (A03).

## 4. 🏭 Contoh Penerapan Nyata

**GitHub, 21 Oktober 2018.** Saat perawatan perangkat optik, konektivitas antara hub jaringan Pantai Timur AS dan data center utama Pantai Timur terputus selama 43 detik. Dalam waktu itu, node Orchestrator (alat failover MySQL mereka) di Pantai Barat dan di cloud publik membentuk kuorum dan memindahkan primary database ke Pantai Barat. Setelah koneksi pulih, aplikasi langsung menulis ke primary baru. Masalahnya, server di Pantai Timur memegang tulisan singkat yang belum direplikasi ke Pantai Barat. Kedua sisi punya tulisan yang tidak dimiliki sisi lain, sehingga primary tidak bisa dikembalikan ke Pantai Timur dengan aman. Layanan terganggu selama 24 jam 11 menit. Salah satu perbaikan: mengatur Orchestrator agar tidak mempromosikan primary melintasi batas region, ditambah praktik sistematis menguji skenario kegagalan, termasuk fault injection dan chaos engineering.
Sumber: ["October 21 post-incident analysis"](https://github.blog/news-insights/company-news/oct21-post-incident-analysis/), GitHub Blog, 30 Oktober 2018.

Pelajarannya mirip lab: partisi 43 detik sudah cukup untuk failover yang "benar" menurut kuorum, tetapi data yang belum tereplikasi membuat kedua sisi bercabang.

☁️ **Di cloud:** layanan yang menyediakan fault injection: AWS Fault Injection Service, Azure Chaos Studio, Chaos Mesh/Litmus untuk Kubernetes. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Setiap panggilan jaringan butuh timeout.** Default tanpa batas di banyak pustaka HTTP adalah bug yang menunggu waktunya (I08).
- **Anggap setiap pesan bisa hilang, tertunda, atau tiba dua kali.** Rancang operasi idempotent (B04, B11).
- **Bedakan "tidak ada jawaban" dari "jawaban gagal".** Timeout pada pembayaran berarti *tidak tahu*, bukan *gagal*; periksa status sebelum mencoba lagi.
- **Ukur sebelum menetapkan timeout.** Pakai latency p99 nyata ditambah margin, bukan angka bulat dari tebakan.
- **Uji partisi dengan sengaja.** Toxiproxy, `tc netem`, atau Chaos Mesh menunjukkan perilaku yang tidak pernah muncul di laptop.
- 🔐 **Kotak Keamanan:** kekeliruan ke-4 ("jaringan aman") berarti lalu lintas internal pun harus dienkripsi dan diautentikasi (mTLS, A11). API Toxiproxy di lab hanya diterbitkan ke `127.0.0.1:8474`; siapa pun yang bisa memanggilnya bisa memutus jaringan service-mu, jadi jangan pernah membukanya di jaringan bersama.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Kalau tidak menjawab, berarti mati" | Bisa lambat, terputus sebagian, atau hanya jawabannya yang hilang |
| "Partisi jaringan jarang terjadi" | Cukup 43 detik untuk menyebabkan gangguan 24 jam (GitHub 2018) |
| "Kuorum mencegah split-brain" | Kuorum yang dihitung dari pandangan masing-masing node tidak cukup; butuh suara per term atau fencing (lab, skenario lambat) |
| "Timeout lebih pendek selalu lebih baik" | Lebih banyak false positive dan failover yang tidak perlu |
| "Retry menyelesaikan masalah jaringan" | Retry tanpa idempotency menggandakan efek; retry tanpa backoff memperparah beban (I08) |

## 7. 🛠️ Hands-on (Go + Toxiproxy + Docker)

**Skenario:** tiga node Go (`a`, `b`, `c`) yang memilih leader dengan cara naif: leader adalah node hidup dengan nama terkecil. Semua lalu lintas antar-node lewat [Toxiproxy](https://github.com/Shopify/toxiproxy), sehingga kita bisa memutus atau memperlambat jalur tertentu. Klien di kedua sisi menulis ke node mana pun yang mengaku leader.
**Prasyarat:** Docker Desktop. Go tidak perlu dipasang; kode dikompilasi di dalam image. Lab memakai kurang dari 200 MB RAM.
**Struktur:** [lab/](lab/) berisi `cmd/node/main.go` (node dan detektor kegagalan), `cmd/alat/main.go` (mengatur Toxiproxy dan menjalankan skenario), `Dockerfile`, dan `docker-compose.yml`.

Ada dua mode:
- `MODE=naif`: node menjadi leader kalau dirinya yang terkecil di antara node yang ia lihat hidup.
- `MODE=kuorum`: syarat tambahan, node hanya boleh memutuskan siapa leader kalau ia melihat mayoritas (≥ 2 dari 3) node hidup. Kalau tidak, ia menolak tulisan.

Dua skenario gangguan:
- `partisi`: semua jalur antara `a` dan `b`/`c` diputus. `a` tetap hidup dan masih bisa dihubungi klien.
- `lambat`: hanya jawaban `a` untuk `b` yang tertunda 1,5 detik. `c` melihat `a` normal.

> 🔐 Hanya API Toxiproxy yang diterbitkan, ke `127.0.0.1:8474`.
> PowerShell: ganti `MODE=nilai docker compose ...` dengan `$env:MODE="nilai"; docker compose ...`.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke      # harus mencetak: smoke test LULUS
docker compose run --rm --no-deps alat status
```

### Langkah 2: Prediksi (tulis dulu!)
Untuk setiap kombinasi mode dan skenario, tebak: berapa lama ada lebih dari satu leader dalam 5 detik, dan berapa tulisan yang diterima node selain leader akhir.

### Langkah 3: Amati
```bash
for m in naif kuorum; do
  MODE=$m docker compose up -d --wait
  docker compose run --rm --no-deps alat skenario partisi
  docker compose run --rm --no-deps alat skenario lambat
done
```

| Mode | Skenario | Waktu dengan > 1 leader (dari 5 s) | Tulisan di `a` | Tulisan di `b` |
|---|---|---|---|---|
| naif | partisi | | | |
| naif | lambat | | | |
| kuorum | partisi | | | |
| kuorum | lambat | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Mode | Skenario | Waktu dengan > 1 leader (dari 5 s) | Tulisan di `a` | Tulisan di `b` |
|---|---|---|---|---|
| naif | partisi | ±3.750 ms (mulai ±930 ms) | 92 | 75 |
| naif | lambat | ±3.750 ms (mulai ±930 ms) | 92 | 75 |
| kuorum | partisi | ±150 ms (mulai ±820 ms) | 18 | 78 |
| kuorum | lambat | ±3.900 ms (mulai ±820 ms) | 93 | 78 |

Pengamatan:
- Sekitar 0,8–0,9 detik pertama, semua masih sepakat `a` leader; ini waktu yang dibutuhkan detektor (batas 1 detik dikurangi jarak ping terakhir).
- `kuorum` menolong saat partisi bersih: `a` mundur setelah 1 detik, tetapi sempat menerima 18 tulisan.
- `kuorum` **tidak** menolong saat hanya satu jalur lambat: `b` melihat `{b, c}`, `a` dan `c` melihat `{a, b, c}`. Dua node sama-sama yakin punya mayoritas.
- Setelah gangguan dihapus, `a` kembali menjadi leader di semua kasus, dan tulisan yang diterima `b` (75–78) bercabang dari data `a`. Node di lab tidak saling mereplikasi, jadi tulisan itu tidak pernah sampai ke `a`.

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
Setelah mengubah kode Go, bangun ulang dengan `docker compose up -d --build --wait` dan `docker compose build alat`.
1. **Timeout terlalu pendek.** Ubah `batasMati` di `cmd/node/main.go` menjadi 300 ms dan tambahkan latency 250 ms dengan jitter 100 ms di semua proxy lewat API Toxiproxy (lihat fungsi `skenario`). Berapa kali leader berganti dalam 30 detik tanpa ada node yang mati?
2. **Node benar-benar mati.** `docker compose stop a`. Bagaimana perilaku `b` dan `c` di kedua mode, dan apa bedanya dengan skenario `partisi` dari sudut pandang mereka?
3. **Leader lama yang tidak sadar.** Di mode `kuorum`, perbesar `batasMati` menjadi 3 detik. Berapa tulisan yang diterima `a` setelah partisi sebelum ia mundur?

### Langkah 5: Refleksi
- Mengapa skenario `partisi` dan `lambat` memberi hasil yang sama di mode naif, padahal di skenario `lambat` tidak ada node yang terputus?
- Apa yang harus ditambahkan agar dua node tidak bisa sama-sama merasa punya mayoritas? (Petunjuk: siapa yang memutuskan, dan bagaimana suara dihitung.)
- Kalau tulisan di `b` sudah dikonfirmasi ke klien, apa yang harus dilakukan setelah jaringan pulih?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** tambahkan fencing token. Setiap kali node menjadi leader, ia mengambil nomor dari penghitung bersama yang terus naik (boleh disimulasikan dengan service kecil terpisah), menyertakan nomor itu di setiap tulisan, dan penyimpanan bersama menolak tulisan dengan nomor lebih kecil dari yang terakhir dilihatnya. Ulangi skenario `lambat`: berapa tulisan yang ditolak penyimpanan?

## 8. 🧠 Cara Mengingat

- **Analogi:** telepon yang tidak diangkat. Kamu tidak tahu apakah temanmu sakit, sibuk, atau sinyalnya hilang; kamu hanya bisa menunggu lalu menebak.
- **Mnemonik delapan kekeliruan:** "**Jaringan** andal, **Latency** nol, **Bandwidth** tak terbatas, **Aman**, **Topologi** tetap, **Satu admin**, **Transport** gratis, **Homogen**": **JaLBA TSTH**.
- **Gambar mental:** diagram split-brain di 3.5.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Apa itu partial failure? | Sebagian sistem gagal sementara sisanya tetap berjalan tanpa tahu pasti apa yang terjadi |
| Lima model kegagalan? | Crash-stop, crash-recovery, omission, timing, Byzantine |
| Mengapa detektor kegagalan tidak bisa selalu benar? | Di jaringan asinkron, mati dan lambat terlihat sama: diam |
| Tradeoff timeout pendek? | Deteksi cepat, tetapi false positive dan failover tidak perlu |
| Apa itu split-brain? | Dua bagian klaster sama-sama menjadi pemimpin dan menerima tulisan |
| Mengapa "mayoritas yang aku lihat" belum cukup? | Node berbeda bisa melihat mayoritas berbeda; butuh suara per term |
| Fungsi fencing token? | Penyimpanan menolak tulisan dari leader dengan nomor lama |

## 9. ✅ Key Takeaways

1. Di sistem terdistribusi, kegagalan bersifat sebagian, dan node lain hanya melihat diam.
2. Delapan kekeliruan adalah daftar asumsi yang harus dibuang sebelum merancang.
3. Pilih model kegagalan secara sadar; kebanyakan sistem bisnis memakai crash-recovery tanpa Byzantine.
4. Setiap timeout adalah tebakan dengan tradeoff antara deteksi cepat dan alarm palsu.
5. Split-brain muncul saat lebih dari satu node boleh memutuskan; kuorum dari pandangan sendiri belum cukup, perlu pemungutan suara dengan term dan fencing (A03).

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Service pembayaran tidak menjawab dalam 5 detik. Apa kesimpulan yang benar?
   a) Pembayaran gagal · b) Pembayaran berhasil · c) Status tidak diketahui; periksa sebelum mencoba lagi · d) Server mati
2. Node restart karena kehabisan memori, lalu membaca WAL dari disk. Model kegagalannya?
   a) Crash-stop · b) Crash-recovery · c) Byzantine · d) Omission
3. GC pause 3 detik membuat node lain mengira leader mati. Ini contoh…
   a) Byzantine · b) Timing failure dan false positive detektor · c) Crash-stop · d) Kekeliruan bandwidth
4. Di lab skenario `lambat` mode `kuorum`, mengapa ada dua leader?
   a) Bug Toxiproxy · b) `b` dan `a` masing-masing melihat mayoritas yang berbeda · c) Mode kuorum tidak aktif · d) `c` mati
5. Alamat IP service lain ditulis di file konfigurasi dan rusak setelah deploy. Kekeliruan nomor berapa?
   a) 1 · b) 2 · c) 5 · d) 8

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Untuk masing-masing delapan kekeliruan, tulis satu kejadian nyata dari pengalamanmu atau dari post-mortem publik (dengan sumber) |
| ⭐⭐ Coding / Lab | Kerjakan "Rusakkan Sistemnya" nomor 1. Lalu ubah detektor agar butuh 3 ping gagal berturut-turut sebelum menganggap peer mati. Ukur ulang jumlah pergantian leader |
| ⭐⭐⭐ Desain | Toko Bu Sari memakai PostgreSQL primary + replika dengan failover otomatis antar dua data center. Rancang aturan failover yang mencegah kejadian seperti GitHub 2018: siapa yang memutuskan, berapa node, apa yang terjadi pada tulisan yang belum tereplikasi, dan kapan manusia harus dilibatkan |

**Debat A vs B:** *Pilihan A:* failover database otomatis dalam 30 detik. *Pilihan B:* failover manual oleh petugas jaga (rata-rata 10 menit). Untuk sistem pembayaran, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-c · 2-b · 3-b · 4-b · 5-c.

**Debat A vs B (analisis ringkas):** A memberi ketersediaan lebih tinggi dan tidak bergantung pada manusia yang sedang tidur, tetapi risiko split-brain dan kehilangan tulisan yang belum tereplikasi lebih besar, terutama saat jaringan hanya terganggu sebentar (GitHub 2018). B lebih lambat, tetapi manusia bisa memeriksa apakah primary benar-benar mati dan berapa data yang tertinggal. Untuk pembayaran, banyak tim memilih otomatis **di dalam** satu region (dengan replikasi sinkron dan konsensus, A03) dan manual **lintas** region (A08).

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Membedakan mati, lambat, terputus | |
| Model kegagalan dipilih secara sadar | |
| Timeout dengan alasan angka | |
| Split-brain dan cara pencegahannya | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Bagaimana mendeteksi bahwa sebuah node mati? | Heartbeat + timeout, beberapa kegagalan berturut-turut, phi accrual; tidak pernah pasti | "Ping saja" |
| 2 | Apa itu split-brain dan bagaimana mencegahnya? | Kuorum dengan suara per term, fencing token, satu penentu (etcd/ZooKeeper) | Tidak tahu fencing |
| 3 | Sebutkan kekeliruan sistem terdistribusi | Delapan kekeliruan dengan contoh akibat | Hanya menghafal daftar |
| 4 | Request ke service lain timeout. Apa yang kamu lakukan? | Status tidak diketahui; idempotency key, periksa status, retry dengan backoff | Langsung retry |

**Pertanyaan lanjutan ("bagaimana kalau…"):** node sengaja berbohong? Jam di dua node berbeda 5 detik (A02)? Partisi hanya satu arah?

## 12. 🔗 Lanjut Belajar

Bab berikutnya, **A02: Waktu & Urutan Kejadian**, membahas asumsi lain yang sering keliru: bahwa jam di setiap mesin menunjukkan waktu yang sama. Setelah itu **A03: Konsensus (Raft)** menjawab pertanyaan refleksi bab ini: bagaimana sekelompok node memilih satu leader dengan aman.

- Bacaan primer: ["October 21 post-incident analysis"](https://github.blog/news-insights/company-news/oct21-post-incident-analysis/) (GitHub, 2018); dokumentasi [Toxiproxy](https://github.com/Shopify/toxiproxy).
- Buku: Martin Kleppmann, *Designing Data-Intensive Applications* (O'Reilly, 2017), bab 8 "The Trouble with Distributed Systems". *[High confidence bahwa bab ini membahas partial failure, jaringan tidak andal, dan jam; nomor bab perlu dicek di edisi yang kamu pegang.]*
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian availability, fail-over, dan CAP
  → *system-design* (karanpratapsingh): bab "Availability" dan "CAP Theorem"
  → *system-design-101* (ByteByteGo): panduan tentang failover dan ketersediaan
  Ketiganya membahas failover dari sisi arsitektur; bab ini menambahkan model kegagalan dan percobaan split-brain yang terukur. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (telepon yang tidak diangkat). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (GitHub 2018). (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Kotak Keamanan: API Toxiproxy, jaringan internal tidak aman. (BL-09)
- [x] Lab Go (BL-01) dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
