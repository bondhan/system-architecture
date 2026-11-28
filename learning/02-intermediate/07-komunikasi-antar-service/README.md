# I07 — Komunikasi Antar-Service (REST, gRPC, Async)

> **Level:** Intermediate · **Estimasi:** ±4 jam · **Prasyarat:** [B02](../../01-basic/02-jaringan-perjalanan-request/README.md), [B04](../../01-basic/04-desain-api-rest/README.md), [I06](../06-microservices-vs-modular-monolith/README.md)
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

Setelah memutuskan memecah sistem (I06), pertanyaan berikutnya adalah bagaimana service-service itu berbicara. Pilihannya memengaruhi latency, ukuran data di jaringan, seberapa mudah kontrak diubah tanpa merusak service lain, dan seberapa erat service saling bergantung.

Setelah bab ini, kita bisa:
1. **Membedakan** komunikasi sinkron (REST, gRPC, GraphQL) dan asinkron (antrean, event).
2. **Menjelaskan** gRPC dan Protocol Buffers: kontrak `.proto`, HTTP/2, dan serialisasi biner.
3. **Mengukur** ukuran pesan dan latency REST/JSON vs gRPC, dan mengenali faktor yang paling berpengaruh.
4. **Mengubah** kontrak tanpa merusak klien lama (evolusi skema).
5. **Menjelaskan** kapan GraphQL berguna, terutama untuk klien yang beragam.

## 2. 🤔 Pemanasan: Tebak Dulu

Service pesanan memanggil service katalog ribuan kali per detik, mengambil data pesanan dengan 20 item. Seorang anggota tim mengusulkan mengganti REST/JSON dengan gRPC "karena gRPC jauh lebih cepat".

Tulis jawabanmu sebelum lanjut:
1. Berapa kira-kira ukuran pesan Protobuf dibanding JSON untuk data yang sama?
2. Di lab, mana yang paling cepat: REST dengan koneksi baru setiap panggilan, REST dengan koneksi dipakai ulang, atau gRPC?
3. Service katalog menambah field baru `catatan`. Apakah service pesanan versi lama ikut rusak?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. Sekitar **sepertiga**. Di lab: JSON 1.568 byte, Protobuf 538 byte (34%). Protobuf tidak mengirim nama field, hanya nomornya, dan angka dikodekan secara ringkas.
2. **REST dengan koneksi dipakai ulang** (p50 ±0,21 ms), lalu gRPC (±0,57 ms), lalu REST dengan koneksi baru (±1,24 ms), di satu mesin dengan Python. Perbedaan terbesar datang dari **memakai ulang koneksi** (B02), bukan dari format pesan. gRPC lebih unggul untuk pesan besar, banyak panggilan bersamaan di satu koneksi, dan streaming; pada pesan kecil di jaringan lokal, overhead pustakanya bisa lebih besar daripada penghematannya.
3. **Tidak**, kalau perubahannya menambah field. Klien Protobuf lama mengabaikan field yang tidak dikenalnya, dan klien JSON biasanya juga. Yang merusak adalah mengganti nama field di JSON, atau mengganti nomor/tipe field di Protobuf.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Bahasa Bersama antar-Kantor

Bayangkan cabang-cabang perusahaan yang saling berkirim formulir. Kalau setiap cabang menulis formulir dengan susunan bebas, penerima harus menebak isinya, dan perubahan kecil (kolom "telepon" diganti "HP") membuat formulir ditolak. Perusahaan yang baik memakai formulir baku dengan nomor kolom tetap, dan aturan bahwa kolom baru boleh ditambahkan di bawah, tetapi kolom lama tidak boleh diganti artinya.

Komunikasi antar-service butuh hal yang sama: format pesan, kontrak yang tertulis, dan aturan perubahan.

### 3.2 Konsep Inti

#### Sinkron dan Asinkron

| | Sinkron (REST, gRPC, GraphQL) | Asinkron (antrean B11, event I05) |
|---|---|---|
| Pemanggil menunggu jawaban? | Ya | Tidak |
| Saat penerima mati | Pemanggil ikut gagal (I06) | Pesan menunggu; pemanggil tetap jalan |
| Latency pengguna | Bertambah dengan setiap panggilan | Tidak bertambah, tetapi hasil menyusul |
| Cocok untuk | Butuh jawaban sekarang (cek harga, cek stok) | Pekerjaan yang boleh menyusul, banyak penerima |

#### REST dan JSON

