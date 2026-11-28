# A03 — Konsensus: Raft

> **Level:** Advanced · **Estimasi:** Jalur Ringan ±4 jam, Jalur Dalam ±8 jam · **Prasyarat:** [A01](../01-kekeliruan-sistem-terdistribusi/README.md), [A02](../02-waktu-urutan-kejadian/README.md), [I01](../../02-intermediate/01-replikasi-database/README.md)
> **Status:** 🟠 DRAF. Kedua lab sudah dijalankan penulis di container Linux (Docker 29.9) pada 28-11-2026, tetapi belum diuji di mesin bersih 8 GB dan belum melewati pilot pembaca (BL-21).

> 🛤️ **Dua jalur (BL-22).** **Jalur Ringan:** baca teori, lalu jalankan etcd (yang memakai Raft) dan matikan leader-nya. Tidak ada kode Raft yang ditulis. **Jalur Dalam:** setelah Jalur Ringan, jalankan dan ubah Raft mini (±330 baris Go) yang memilih leader dan mereplikasi log. Bagian yang khusus Jalur Dalam ditandai 🔬.

**Checklist progres** (centang saat selesai):
- [ ] Tebak dulu
- [ ] Baca teori
- [ ] Lab Jalur Ringan (etcd)
- [ ] 🔬 Lab Jalur Dalam (Raft mini)
- [ ] Kuis cepat
- [ ] Latihan
- [ ] Flashcard diimpor

---

## 1. 🎯 Tujuan Belajar

A01 berakhir dengan pertanyaan: bagaimana sekelompok node memilih **satu** leader dengan aman, padahal mereka tidak bisa membedakan node mati dari node lambat? A02 menambahkan: bagaimana mereka sepakat tentang **urutan** tulisan tanpa jam yang bisa dipercaya? Konsensus menjawab keduanya.

Setelah bab ini, kita bisa:
1. **Menjelaskan** masalah konsensus dan mengapa kuorum mayoritas menjadi dasarnya.
2. **Menguraikan** tiga bagian Raft: pemilihan leader dengan term, replikasi log, dan aturan keamanan.
3. **Menghitung** toleransi kegagalan klaster berukuran N, dan menjelaskan mengapa ukuran ganjil disarankan.
4. **Mengamati** apa yang terjadi saat leader mati atau terisolasi, dan berapa lama tulisan berhenti.
5. **Memutuskan** kapan memakai layanan konsensus (etcd, ZooKeeper, Consul) dan kapan tidak perlu.

## 2. 🤔 Pemanasan: Tebak Dulu

Klaster tiga node memakai Raft. Leader-nya `n3`.

1. `n3` terputus dari dua node lain, tetapi masih hidup dan klien di sisinya masih menulis ke `n3`. Apakah tulisan itu berhasil?
2. Setelah jaringan pulih, `n3` punya dua entri di log-nya yang tidak dimiliki node lain. Apa yang terjadi dengan entri itu?
3. Di klaster etcd tiga node, leader dimatikan paksa (`kill`). Berapa lama klien tidak bisa menulis? Bagaimana kalau dimatikan dengan sopan (`stop`)?
4. Dua dari tiga node etcd mati. Apakah node yang tersisa masih menerima tulisan?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **Tidak.** `n3` menambahkan entri ke log-nya, tetapi tidak bisa mendapatkan konfirmasi dari mayoritas, jadi entri tidak pernah ter-commit dan klien menerima galat setelah batas waktu. Bandingkan dengan A01, di mana leader lama menerima tulisan.
2. **Dibuang.** Leader baru (`term` lebih tinggi) memaksa log `n3` sama dengan log-nya. Di lab: "membuang 2 entri yang tidak ter-commit mulai indeks 4", dan ketiga log identik. Klien tidak pernah diberi tahu bahwa entri itu berhasil, jadi tidak ada yang dijanjikan lalu hilang.
3. **`kill`: ±1,1–1,6 detik** di lab, sekitar satu election timeout (default etcd 1.000 ms) ditambah waktu klien pindah node. **`stop`: ±28 ms**, karena leader yang dimatikan dengan sopan memindahkan kepemimpinan sebelum berhenti (terlihat di log etcd: "starts to transfer leadership").
4. **Tidak.** Satu node bukan mayoritas dari tiga. Tulisan berhenti sampai satu node lain kembali (lab: jeda ±5,2 detik selama dua node mati). Klaster memilih konsistensi daripada ketersediaan (I04).

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Rapat RT Tanpa Ketua Tetap

