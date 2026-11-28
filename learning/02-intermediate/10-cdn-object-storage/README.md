# I10 — CDN, Object Storage & Media Delivery

> **Level:** Intermediate · **Estimasi:** ±4 jam · **Prasyarat:** [B02](../../01-basic/02-jaringan-perjalanan-request/README.md), [B03](../../01-basic/03-client-server-stateless-stateful/README.md), [B07](../../01-basic/07-caching/README.md)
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

Foto produk, video, dan berkas unduhan berbeda dari data lain: ukurannya besar, jarang berubah, dan dibaca jauh lebih sering daripada ditulis. Menyimpannya di disk server aplikasi melanggar prinsip stateless (B03), dan mengirimnya dari satu lokasi ke seluruh negeri membayar RTT jarak jauh (B02) untuk setiap pengguna. Bab ini membahas dua komponen yang menangani hal itu: **object storage** untuk menyimpan, dan **CDN** untuk mengirimkan dari dekat pengguna.

Setelah bab ini, kita bisa:
1. **Membedakan** block storage, file storage, dan object storage.
2. **Menjelaskan** cara kerja CDN: edge, origin, cache hit/miss, `Cache-Control`.
3. **Menerapkan** unggahan dan unduhan langsung ke object storage dengan *presigned URL*.
4. **Mengukur** dampak CDN terhadap latency dan beban origin.
5. **Menangani** invalidasi konten (URL berversi vs purge) dan perilaku saat origin mati.

## 2. 🤔 Pemanasan: Tebak Dulu

Toko Bu Sari menyimpan foto produk (±500 KB) di disk server aplikasinya di Jakarta. Pembeli dari Jayapura membuka halaman produk dengan 20 foto. Server kini berjalan di tiga instance (B08).

Tulis jawabanmu sebelum lanjut:
1. Foto diunggah ke instance 1. Pembeli yang dilayani instance 2 membuka halaman produk. Apa yang terjadi?
2. Dengan "server cache" di dekat pembeli yang menyimpan salinan foto, berapa kira-kira percepatan untuk foto kedua dan seterusnya?
3. Penjual mengganti foto produk. Kapan pembeli melihat foto baru?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **Foto tidak ditemukan.** Foto hanya ada di disk instance 1. Berkas di disk lokal adalah state (B03). Solusinya object storage yang dipakai bersama semua instance.
2. **Sangat besar.** Di lab, dengan origin yang berjarak RTT 150 ms, request pertama lewat edge butuh ±182 ms (MISS), sedangkan request berikutnya ±1 ms (HIT). Dari 21 request, hanya 1 yang sampai ke origin.
3. **Setelah salinan di cache kedaluwarsa** (`max-age`), kecuali URL-nya diubah. Di lab, setelah foto diganti, edge tetap menyajikan foto lama (500 KB), sedangkan URL berversi `?v=2` langsung menampilkan yang baru (100 KB).

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Gudang Pusat dan Toko Cabang

Bayangkan distributor minuman dengan satu gudang besar di Jakarta. Kalau setiap warung di seluruh Indonesia harus mengambil langsung ke gudang Jakarta, ongkos dan waktunya luar biasa. Distributor membuka **gudang cabang** di kota-kota besar yang menyimpan barang paling laku. Warung mengambil dari cabang terdekat; cabang hanya mengambil ke pusat saat stoknya habis.

Object storage adalah gudang pusat yang besar, murah, dan awet. CDN adalah jaringan gudang cabang.

### 3.2 Konsep Inti

#### Tiga Jenis Penyimpanan

