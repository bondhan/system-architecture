# B10 — Estimasi Kapasitas (Back-of-the-envelope)

> **Level:** Basic · **Estimasi:** ±5 jam · **Prasyarat:** [B01](../01-cara-berpikir-system-design/README.gaya-hibrida.md), [B09](../09-scalability-vertical-horizontal/README.md)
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

Di B01 kita memperkenalkan langkah "Hitung". Bab ini melatihnya sampai lancar: dari jumlah pengguna dan kebiasaan mereka, kita sampai ke request per detik, terabyte data, megabyte per detik, dan jumlah server, dalam lima menit dan dengan asumsi yang tertulis. Bab ini juga membahas satu masalah kecil yang muncul di hampir setiap desain: membuat ID unik saat datanya ditulis di banyak server.

Setelah bab ini, kita bisa:
1. **Mengestimasi** request per detik (rata-rata dan puncak), kebutuhan penyimpanan, bandwidth, dan jumlah server dari asumsi tertulis.
2. **Membulatkan** dengan pangkat sepuluh dan mengenali kapan hasil estimasi "jauh dari wajar".
3. **Memvalidasi** asumsi "kapasitas per server" dengan pengukuran, bukan tebakan.
4. **Mengurutkan** angka latensi penting (memori, disk, jaringan) dan mengukurnya di mesin sendiri.
5. **Membandingkan** cara membuat ID unik: auto-increment, UUID, dan Snowflake, termasuk risiko tabrakan ID acak yang pendek.

## 2. 🤔 Pemanasan: Tebak Dulu

Seorang investor bertanya kepada tim, "Kalau aplikasi media sosial kita mencapai **100 juta pengguna aktif harian**, berapa server yang dibutuhkan, dan berapa besar datanya setelah lima tahun?" Tim punya lima menit dan selembar kertas.

Tulis jawabanmu sebelum lanjut:
1. Informasi apa yang perlu diasumsikan sebelum bisa menghitung?
2. Tebak orde besarannya: ratusan, ribuan, atau ratusan ribu request per detik untuk membaca timeline?
3. Satu fitur membutuhkan kode undangan acak sepanjang 4 karakter (huruf besar, huruf kecil, angka). Kalau dibuat 20.000 kode, berapa kira-kira kode yang kembar?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. Paling tidak: berapa kali tiap pengguna menulis dan membaca per hari, faktor puncak, ukuran satu tulisan, berapa lama data disimpan, berapa salinan, dan berapa request yang sanggup dilayani satu server. Inilah daftar isian `kalkulator.py` di lab.
2. **Ratusan ribu.** Dengan asumsi 100 bacaan per pengguna per hari: 10⁸ × 100 / 10⁵ ≈ 10⁵ rps rata-rata, dan dengan puncak 3×, sekitar 350.000 rps. Untuk menulis (2 per hari) hanya sekitar 2.300 rps. Rasio baca dan tulis sangat timpang, dan itu yang menentukan desainnya.
3. **Belasan.** Ruangnya 62⁴ ≈ 14,8 juta, jauh lebih besar dari 20.000, tetapi peluang dua kode sama tumbuh dengan kuadrat jumlah kode (paradoks ulang tahun). Rumus kasarnya n² / (2 × ruang) ≈ 13,5. Di lab: 7 sampai 17 kode kembar dalam lima kali percobaan.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Desain Tanpa Angka

Bayangkan memesan nasi kotak untuk acara keluarga tanpa tahu berapa tamu yang datang. Pesan 50 untuk 500 tamu itu bencana; pesan 500 untuk 50 tamu itu pemborosan. Tidak perlu tahu angka pastinya. Cukup tahu bahwa tamunya "sekitar ratusan, bukan puluhan atau ribuan".

Estimasi kapasitas adalah hal yang sama untuk sistem. Ia tidak dimaksudkan tepat. Ia dimaksudkan untuk menjawab pertanyaan seperti "apakah satu database cukup, atau kita butuh 50?" dan "apakah datanya muat di satu disk?" sebelum menulis satu baris kode.

> **Estimasi back-of-the-envelope** (secara harfiah "di balik amplop") adalah perhitungan kasar dengan asumsi tertulis dan pembulatan agresif, untuk mendapatkan **orde besaran** sebuah kebutuhan.