Teks, mudah dibaca dan di-debug dengan `curl`, didukung semua bahasa dan browser, mudah di-cache (B04). Kelemahannya: nama field ikut dikirim di setiap pesan, angka dikirim sebagai teks, dan kontrak sering hanya tertulis di dokumentasi (kecuali memakai OpenAPI).

#### gRPC dan Protocol Buffers

**gRPC** adalah kerangka RPC (*remote procedure call*) yang berjalan di atas HTTP/2. Kontraknya ditulis dalam berkas `.proto`:

```protobuf
message Pesanan {
  int64 id = 1;
  string pelanggan = 2;
  repeated Item item = 3;
  int64 total = 4;
  string catatan = 5;   // field baru: nomor baru
}
service LayananPesanan { rpc Ambil (AmbilPesanan) returns (Pesanan); }
```

Dari berkas itu, alat `protoc` menghasilkan kode klien dan server untuk banyak bahasa, sehingga kesalahan tipe tertangkap saat kompilasi. Pesan dikodekan dalam **Protocol Buffers** (biner): yang dikirim adalah **nomor field** dan nilainya, bukan namanya. HTTP/2 membuat banyak panggilan bisa berjalan bersamaan di satu koneksi, dan gRPC mendukung *streaming* dua arah.

Kelemahannya: tidak bisa dibaca manusia tanpa alat, sulit dipanggil langsung dari browser (butuh gRPC-Web atau proxy), dan load balancer L4 hanya melihat satu koneksi HTTP/2 yang panjang, sehingga beban bisa menumpuk ke satu backend kecuali memakai load balancing L7 atau di sisi klien (B08).

#### GraphQL

**GraphQL** membiarkan klien menulis query yang menyebut field persis yang ia butuhkan, dalam satu request ke satu endpoint. Ini menolong saat banyak jenis klien (web, Android, iOS, mitra) butuh potongan data yang berbeda, dan REST memaksa mereka mengambil terlalu banyak data (*over-fetching*) atau melakukan banyak request. Harganya: cache HTTP lebih sulit (semua request ke satu URL dengan `POST`), query yang terlalu dalam bisa sangat mahal sehingga perlu dibatasi, dan pemantauan per "endpoint" tidak lagi berarti. GraphQL paling sering dipakai di depan service-service internal (sebagai lapisan untuk klien), bukan antar-service.

#### Evolusi Skema: Aturan yang Sama di Semua Format

| Perubahan | JSON | Protobuf |
|---|---|---|
| Tambah field opsional | Aman (klien lama mengabaikan) | Aman (klien lama mengabaikan field tak dikenal) |
| Hapus field | Merusak klien yang memakainya | Merusak; **cadangkan** nomornya (`reserved 5;`) agar tidak dipakai ulang |
| Ganti nama field | **Merusak tanpa peringatan** (lab: nilai jadi `None`) | Aman di kabel (nomor tetap), merusak kode yang memakai nama lama saat dikompilasi ulang |
| Ganti tipe atau nomor field | Bisa merusak | **Merusak**: data dibaca sebagai hal lain |
| Jadikan field wajib | Merusak pengirim lama | proto3 tidak punya field wajib; tegakkan di logika aplikasi |

### 3.3 Variasi dan Tradeoff

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **REST + JSON** | Universal, mudah di-debug, mudah di-cache | Pesan lebih besar, kontrak longgar tanpa OpenAPI | API publik, browser, kebanyakan antar-service |
| **gRPC + Protobuf** | Kontrak ketat dengan kode yang dihasilkan, pesan kecil, streaming, multiplexing | Sulit dari browser, butuh alat untuk debug, load balancing perlu perhatian | Antar-service internal dengan volume tinggi, banyak bahasa |
| **GraphQL** | Klien memilih field, satu request untuk banyak data | Cache dan pembatasan biaya query lebih sulit | Lapisan untuk banyak jenis klien |
| **Asinkron (antrean/event)** | Lepas dari ketersediaan penerima, meredam lonjakan | Tidak ada jawaban langsung, debugging lebih sulit | Pekerjaan yang boleh menyusul, banyak penerima (B11, I05) |

### 3.4 Angka yang Perlu Diingat

*Hasil satu mesin lab, Python di kedua sisi, satu klien, pesanan 20 item.*