| Jenis | Cara mengakses | Contoh | Cocok untuk |
|---|---|---|---|
| **Block storage** | Disk mentah berisi blok bernomor; sistem operasi memformatnya menjadi filesystem | Disk virtual mesin (EBS, Persistent Disk), SSD lokal | Database, disk sistem operasi; latency rendah, satu mesin |
| **File storage** | Folder dan berkas lewat protokol jaringan (NFS, SMB), bisa dibagi ke banyak mesin | NAS, EFS, Filestore | Aplikasi lama yang butuh filesystem bersama |
| **Object storage** | Objek utuh (data + metadata) di dalam *bucket*, diakses lewat HTTP API (S3) dengan kunci | Amazon S3, Google Cloud Storage, Azure Blob, MinIO, SeaweedFS | Foto, video, backup, log, data besar; skala sangat besar, murah per GB |

Object storage tidak mendukung mengubah sebagian isi berkas atau mengunci berkas seperti filesystem; objek ditulis dan dibaca utuh. Sebagai gantinya, ia hampir tidak terbatas kapasitasnya, sangat awet karena data disalin ke banyak disk dan lokasi, dan bisa diakses langsung oleh browser.

> 🔎 **Sidebar: RAID (BL-36).** Di tingkat disk, **RAID** menggabungkan beberapa disk fisik menjadi satu. RAID 0 membagi data ke beberapa disk (cepat, tanpa perlindungan), RAID 1 menyalin data ke dua disk (satu boleh rusak), RAID 5/6 menyimpan paritas (satu/dua disk boleh rusak dengan kapasitas lebih hemat), RAID 10 menggabungkan salinan dan pembagian. RAID melindungi dari disk yang rusak, **bukan** dari penghapusan tidak sengaja atau kebakaran pusat data. Object storage modern melindungi data dengan salinan atau *erasure coding* antar-mesin dan antar-lokasi, prinsip yang sama di skala yang lebih besar. HDFS (sistem berkas Hadoop) memakai pendekatan serupa: setiap blok disalin ke beberapa mesin.

#### Unggah dan Unduh Langsung dengan Presigned URL

Server aplikasi tidak perlu menjadi perantara untuk berkas besar. Ia cukup memberi klien **presigned URL**: URL ke object storage yang sudah ditandatangani dengan kunci rahasia server, hanya berlaku untuk satu objek, satu operasi (PUT atau GET), dan waktu terbatas.

```mermaid
sequenceDiagram
    participant K as Klien
    participant A as Server aplikasi
    participant S as Object storage
    K->>A: "saya mau unggah sepatu.jpg"
    A->>A: periksa hak akses, buat presigned PUT (berlaku 5 menit)
    A-->>K: URL bertanda tangan
    K->>S: PUT sepatu.jpg (500 KB) langsung
    S-->>K: 200 OK
    Note over A: server aplikasi tidak menyentuh 500 KB itu
```

#### CDN: Edge dan Origin

**CDN** (*content delivery network*) adalah jaringan server cache (**edge**) di banyak lokasi. Pengguna diarahkan ke edge terdekat (lewat DNS atau anycast). Kalau edge punya salinannya (**hit**), ia langsung menjawab dari dekat. Kalau tidak (**miss**), ia mengambil ke **origin** (server aplikasi atau object storage), menyimpan salinannya, lalu menjawab.

```mermaid
flowchart LR
    U1[Pembeli Jayapura] --> E1[Edge Makassar]
    U2[Pembeli Medan] --> E2[Edge Medan]
    E1 -- "miss: ambil sekali" --> O[(Origin Jakarta:<br/>object storage)]
    E2 -- miss --> O
```

Header `Cache-Control` dari origin menentukan perilaku cache (B07):
- `public, max-age=86400`: boleh disimpan di cache bersama selama satu hari.
- `private`: hanya browser pengguna yang boleh menyimpan (data pribadi).
- `no-store`: jangan disimpan di mana pun.

#### Invalidasi: URL Berversi atau Purge

| Cara | Cara kerja | Kelebihan | Kekurangan |
|---|---|---|---|
| **URL berversi** (`sepatu.jpg?v=2`, `sepatu.a1b2c3.jpg`) | Konten baru mendapat URL baru; salinan lama dibiarkan kedaluwarsa | Instan, pasti, tanpa API CDN | Halaman yang merujuk harus diperbarui |
| **Purge / invalidation** | Minta CDN menghapus salinan di semua edge | URL tetap sama | Butuh waktu menyebar ke semua edge; sering dikenai batas atau biaya |
| **`max-age` pendek** | Salinan cepat kedaluwarsa | Sederhana | Lebih banyak miss dan beban origin |