Warga satu RT harus memutuskan urutan kegiatan bulan depan, tetapi mereka hanya bisa berkomunikasi lewat surat yang kadang terlambat atau hilang, dan beberapa warga sedang mudik. Aturan yang mereka sepakati:
- Setiap periode kepengurusan punya **nomor** (periode 1, 2, 3…). Nomor yang lebih besar selalu menang.
- Seorang warga menjadi ketua periode itu hanya kalau **lebih dari separuh** warga memilihnya, dan setiap warga hanya memberi satu suara per periode.
- Keputusan dianggap sah hanya setelah lebih dari separuh warga mencatatnya di buku mereka.
- Ketua lama yang baru pulang dan melihat surat dengan nomor periode lebih besar langsung mundur.

Karena dua kelompok "lebih dari separuh" selalu punya setidaknya satu anggota yang sama, tidak mungkin ada dua ketua sah di periode yang sama, dan keputusan yang sudah sah tidak mungkin dilupakan oleh ketua berikutnya. Itulah inti Raft.

> **Konsensus** adalah masalah membuat sekelompok node sepakat tentang satu nilai atau satu urutan nilai, meskipun sebagian node mati dan pesan bisa terlambat atau hilang. **Raft** adalah algoritma konsensus yang dirancang agar mudah dipahami, dengan toleransi kegagalan dan performa setara Paxos.

### 3.2 Kuorum Mayoritas

Klaster dengan N node butuh mayoritas `⌊N/2⌋ + 1` untuk memutuskan, sehingga tahan terhadap `⌊(N−1)/2⌋` node mati.

| Ukuran klaster | Mayoritas | Node boleh mati |
|---|---|---|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Klaster genap tidak menambah toleransi dibanding ganjil yang lebih kecil, tetapi menambah node yang harus menjawab. Karena itu dokumentasi etcd menyarankan jumlah anggota ganjil. Lebih banyak node juga berarti setiap tulisan menunggu lebih banyak konfirmasi; 3 atau 5 node adalah pilihan umum.

### 3.3 Tiga Bagian Raft

Setiap node berada di salah satu dari tiga peran: **follower**, **kandidat**, atau **leader**. Waktu dibagi menjadi **term** bernomor yang terus naik.

```mermaid
stateDiagram-v2
    [*] --> Follower
    Follower --> Kandidat: tidak mendengar leader\nselama election timeout
    Kandidat --> Kandidat: timeout lagi\n(term + 1, pilih ulang)
    Kandidat --> Leader: mendapat suara mayoritas
    Kandidat --> Follower: melihat term lebih besar\natau leader sah
    Leader --> Follower: melihat term lebih besar
```

**1. Pemilihan leader.**
- Leader mengirim heartbeat berkala (etcd: 100 ms). Follower yang tidak mendengar apa pun selama **election timeout** (etcd: 1.000 ms; Raft mini: acak 300–600 ms) menaikkan term, menjadi kandidat, memilih dirinya sendiri, dan meminta suara.
- Setiap node memberi paling banyak **satu suara per term**, dan hanya ke kandidat yang log-nya setidaknya semutakhir log-nya sendiri.
- Timeout diacak agar dua kandidat jarang mencalonkan diri bersamaan dan saling memecah suara.
- Node yang melihat term lebih besar dari miliknya langsung menjadi follower. Ini yang menyelesaikan skenario `lambat` di A01: leader lama tidak bisa bertahan karena setiap balasan membawa term baru.

**2. Replikasi log.**
- Klien hanya menulis ke leader. Leader menambahkan entri `(term, data)` ke log-nya dan mengirimnya ke follower bersama indeks dan term entri sebelumnya.
- Follower menolak kalau entri sebelumnya tidak cocok; leader mundur satu indeks dan mencoba lagi sampai menemukan titik yang sama, lalu menimpa sisa log follower.
- Entri **ter-commit** setelah tersimpan di mayoritas node. Baru setelah itu leader menjalankannya dan menjawab klien.

**3. Keamanan.**
- Karena suara hanya diberikan ke kandidat dengan log yang mutakhir, dan entri ter-commit ada di mayoritas, setiap leader baru pasti memiliki semua entri yang sudah ter-commit.
- Entri yang belum ter-commit (seperti `x1`, `x2` di lab) boleh dibuang, karena klien tidak pernah diberi tahu bahwa entri itu berhasil.
- Leader hanya meng-commit entri dari term-nya sendiri dengan menghitung replika; entri lama ikut ter-commit secara tidak langsung.