| Besaran | Nilai |
|---|---|
| Ukuran JSON vs Protobuf | 1.568 vs 538 byte (34%) |
| p50 REST, koneksi baru tiap panggilan | ±1,24 ms |
| p50 REST, koneksi dipakai ulang | ±0,21 ms |
| p50 gRPC, satu channel | ±0,57 ms |

Di jaringan sungguhan dengan RTT beberapa milidetik dan pesan yang lebih besar, ukuran pesan dan multiplexing gRPC lebih terasa. Dengan bahasa lain (Go, Java, C++), overhead pustaka gRPC biasanya jauh lebih kecil. Ukur di lingkunganmu.

> 🔎 **Naik Level (opsional):** gRPC punya *deadline* yang ikut diteruskan dari service ke service: kalau klien hanya mau menunggu 300 ms, service berikutnya tahu sisa waktunya dan bisa berhenti lebih awal. Bandingkan dengan REST, di mana setiap service biasanya punya timeout sendiri yang tidak tahu apa-apa tentang timeout pemanggilnya. Bagaimana ini memengaruhi *cascading failure* di I08?

## 4. 🏭 Contoh Penerapan Nyata

**Google, Stubby, dan gRPC 1.0 (2016).** Google menjalankan kerangka RPC internal bernama Stubby selama sekitar 15 tahun untuk komunikasi antar-service di pusat datanya, yang menurut Google menangani puluhan miliar request per detik. gRPC adalah versi open source dari gagasan itu, dibangun di atas HTTP/2 dan Protocol Buffers. Versi 1.0 dirilis pada Agustus 2016 untuk C++, Java, Go, Node, Ruby, Python, dan C#. Proyek seperti etcd (A03) sudah memakai gRPC saat itu.
Sumber: Varun Talwar, ["gRPC: a true internet-scale RPC framework is now 1.0 and ready for production deployments"](https://cloud.google.com/blog/products/gcp/grpc-a-true-internet-scale-rpc-framework-is-now-1-and-ready-for-production-deployments/), Google Cloud Blog, 23 Agustus 2016.

**GitHub dan GraphQL API (2016).** GitHub mengumumkan API publik berbasis GraphQL setelah tiga versi API REST. Dalam pengumumannya, GitHub menyebut bahwa API REST menyumbang lebih dari 60% request ke lapisan database mereka, dan bahwa para pengembang integrasi merasa API REST kurang fleksibel. GraphQL memberi tipe yang ketat, kemampuan klien untuk menanyakan skema (*introspection*), dokumentasi yang dihasilkan otomatis, dan bentuk respons yang bisa diprediksi karena mengikuti query.
Sumber: ["The GitHub GraphQL API"](https://github.blog/2016-09-14-the-github-graphql-api/), GitHub Blog, 14 September 2016; ringkasan [InfoQ, Oktober 2016](https://www.infoq.com/news/2016/10/graphQL-GitHub). Penulis membaca bagian pembuka tulisan asli dan ringkasannya.

☁️ **Di cloud:** load balancer L7 terkelola umumnya mendukung gRPC (misalnya AWS ALB, Google Cloud Load Balancing). GraphQL terkelola: AWS AppSync, dan berbagai layanan pihak ketiga. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Pakai ulang koneksi** (connection pool, satu channel gRPC per tujuan). Ini sering memberi perbaikan lebih besar daripada mengganti format.
- **Tulis kontrak sebagai berkas** (`.proto` atau OpenAPI) di repositori, dan tinjau perubahannya seperti kode.
- **Ikuti aturan perubahan aditif**: tambah field baru dengan nomor baru, jangan ubah atau pakai ulang nomor lama, cadangkan nomor yang dihapus.
- **Selalu pasang deadline/timeout** di setiap panggilan sinkron (I08).
- **Pilih REST untuk API publik dan browser**, gRPC untuk jalur internal bervolume tinggi lintas bahasa, dan asinkron untuk apa pun yang tidak perlu dijawab sekarang.
- **Untuk gRPC di belakang load balancer**, pastikan load balancing per request (L7) atau di sisi klien, bukan per koneksi (B08).
- 🔐 **Kotak Keamanan:** lab memakai gRPC tanpa TLS (`insecure_channel`) karena berjalan di satu mesin. Di produksi, pakai TLS, dan untuk komunikasi antar-service pertimbangkan **mTLS** (kedua pihak saling membuktikan identitas dengan sertifikat). Batasi ukuran pesan maksimum di server agar satu pesan raksasa tidak menghabiskan memori. Untuk GraphQL, batasi kedalaman dan kompleksitas query, dan pertimbangkan mematikan introspection untuk API yang tidak publik.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "gRPC selalu lebih cepat dari REST" | Pesannya lebih kecil, tetapi latency bergantung pada pustaka, ukuran pesan, dan pemakaian ulang koneksi. Di lab, REST dengan keep-alive lebih cepat |
| "Format biner berarti kontrak aman" | Mengganti nomor atau tipe field tetap merusak klien |
| "JSON tidak punya masalah kompatibilitas" | Mengganti nama field merusak klien tanpa error apa pun |
| "GraphQL menggantikan REST di semua tempat" | Ia menolong klien yang beragam, dengan biaya cache dan pembatasan query |
| "Async selalu lebih baik" | Pemanggil tidak mendapat jawaban; untuk "cek stok sebelum checkout", sinkron tetap dibutuhkan |
| "Satu koneksi gRPC dibagi rata oleh load balancer L4" | L4 melihat satu koneksi panjang; semua request bisa menumpuk ke satu backend |

## 7. 🛠️ Hands-on (Python + gRPC + Docker)

**Skenario:** satu server melayani data pesanan yang sama lewat REST/JSON (port 8080) dan gRPC/Protobuf (port 50051). Kita membandingkan ukuran pesan dan latency, lalu menguji apa yang terjadi saat kontrak berubah.
**Prasyarat:** Docker Desktop. Lab memakai kurang dari 300 MB RAM.
**Struktur:** [lab/](lab/) berisi `pesanan.proto` (kontrak v2), `pesanan_v1.proto` (kontrak lama tanpa field `catatan`), `server.py`, `banding.py`, `kompatibel.py`, dan `smoke_test.py`. Kode gRPC dihasilkan dari `.proto` saat `docker compose build`.

> 🔐 Port tidak diterbitkan ke host; gRPC berjalan tanpa TLS karena hanya di jaringan Docker. Kalau kamu mengubah berkas `.proto` atau `.py`, jalankan `docker compose build`.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Tebak ukuran Protobuf dibanding JSON, urutan latency ketiga cara memanggil, dan hasil ketiga percobaan kompatibilitas.

### Langkah 3: Amati
```bash
docker compose run --rm --no-deps alat banding.py
docker compose run --rm --no-deps alat kompatibel.py
```

| Pengukuran | Hasilmu |
|---|---|
| Ukuran JSON / Protobuf | |
| p50 REST koneksi baru / REST keep-alive / gRPC | |
| Protobuf v2 dibaca klien v1 | |
| Protobuf v1 dibaca server v2 | |
| JSON dengan field diganti nama | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Pengukuran | Hasil |
|---|---|
| Ukuran JSON / Protobuf | 1.568 / 538 byte (34%) |
| p50 REST koneksi baru / REST keep-alive / gRPC | 1,24 / 0,21 / 0,57 ms (p99: 2,06 / 0,40 / 1,08 ms) |
| Protobuf v2 dibaca klien v1 | Berhasil; `catatan` diabaikan |
| Protobuf v1 dibaca server v2 | Berhasil; `catatan` bernilai default `''` |
| JSON dengan field diganti nama | Klien lama membaca `pelanggan = None` tanpa error |

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
1. **Ganti nomor field.** Di `pesanan.proto`, tukar nomor `pelanggan = 2` dan `total = 4` (jadi `pelanggan = 4`, `total = 2`), bangun ulang, lalu jalankan `kompatibel.py`. Apa yang dibaca klien v1? Inilah alasan nomor field adalah bagian kontrak.
2. **Ganti tipe field.** Ubah `int64 total = 4` menjadi `string total = 4` di v2 dan bangun ulang. Apa yang terjadi saat v1 membaca pesan dari v2?
3. **Pesan besar.** Ubah `data.py` agar pesanan berisi 5.000 item, bangun ulang, dan jalankan `banding.py --ulang 200`. Bagaimana rasio ukuran dan latency berubah?

### Langkah 5: Refleksi
- Mengapa perbedaan terbesar di lab ada antara REST dengan koneksi baru dan REST dengan keep-alive?
- Kapan ukuran pesan 34% lebih kecil benar-benar berarti? Hitung untuk 10.000 panggilan per detik dengan pesan 1,5 KB (B10).
- Mengapa Protobuf aman saat nama field diganti, tetapi tidak saat nomornya diganti?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** tambahkan RPC streaming `rpc Pantau (AmbilPesanan) returns (stream Pesanan);` yang mengirim pembaruan status setiap 0,5 detik, dan tulis klien yang menerimanya. Bagaimana kamu melakukan hal yang sama dengan REST (B02, I13: polling, SSE, WebSocket)?

## 8. 🧠 Cara Mengingat

- **Analogi:** formulir baku antar-cabang. JSON adalah formulir yang menuliskan judul setiap kolom; mudah dibaca, tetapi panjang, dan kalau judul kolom diganti, penerima bingung. Protobuf adalah formulir yang hanya menulis nomor kolom; ringkas, dan judulnya boleh diganti, tetapi nomornya tidak boleh.
- **Mnemonik evolusi skema:** "**Tambah boleh, ganti jangan, hapus cadangkan.**"
- **Gambar mental:** dua pesan berdampingan: JSON 1.568 byte dan Protobuf 538 byte, dengan panah "koneksi dipakai ulang" yang lebih tebal dari keduanya.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Apa itu gRPC? | Kerangka RPC di atas HTTP/2 dengan kontrak `.proto` dan pesan Protobuf |
| Mengapa pesan Protobuf lebih kecil? | Mengirim nomor field (bukan nama) dan angka dalam bentuk biner ringkas |
| Perubahan apa yang aman di Protobuf? | Menambah field dengan nomor baru; mengganti nama field |
| Perubahan apa yang merusak di Protobuf? | Mengganti nomor atau tipe field; memakai ulang nomor yang dihapus |
| Kapan GraphQL berguna? | Banyak jenis klien yang butuh potongan data berbeda |
| Kelemahan gRPC? | Sulit dari browser, butuh alat untuk debug, load balancing per koneksi |
| Faktor terbesar latency di lab? | Memakai ulang koneksi |
| Kapan memilih komunikasi asinkron? | Saat pemanggil tidak butuh jawaban sekarang |

## 9. ✅ Key Takeaways

1. Pilih sinkron saat jawaban dibutuhkan sekarang; asinkron saat boleh menyusul.
2. gRPC memberi kontrak ketat, pesan kecil, multiplexing, dan streaming, dengan biaya alat dan load balancing.
3. Memakai ulang koneksi sering lebih penting daripada format pesan.
4. Evolusi skema: tambah field aman di semua format; ganti nama merusak JSON diam-diam; ganti nomor atau tipe merusak Protobuf.
5. GraphQL membantu klien yang beragam, dengan biaya cache dan pembatasan query.
6. Ukur di lingkunganmu sendiri sebelum mengganti protokol karena alasan kecepatan.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Perubahan Protobuf mana yang aman untuk klien lama?
   a) Mengganti `int64 total = 4` menjadi `string total = 4` · b) Menambah `string catatan = 5` · c) Mengganti nomor `pelanggan` dari 2 ke 6 · d) Memakai ulang nomor field yang dihapus