Untuk aset yang dibuat saat deploy (CSS, JS) dan foto yang diunggah, URL berversi dengan `max-age` panjang adalah pola paling umum.

### 3.3 Variasi dan Tradeoff

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **Berkas di disk server aplikasi** | Paling sederhana | Tidak bisa dipakai banyak instance; hilang bersama server | Prototipe satu server |
| **Object storage tanpa CDN** | Bersama, awet, murah | Setiap pengguna membayar RTT ke region object storage | Pengguna dekat region, volume kecil |
| **Object storage + CDN** | Cepat di mana-mana, origin terlindungi | Biaya CDN; invalidasi harus dirancang | Default untuk media publik |
| **Server cache sendiri di lokasi mitra** (seperti Open Connect) | Kendali penuh, biaya bandwidth sangat rendah di skala besar | Butuh hubungan dengan ISP dan operasi perangkat keras | Penyedia video berskala sangat besar |

### 3.4 Angka yang Perlu Diingat

*Hasil satu mesin lab: edge → origin dengan RTT buatan 150 ms, gambar 500 KB.*

| Besaran | Nilai |
|---|---|
| Request pertama lewat edge (MISS) | ±182 ms |
| Request berikutnya lewat edge (HIT) | ±1 ms (median 20 request) |
| Langsung ke origin yang jauh, tanpa cache | ±179 ms |
| Request yang sampai ke origin | 1 dari 21 |

> 🔎 **Naik Level (opsional):** video jarang dikirim sebagai satu berkas besar. Ia dipotong menjadi segmen beberapa detik dalam beberapa kualitas (HLS/DASH), sehingga pemutar bisa berganti kualitas sesuai kecepatan jaringan (*adaptive bitrate*) dan setiap segmen bisa di-cache di edge seperti gambar biasa. Cari tahu bagaimana sebuah playlist `.m3u8` menunjuk ke segmen-segmen itu, lalu pikirkan berapa banyak objek yang tercipta dari satu film 2 jam dalam 5 kualitas.

## 4. 🏭 Contoh Penerapan Nyata

