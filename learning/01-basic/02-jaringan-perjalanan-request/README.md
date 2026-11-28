# B02 — Jaringan & Perjalanan Sebuah Request

> **Level:** Basic · **Estimasi:** ±5 jam · **Prasyarat:** [B01](../01-cara-berpikir-system-design/README.gaya-hibrida.md)
> **Status:** 🟠 DRAF. Lab sudah dijalankan penulis di container Linux (Docker 29.9) pada 28-11-2026, tetapi belum diuji di mesin bersih 8 GB dan belum melewati pilot pembaca (BL-21). Angka di bagian 7 adalah hasil satu mesin, bukan patokan.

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

Di B01 kita menghitung waktu kerja server. Pengguna merasakan hal lain: waktu sejak mereka menekan tombol sampai halaman muncul. Di antara keduanya ada jaringan, dan sering kali jaringanlah yang memakan waktu paling banyak.

Setelah bab ini, kita bisa:
1. **Menjelaskan** langkah-langkah sebuah request HTTPS: DNS, TCP, TLS, lalu HTTP.
2. **Menghitung** berapa kali bolak-balik (*round trip*) yang dibutuhkan sebelum byte pertama halaman tiba.
3. **Mengukur** waktu tiap fase dengan `curl -w` dan membaca hasilnya.
4. **Menjelaskan** mengapa memakai ulang koneksi dan TLS 1.3 menghemat waktu.
5. **Membedakan** waktu kerja server dari waktu tunggu jaringan saat ada keluhan "halaman lambat".

## 2. 🤔 Pemanasan: Tebak Dulu

Toko online Bu Sari kini punya server di Jakarta. Server itu sangat cepat: setiap halaman selesai diproses dalam **20 ms**. Seorang pelanggan di Jayapura mengeluh halaman pertama terasa lambat, sekitar setengah detik, padahal halaman berikutnya terasa jauh lebih cepat.

Tulis jawabanmu sebelum lanjut:
1. Kalau server hanya butuh 20 ms, ke mana perginya sisa waktu itu?
2. Mengapa halaman pertama lebih lambat daripada halaman kedua?
3. Apakah membeli server dua kali lebih cepat akan menyelesaikan keluhan ini?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **Ke jaringan.** Sebelum server bisa mulai bekerja, browser harus mencari alamat server (DNS), membuka koneksi (TCP), lalu menyepakati enkripsi (TLS). Setiap langkah butuh paling tidak satu kali bolak-balik Jayapura–Jakarta. Kalau satu bolak-balik sekitar 100 ms, empat bolak-balik sudah 400 ms (bagian 3.2).
2. Halaman kedua biasanya **memakai ulang koneksi** yang sudah terbuka, dan alamat server sudah tersimpan di cache DNS. Yang tersisa hanya satu bolak-balik untuk request itu sendiri.
3. **Hampir tidak.** Menghemat 10 ms di server tidak banyak berarti kalau 400 ms habis di jaringan. Ini contoh bottleneck dari B01: perbaikilah bagian yang paling lambat, bukan bagian yang paling mudah dibeli.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Apa yang Rusak Kalau Kita Mengabaikan Jaringan?

Bayangkan kamu memesan barang lewat kurir antarkota. Gudang penjual hanya butuh 5 menit untuk mengemas barang, tetapi kurirnya butuh dua hari di jalan. Mempercepat gudang menjadi 2 menit tidak akan membuat pelanggan senang.

Banyak tim software terjebak di sini. Mereka mengoptimalkan kode dan query database karena itu yang terlihat di log server, sementara pengguna menunggu di jalan raya antara browser dan server. Log server tidak pernah mencatat waktu itu, karena server baru tahu ada request setelah request itu tiba.

> **Round trip time (RTT)** adalah waktu yang dibutuhkan pesan untuk pergi dari klien ke server lalu kembali lagi. RTT ditentukan oleh jarak, kualitas jalur, dan jumlah perangkat jaringan di tengah. Kode kita tidak bisa mengubahnya; kita hanya bisa **mengurangi berapa kali kita membayarnya**.

### 3.2 Konsep Inti