### 3.2 Konsep Inti

#### Lima Langkah

```mermaid
flowchart LR
    A["1. Asumsi<br/>pengguna, aksi, ukuran"] --> Q["2. Beban<br/>rps rata-rata & puncak"]
    Q --> S["3. Penyimpanan<br/>per hari, total, salinan"]
    S --> B["4. Bandwidth<br/>masuk & keluar"]
    B --> N["5. Server<br/>rps puncak / kapasitas + 1"]
    N -. "hasil aneh?" .-> A
```

| Langkah | Rumus | Contoh Twitter-mini (asumsi) |
|---|---|---|
| 1. Asumsi | Tulis semuanya | 100 juta pengguna aktif harian, 2 tulisan dan 100 bacaan per orang per hari, 300 byte per tulisan, puncak 3×, simpan 5 tahun, 3 salinan |
| 2. Beban | aksi per hari / 86.400 | Tulis: 2 × 10⁸ / 10⁵ ≈ 2.300 rps; baca: 10¹⁰ / 10⁵ ≈ 116.000 rps; puncak ×3 |
| 3. Penyimpanan | tulis per hari × ukuran × hari × salinan | 2 × 10⁸ × 300 B = 60 GB/hari → 60 GB × 1.825 × 3 ≈ 330 TB |
| 4. Bandwidth | rps × ukuran | Keluar: 350.000 × 1 KB ≈ 350 MB/s saat puncak |
| 5. Server | ⌈rps puncak / rps per server⌉ + 1 | 354.000 / 2.000 + 1 ≈ 179 server aplikasi |

#### Kebiasaan yang Membuat Estimasi Berguna

- **Pakai pangkat sepuluh.** 86.400 detik ≈ 10⁵. 2 × 10⁸ / 10⁵ = 2 × 10³. Hitungan seperti ini bisa dilakukan di kepala.
- **Tulis asumsi di samping angka.** Saat orang lain tidak setuju, mereka bisa menunjuk asumsinya, bukan hitungannya.
- **Pisahkan baca dan tulis.** Rasionya menentukan desain: 50:1 berarti cache dan replika baca (B07, I01); 1:1 berarti penyimpanan yang kuat menulis (B06).
- **Hitung media terpisah.** Satu foto (±1–5 MB) setara dengan ribuan tulisan teks. Data media hampir selalu mendominasi penyimpanan dan bandwidth (I10).
- **Uji kewajaran.** 330 TB untuk teks lima tahun? Masuk akal untuk 100 juta pengguna. 330 PB? Ada asumsi yang salah satuan.
- **Ukur angka yang bisa diukur.** "Rps per server" adalah asumsi paling berbahaya karena sering ditebak. Di lab, kita mengukurnya.

#### Angka Latensi yang Perlu Diingat

Daftar lengkapnya ada di [CHEATSHEET.md](../../CHEATSHEET.md). Yang terpenting adalah urutannya:

```
memori (~100 ns) ≪ SSD (~100 µs) ≪ jaringan di pusat data (~0,5 ms) ≪ antarbenua (~150 ms)
```

Setiap tingkat sekitar 100 sampai 1.000 kali lebih lambat dari tingkat sebelumnya. Angka pastinya berubah setiap generasi perangkat keras (BL-15), jadi lab meminta kita mengukurnya sendiri.

#### Membuat ID Unik

Saat data ditulis di satu database, `AUTO_INCREMENT` sudah cukup. Saat ditulis di banyak server atau banyak database (I02), muncul pertanyaan: siapa yang memberi nomor berikutnya?

