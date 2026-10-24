# [Kode] — Studi Kasus: [Nama Sistem]

> **Level:** Basic / Intermediate / Advanced · **Estimasi:** ±6 jam · **Prasyarat:** [bab konsep yang dipakai]
> Template ini untuk capstone dan bank studi kasus. Untuk bab konsep, pakai [LESSON_TEMPLATE.md](LESSON_TEMPLATE.md).
> Aturan: 1 sistem = 1 studi kasus. Contoh perusahaan nyata wajib bersumber primer (BL-06).

**Checklist progres:**
- [ ] Tebak dulu (desain kasar dari ingatan, 10 menit)
- [ ] Requirements & estimasi
- [ ] Desain tingkat tinggi
- [ ] Desain detail
- [ ] Bottleneck
- [ ] Lab
- [ ] Bandingkan dengan sumber
- [ ] Wawancara tiruan

---

## 0. 🎯 Tujuan Belajar
Setelah studi kasus ini, kamu bisa:
1. Menurunkan requirement dan estimasi kapasitas untuk [sistem].
2. Menggambar desain tingkat tinggi dan menjelaskan peran tiap komponen.
3. Memilih dan mempertahankan 3 tradeoff utama dengan angka.

## 1. 🤔 Tebak Dulu: Gambar Desain Kasarmu
Sebelum membaca, gambar desain [sistem] dalam 10 menit tanpa catatan. Simpan gambarnya; dibandingkan di bagian 8.

## 2. Requirements
Tanyakan dulu, jangan asumsi. Daftar pertanyaan klarifikasi yang akan diajukan ke "pewawancara":
- ...

| Jenis | Requirement |
|---|---|
| Fungsional | ... |
| Non-fungsional (latency, availability, konsistensi, durabilitas) | ... |
| Di luar cakupan (dinyatakan eksplisit) | ... |

## 3. Estimasi & Batasan
Tulis asumsi sebagai angka yang bisa dikoreksi. Rujuk `CHEATSHEET.md`.

| Besaran | Asumsi | Hitungan | Hasil |
|---|---|---|---|
| Pengguna aktif harian | | | |
| Rata-rata & puncak QPS (baca / tulis) | | | |
| Storage (per tahun, 5 tahun) | | | |
| Bandwidth masuk / keluar | | | |
| Memori cache (aturan 80/20) | | | |

> Rasio baca:tulis berapa? Angka ini menentukan seluruh desain.

## 4. Model Data & API
**Entitas utama:** diagram ER (Mermaid) + alasan memilih penyimpanan (SQL / NoSQL / object store).

| Endpoint | Input | Output | Catatan (idempotency, pagination, auth) |
|---|---|---|---|
| | | | |

## 5. Desain Tingkat Tinggi
Mulai dari yang paling sederhana yang memenuhi requirement, lalu skalakan.

1. **Versi 0:** satu server + satu database. Di mana ia patah pertama kali (rujuk estimasi)?
2. **Versi 1..n:** tambahkan komponen satu per satu, tiap penambahan dijawab dengan masalah yang dipecahkannya.

```mermaid
flowchart LR
    C[Client] --> LB[Load Balancer]
    LB --> S[Service]
    S --> D[(Database)]
```

## 6. Desain Detail
Pilih 2–3 komponen yang paling sulit dan dalami (mis. generator ID, fan-out feed, matching lokasi, penyimpanan media).

| Komponen | Opsi | Pilihan & alasan | Tradeoff |
|---|---|---|---|
| | | | |

## 7. Bottleneck & Kegagalan (dijawab sebagai pertanyaan)
Setiap pertanyaan dijawab dengan: **dampak → deteksi → mitigasi → biaya mitigasi.**

| # | Pertanyaan | Jawaban |
|---|---|---|
| 1 | Bagaimana kalau satu service mati? | |
| 2 | Apakah [komponen X] single point of failure? | |
| 3 | Bagaimana kalau beban naik 10×? | |
| 4 | Bagaimana kalau data/replika tertinggal (replication lag)? | |
| 5 | Bagaimana kalau biaya dipangkas setengah? | |

## 8. Bandingkan Sumber
Gambar desainmu di bagian 1 vs desain di bab ini vs sumber lain.
- Apa yang kamu lewatkan? Apa yang kamu tambahkan yang tidak perlu?
- Kotak **Bandingkan sumber** (BL-40): 2–3 tautan (Primer, Karan, SD101, blog engineering) + 1 kalimat di mana mereka berbeda pendapat atau sudah usang.

## 9. 🏭 Contoh Nyata
2–3 contoh perusahaan. Setiap klaim: **sumber primer + tahun** (blog engineering, paper, talk). Detail tak terverifikasi → tandai "diperkirakan".

| Perusahaan | Keputusan desain | Alasan | Sumber (tahun) |
|---|---|---|---|

## 10. 🛠️ Hands-on (Python / Go + Docker)
**Cakupan lab:** versi kecil dari sistem ini; bukan seluruh sistem. Standar lab: PLAN §10 (satu perintah, versi image terkunci, profil ringan untuk mesin 8 GB).
1. Jalankan · 2. Prediksi · 3. Ukur (tabel hasil kosong) · 4. 🔥 Rusakkan (Toxiproxy / matikan container) · 5. Refleksi · 6. Bersihkan

## 11. 📝 Latihan
| Tingkat | Soal |
|---|---|
| ⭐⭐ | Ubah requirement (mis. tambah fitur X): bagian desain mana yang berubah? |
| ⭐⭐⭐ | Skala ×100 atau multi-region: gambar ulang dan hitung ulang biaya |

**Whiteboard drill 10 menit:** gambar ulang desain dari ingatan, cocokkan dengan kunci.

## 12. 🎤 Wawancara Tiruan
Skrip 45 menit: klarifikasi 5 menit → estimasi 5 → desain tingkat tinggi 10 → desain detail 15 → bottleneck 10.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai | Catatan |
|---|:-:|---|
| Mengajukan pertanyaan klarifikasi | | |
| Estimasi masuk akal & asumsi dinyatakan | | |
| Desain dimulai sederhana, berkembang bertahap | | |
| Tradeoff disebut dengan angka | | |
| Kegagalan & bottleneck diantisipasi | | |
| Komunikasi jelas dan terstruktur | | |

## 13. ✅ Key Takeaways
1. ... (5–7 poin)

## 14. 🔗 Lanjut Belajar
- Bab konsep terkait: ...
- Sumber primer: ...
- Pertanyaan terbuka → `BACKLOG.md` (`BL-xx`)

## Catatan Jalur (untuk studi kasus Advanced; BL-22)
- **Jalur Ringan:** bagian 1–7 dan 9, tanpa implementasi komponen tersulit; jalankan alat jadi (mis. etcd) di lab.
- **Jalur Dalam:** semua bagian, termasuk implementasi komponen inti.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [ ] Analogi berasal dari kehidupan sehari-hari, bukan istilah kuliah. (BL-25)
- [ ] Istilah Inggris dijelaskan saat pertama muncul dan masuk `GLOSSARY.md`. (BL-03)
- [ ] Setiap contoh perusahaan punya sumber primer + tahun. (BL-06)
- [ ] Kotak "Bandingkan sumber" terisi. (BL-40)
- [ ] Lab diuji di mesin bersih 8 GB. (BL-04)