### 3.4 Apa yang Tidak Diselesaikan Raft

- **Ketersediaan saat mayoritas hilang:** tulisan berhenti. Ini pilihan sadar (CP dalam I04).
- **Throughput:** semua tulisan lewat satu leader dan menunggu mayoritas. Sistem besar membagi data ke banyak grup Raft (*multi-Raft*), satu grup per partisi (I02).
- **Node berbohong:** Raft berasumsi crash-recovery tanpa Byzantine (A01).
- **Gangguan dari node yang kembali:** node terisolasi terus menaikkan term-nya; saat kembali, term besarnya bisa memaksa leader sehat mundur. Implementasi produksi menambah tahap **PreVote** untuk mencegah ini. *[Medium confidence untuk detail implementasi; PreVote dijelaskan di disertasi Ongaro dan dipakai etcd.]*
- **Kebenaran implementasi:** algoritmanya terbukti benar, tetapi implementasinya bisa salah. Raft mini di bab ini tidak menyimpan term, suara, dan log ke disk, jadi node yang restart bisa memberi dua suara di term yang sama. Jangan memakainya di luar pembelajaran.

### 3.5 Kapan Dipakai, Kapan Tidak

Hampir tidak ada yang perlu mengimplementasikan Raft sendiri. Yang biasa dilakukan adalah **memakai** sistem yang sudah menjalankannya:
- **Penyimpanan konfigurasi dan koordinasi:** etcd (menyimpan seluruh data API server Kubernetes), Consul, ZooKeeper (memakai protokol ZAB yang serupa).
- **Leader election dan lock** untuk aplikasi: ambil *lease* di etcd, dengan fencing token dari revisi etcd (A01).
- **Database dengan replikasi konsensus:** CockroachDB, TiDB/TiKV, YugabyteDB, dan Kafka sejak KRaft. *[Medium confidence; periksa dokumentasi versi yang kamu pakai.]*

Tidak perlu kalau satu database primary dengan failover manual atau terkelola sudah memenuhi target ketersediaan (B09).

## 4. 🏭 Contoh Penerapan Nyata