2. Klien JSON lama membaca field `pelanggan`. Server mengganti namanya menjadi `nama_pelanggan`. Yang terjadi?
   a) Error kompilasi · b) Klien membaca nilai kosong tanpa peringatan · c) Tidak ada masalah · d) Server menolak request
3. Mengapa gRPC sulit dipanggil langsung dari browser?
   a) Tidak terenkripsi · b) Browser tidak memberi akses penuh ke fitur HTTP/2 yang dibutuhkan gRPC · c) Terlalu lambat · d) Tidak mendukung JSON
4. Satu klien gRPC dengan satu koneksi panjang di belakang load balancer L4 dengan 4 backend. Masalah yang mungkin?
   a) Tidak ada · b) Semua request menumpuk ke satu backend · c) Request hilang · d) Pesan rusak
5. Aplikasi mobile, web, dan mitra butuh potongan data profil yang berbeda-beda. Pilihan yang paling menolong?
   a) gRPC · b) GraphQL · c) Antrean · d) SOAP

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Untuk alur checkout (cek harga, cek stok, buat pesanan, kirim email, perbarui rekomendasi), tentukan untuk setiap langkah: sinkron atau asinkron, dan REST, gRPC, atau event. Beri alasan |
| ⭐⭐ Coding / Lab | Ubah `banding.py` agar mengukur 20 panggilan bersamaan (thread) untuk REST keep-alive (satu koneksi per thread) dan gRPC (satu channel bersama). Bagaimana hasilnya berubah dibanding satu klien? |
| ⭐⭐⭐ Desain | Rancang aturan dan proses perubahan kontrak untuk 30 service internal yang memakai gRPC: di mana berkas `.proto` disimpan, bagaimana perubahan ditinjau, bagaimana mendeteksi perubahan yang merusak secara otomatis, dan bagaimana menghapus field dengan aman |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar tabel "sinkron vs asinkron" dan "REST vs gRPC vs GraphQL" (keunggulan, kelemahan, cocok untuk). Lalu tulis empat aturan evolusi skema.