#### Empat Langkah Sebelum Halaman Tiba

Saat browser membuka `https://toko-bu-sari.id/produk` untuk pertama kali, terjadi urutan berikut:

| Langkah | Apa yang terjadi | Biaya kasar |
|---|---|---|
| 1. **DNS** (*Domain Name System*) | Browser bertanya "berapa alamat IP `toko-bu-sari.id`?" ke resolver DNS. Jawabannya disimpan sementara (*cache*) selama TTL | 0 RTT kalau sudah ada di cache, ±1 RTT ke resolver kalau belum (bisa lebih bila resolver juga harus bertanya ke server lain) |
| 2. **TCP** (*Transmission Control Protocol*) | Klien dan server berjabat tangan tiga kali (SYN, SYN-ACK, ACK) untuk membuka jalur yang andal: data tiba berurutan dan yang hilang dikirim ulang | 1 RTT |
| 3. **TLS** (*Transport Layer Security*) | Klien dan server menyepakati kunci enkripsi dan klien memeriksa sertifikat server. Inilah huruf "S" di HTTPS | TLS 1.2: 2 RTT. TLS 1.3: 1 RTT |
| 4. **HTTP** | Klien mengirim request, server bekerja, lalu mengirim jawaban | 1 RTT + waktu kerja server |

```mermaid
sequenceDiagram
    participant B as Browser
    participant D as Resolver DNS
    participant S as Server
    B->>D: alamat toko-bu-sari.id?
    D-->>B: 203.0.113.10 (simpan selama TTL)
    B->>S: TCP SYN
    S-->>B: SYN-ACK
    B->>S: ACK + TLS ClientHello
    S-->>B: TLS ServerHello, sertifikat, Finished
    B->>S: TLS Finished + GET /produk
    Note over S: server bekerja 20 ms
    S-->>B: 200 OK + HTML
```

Diagram di atas memakai TLS 1.3. Hitung panah yang pergi dan kembali: untuk koneksi baru, byte pertama halaman tiba setelah sekitar **3 RTT ditambah waktu kerja server** (belum termasuk DNS). Dengan RTT 100 ms dan server 20 ms, itu sekitar 320 ms. Server kita hanya menyumbang 6% dari waktu tunggu.

#### Memakai Ulang Koneksi

Membuka koneksi itu mahal, jadi HTTP/1.1 secara default membiarkan koneksi tetap terbuka (*keep-alive*) untuk request berikutnya. Request kedua lewat koneksi yang sama hanya membayar **1 RTT + waktu server**. Itulah sebabnya halaman kedua di Pemanasan terasa cepat.

HTTP/2 melangkah lebih jauh: banyak request berjalan bersamaan di atas satu koneksi (*multiplexing*), sehingga browser tidak perlu membuka enam koneksi paralel seperti di HTTP/1.1. HTTP/3 berjalan di atas QUIC (berbasis UDP) dan menggabungkan jabat tangan transport dan TLS menjadi satu, sehingga koneksi baru bisa siap dalam 1 RTT.

#### Satu Hal Lagi: Kecepatan Cahaya

RTT punya batas bawah fisik. Cahaya di kabel serat optik merambat sekitar 200.000 km per detik, atau sekitar 1 ms per 200 km. Jarak Jakarta–Jayapura sekitar 3.700 km garis lurus, jadi satu arah paling cepat ±18 ms dan bolak-balik ±37 ms. Itu batas teoretis. Jalur kabel sungguhan berbelok dan melewati banyak router, jadi RTT nyata lebih besar. Tidak ada uang yang bisa membeli RTT di bawah batas ini; satu-satunya cara adalah **memindahkan server lebih dekat ke pengguna**, yang akan kita bahas di I10 (CDN) dan A08 (multi-region).