**Raft.** Diego Ongaro dan John Ousterhout, "In Search of an Understandable Consensus Algorithm". Versi yang sedikit lebih pendek mendapat Best Paper Award di USENIX Annual Technical Conference 2014. Situs resmi [raft.github.io](https://raft.github.io/) menjelaskan Raft sebagai algoritma konsensus yang dirancang agar mudah dipahami, setara Paxos dalam toleransi kegagalan dan performa, dan memuat visualisasi interaktif serta daftar implementasi.

**etcd di balik Kubernetes.** Dokumentasi komponen Kubernetes menggambarkan etcd sebagai penyimpanan kunci-nilai yang konsisten dan sangat tersedia untuk semua data API server. Dokumentasi etcd v3.5 menyatakan klaster butuh mayoritas (kuorum) untuk menyetujui perubahan, memuat tabel toleransi kegagalan seperti di 3.2, dan menyebut heartbeat default 100 ms serta election timeout default 1.000 ms.
Sumber: [Kubernetes Components](https://kubernetes.io/docs/concepts/overview/components/); [etcd FAQ v3.5](https://etcd.io/docs/v3.5/faq/); [etcd Tuning v3.5](https://etcd.io/docs/v3.5/tuning/).

**Kasus nyata kegagalan:** GitHub 2018 (A01) melibatkan Orchestrator yang memakai Raft untuk memutuskan failover. Konsensus bekerja benar di antara node Orchestrator; masalahnya ada pada data MySQL yang belum tereplikasi. Konsensus untuk **siapa leader** tidak sama dengan konsensus untuk **data**.

☁️ **Di cloud:** etcd terkelola tersembunyi di balik layanan Kubernetes terkelola (EKS, GKE, AKS). Database dengan replikasi konsensus: Cloud Spanner (Paxos), CockroachDB Cloud (Raft). *[Medium confidence untuk protokol masing-masing; periksa dokumentasi resmi.]* Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Jangan menulis Raft sendiri untuk produksi.** Pakai etcd, Consul, ZooKeeper, atau pustaka matang (etcd/raft, hashicorp/raft).
- **Pilih 3 atau 5 node**, tersebar di zona berbeda. Lima node di satu rak tidak lebih tahan daripada satu rak.
- **Disk lambat membuat leader sering berganti.** Raft menyimpan log ke disk sebelum menjawab; etcd sangat sensitif terhadap latency fsync.
- **Election timeout jauh di atas latency antar-node**, dan heartbeat jauh di bawah election timeout.
- **Matikan node dengan sopan saat perawatan.** Di lab, `stop` hanya menghentikan tulisan ±28 ms, `kill` ±1,1–1,6 detik.
- **Klien harus mencoba node lain** dan tahu cara menemukan leader baru.
- 🔐 **Kotak Keamanan:** etcd menyimpan rahasia Kubernetes (Secret). Di produksi: aktifkan TLS antar-peer dan klien, autentikasi klien dengan sertifikat, enkripsi data saat diam (*encryption at rest*) untuk Secret, dan jangan pernah membuka port 2379/2380 ke jaringan publik. Lab ini memakai HTTP tanpa autentikasi dan tidak menerbitkan port apa pun ke mesin.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Lebih banyak node, lebih tahan" | 4 node tidak lebih tahan dari 3; dan setiap tulisan menunggu lebih banyak konfirmasi |
| "Raft membuat sistem selalu tersedia" | Tanpa mayoritas, tulisan berhenti (lab: ±5,2 detik saat dua node mati) |
| "Leader terisolasi tetap bisa menerima tulisan" | Ia menambah ke log-nya, tetapi tidak pernah ter-commit; klien menerima galat |
| "Entri yang dibuang setelah partisi berarti data hilang" | Entri itu tidak pernah dikonfirmasi ke klien, jadi tidak ada janji yang dilanggar |
| "Konsensus leader berarti data aman" | GitHub 2018: Orchestrator sepakat, tetapi data MySQL belum tereplikasi |

## 7. 🛠️ Hands-on

**Prasyarat:** Docker Desktop. Go tidak perlu dipasang. Masing-masing lab memakai kurang dari 300 MB RAM dan tidak menerbitkan port ke mesin.

> PowerShell: skrip latar belakang `( ... ) &` di bawah tidak berlaku. Jalankan perintah `alat tulis` di satu jendela, lalu perintah `kill`/`stop` di jendela lain dalam beberapa detik.

### Jalur Ringan: etcd Tiga Node

**Struktur:** [lab/ringan/](lab/ringan/) berisi `docker-compose.yml` (tiga node etcd v3.5.17) dan `cmd/alat/main.go` (klien Go yang memakai gateway HTTP/JSON etcd tanpa pustaka tambahan).

#### Langkah 1: Jalankan
Dari folder `lab/ringan/`:
```bash
docker compose up -d --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke     # harus mencetak: smoke test LULUS
docker compose run --rm --no-deps alat status
```

#### Langkah 2: Prediksi (tulis dulu!)
Tebak jeda terlama tanpa tulisan berhasil untuk: leader di-`kill`, leader di-`stop`, dan dua node di-`kill`.

#### Langkah 3: Amati
`alat tulis 10` menulis setiap 20 ms selama 10 detik dan pindah ke node lain kalau gagal. Bash:
```bash
L=$(docker compose run --rm --no-deps alat leader)
( docker compose run --rm --no-deps alat tulis 10 ) & sleep 4; docker compose kill $L; wait
docker compose up -d --wait        # hidupkan lagi, ulangi dengan 'stop' sebagai pengganti 'kill'
```
Untuk dua node: `docker compose kill etcd1 etcd2`, tunggu 4 detik, lalu `docker compose start etcd1`.

| Gangguan | Jeda terlama (ms) | Tulisan gagal | Leader baru |
|---|---|---|---|
| `kill` leader | | | |
| `stop` leader | | | |
| `kill` dua node, satu kembali setelah 4 s | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Gangguan | Jeda terlama (ms) | Tulisan gagal | Leader baru |
|---|---|---|---|
| `kill` leader (3 kali) | 1.107, 1.608, 1.627 | 4 (percobaan pertama) | node lain, term naik 1 |
| `stop` leader | 28 | 0 | node lain, term naik 1 |
| `kill` dua node, satu kembali setelah 4 s | 5.198 | 26 | etcd3 |

- `kill` mendekati election timeout etcd (1.000 ms) ditambah waktu deteksi dan pindah node.
- `stop` mengirim SIGTERM. Log etcd node itu mencatat `starts to transfer leadership to …` lalu `leadership transfer finished`, jadi node lain menjadi leader sebelum yang lama berhenti.
- Saat dua node mati, node yang tersisa menolak tulisan sampai mayoritas kembali.

</details>

### 🔬 Jalur Dalam: Raft Mini

**Struktur:** [lab/dalam/](lab/dalam/) berisi `cmd/raft/main.go` (±330 baris: pemilihan leader dengan term, replikasi log, commit mayoritas) dan `cmd/alat/main.go` (skenario). Endpoint `/putus?nyala=1` membuat node berhenti mengirim dan menolak semua RPC Raft, tetapi tetap menjawab klien: partisi yang sama seperti di A01.

#### Langkah 1: Jalankan
Dari folder `lab/dalam/`:
```bash
docker compose up -d --build --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke     # harus mencetak: smoke test LULUS
```

#### Langkah 2: Prediksi (tulis dulu!)
Skenario: tulis `a1..a3` ke leader; putus leader; tulis `x1, x2` ke leader lama dan `b1, b2` ke leader baru; pulihkan. Tebak isi log setiap node di setiap tahap, dan apakah `x1`, `x2` berhasil.

#### Langkah 3: Amati
```bash
docker compose run --rm --no-deps alat skenario
```

<details><summary>Hasil uji penulis (buka setelah mencatat prediksimu)</summary>

```
1) leader awal: n3 (ditemukan dalam 3 ms)
   menulis a1..a3 ke leader: semua ter-commit
  node term  peran     leader  commit  log
  n1   1     follower  n3      3       [a1 a2 a3]
  n2   1     follower  n3      3       [a1 a2 a3]
  n3   1     leader    n3      3       [a1 a2 a3]
2) n3 diputus dari dua node lain
   leader baru di sisi mayoritas: n2 (±377 ms setelah partisi)
   tulis x1 ke n3: ok=false (belum ter-commit (tidak ada mayoritas))
   tulis x2 ke n3: ok=false (belum ter-commit (tidak ada mayoritas))
   tulis b1 ke n2: ok=true (commit indeks 4)
   tulis b2 ke n2: ok=true (commit indeks 5)
  n1   2     follower  n2      4       [a1 a2 a3 b1 b2]
  n2   2     leader    n2      5       [a1 a2 a3 b1 b2]
  n3   1     leader    n3      3       [a1 a2 a3 x1 x2] (terputus)
3) partisi dipulihkan
  n1   2     follower  n2      5       [a1 a2 a3 b1 b2]
  n2   2     leader    n2      5       [a1 a2 a3 b1 b2]
  n3   2     follower  n2      5       [a1 a2 a3 b1 b2]
   leader akhir: n2; log ketiga node identik: true
   catatan n3:
     term 2: kembali menjadi follower
     term 2: mengikuti leader n2
     term 2: membuang 2 entri yang tidak ter-commit mulai indeks 4
```
Waktu sampai leader baru di empat percobaan: ±355, ±377, ±467, ±482 ms (election timeout acak 300–600 ms). Nama leader berubah antar-percobaan; polanya sama.

Perhatikan bahwa `n3` tetap menganggap dirinya leader selama terputus, persis seperti A01. Bedanya, ia tidak bisa meng-commit apa pun tanpa mayoritas, dan begitu melihat term 2 ia mundur dan membuang entri yang tidak ter-commit.

</details>

#### Langkah 4: 🔥 Rusakkan Sistemnya
Setelah mengubah kode Go, bangun ulang dengan `docker compose up -d --build --wait` dan `docker compose build alat`.
1. **Commit tanpa mayoritas.** Di `majukanCommit`, ubah syarat menjadi `jumlah >= 1`. Ulangi skenario. Apa yang terjadi pada `x1` dan `x2`, dan apa yang terjadi pada klien yang sudah menerima "commit"?
2. **Suara ganda.** Di handler `/vote`, hapus syarat `pilihan == "" || pilihan == a.Kandidat`. Jalankan `alat status` berulang kali sambil memutus dan memulihkan node. Bisakah dua leader muncul di term yang sama?
3. **Timeout tidak acak.** Ubah `acak()` agar selalu 300 ms. Berapa lama pemilihan sekarang, dan seberapa sering kandidat saling memecah suara?

#### Langkah 5: Refleksi
- Mengapa leader lama di lab tidak merusak data, padahal di A01 ia menerima puluhan tulisan?
- Mengapa entri `x1`, `x2` boleh dibuang, tetapi `b1`, `b2` tidak boleh?
- Di Jalur Ringan, mengapa `stop` jauh lebih cepat dari `kill`, dan kapan kamu tidak bisa memilih `stop`?

#### Langkah 6: Bersihkan
Di masing-masing folder:
```bash
docker compose down -v
```

**Tantangan ekstra (🔬):** simpan `term`, `pilihan`, dan `logR` ke file JSON setiap kali berubah dan baca saat start. Lalu `docker compose restart n1` di tengah skenario dan tunjukkan bahwa n1 tidak memberi dua suara di term yang sama. Tantangan kedua: tambahkan PreVote, lalu ukur apakah node yang kembali dari partisi masih memaksa leader sehat mundur.

## 8. 🧠 Cara Mengingat

- **Analogi:** rapat RT dengan nomor periode dan suara terbanyak; keputusan sah kalau sudah dicatat lebih dari separuh warga.
- **Mnemonik:** **TSL** → **T**erm menang kalau lebih besar, **S**atu suara per term, **L**og ter-commit di mayoritas.
- **Gambar mental:** diagram peran di 3.3 dan tabel kuorum di 3.2.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Rumus mayoritas dan toleransi untuk N node? | Mayoritas ⌊N/2⌋+1, tahan ⌊(N−1)/2⌋ node mati |
| Mengapa ukuran ganjil? | Genap tidak menambah toleransi, tetapi menambah node yang harus menjawab |
| Tiga peran Raft? | Follower, kandidat, leader |
| Kapan follower mencalonkan diri? | Tidak mendengar leader selama election timeout |
| Mengapa election timeout diacak? | Agar kandidat jarang mencalonkan diri bersamaan dan memecah suara |
| Kapan entri ter-commit? | Setelah tersimpan di mayoritas node |
| Mengapa leader baru pasti punya semua entri ter-commit? | Suara hanya untuk kandidat dengan log mutakhir, dan dua mayoritas selalu beririsan |
| Apa yang terjadi pada leader lama yang melihat term lebih besar? | Menjadi follower; entri yang tidak ter-commit ditimpa |

## 9. ✅ Key Takeaways

1. Konsensus membuat node sepakat tentang leader dan urutan tulisan, dengan mayoritas sebagai dasar: dua mayoritas selalu beririsan.
2. Raft = pemilihan dengan term dan satu suara per term + replikasi log + aturan keamanan.
3. Tulisan dikonfirmasi ke klien hanya setelah tersimpan di mayoritas; yang belum dikonfirmasi boleh dibuang.
4. Tanpa mayoritas, sistem berhenti menulis: pilihan konsistensi di atas ketersediaan.
5. Pakai etcd, Consul, ZooKeeper, atau database yang sudah memakai konsensus; jangan menulis sendiri.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Klaster 5 node. Berapa node boleh mati sambil tetap menerima tulisan?
   a) 1 · b) 2 · c) 3 · d) 4