**Debat A vs B:** *Pilihan A:* ganti semua komunikasi internal dari REST ke gRPC. *Pilihan B:* tetap REST, tetapi wajibkan OpenAPI dan connection pool. Untuk 8 service Python dengan 500 panggilan per detik total, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-b · 3-b · 4-b · 5-b.

**Latihan ⭐ (contoh):** cek harga dan cek stok: sinkron (butuh jawaban), REST atau gRPC internal. Buat pesanan: sinkron di service pesanan. Kirim email dan perbarui rekomendasi: asinkron lewat event (I05) atau antrean (B11).

**Debat A vs B (analisis ringkas):** 500 panggilan per detik itu kecil, dan lab menunjukkan bahwa di Python, REST dengan koneksi dipakai ulang tidak lebih lambat daripada gRPC. B memberi kontrak tertulis (OpenAPI) dan perbaikan latency terbesar (connection pool) tanpa biaya migrasi dan alat baru. A layak saat volume besar, pesan besar, streaming, atau banyak bahasa membuat kontrak `.proto` dan kode yang dihasilkan sangat berharga. Jawaban yang menyebut pengukuran sebelum migrasi bernilai lebih tinggi.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Memisahkan kebutuhan sinkron dan asinkron | |
| Menyebut pemakaian ulang koneksi | |
| Menyebut aturan evolusi skema | |
| Keputusan berdasarkan pengukuran | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | REST atau gRPC untuk komunikasi internal? | Volume, ukuran pesan, bahasa, streaming, kebutuhan browser, alat; ukur | "gRPC karena lebih cepat" tanpa syarat |
| 2 | Bagaimana mengubah API tanpa merusak klien? | Perubahan aditif, versi untuk perubahan merusak, aturan nomor field Protobuf, deteksi otomatis | "Kabari semua tim" saja |
| 3 | Kapan memakai GraphQL? | Banyak jenis klien, over-fetching; biaya cache dan pembatasan query | "Selalu lebih baik dari REST" |
| 4 | Sinkron atau asinkron antar-service? | Butuh jawaban sekarang vs boleh menyusul; dampak saat penerima mati | Memilih satu untuk semua |
| 5 | Mengapa load balancing gRPC butuh perhatian khusus? | Koneksi HTTP/2 panjang; L4 per koneksi; pakai L7 atau load balancing di klien | Tidak tahu |