### 3.3 Variasi dan Tradeoff

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **HTTP tanpa TLS** | Hemat 1–2 RTT per koneksi baru | Isi bisa dibaca dan diubah siapa pun di jalur. Browser menandainya "tidak aman" | Hanya jaringan internal yang terkontrol, dan itu pun makin jarang dibenarkan |
| **HTTPS dengan TLS 1.2** | Didukung hampir semua klien lama | 2 RTT untuk jabat tangan | Klien lama yang belum mendukung TLS 1.3 |
| **HTTPS dengan TLS 1.3** | 1 RTT, cipher lama yang lemah dibuang | Klien yang sangat lama tidak bisa tersambung | Default untuk layanan baru |
| **TLS 1.3 0-RTT** (lanjutan sesi) | Klien yang pernah tersambung bisa mengirim data tanpa menunggu | Data awal bisa diputar ulang (*replay*) oleh penyerang | Hanya request yang aman diulang, misalnya GET yang tidak mengubah data |
| **Koneksi baru tiap request** | Sederhana | Membayar TCP + TLS setiap kali | Hampir tidak pernah; ini biasanya kesalahan konfigurasi |
| **Koneksi dipakai ulang** (keep-alive, pool) | Request berikutnya hanya 1 RTT | Koneksi terbuka memakai memori di server dan perlu batas waktu | Default untuk browser dan klien antar-service |

### 3.4 Angka yang Perlu Diingat

*Ini perkiraan orde besaran. Ukur sendiri di jaringanmu (BL-15).*

| Besaran | Nilai kasar | Asal angka |
|---|---|---|
| Kecepatan cahaya di serat optik | ±200.000 km/detik, atau ±1 ms per 200 km satu arah | Fisika; RTT nyata selalu lebih besar |
| RTT di dalam satu mesin atau satu jaringan Docker | di bawah 1 ms | Terlihat di lab |
| Jabat tangan sebelum byte pertama (koneksi baru, HTTPS, TLS 1.3) | 3 RTT + kerja server | TCP 1 + TLS 1 + HTTP 1 |
| Sama, dengan TLS 1.2 | 4 RTT + kerja server | TCP 1 + TLS 2 + HTTP 1 |
| Request lewat koneksi yang dipakai ulang | 1 RTT + kerja server | Tanpa jabat tangan |

> 🔎 **Naik Level (opsional):** TCP tidak langsung mengirim data dengan kecepatan penuh. Ia mulai pelan lalu menaikkan laju setiap kali kiriman berhasil (*slow start*). Akibatnya, mengunduh berkas besar lewat koneksi baru butuh beberapa RTT tambahan sebelum mencapai kecepatan penuh. Cari istilah "TCP slow start" dan "initial congestion window", lalu pikirkan mengapa halaman pertama yang berukuran kecil lebih cepat tampil daripada halaman yang memuat gambar besar di awal.

## 4. 🏭 Contoh Penerapan Nyata

