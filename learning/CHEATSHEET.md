# Cheatsheet: Angka & Rumus

> Ringkasan angka dan rumus yang dipakai di banyak bab. Semua angka latensi adalah **perkiraan orde besaran** (BL-15): perangkat keras berubah setiap tahun, jadi hafalkan **urutannya**, bukan angka pastinya, lalu ukur sendiri dengan lab B10 (`ukur_angka.py`).
> Status: tumbuh seiring bab. Kolom "Asal" menyebut dari mana angka itu datang.

## 1. Aritmetika Cepat

| Besaran | Nilai | Catatan |
|---|---|---|
| Detik dalam sehari | 86.400 ≈ 10⁵ | Bulatkan agar hitungan cepat |
| Detik dalam sebulan | ±2,6 juta ≈ 2,5 × 10⁶ | |
| Detik dalam setahun | ±31,5 juta ≈ 3 × 10⁷ | |
| 1 juta request/hari | ±12 rps rata-rata | 10⁶ / 86.400 |
| 1 miliar request/hari | ±12.000 rps rata-rata | |
| Puncak vs rata-rata | 2×–10× (asumsi) | Promo dan acara bisa lebih |
| KB → MB → GB → TB → PB | ×1.000 tiap langkah | Pakai 10³ untuk estimasi |
| 1 juta × 1 KB | ±1 GB | |
| 1 miliar × 1 KB | ±1 TB | |

## 2. Rumus

| Rumus | Arti | Bab |
|---|---|---|
| kapasitas ≈ jumlah_worker / S | S = waktu layanan per request (detik) | B01, B10 |
| rps = pengguna_aktif × aksi_per_hari / 86.400 | Beban rata-rata | B10 |
| storage = tulis_per_hari × ukuran × hari_retensi × salinan | Kebutuhan disk | B10 |
| bandwidth = rps × ukuran_per_request | Kebutuhan jaringan | B10 |
| server = ⌈rps_puncak / rps_per_server⌉ + 1 | Dengan cadangan N+1 | B09, B10 |
| beban_database = Q × (1 − hit_ratio) | Dampak cache | B07 |
| throughput ≈ min(instance × kapasitas, kapasitas_komponen_bersama) | Plafon scale out | B09 |
| percepatan = 1 / ((1 − p) + p / n) | Hukum Amdahl | B09 |
| A_seri = A₁ × A₂ × … | Semua harus hidup | B09 |
| A_paralel = 1 − (1 − A₁)(1 − A₂)… | Cukup satu hidup, kegagalan independen | B09 |
| L = λ × W | Hukum Little: yang sedang diproses = laju × waktu | B01, A09 |
| tabrakan ≈ n² / (2 × ruang) | Paradoks ulang tahun untuk ID acak | B10 |

## 3. Availability

| Availability | Downtime/tahun | Downtime/bulan |
|---|---|---|
| 99% | 3,65 hari | 7,3 jam |
| 99,9% | 8,8 jam | 44 menit |
| 99,95% | 4,4 jam | 22 menit |
| 99,99% | 53 menit | 4,4 menit |
| 99,999% | 5 menit | 26 detik |

## 4. Latensi: Urutan yang Perlu Diingat

Rentang di bawah adalah perkiraan untuk perangkat keras server dan laptop sekitar 2020-an. Daftar aslinya dipopulerkan oleh Jeff Dean dalam keynote LADIS 2009 ("Numbers Everyone Should Know"); angka-angka itu sudah usang di beberapa baris (terutama SSD dan jaringan pusat data), tetapi **urutannya** masih berguna.

| Operasi | Orde besaran | Hasil lab penulis (B10, container, 2026) |
|---|---|---|
| Akses cache CPU (L1/L2) | ~1–10 ns | (tidak terukur dari Python) |
| Akses memori utama | ~100 ns | ±260 ns per akses acak, termasuk overhead Python |
| Baca 1 MB berurutan dari memori | ~10–1.000 µs | ±840 µs (Python menyalin byte) |
| SHA-256 atas 1 KB | ~1 µs | ±1,2 µs |
| Tulis kecil + fsync ke SSD | ~10 µs – 1 ms | ±160 µs |
| Tulis 1 MB berurutan ke SSD | ~0,5–5 ms | ±1,5 ms |
| RTT TCP lokal (satu mesin) | ~10–100 µs | ±41 µs |
| RTT di dalam satu pusat data | ~0,1–1 ms | HTTP ke container lain ±1,2 ms (koneksi baru) |
| RTT antarkota satu negara | ~10–50 ms | Lihat B02 |
| RTT antarbenua | ~100–300 ms | Batas fisik: ±1 ms per 200 km satu arah di serat optik |

Pelajaran utamanya: memori ±1.000× lebih cepat daripada jaringan pusat data, dan jaringan pusat data ±100× lebih cepat daripada jaringan antarbenua. Desain yang menghindari satu RTT antarbenua sering lebih berharga daripada optimasi kode apa pun.

## 5. Ukuran Kasar

| Data | Ukuran kasar | Catatan |
|---|---|---|
| ID numerik 64-bit | 8 byte | Snowflake, bigint |
| UUID | 16 byte (36 karakter sebagai teks) | |
| Baris pengguna sederhana | ±1 KB | Nama, email, beberapa kolom |
| Pesan chat atau tweet (teks + metadata) | ±200–500 byte | Tanpa media |
| Foto ponsel terkompresi | ±1–5 MB | Thumbnail ±10–50 KB |
| Video 1 menit, 1080p | ±50–150 MB | Bergantung codec dan bitrate |
| Cookie maksimum per cookie | ±4 KB | B03 |

## 6. Sumber

- Jeff Dean, ["Designs, Lessons and Advice from Building Large Distributed Systems"](https://research.cs.cornell.edu/ladis2009/talks/dean-keynote-ladis2009.pdf), keynote LADIS 2009.
- Angka availability: aritmetika (365 × 24 × 60 menit per tahun).
- Kolom "Hasil lab penulis": satu kali pengukuran di container Linux; jalankan `ukur_angka.py` di mesinmu.