| Cara | Bentuk | Keunggulan | Kelemahan |
|---|---|---|---|
| **Auto-increment database** | 1, 2, 3, … | Kecil, terurut, sederhana | Satu database jadi titik pusat; ID bisa ditebak (B04: BOLA); sulit saat sharding |
| **UUIDv4** | 128 bit acak | Dibuat di mana saja tanpa koordinasi; praktis tidak pernah bertabrakan | Besar (16 byte); tidak terurut, sehingga sisipan ke index B-tree tersebar dan kurang efisien (B05) |
| **UUIDv7** | 128 bit, diawali waktu | Seperti UUID, tetapi terurut waktu | Masih 16 byte; dukungan pustaka bervariasi |
| **Gaya Snowflake** | 64 bit: waktu + nomor mesin + urutan | Kecil, terurut waktu, dibuat tanpa koordinasi antar-mesin | Butuh nomor mesin unik; rawan jika jam mesin mundur |
| **Kode acak pendek** | Mis. 7 karakter base62 | Enak dibaca dan diketik (URL pendek, kode undangan) | Tabrakan tumbuh dengan kuadrat jumlah; harus dicek ke database |

Susunan bit gaya Snowflake yang dipakai lab:

```
| 41 bit: milidetik sejak epoch kustom | 10 bit: nomor mesin (0–1023) | 12 bit: urutan (0–4095) |
```

41 bit milidetik cukup untuk sekitar 70 tahun. Setiap mesin bisa membuat 4.096 ID per milidetik. Karena bit paling depan adalah waktu, ID yang dibuat belakangan selalu lebih besar, sehingga mengurutkan berdasarkan ID sama dengan mengurutkan berdasarkan waktu pembuatan.

Untuk ID acak, peluang tabrakan mengikuti **paradoks ulang tahun**: dengan **n** ID di ruang berukuran **N**, jumlah pasangan kembar yang diharapkan sekitar `n² / (2N)`. Menggandakan jumlah ID menaikkan tabrakan empat kali.

### 3.3 Variasi dan Tradeoff

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **Estimasi lima menit** | Cepat, cukup untuk memilih arah | Bisa meleset 2–3× | Awal desain, wawancara |
| **Estimasi + validasi dengan load test** | Angka kapasitas server nyata | Butuh prototipe | Sebelum membeli atau memesan kapasitas |
| **Data produksi** | Paling akurat | Hanya ada setelah sistem berjalan | Perencanaan kapasitas berkala (A09) |
| **Faktor puncak kecil (2×)** | Hemat | Bisa kewalahan saat promo | Beban yang stabil |
| **Faktor puncak besar (10×+)** | Aman | Mahal kalau kapasitasnya tetap; lebih baik dipenuhi dengan autoscaling atau antrean | Flash sale, peluncuran, acara |

### 3.4 Angka yang Perlu Diingat

| Besaran | Nilai kasar |
|---|---|
| Detik per hari / bulan / tahun | 10⁵ / 2,5 × 10⁶ / 3 × 10⁷ |
| 1 juta request per hari | ±12 rps |
| 1 miliar × 1 KB | ±1 TB |
| Ruang 7 karakter base62 | ±3,5 × 10¹² |
| Rentang 41 bit milidetik | ±70 tahun |

Daftar lengkap: [CHEATSHEET.md](../../CHEATSHEET.md).

> 🔎 **Naik Level (opsional):** Hukum Little (L = λ × W) dari B01 juga alat estimasi. Kalau layanan menerima 2.000 rps dan setiap request butuh 50 ms, berapa request yang sedang diproses bersamaan pada satu waktu? Berapa thread atau koneksi database yang dibutuhkan? Coba hitung untuk `layanan.py` di lab (160 rps, 25 ms), lalu bandingkan dengan `WORKERS=4`.

## 4. 🏭 Contoh Penerapan Nyata