**Google dan biaya 100–400 ms (2009).** Google menguji dampak keterlambatan dengan sengaja memperlambat halaman hasil pencarian bagi sebagian pengguna sebesar 100 sampai 400 ms. Hasilnya, jumlah pencarian per pengguna turun 0,2% sampai 0,6%. Efeknya makin besar semakin lama pengguna terpapar, dan pada kelompok 400 ms jumlah pencarian masih di bawah kelompok kontrol beberapa waktu setelah keterlambatan dihentikan. Pelajaran untuk kita: ratusan milidetik, yang ukurannya sama dengan beberapa RTT, sudah cukup untuk mengubah perilaku pengguna.
Sumber: Jake Brutlag, ["Speed Matters"](https://research.google/blog/speed-matters/), Google Research Blog, 23 Juni 2009, dan laporan PDF ["Speed Matters for Google Web Search"](https://services.google.com/fh/files/blogs/google_delayexp.pdf) (2009). Angka di blog dan di PDF sedikit berbeda untuk kelompok 400 ms; rujuk PDF untuk angka pastinya.

**Cloudflare dan TLS 1.3 (2018).** Saat TLS 1.3 diterbitkan sebagai RFC 8446, Cloudflare menjelaskan perubahan terpentingnya bagi kecepatan: jabat tangan baru turun dari dua RTT di TLS 1.2 menjadi satu RTT, karena klien langsung mengirim bagian kuncinya di pesan pertama. Untuk klien yang pernah tersambung, TLS 1.3 juga menawarkan 0-RTT, dengan catatan data awal itu bisa diputar ulang sehingga hanya cocok untuk request yang aman diulang. Lab di bagian 7 menunjukkan selisih yang sama: TLS 1.2 menghabiskan sekitar dua kali waktu TLS 1.3.
Sumber: Cloudflare Blog, ["A Detailed Look at RFC 8446 (a.k.a. TLS 1.3)"](https://blog.cloudflare.com/rfc-8446-aka-tls-1-3/), 10 Agustus 2018, dan ["Introducing Zero Round Trip Time Resumption (0-RTT)"](https://blog.cloudflare.com/introducing-0-rtt/).

☁️ **Di cloud:** resolver dan zona DNS dikelola dengan Route 53 (AWS), Cloud DNS (GCP), atau Azure DNS. Sertifikat TLS biasanya dipasang di load balancer terkelola (lihat B08), lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Ukur dari sisi klien.** Log server hanya melihat waktu kerja server. Pakai `curl -w`, tab Network di DevTools browser, atau pengukuran dari pengguna sungguhan untuk melihat seluruh perjalanan.
- **Hitung RTT sebelum mengoptimalkan kode.** Kalau halaman butuh 4 RTT dan RTT-nya 100 ms, 400 ms itu tidak akan hilang dengan mempercepat query.
- **Pastikan koneksi dipakai ulang.** Di kode antar-service, buat satu klien HTTP (dengan *connection pool*) lalu pakai berulang. Membuat klien baru di setiap request adalah penyebab latency tinggi yang sangat umum.
- **Aktifkan TLS 1.3 dan HTTP/2** di load balancer atau reverse proxy. Biasanya hanya satu baris konfigurasi.
- **Kurangi jumlah domain berbeda** di satu halaman. Setiap domain baru berarti DNS, TCP, dan TLS sendiri.
- **Perhatikan TTL DNS.** TTL panjang membuat lookup jarang terjadi, tetapi perubahan alamat butuh waktu lama untuk menyebar. TTL pendek kebalikannya. Turunkan TTL beberapa hari sebelum rencana pindah server.
- 🔐 **Kotak Keamanan:** skrip lab memakai `curl -k` karena sertifikatnya *self-signed* (dibuat sendiri, tidak ditandatangani otoritas tepercaya). Opsi itu mematikan pemeriksaan sertifikat, sehingga klien tidak bisa membedakan server asli dari penyamar. **Jangan pernah** mematikan verifikasi sertifikat di kode produksi, termasuk "sementara" untuk mengatasi error. Perbaiki sertifikatnya.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Server kita cepat, jadi aplikasi kita cepat" | Pengguna merasakan waktu server **ditambah** beberapa RTT. Untuk pengguna jauh, RTT sering lebih besar daripada waktu server |
| "Bandwidth besar menyelesaikan masalah lambat" | Bandwidth menentukan seberapa cepat data besar mengalir. Halaman kecil lebih dipengaruhi jumlah RTT dan jarak |
| "HTTPS membuat situs jauh lebih lambat" | Biayanya 1 RTT tambahan per koneksi baru dengan TLS 1.3, dan nol untuk koneksi yang dipakai ulang. Enkripsinya sendiri murah di CPU modern |
| "DNS itu instan" | Lookup pertama bisa butuh beberapa RTT ke beberapa server DNS. Ia cepat hanya karena di-cache |
| "Mengubah alamat DNS langsung berlaku untuk semua orang" | Resolver di seluruh dunia menyimpan jawaban lama sampai TTL-nya habis |
| "Waktu di log server = waktu yang dirasakan pengguna" | Log server tidak bisa melihat DNS, jabat tangan, dan perjalanan data kembali ke klien |

## 7. 🛠️ Hands-on (Python + Docker)

**Skenario:** satu server cepat (20 ms per halaman) yang bisa diakses langsung atau lewat **Toxiproxy**, perantara yang bisa menambah jeda jaringan buatan. Kita mengukur setiap fase request dan membuktikan berapa RTT yang dibayar.
**Prasyarat:** Docker Desktop (lab memakai kurang dari 300 MB RAM). Tidak perlu memasang Python atau curl karena semuanya berjalan di container.
**Struktur:** [lab/](lab/) berisi `server.py` (HTTP di port 8080 dan HTTPS di 8443), `toxiproxy.json` (perantara di port 9080 dan 9443), dan folder `skrip/` (`ukur.sh`, `jeda.sh`, `smoke_test.sh`).

```mermaid
flowchart LR
    K[klien curl] -->|langsung| S[server :8080 / :8443]
    K -->|lewat jeda buatan| T[Toxiproxy :9080 / :9443] --> S
```

> 🔐 Port hanya diterbitkan ke `127.0.0.1`. Sertifikat dibuat otomatis saat build dan tidak disimpan di repositori.
> 📊 **Cara membaca hasil:** `ukur.sh` mengulang tiap pengukuran 7 kali setelah pemanasan dan melaporkan median. Bandingkan **selisih antar-skenario**, bukan angka mutlaknya.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose run --rm --no-deps klien smoke_test.sh     # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Kita akan memasang jeda dengan **RTT 100 ms** di Toxiproxy. Untuk request HTTPS lewat Toxiproxy, perkirakan berapa ms untuk fase TLS, berapa untuk TTFB, dan berapa totalnya. Lalu perkirakan apa yang berubah kalau koneksi dipakai ulang.

### Langkah 3: Amati
```bash
docker compose run --rm --no-deps klien ukur.sh http://server:8080/halaman
docker compose run --rm --no-deps klien ukur.sh https://server:8443/halaman
docker compose run --rm --no-deps klien jeda.sh tambah 100
docker compose run --rm --no-deps klien ukur.sh http://toxiproxy:9080/halaman
docker compose run --rm --no-deps klien ukur.sh https://toxiproxy:9443/halaman
docker compose run --rm --no-deps klien ukur.sh https://toxiproxy:9443/halaman 7 pakai-ulang
```

Isi tabel dengan median dari keluaran:

| Skenario | TLS (ms) | TTFB (ms) | Total (ms) |
|---|---|---|---|
| HTTP langsung | | | |
| HTTPS langsung | | | |
| HTTP, RTT 100 ms | | | |
| HTTPS, RTT 100 ms | | | |
| HTTPS, RTT 100 ms, koneksi dipakai ulang | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

Diukur sekali di container Linux pada 28-11-2026. Mesinmu akan berbeda; yang penting arah dan selisihnya.

| Skenario | TLS (ms) | TTFB (ms) | Total (ms) |
|---|---|---|---|
| HTTP langsung | 0 | 20,8 | 21,7 |
| HTTPS langsung | 4,4 | 20,9 | 26,1 |
| HTTP, RTT 100 ms | 0 | 122,6 | 123,6 |
| HTTPS, RTT 100 ms | 106,2 | 123,3 | 230,7 |
| HTTPS, RTT 100 ms, koneksi dipakai ulang | 0 | 122,1 | 122,2 |
| HTTPS TLS 1.2, RTT 100 ms (Langkah 4) | 207,5 | 122,1 | 330,7 |

Fase TLS menghabiskan sekitar 1 RTT, TTFB sekitar 1 RTT + 20 ms kerja server, dan koneksi yang dipakai ulang menghapus seluruh biaya TLS.

</details>

> ⚠️ **Keterbatasan lab:** fase **TCP** selalu terlihat hampir nol, juga lewat Toxiproxy. Toxiproxy menerima koneksi TCP dari klien seketika di dalam jaringan Docker, lalu baru menambah jeda pada data yang lewat. Di internet sungguhan, jabat tangan TCP juga membayar 1 RTT. Simulasi yang lebih setia ada di Naik Level `tc`/`netem` (khusus Linux, BL-17).

### Langkah 4: 🔥 Rusakkan Sistemnya
1. **Turunkan ke TLS 1.2.** Prediksi dulu fase TLS-nya, lalu:
   ```bash
   TLS_MAX=TLSv1_2 docker compose up -d --wait
   docker compose run --rm --no-deps klien ukur.sh https://toxiproxy:9443/halaman
   ```
   (PowerShell: `$env:TLS_MAX="TLSv1_2"; docker compose up -d --wait`.) Kembalikan dengan `docker compose up -d --wait` tanpa variabel.
2. **Jadikan pengguna sangat jauh.** `jeda.sh tambah 300` meniru RTT antarbenua. Ukur HTTPS dengan koneksi baru dan dengan `pakai-ulang`. Berapa persen waktu total yang berasal dari server sekarang?
3. **Matikan servernya.** `docker compose stop server`, lalu jalankan `ukur.sh` ke Toxiproxy. Apa yang dilaporkan curl, dan di fase mana kegagalan terjadi? Hidupkan lagi dengan `docker compose start server`.
   <details><summary>Yang penulis lihat</summary>

   `ukur.sh` mencetak `GAGAL: 7 dari 7 request`, dan curl melaporkan `(35) TLS connect error`. Koneksi TCP ke Toxiproxy tetap berhasil karena Toxiproxy masih hidup. Kegagalan baru muncul saat Toxiproxy mencoba meneruskan ke server yang mati, sehingga jabat tangan TLS terputus. Pengguna sungguhan akan melihat error koneksi, bukan halaman 500 dari server. Pelajaran ini kembali di B08: perantara di tengah (load balancer, proxy) bisa menyembunyikan di mana kerusakan sebenarnya terjadi.

   </details>

### Langkah 5: Refleksi
- Fase mana yang berubah saat jeda ditambah, dan fase mana yang tidak? Cocokkan dengan tabel di 3.2.
- Dengan RTT 100 ms, berapa persen waktu total yang dipakai server untuk bekerja? Apa artinya bagi tim yang hanya memantau log server?
- Mengapa `pakai-ulang` menghapus biaya TLS tetapi tidak bisa menghapus TTFB?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** tambahkan endpoint `/gambar` yang mengirim 2 MB data, lalu ukur fase "unduh" dengan dan tanpa jeda. Apakah waktu unduh naik sebanding dengan RTT? Hubungkan dengan Naik Level *slow start* di 3.4.

## 8. 🧠 Cara Mengingat

- **Analogi:** mengirim surat ke kantor yang belum pernah kamu datangi. Pertama cari alamatnya di buku telepon (DNS). Lalu telepon dulu untuk memastikan ada yang menerima (TCP). Lalu sepakati kata sandi agar suratmu tidak dibaca orang lain (TLS). Baru setelah itu kirim pesanannya (HTTP). Kiriman berikutnya ke kantor yang sama tidak perlu tiga langkah pertama lagi.
- **Mnemonik:** **D-T-T-H** → **D**NS, **T**CP, **T**LS, **H**TTP. "Dulu Telepon, Tukar kunci, Habis itu pesan."
- **Gambar mental:** diagram urutan di 3.2, lalu hitung panah bolak-baliknya: 1 TCP, 1 TLS, 1 HTTP.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Apa itu RTT? | Waktu pesan pergi dari klien ke server dan kembali lagi |
| Berapa RTT untuk jabat tangan TCP? | 1 RTT |
| Berapa RTT jabat tangan TLS 1.2 dan TLS 1.3? | TLS 1.2: 2 RTT. TLS 1.3: 1 RTT |
| Berapa RTT sebelum byte pertama untuk koneksi HTTPS baru dengan TLS 1.3 (tanpa DNS)? | Sekitar 3 RTT + waktu kerja server |
| Mengapa request kedua lebih cepat? | Koneksi dipakai ulang (keep-alive) dan DNS sudah di-cache; tersisa 1 RTT + waktu server |
| Apa risiko 0-RTT di TLS 1.3? | Data awal bisa diputar ulang, jadi hanya untuk request yang aman diulang |
| Apa arti TTL di DNS? | Berapa lama jawaban DNS boleh disimpan sebelum ditanyakan ulang |
| Batas bawah RTT untuk jarak 1.000 km lewat serat optik? | Sekitar 10 ms (1 ms per 200 km satu arah, dikali dua) |

## 9. ✅ Key Takeaways

1. Waktu yang dirasakan pengguna adalah waktu server ditambah sejumlah RTT. Untuk pengguna yang jauh, RTT sering mendominasi.
2. Koneksi HTTPS baru dengan TLS 1.3 membayar sekitar 3 RTT sebelum byte pertama tiba, dan TLS 1.2 sekitar 4 RTT.
3. Memakai ulang koneksi menurunkan biaya request berikutnya menjadi 1 RTT. Pastikan kode kita memakai *connection pool*.
4. RTT punya batas bawah fisik. Cara mengalahkannya adalah mendekatkan server ke pengguna.
5. DNS cepat karena di-cache. TTL menentukan seberapa cepat perubahan alamat menyebar.
6. Ukur dari sisi klien. Log server tidak melihat waktu yang hilang di jaringan.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Koneksi HTTPS baru memakai TLS 1.3, RTT 50 ms, server bekerja 10 ms, DNS sudah di-cache. Perkiraan waktu sampai byte pertama?
   a) 60 ms · b) 110 ms · c) 160 ms · d) 210 ms