**Netflix Open Connect.** Netflix mengirim videonya lewat jaringan pengiriman konten miliknya sendiri, Open Connect. Intinya adalah server khusus buatan Netflix (*Open Connect Appliances*) yang ditempatkan di dalam jaringan penyedia internet (ISP) dan di titik pertukaran internet. Netflix menyediakan perangkat kerasnya tanpa biaya untuk ISP mitra yang memenuhi syarat, sedangkan ISP menyediakan tempat, listrik, dan koneksi. ISP mengatur pelanggan mana yang diarahkan ke server itu (lewat BGP), dan kalau server di dalam ISP bermasalah, trafik dialihkan ke server Netflix di titik pertukaran internet. Ini bentuk ekstrem dari prinsip bab ini: menaruh salinan konten sedekat mungkin dengan pengguna.
Sumber: [Open Connect Overview](https://openconnect.netflix.com/Open-Connect-Overview.pdf) dan halaman [Open Connect Appliances](https://openconnect.netflix.com/en/appliances/), openconnect.netflix.com (diakses November 2026). Jumlah lokasi dan spesifikasi berubah dari waktu ke waktu; periksa situs resminya untuk angka terbaru.

**Toko Bu Sari (fiktif, dihitung).** Halaman produk dengan 20 foto × 500 KB = 10 MB. Dengan 10.000 kunjungan per hari, origin mengirim 100 GB/hari tanpa CDN. Dengan hit ratio CDN 95%, origin hanya mengirim 5 GB/hari (B07: `Q × (1 − h)`), dan pembeli di luar Jawa tidak lagi membayar RTT ke Jakarta untuk setiap foto.

☁️ **Di cloud:** object storage: Amazon S3, Google Cloud Storage, Azure Blob Storage. CDN: Amazon CloudFront, Google Cloud CDN / Media CDN, Azure Front Door; juga penyedia independen seperti Cloudflare dan Fastly. Lab ini memakai SeaweedFS sebagai object storage kompatibel S3 dan Nginx sebagai "CDN" satu titik. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Jangan simpan berkas unggahan di disk server aplikasi.** Langsung ke object storage.
- **Pakai presigned URL** untuk unggah dan unduh berkas besar; server aplikasi hanya memeriksa hak dan membuat URL.
- **Beri nama berkas berversi** (hash isi atau nomor versi) dan `Cache-Control: public, max-age` panjang untuk konten publik.
- **Jangan cache konten pribadi di CDN** (`private` atau `no-store`), atau gunakan URL bertanda tangan per pengguna.
- **Aktifkan "sajikan salinan lama saat origin bermasalah"** (`stale-if-error`, di Nginx `proxy_cache_use_stale`). Di lab, foto yang sudah di-cache tetap tampil saat origin mati.
- **Lindungi origin dari banjir miss** dengan *request collapsing* (`proxy_cache_lock` di Nginx), sama seperti stampede di B07.
- **Hitung biaya keluar (egress).** Di cloud, mengirim data keluar sering lebih mahal daripada menyimpannya; CDN bisa menurunkan biaya itu.
- 🔐 **Kotak Keamanan:** bucket yang tidak sengaja dibuka untuk umum adalah penyebab kebocoran data yang sangat sering. Biarkan bucket **privat** dan beri akses lewat presigned URL dengan umur pendek (lab: 10 detik untuk melihat, 5 menit untuk mengunggah). Validasi jenis dan ukuran berkas yang diunggah, karena presigned PUT mengizinkan klien mengunggah apa saja ke kunci itu. Kunci akses di `s3.json` lab hanya untuk mesin lokal; di produksi, simpan di penyimpan rahasia (A11) dan beri izin sesempit mungkin.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Simpan foto di disk server, nanti juga cukup" | Tidak bisa dipakai bersama banyak instance dan hilang bersama server (B03) |
| "CDN hanya untuk perusahaan besar" | CDN terkelola murah untuk volume kecil dan langsung menurunkan latency pengguna jauh |
| "Mengganti berkas di origin langsung terlihat" | Salinan di edge tetap tersaji sampai kedaluwarsa (lab: foto lama tetap HIT) |
| "Bucket privat berarti tidak bisa diakses browser" | Browser bisa mengakses lewat presigned URL, tanpa kunci rahasia |
| "Object storage bisa dipakai seperti disk" | Objek ditulis dan dibaca utuh; tidak cocok untuk database atau berkas yang sering diubah sebagian |
| "RAID adalah backup" | RAID melindungi dari disk rusak, bukan dari penghapusan atau bencana lokasi |

## 7. 🛠️ Hands-on (Python + SeaweedFS + Nginx + Toxiproxy + Docker)

**Skenario:** object storage kompatibel S3 (SeaweedFS) menyimpan foto produk dalam bucket privat. Origin menyajikan foto dengan `Cache-Control`. Nginx berperan sebagai edge CDN, dan Toxiproxy menempatkan origin "jauh" (RTT 150 ms). Kita mengunggah dengan presigned URL, mengukur hit dan miss, menguji kedaluwarsa URL, mengganti foto, dan mematikan origin.
**Prasyarat:** Docker Desktop. Lab memakai sekitar 700 MB RAM.
**Struktur:** [lab/](lab/) berisi `s3.py` (klien boto3), `origin.py`, `nginx.conf` (edge), `s3.json` (identitas object storage lab), `jarak.py`, `unggah.py`, `ukur.py`, `kedaluwarsa.py`, dan `smoke_test.py`.

```mermaid
flowchart LR
    A[alat] -->|presigned PUT/GET| S[(SeaweedFS S3<br/>bucket privat)]
    A -->|GET /gambar| E[edge: Nginx cache] --> T[Toxiproxy<br/>RTT 150 ms] --> O[origin.py] --> S
```

> 🔐 Tidak ada port yang diterbitkan ke host. Kunci di `s3.json` hanya untuk lab.
> Catatan versi: rencana awal memakai MinIO, tetapi tag image MinIO yang dikunci tidak bisa diunduh saat lab ini diuji, sehingga lab memakai SeaweedFS (juga kompatibel S3). Kode klien (`boto3`) sama untuk keduanya dan untuk Amazon S3.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
docker compose run --rm --no-deps alat jarak.py 150
```

### Langkah 2: Prediksi (tulis dulu!)
Tebak latency request pertama dan berikutnya lewat edge, jumlah request yang sampai ke origin, apa yang terjadi pada presigned URL setelah 12 detik, dan apa yang tersaji setelah foto diganti.

### Langkah 3: Amati
```bash
docker compose run --rm --no-deps alat unggah.py --nama sepatu.jpg --kb 500
docker compose run --rm --no-deps alat ukur.py --nama sepatu.jpg
docker compose run --rm --no-deps alat kedaluwarsa.py --nama sepatu.jpg
```

| Pengukuran | Hasilmu |
|---|---|
| Request pertama lewat edge (status, ms) | |
| Median 20 request berikutnya (status, ms) | |
| Request yang sampai ke origin | |
| Langsung ke origin jauh (ms) | |
| Akses tanpa tanda tangan / presigned segera / setelah 12 s | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Pengukuran | Hasil |
|---|---|
| Request pertama lewat edge | MISS, 181,8 ms |
| Median 20 request berikutnya | HIT, 1,1 ms |
| Request yang sampai ke origin | 1 dari 21 |
| Langsung ke origin jauh | 178,7 ms |
| Akses tanpa tanda tangan / presigned segera / setelah 12 s | 403 / 200 / 403 |

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
1. **Ganti foto.** Unggah ulang `sepatu.jpg` dengan ukuran berbeda, lalu ambil lewat edge dengan dan tanpa versi:
   ```bash
   docker compose run --rm --no-deps alat unggah.py --nama sepatu.jpg --kb 100
   docker compose run --rm --no-deps --entrypoint python alat -c "import urllib.request as u; [print(x, len(u.urlopen('http://edge/gambar/'+x).read())//1024, 'KB') for x in ['sepatu.jpg', 'sepatu.jpg?v=2']]"
   ```
2. **Origin mati.** `docker compose stop origin`, lalu ambil `sepatu.jpg` (sudah di-cache) dan `baru.jpg` (belum pernah diambil) lewat edge. Hidupkan lagi dengan `docker compose start origin`.
3. **Bucket dibuka.** Di `kedaluwarsa.py`, baris pertama mencoba mengakses objek tanpa tanda tangan. Pikirkan: apa dampaknya kalau bucket berisi KTP pelanggan dan baris itu menjawab 200?

<details><summary>Hasil uji penulis</summary>

1. Tanpa versi: edge tetap menyajikan foto lama **500 KB** (HIT). Dengan `?v=2`: foto baru **100 KB** (MISS, lalu disimpan).
2. Origin mati: `sepatu.jpg` tetap tersaji (200, HIT); `baru.jpg` gagal (502), karena edge belum punya salinannya.

</details>

### Langkah 5: Refleksi
- Mengapa request kedua lewat edge ±170 kali lebih cepat? Komponen mana dari B02 yang dihemat?
- Kapan URL berversi lebih baik daripada purge? Kapan sebaliknya?
- Apa risiko presigned URL berumur 7 hari yang dibagikan lewat chat?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** buat `origin.py` menghasilkan *thumbnail* (gambar kecil) saat foto diunggah, menyimpannya sebagai objek terpisah (`thumbs/sepatu.jpg`), dan sajikan thumbnail itu di halaman daftar produk. Hitung penghematan bandwidth untuk halaman berisi 20 produk (B10).

## 8. 🧠 Cara Mengingat

- **Analogi:** gudang pusat (object storage) dan gudang cabang (edge CDN). Warung mengambil dari cabang terdekat; cabang mengambil ke pusat hanya saat barangnya belum ada. Kalau kemasan produk berubah, beri kode produk baru (URL berversi) agar cabang tidak menjual kemasan lama.
- **Mnemonik:** **B-F-O** → **B**lok untuk database, **F**ile untuk berbagi folder, **O**bjek untuk media dan backup.
- **Gambar mental:** diagram urutan presigned URL di 3.2: berkas besar mengalir langsung dari klien ke object storage, melewati server aplikasi.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Beda block, file, dan object storage? | Disk mentah per mesin; folder bersama lewat NFS/SMB; objek utuh lewat HTTP API |
| Apa itu presigned URL? | URL bertanda tangan untuk satu objek, satu operasi, dan waktu terbatas |
| Apa itu edge dan origin di CDN? | Server cache dekat pengguna; sumber asli konten |
| Arti `Cache-Control: public, max-age=86400`? | Boleh disimpan di cache bersama selama satu hari |
| Cara paling pasti mengganti konten di CDN? | URL berversi |
| Apa yang terjadi saat origin mati? | Konten yang sudah di-cache bisa tetap tersaji (stale-if-error); yang belum, gagal |
| Apakah RAID backup? | Tidak; RAID melindungi dari disk rusak |
| Risiko keamanan object storage yang paling umum? | Bucket yang tidak sengaja dibuka untuk umum |

## 9. ✅ Key Takeaways

1. Berkas besar disimpan di object storage, bukan di disk server aplikasi.
2. Presigned URL membuat klien mengunggah dan mengunduh langsung, sehingga server aplikasi tidak menjadi perantara berkas besar.
3. CDN menyajikan salinan dari dekat pengguna dan melindungi origin. Di lab, 20 dari 21 request tidak menyentuh origin.
4. `Cache-Control` menentukan apa yang boleh di-cache, oleh siapa, dan berapa lama.
5. Invalidasi paling pasti dengan URL berversi; purge butuh waktu menyebar.
6. Biarkan bucket privat dan beri akses lewat URL berumur pendek.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Penyimpanan mana yang paling cocok untuk data file PostgreSQL?
   a) Object storage · b) Block storage · c) CDN · d) Cache browser
2. Mengapa unggah lewat presigned URL lebih baik daripada lewat server aplikasi?
   a) Lebih aman tanpa tanda tangan · b) Berkas besar tidak membebani server aplikasi · c) Tidak butuh internet · d) Gratis
3. Foto diganti dengan nama yang sama, `max-age=86400`. Kapan semua pengguna melihat foto baru tanpa purge?
   a) Seketika · b) Paling lambat sekitar satu hari · c) Tidak pernah · d) Setelah restart server
4. Header mana untuk halaman "riwayat pesanan saya"?
   a) `public, max-age=3600` · b) `private` atau `no-store` · c) Tanpa header · d) `max-age=31536000`
5. Origin mati. Konten mana yang masih bisa tersaji dari CDN?
   a) Semua · b) Yang sudah di-cache di edge dan diizinkan disajikan basi · c) Tidak ada · d) Hanya HTML

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Untuk aplikasi kursus video, tentukan di mana menyimpan video, slide PDF, foto profil, dan sertifikat; header `Cache-Control` untuk masing-masing; dan apakah boleh lewat CDN publik |
| ⭐⭐ Coding / Lab | Ubah `origin.py` agar mengirim `ETag` dan menjawab `304 Not Modified` untuk `If-None-Match`. Ukur ukuran respons kedua dari browser/klien saat konten tidak berubah |
| ⭐⭐⭐ Desain | Rancang penyimpanan dan pengiriman foto untuk marketplace dengan 5 juta foto baru per hari (B10) dan pembeli di seluruh Indonesia. Hitung penyimpanan per tahun, rancang URL dan thumbnail, kebijakan cache, invalidasi saat penjual mengganti foto, dan penghapusan foto saat produk dihapus |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar alur unggah dengan presigned URL, lalu alur unduh lewat CDN (hit dan miss). Tulis tabel block/file/object di sampingnya.

**Debat A vs B:** *Pilihan A:* nama foto tetap (`produk-42.jpg`) dengan purge CDN setiap kali diganti. *Pilihan B:* nama foto berisi hash isi (`produk-42-a1b2c3.jpg`) dengan `max-age` satu tahun. Untuk marketplace dengan jutaan foto yang jarang diganti, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-b · 3-b · 4-b · 5-b.

**Debat A vs B (analisis ringkas):** B membuat penggantian foto instan dan pasti (URL baru), hit ratio sangat tinggi (salinan tidak pernah perlu dihapus), dan tanpa ketergantungan pada API purge yang punya batas dan jeda. Harganya: database harus menyimpan nama berkas terbaru, dan foto lama tetap ada di object storage sampai dibersihkan. A membuat URL stabil tetapi bergantung pada purge yang lambat menyebar dan bisa gagal diam-diam. Untuk jutaan foto, B hampir selalu dipilih.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Jenis penyimpanan dipilih sesuai pola akses | |
| Presigned URL dan bucket privat | |
| Cache-Control dan invalidasi dirancang | |
| Perhitungan volume dan biaya keluar | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Di mana menyimpan foto yang diunggah pengguna? | Object storage, presigned URL, metadata di database, CDN untuk penyajian | Disk server aplikasi |
| 2 | Bagaimana CDN bekerja? | Edge dekat pengguna, hit/miss ke origin, Cache-Control, pengarahan lewat DNS/anycast | "Server cadangan" |
| 3 | Bagaimana mengganti konten yang sudah di-cache CDN? | URL berversi; purge sebagai pilihan kedua; tradeoff | Tidak tahu konten bisa basi |
| 4 | Beda block, file, object storage? | Akses, protokol, skala, kegunaan | Menyamakan ketiganya |
| 5 | Bagaimana mengamankan berkas pribadi di object storage? | Bucket privat, presigned URL berumur pendek, izin sempit, validasi unggahan | "Bucket publik dengan nama acak" |

**Pertanyaan lanjutan ("bagaimana kalau…"):** video 4K untuk jutaan penonton? Konten harus dihapus karena permintaan hukum? Biaya egress terlalu besar?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**I11: Search & Indexing**), kita membangun pencarian produk yang tidak bisa dilayani index database biasa. Konsep dari bab ini akan kembali di B07 (cache dan invalidasi), A08 (penyimpanan dan pengiriman lintas region), dan A12 (studi kasus video streaming).

- Bacaan primer: dokumentasi Amazon S3 tentang [presigned URL](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html), dan [RFC 9111](https://www.rfc-editor.org/rfc/rfc9111) (HTTP Caching) bagian tentang `Cache-Control`.
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian "Content delivery network" (push vs pull CDN)
  → *system-design* (karanpratapsingh): bab "Content Delivery Network (CDN)" dan "Storage" (RAID, volume, file, block, object storage)
  → *system-design-101* (ByteByteGo): panduan tentang CDN dan jenis penyimpanan
  Primer membedakan CDN *push* dan *pull*; lab ini memakai *pull* (edge mengambil saat miss), yang paling umum. Karan membahas RAID dan jenis penyimpanan lebih panjang; bab ini meringkasnya sesuai keputusan BL-36. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (gudang pusat dan cabang). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer (Netflix Open Connect, halaman resmi, diakses 2026). (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Tabel block/file/object + sidebar RAID, HDFS disebut. (BL-36)
- [x] Kotak Keamanan: bucket publik, umur presigned URL, validasi unggahan. (BL-09)
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan. Image MinIO diganti SeaweedFS (dicatat).
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