**Twitter Snowflake (2010).** Saat Twitter memindahkan penyimpanan tweet dari satu database MySQL, mereka butuh ID yang tetap unik di banyak server, tetap berupa bilangan 64-bit, dan masih kira-kira terurut waktu agar tweet bisa diurutkan dengan ID-nya. Mereka membangun Snowflake: ID dibuat tanpa koordinasi antar-mesin dengan menggabungkan stempel waktu, nomor *worker*, dan nomor urut. Perubahan ini membuat ID tweet tidak lagi berurutan satu-satu, sehingga para pengembang aplikasi pihak ketiga diberi tahu sebelumnya.
Sumber: ["Announcing Snowflake"](https://blog.x.com/engineering/en_us/a/2010/announcing-snowflake), Twitter Engineering Blog, 2010. Pembagian bit 41/10/12 yang sering dikutip berasal dari implementasi dan tulisan turunan; penulis belum memverifikasinya ke tulisan asli, jadi lab memakainya sebagai contoh gaya, bukan sebagai spesifikasi Twitter.

**Instagram: ID di dalam PostgreSQL (±2012).** Instagram, yang memecah datanya ke ribuan *shard* logis di PostgreSQL, membuat ID 64-bit sendiri di dalam database: **41 bit** milidetik sejak epoch kustom, **13 bit** nomor shard, dan **10 bit** urutan (1.024 ID per shard per milidetik). ID dibuat oleh fungsi PL/pgSQL memakai sequence bawaan setiap tabel, sehingga mereka tidak perlu layanan ID terpisah. Karena nomor shard ada di dalam ID, aplikasi tahu di shard mana sebuah objek tinggal hanya dari ID-nya.
Sumber: ["Sharding & IDs at Instagram"](https://instagram-engineering.com/1cf5a71e5a5c), Instagram Engineering, dan slide [Instagram di SFPUG](https://media.postgresql.org/sfpug/instagram_sfpug.pdf). Tanggal terbit tidak terlihat di hasil penelusuran penulis; epoch kustom di tulisan itu jatuh pada Agustus 2011, dan tulisan ini umum dikutip sebagai tulisan 2012.

☁️ **Di cloud:** kalkulator harga dan kapasitas resmi tersedia di setiap penyedia (AWS Pricing Calculator, Google Cloud Pricing Calculator, Azure Pricing Calculator). Hasil estimasi bab ini adalah masukannya. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Bulatkan ke satu angka penting.** 86.400 jadi 10⁵, 1.825 hari jadi 2.000. Kesalahan 15% tidak mengubah keputusan.
- **Tulis satuan di setiap angka.** Kesalahan paling umum adalah tertukar byte dan bit, atau KB dan MB.
- **Mulai dari pengguna aktif harian, bukan total pendaftar.** Pengguna terdaftar bisa sepuluh kali lebih banyak daripada yang aktif.
- **Tanyakan rasio baca:tulis di awal.** Itu yang paling menentukan bentuk desain.
- **Ukur kapasitas per server dengan prototipe** (seperti `layanan.py` di lab). Tebakan "satu server bisa 10.000 rps" sering meleset jauh.
- **Jangan pakai auto-increment yang terlihat publik** untuk objek yang sensitif. Selain bocor jumlah datanya, ID berurutan memudahkan pencarian celah BOLA (B04).
- 🔐 **Kotak Keamanan:** kode acak yang dipakai sebagai rahasia (token reset kata sandi, tautan undangan) harus dibuat dengan pembangkit acak yang aman (`secrets` di Python, bukan `random`) dan cukup panjang agar tidak bisa ditebak. `id_unik.py` memakai `random` karena hanya mengukur tabrakan; jangan menyalinnya untuk token. UUIDv4 sulit ditebak, tetapi ID Snowflake dan UUIDv7 membocorkan waktu pembuatan.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Estimasi harus tepat" | Tujuannya orde besaran. Asumsi tertulis lebih penting daripada angka desimal |
| "Pengguna terdaftar = beban" | Yang menentukan beban adalah pengguna aktif dan kebiasaan mereka |
| "Rata-rata cukup untuk merencanakan" | Sistem harus tahan puncak. Rencanakan dengan rps puncak dan cadangan N+1 |
| "Teks itu kecil, abaikan saja" | Untuk 100 juta pengguna, teks saja sudah ratusan TB dalam lima tahun |
| "Kode acak 5 karakter tidak mungkin kembar" | Dengan 50.000 kode, tabrakan sudah terjadi (lab: 0–3 per percobaan) |
| "UUID selalu pilihan terbaik untuk ID" | UUIDv4 besar dan tidak terurut. Untuk primary key yang sering disisipkan, ID terurut waktu lebih ramah index |
| "Angka latensi dari internet itu pasti benar" | Banyak tabel berasal dari sekitar 2009–2012. Pakai urutannya, ukur angkanya |

## 7. 🛠️ Hands-on (Python + Docker)

**Skenario:** empat kegiatan kecil: menghitung tiga skenario dengan kalkulator, mengukur angka latensi di mesinmu, membandingkan cara membuat ID, dan memvalidasi asumsi "rps per server" dengan load test.
**Prasyarat:** Docker Desktop. Lab memakai kurang dari 400 MB RAM dan sekitar 70 MB disk sementara.
**Struktur:** [lab/](lab/) berisi `kalkulator.py` + folder `skenario/` (berkas JSON berisi asumsi), `ukur_angka.py`, `id_unik.py`, `layanan.py` (layanan berkapasitas diketahui), `loadtest.py`, dan `smoke_test.py`.

> 🔐 Lab tidak menerbitkan port apa pun ke luar Docker.
> Kalau kamu mengubah berkas di `skenario/` atau `.py`, jalankan `docker compose build alat` sebelum menjalankannya lagi.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Buka `skenario/twitter-mini.json` dan `skenario/whatsapp-mini.json`. Sebelum menjalankan kalkulator, hitung dengan tangan (pangkat sepuluh) rps tulis, rps baca, dan data per hari untuk keduanya. Tulis juga tebakanmu untuk angka-angka di `ukur_angka.py`, urutkan dari yang tercepat.

### Langkah 3: Amati
```bash
docker compose run --rm --no-deps alat kalkulator.py skenario/twitter-mini.json
docker compose run --rm --no-deps alat kalkulator.py skenario/whatsapp-mini.json
docker compose run --rm --no-deps alat ukur_angka.py
docker compose run --rm --no-deps alat id_unik.py
```

| Skenario | rps tulis (puncak) | rps baca (puncak) | Data per hari | Total disimpan | Server |
|---|---|---|---|---|---|
| Twitter-mini | | | | | |
| WhatsApp-mini | | | | | |

| Operasi (dari `ukur_angka.py`) | Hasilmu | Tebakanmu |
|---|---|---|
| Akses acak ke memori | | |
| SHA-256 atas 1 KB | | |
| Tulis 100 byte + fsync | | |
| Tulis 1 MB ke disk | | |
| RTT TCP localhost | | |
| HTTP ke container lain | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Skenario | rps tulis (puncak) | rps baca (puncak) | Data per hari | Total disimpan | Server |
|---|---|---|---|---|---|
| Twitter-mini | 6.944 | 347.222 | 60 GB | 328,5 TB (5 tahun, 3 salinan) | 179 |
| WhatsApp-mini | 462.963 | 462.963 | 4 TB | 364,9 TB (±1 bulan, 3 salinan) | 94 |

Perhatikan bentuknya: Twitter-mini didominasi baca (50:1), sedangkan WhatsApp-mini menulis sebanyak membaca dan menghasilkan data per hari 67 kali lebih besar, walaupun disimpan jauh lebih singkat.

| Operasi | Hasil penulis |
|---|---|
| Akses acak ke memori (termasuk overhead Python) | ±258 ns |
| SHA-256 atas 1 KB | ±1,2 µs |
| Tulis 100 byte + fsync | ±162 µs |
| Tulis 1 MB berurutan ke disk | ±1,5 ms |
| RTT TCP localhost | ±41 µs |
| HTTP ke container lain (koneksi baru) | ±1,2 ms |
| DNS lookup nama service Docker | ±199 µs |

`id_unik.py`: UUIDv4 ±346.000 ID/detik, Snowflake ±1.045.000 ID/detik (dalam satu proses Python). Tabrakan kode 4 karakter dari 20.000 kode: 7–17 (harapan ±13,5); 5 karakter dari 50.000 kode: 0–3 (harapan ±1,4); 7 karakter: 0.

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
1. **Salah satuan.** Ubah `byte_per_tulis` di `twitter-mini.json` dari `300` menjadi `300000` (seolah-olah setiap tweet berisi foto 300 KB), bangun ulang (`docker compose build alat`), lalu hitung lagi. Berapa total penyimpanannya? Apakah keputusan desain berubah?
2. **Puncak yang terlupakan.** Ubah `faktor_puncak` di `toko-bu-sari.json` menjadi `1`. Berapa server yang "dibutuhkan"? Apa yang terjadi saat flash sale kalau kamu memesan sejumlah itu?
3. **Jam yang mundur.** Di `id_unik.py`, kelas `Snowflake` menolak membuat ID kalau jam mesin mundur. Mengapa itu lebih aman daripada diam-diam melanjutkan? Apa yang bisa membuat jam server mundur? (Petunjuk: sinkronisasi waktu NTP; topik ini kembali di A02.)

### Langkah 5: Validasi Asumsi "rps per server"
`layanan.py` punya 4 jalur kerja dengan 25 ms per request. Dengan rumus dari B01, kapasitasnya 4 × 1 / 0,025 = **160 rps**. Ukur:
```bash
docker compose run --rm --no-deps alat loadtest.py --concurrency 40 --duration 6 --repeat 3
WORKERS=8 docker compose up -d --wait
docker compose run --rm --no-deps alat loadtest.py --concurrency 40 --duration 6 --repeat 3
```

| Konfigurasi | Kapasitas teoretis | rps terukur | Selisih |
|---|---|---|---|
| 4 jalur × 25 ms | 160 rps | | |
| 8 jalur × 25 ms | 320 rps | | |

<details><summary>Hasil uji penulis</summary>

4 jalur × 25 ms: terukur **157 rps** (teoretis 160, selisih 2%). 8 jalur × 25 ms: terukur **315 rps** (teoretis 320, selisih 2%). Angka inilah yang dipakai sebagai `rps_per_server` di `toko-bu-sari.json`. Kalau kapasitas terukur jauh di bawah teoretis, ada bottleneck lain (CPU, jaringan, pengukur), dan estimasimu harus memakai angka terukur.

</details>

### Langkah 6: Refleksi dan Bersihkan
- Asumsi mana di `twitter-mini.json` yang paling memengaruhi jumlah server? Mana yang paling memengaruhi penyimpanan?
- Di mesinmu, berapa kali lebih lambat HTTP ke container lain dibanding akses memori? Apa artinya bagi desain yang memanggil service lain berkali-kali per request?
- Untuk URL pendek (B12), berapa panjang kode base62 yang kamu pilih untuk 1 miliar URL, dan bagaimana menangani tabrakan?

```bash
docker compose down -v
```

**Tantangan ekstra:** tambahkan berkas `skenario/youtube-mini.json` dengan media video: asumsikan sebagian kecil pengguna mengunggah video berukuran besar setiap hari. Tambahkan juga kolom baru di `kalkulator.py` untuk penyimpanan media terpisah dari metadata. Mana yang lebih besar, dan berapa kali?

## 8. 🧠 Cara Mengingat

- **Analogi:** memesan nasi kotak. Tidak perlu tahu jumlah tamu pasti, cukup ratusan atau ribuan. Tulis asumsimu ("tiap keluarga bawa 4 orang"), lalu tambah cadangan.
- **Mnemonik lima langkah:** **A-B-P-B-S** → **A**sumsi, **B**eban, **P**enyimpanan, **B**andwidth, **S**erver. "Ayo Bikin Perkiraan Biar Selamat."
- **Gambar mental:** tangga latensi memori → SSD → pusat data → antarbenua, dengan "×1.000" di setiap anak tangga.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Detik per hari dibulatkan? | ±10⁵ (86.400) |
| 1 juta request/hari = berapa rps? | ±12 rps |
| Rumus penyimpanan total? | tulis/hari × ukuran × hari retensi × jumlah salinan |
| Rumus jumlah server? | ⌈rps puncak / rps per server⌉ + 1 |
| Mengapa memisahkan baca dan tulis? | Rasionya menentukan desain (cache/replika vs penyimpanan kuat tulis) |
| Urutan latensi memori, SSD, pusat data, antarbenua? | ~100 ns, ~100 µs, ~0,5 ms, ~150 ms |
| Susunan ID gaya Snowflake? | waktu (41 bit) + mesin (10 bit) + urutan (12 bit) |
| Kelemahan UUIDv4 sebagai primary key? | Besar dan tidak terurut, sehingga sisipan ke index tersebar |
| Rumus tabrakan ID acak? | ±n² / (2 × ruang) |

## 9. ✅ Key Takeaways

1. Estimasi kapasitas mencari orde besaran dengan asumsi tertulis. Lima langkahnya: asumsi, beban, penyimpanan, bandwidth, server.
2. Pakai pangkat sepuluh, tulis satuan, dan uji kewajaran hasil.
3. Pisahkan baca dan tulis, dan hitung media terpisah dari teks.
4. Asumsi "kapasitas per server" harus diukur. Di lab, rumus `jumlah worker / S` meleset hanya 2%.
5. Hafalkan urutan latensi (memori ≪ disk ≪ jaringan lokal ≪ antarbenua), dan ukur angka pastinya di mesinmu.
6. ID unik di banyak server bisa dibuat tanpa koordinasi dengan skema gaya Snowflake. ID acak pendek pasti bertabrakan pada jumlah yang lebih kecil dari dugaan.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. 20 juta pengguna aktif harian, masing-masing 5 aksi tulis per hari. Rps tulis rata-rata kira-kira?
   a) 100 · b) 1.000 · c) 10.000 · d) 100.000