2. Mana yang **tidak** mengurangi jumlah RTT untuk pengguna yang kembali?
   a) Keep-alive · b) Cache DNS · c) Server dengan CPU dua kali lebih cepat · d) TLS 1.3
3. Kamu mengganti alamat IP server, tetapi sebagian pengguna masih diarahkan ke server lama selama berjam-jam. Penyebab paling mungkin?
   a) TLS · b) TTL DNS yang panjang · c) TCP slow start · d) Keep-alive
4. Mengapa 0-RTT di TLS 1.3 tidak cocok untuk request "kirim pembayaran"?
   a) Terlalu lambat · b) Data awal bisa diputar ulang sehingga pembayaran bisa terjadi dua kali · c) Tidak terenkripsi · d) Butuh HTTP/3
5. Log server menunjukkan semua request selesai di bawah 30 ms, tetapi pengguna di luar negeri mengeluh lambat. Langkah pertama yang tepat?
   a) Optimalkan query · b) Ukur dari sisi klien dan hitung RTT-nya · c) Tambah server · d) Ganti bahasa pemrograman

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Gambar diagram urutan untuk koneksi HTTPS baru dengan TLS 1.2, lalu tandai setiap RTT. Berapa totalnya sampai byte pertama? |
| ⭐⭐ Coding / Lab | Jalankan `ukur.sh` ke situs sungguhan dari laptopmu (bukan dari container), misalnya `curl -w` ke dua situs di negara berbeda. Hitung RTT kasarnya dari fase TCP. Apakah sesuai dengan perkiraan jarak di 3.2? |
| ⭐⭐⭐ Desain | Toko Bu Sari punya 30% pelanggan di Papua dan 70% di Jawa, dengan server di Jakarta. Halaman produk memuat HTML, 3 file CSS/JS dari domain yang sama, dan 10 gambar dari domain lain. Tuliskan tiga perubahan yang mengurangi jumlah RTT untuk kunjungan pertama, beserta perkiraan penghematannya |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar perjalanan request HTTPS pertama dari browser ke server: DNS, TCP, TLS 1.3, HTTP. Tulis jumlah RTT di setiap panah dan hitung totalnya untuk RTT 80 ms dan server 20 ms. Lalu gambar versi request kedua.