**Pertanyaan lanjutan ("bagaimana kalau…"):** service di bahasa berbeda? Pesan 10 MB? Klien mobile dengan sinyal lemah?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**I08: Resilience: Timeout, Retry, Circuit Breaker, Backpressure**), kita menangani apa yang terjadi saat panggilan antar-service ini lambat atau gagal. Konsep dari bab ini akan kembali di I13 (WebSocket dan SSE untuk komunikasi real-time), A03 (etcd memakai gRPC), dan A11 (mTLS antar-service).

- Bacaan primer: [dokumentasi gRPC](https://grpc.io/docs/) bagian "Introduction" dan [panduan Protocol Buffers](https://protobuf.dev/programming-guides/proto3/) bagian "Updating A Message Type".
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian "Remote procedure call (RPC)" dan perbandingan RPC vs REST
  → *system-design* (karanpratapsingh): bab "REST, GraphQL, gRPC"
  → *system-design-101* (ByteByteGo): panduan tentang gRPC, GraphQL, dan perbandingan gaya API
  Banyak ringkasan menyatakan gRPC "jauh lebih cepat". Bab ini menunjukkan bahwa klaim itu bergantung pada lingkungan, dan bahwa pemakaian ulang koneksi serta disiplin evolusi skema sering lebih penting. GraphQL dibahas di sini sesuai keputusan BL-37. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (formulir baku antar-cabang). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Google gRPC 2016, GitHub GraphQL 2016). (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] GraphQL tercakup. (BL-37, COVERAGE)
- [x] Kotak Keamanan: TLS/mTLS, batas ukuran pesan, batas query GraphQL. (BL-09)
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