2. 1 juta foto baru per hari, 2 MB masing-masing, disimpan 3 tahun dengan 3 salinan. Total kira-kira?
   a) 6 TB · b) 600 TB · c) 6,6 PB · d) 66 PB
3. Mana yang **paling** lambat?
   a) Baca dari memori · b) fsync ke SSD · c) RTT di dalam pusat data · d) RTT Jakarta–Amsterdam
4. Kamu butuh ID yang terurut waktu, 64 bit, dan dibuat di 50 server tanpa koordinasi. Pilihan paling cocok?
   a) Auto-increment · b) UUIDv4 · c) Gaya Snowflake · d) Kode acak 6 karakter
5. Dengan ID acak di ruang N, jumlah ID digandakan. Jumlah tabrakan yang diharapkan menjadi?
   a) Sama · b) 2× · c) 4× · d) Setengah

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Estimasi untuk layanan ojek online: 5 juta perjalanan per hari, setiap pengemudi aktif mengirim lokasi setiap 4 detik, 500.000 pengemudi aktif saat puncak. Hitung rps tulis lokasi saat puncak dan data lokasi per hari (asumsikan 50 byte per pembaruan). Mana yang lebih berat: perjalanan atau lokasi? |
| ⭐⭐ Coding / Lab | Tambahkan generator UUIDv7 sederhana ke `id_unik.py` (48 bit milidetik di depan, sisanya acak; lihat RFC 9562), lalu tunjukkan bahwa ID-nya terurut waktu seperti Snowflake tetapi tidak butuh nomor mesin |
| ⭐⭐⭐ Desain | Lakukan estimasi lengkap (lima langkah) untuk layanan penyimpanan foto keluarga: 10 juta pengguna terdaftar, 20% aktif harian, rata-rata 3 foto diunggah dan 30 foto dilihat per pengguna aktif per hari, foto disimpan selamanya. Tentukan penyimpanan setelah 5 tahun, bandwidth keluar saat puncak, dan dua keputusan desain yang muncul dari angka itu |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, lakukan estimasi lima langkah untuk "Instagram-mini" (50 juta pengguna aktif harian, 1 foto diunggah per 10 pengguna per hari, 50 foto dilihat per pengguna). Tulis semua asumsi, lalu cocokkan cara berpikirmu dengan kunci.