**Debat A vs B:** *Pilihan A:* pindahkan server ke Makassar agar lebih dekat ke rata-rata pelanggan. *Pilihan B:* tetap di Jakarta, tetapi aktifkan TLS 1.3, HTTP/2, dan satukan semua aset ke satu domain. Untuk toko dengan pelanggan di Papua dan Jawa seperti di latihan ⭐⭐⭐, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-c (TCP 50 + TLS 50 + HTTP 50 + server 10 = 160 ms) · 2-c (CPU lebih cepat hanya mengurangi waktu server, tidak mengurangi RTT) · 3-b · 4-b · 5-b.

**Latihan ⭐:** TCP 1 RTT + TLS 1.2 2 RTT + HTTP 1 RTT = 4 RTT + waktu server.

**Latihan ⭐⭐⭐ (contoh kunci):** (1) TLS 1.3, hemat 1 RTT per koneksi baru. (2) Pindahkan gambar ke domain yang sama atau ke CDN dengan titik dekat pengguna (I10), hemat DNS + TCP + TLS untuk domain kedua. (3) HTTP/2 agar CSS/JS/gambar berbagi satu koneksi. Penghematan dinyatakan dalam RTT, lalu dikali RTT Papua–Jakarta yang kamu perkirakan.

**Whiteboard:** request pertama 3 × 80 + 20 = 260 ms (tanpa DNS). Request kedua 80 + 20 = 100 ms.