2. Follower menerima AppendEntries dengan term 7, padahal term-nya 9. Apa yang dilakukannya?
   a) Menerima · b) Menolak dan membalas dengan term 9 · c) Menjadi kandidat · d) Mati
3. Mengapa klaster 4 node kurang efisien dibanding 3?
   a) Lebih lambat memilih · b) Toleransinya sama (1), tetapi butuh 3 konfirmasi · c) Raft tidak mendukung genap · d) Tidak ada bedanya
4. Leader terisolasi menerima tulisan dari klien. Klien itu akan…
   a) Mendapat konfirmasi sukses · b) Mendapat galat atau timeout karena tidak ada mayoritas · c) Datanya pasti tersimpan · d) Diarahkan ke Byzantine
5. Di etcd, mengapa `stop` leader hanya menghentikan tulisan ±28 ms?
   a) etcd tidak memakai Raft · b) Leader memindahkan kepemimpinan sebelum berhenti · c) Klien cache · d) Kebetulan

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Gambar urutan pesan Raft untuk: pemilihan di term 1, tiga tulisan, leader mati, pemilihan di term 2 yang dimenangkan node dengan log paling lengkap. Tandai kapan setiap entri ter-commit |
| ⭐⭐ Coding / Lab | Jalur Ringan: pakai etcd untuk leader election aplikasi (lease + transaksi `create_revision == 0`) dengan gateway HTTP/JSON. Jalankan dua proses, matikan pemegang lease, ukur berapa lama sampai proses lain mengambil alih. 🔬 Jalur Dalam: kerjakan tantangan ekstra (persistensi) |
| ⭐⭐⭐ Desain | Layanan pembayaran ingin "tepat satu worker memproses setiap batch settlement" di 3 zona. Rancang dengan etcd: lease, fencing token dari revisi etcd, apa yang terjadi saat worker GC pause melewati lease, dan apa yang terjadi saat zona etcd mayoritas hilang |