**Debat A vs B:** *Pilihan A:* primary key UUIDv4 untuk tabel pesanan. *Pilihan B:* ID 64-bit gaya Snowflake. Untuk toko yang berencana memecah databasenya (I02) dalam dua tahun, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b (10⁸ / 10⁵ = 10³) · 2-c (2 TB/hari × 1.095 × 3 ≈ 6,6 PB) · 3-d · 4-c · 5-c.

**Latihan ⭐ (kerangka):** lokasi: 500.000 / 4 = 125.000 rps tulis saat puncak. Data per hari (anggap rata-rata 1/3 dari puncak sepanjang hari): ±42.000 × 50 B × 86.400 ≈ 180 GB/hari. Perjalanan: 5 × 10⁶ / 10⁵ = 50 rps. Lokasi ±2.500 kali lebih berat, jadi desainnya ditentukan oleh pembaruan lokasi, bukan pemesanan.

**Whiteboard (kerangka):** unggah 5 juta foto/hari ≈ 50 rps tulis; lihat 2,5 miliar/hari ≈ 29.000 rps (puncak ×3 ≈ 87.000); foto 2 MB → 10 TB/hari; thumbnail untuk tampilan (50 KB) → bandwidth keluar puncak ±4 GB/s. Keputusan: object storage + CDN (I10), metadata terpisah, thumbnail dibuat saat unggah.