**Debat A vs B (analisis ringkas):** pilihan B menghemat RTT untuk **semua** pelanggan tanpa memindahkan infrastruktur, dan murah. Pilihan A hanya mengubah jarak: pelanggan Papua untung, pelanggan Jawa (70%) rugi. Untuk sebaran pelanggan seperti ini, B biasanya langkah pertama yang lebih masuk akal. Kalau setelah itu RTT ke Papua masih jadi masalah, solusi berikutnya adalah CDN atau server tambahan di timur (I10, A08), bukan memindahkan satu-satunya server.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Menghitung dalam satuan RTT, bukan menebak | |
| Membedakan waktu server dari waktu jaringan | |
| Menyebut koneksi baru vs koneksi dipakai ulang | |
| Menyebut biaya atau risiko tiap pilihan | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | "Apa yang terjadi saat kamu mengetik URL dan menekan Enter?" | DNS (cache, resolver), TCP 3-way handshake, TLS (sertifikat, kunci), HTTP request/response, render. Sebut jumlah RTT | Berhenti di "browser mengirim request ke server" |
| 2 | Situs kita cepat di kantor tetapi lambat di negara lain. Mengapa? | RTT lebih besar dikalikan jumlah jabat tangan. Ukur dari klien. Solusi: kurangi RTT (TLS 1.3, keep-alive, HTTP/2) dan dekatkan konten (CDN) | Langsung menyarankan server lebih besar |
| 3 | Apa beda TLS 1.2 dan TLS 1.3 dari sisi performa? | 2 RTT vs 1 RTT untuk jabat tangan baru; 0-RTT untuk lanjutan sesi dengan risiko replay | Tidak tahu bahwa ada perbedaan RTT |
| 4 | Mengapa memakai *connection pool* di klien HTTP antar-service? | Menghindari TCP + TLS di setiap request, latency lebih stabil, beban CPU server lebih kecil | "Agar kode lebih rapi" |
| 5 | Kita akan pindah server. Apa yang perlu disiapkan di DNS? | Turunkan TTL jauh hari, jalankan server lama dan baru bersamaan sampai TTL lama habis, lalu naikkan TTL lagi | Mengira perubahan DNS langsung berlaku |