**Debat A vs B:** *Pilihan A:* PostgreSQL primary + replika dengan failover otomatis berbasis konsensus (misalnya Patroni + etcd). *Pilihan B:* database terdistribusi berbasis Raft (misalnya CockroachDB). Untuk toko online dengan 2 juta pesanan per hari, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-b · 3-b · 4-b · 5-b.

**Debat A vs B (analisis ringkas):** 2 juta pesanan per hari ≈ 23 tulisan per detik rata-rata, jauh di bawah kapasitas satu primary PostgreSQL (B10). A memakai teknologi yang dikenal tim, konsensus hanya untuk memilih primary, dan risiko utamanya data yang belum tereplikasi saat failover (atur replikasi sinkron ke satu replika). B memberi konsistensi kuat dan failover otomatis per partisi, tetapi setiap tulisan menunggu mayoritas lintas zona, latency lebih tinggi, dan tim harus belajar sistem baru. Untuk skala ini, A biasanya cukup; B layak saat data atau tulisan melampaui satu mesin atau dibutuhkan multi-region (A08).

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Kuorum dan toleransi dihitung benar | |
| Term dan satu suara per term dijelaskan | |
| Commit mayoritas dan pembuangan entri tidak ter-commit dijelaskan | |
| Tahu kapan memakai sistem konsensus yang ada | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Jelaskan Raft | Peran, term, pemilihan, replikasi log, commit mayoritas, keamanan | Hanya "ada leader" |
| 2 | Bagaimana mencegah split-brain? | Kuorum dengan suara per term, fencing token, layanan konsensus | "Heartbeat" saja |
| 3 | Berapa node etcd yang kamu pasang dan mengapa? | 3 atau 5, ganjil, beda zona, disk cepat | "Sebanyak mungkin" |
| 4 | Bagaimana mengimplementasikan distributed lock? | Lease di etcd/ZooKeeper + fencing token; bukan lock Redis tunggal untuk kebenaran | Tidak tahu masalah GC pause |