**Debat A vs B (analisis ringkas):** B lebih kecil (8 vs 16 byte, penting untuk index dan foreign key), terurut waktu (sisipan ramah B-tree, B05), dan bisa membawa informasi shard seperti di Instagram. A tidak butuh nomor mesin dan tidak membocorkan waktu. Untuk tabel pesanan dengan rencana sharding, B biasanya lebih tepat. UUIDv7 adalah jalan tengah yang patut disebut.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Asumsi ditulis di samping angka | |
| Satuan benar dan pembulatan wajar | |
| Baca/tulis dan media dipisahkan | |
| Ada keputusan desain yang diturunkan dari angka | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Estimasi QPS dan penyimpanan untuk sistem X | Asumsi tertulis → rps rata-rata dan puncak → penyimpanan dengan retensi dan salinan → bandwidth → server; uji kewajaran | Langsung angka tanpa asumsi, atau menolak menebak |
| 2 | Bagaimana membuat ID unik di sistem terdistribusi? | Bandingkan auto-increment, UUID (v4/v7), Snowflake; sebut ukuran, urutan, koordinasi, jam mundur | Hanya "pakai UUID" tanpa tradeoff |
| 3 | Berapa panjang kode URL pendek untuk 1 miliar URL? | Ruang base62, paradoks ulang tahun, cek tabrakan di database atau counter yang dikodekan | Mengira tabrakan mustahil |
| 4 | Sebutkan beberapa angka latensi penting | Urutan memori, SSD, pusat data, antarbenua dengan orde besaran; akui angka berubah | Angka sangat presisi tanpa sadar usang, atau tidak tahu urutannya |
| 5 | Bagaimana tahu satu server sanggup berapa rps? | Ukur dengan prototipe dan load test; rumus worker / S sebagai pemeriksa | Menebak "10.000 rps" |