**Pertanyaan lanjutan ("bagaimana kalau…"):** pengguna di jaringan seluler dengan RTT 300 ms? Resolver DNS penyedia internet sedang lambat? Sertifikat TLS kedaluwarsa tengah malam?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**B03: Client-Server, Stateless vs Stateful**), kita masuk ke sisi server: mengapa server yang tidak menyimpan data sesi lebih mudah diperbanyak. Konsep dari bab ini akan kembali di B08 (TLS di load balancer), I07 (koneksi antar-service), dan I10 (CDN untuk mengurangi RTT).

- Bacaan primer: [RFC 8446](https://www.rfc-editor.org/rfc/rfc8446) (spesifikasi TLS 1.3), cukup baca bagian 1 dan 2.
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian "Domain name system", "TCP", "UDP", "HTTP", dan lampiran "Latency numbers every programmer should know"
  → *system-design* (karanpratapsingh): bab tentang IP, model OSI, TCP dan UDP, serta DNS
  → *system-design-101* (ByteByteGo): kategori "Communication protocols" (HTTP/1.1 sampai HTTP/3, HTTPS)
  Ketiganya menjelaskan protokol satu per satu. Bab ini menghitungnya dalam satuan RTT dan membuktikannya dengan pengukuran. Tabel angka latensi di Primer berasal dari tahun-tahun awal 2010-an, jadi perlakukan sebagai orde besaran (BL-15). Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (kurir, surat, telepon). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh perusahaan punya sumber primer + tahun (Google 2009, Cloudflare 2018). (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