**Pertanyaan lanjutan ("bagaimana kalau…"):** klaster di 3 region dengan latency 80 ms? Membaca dari follower (linearizable read vs stale read)? Menambah node tanpa downtime?

## 12. 🔗 Lanjut Belajar

Bab berikutnya, **A04: Distributed Transactions (2PC, Saga, Outbox, CDC)**, membahas masalah yang tidak diselesaikan konsensus di dalam satu grup: bagaimana menjaga konsistensi **lintas** service dan database yang berbeda.

- Bacaan primer: [raft.github.io](https://raft.github.io/) (makalah, visualisasi, daftar implementasi); [etcd FAQ v3.5](https://etcd.io/docs/v3.5/faq/); [etcd Tuning v3.5](https://etcd.io/docs/v3.5/tuning/).
- Buku: Martin Kleppmann, *Designing Data-Intensive Applications*, bagian "Consistency and Consensus". *[High confidence untuk topik; nomor bab perlu dicek di edisimu.]*
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): tidak membahas Raft secara khusus; bagian fail-over dan replikasi
  → *system-design* (karanpratapsingh): bagian "Distributed Consensus" dan "Leader Election" *[perlu verifikasi judul bagian]*
  → *system-design-101* (ByteByteGo): panduan tentang konsensus dan leader election *[perlu verifikasi]*
  Bab ini lebih dalam dari ketiganya dengan dua lab yang terukur. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (rapat RT dengan nomor periode). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Raft 2014, dokumentasi etcd v3.5 dan Kubernetes). (BL-06)
- [x] Jalur Ringan dan Jalur Dalam. (BL-22)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Kotak Keamanan: etcd menyimpan Secret, TLS, port. (BL-09)
- [x] Kedua lab Go (BL-01) dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