**Pertanyaan lanjutan ("bagaimana kalau…"):** pengguna 10×? Retensi diubah dari 5 tahun ke selamanya? Separuh tulisan berisi video?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**B11: Message Queue Dasar & Async Processing**), kita memakai antrean untuk menyerap puncak tulis yang baru saja kita hitung, agar kapasitas tidak perlu dipesan untuk puncak tertinggi. Konsep dari bab ini akan kembali di B12 (estimasi URL shortener), I02 (ID dan sharding), A02 (jam yang tidak bisa dipercaya), dan A09 (perencanaan kapasitas dengan data nyata).

- Bacaan primer: Jeff Dean, ["Designs, Lessons and Advice from Building Large Distributed Systems"](https://research.cs.cornell.edu/ladis2009/talks/dean-keynote-ladis2009.pdf), LADIS 2009 (slide "Numbers Everyone Should Know"; ingat bahwa angkanya dari 2009). Spesifikasi UUIDv7: [RFC 9562](https://www.rfc-editor.org/rfc/rfc9562).
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): lampiran "Powers of two table" dan "Latency numbers every programmer should know"
  → *system-design* (karanpratapsingh): bagian estimasi di setiap studi kasus (URL shortener, WhatsApp, Twitter)
  → *system-design-101* (ByteByteGo): panduan tentang estimasi dan pembuatan ID unik
  Primer memakai pangkat dua, bab ini memakai pangkat sepuluh agar hitungan di kepala lebih mudah; keduanya sah. Tabel latensi Primer sudah lama, jadi lab meminta kamu mengukur sendiri. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (memesan nasi kotak). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Twitter 2010, Instagram ±2012 dengan catatan tanggal). (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Unique ID generation tercakup. (BL-32)
- [x] Pembaca mengukur angka latensi sendiri; CHEATSHEET dibuat dengan rentang + sumber + tahun. (BL-15)
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
