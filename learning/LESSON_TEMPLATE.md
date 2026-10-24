# [Kode Bab] — [Judul Bab]

> **Level:** Basic / Intermediate / Advanced · **Estimasi:** ±5 jam · **Prasyarat:** [bab sebelumnya]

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
Setelah bab ini, kamu bisa:
1. [kata kerja terukur: menjelaskan / membandingkan / mengimplementasikan / mengestimasi]
2. ...
3. ...

## 2. 🤔 Pemanasan: Tebak Dulu
Skenario singkat + 2–3 pertanyaan. Tulis jawabanmu sebelum lanjut.

<details><summary>Buka jawaban (setelah menebak!)</summary>

Jawaban + penjelasan singkat. Rujuk ke bagian teori.

</details>

## 3. 📖 Teori
### 3.1 Masalahnya: apa yang rusak tanpa konsep ini?
Cerita/analogi sehari-hari (maks. 1 layar).

### 3.2 Konsep inti
Definisi ringkas → cara kerja → **diagram Mermaid**.

### 3.3 Variasi & tradeoff
| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|

### 3.4 Angka yang perlu diingat
(latency, throughput, ukuran — rujuk `CHEATSHEET.md`)

> 🔎 **Naik Level (opsional):** pendalaman bagi yang ingin lebih jauh.

## 4. 🏭 Contoh Penerapan Nyata
2–3 contoh: produk/perusahaan, masalah yang dihadapi, keputusan desain, hasilnya.

☁️ **Di cloud:** satu baris pemetaan alat lab ke layanan cloud, lihat [CLOUD_MAPPING.md](CLOUD_MAPPING.md). (BL-10)

## 5. 💡 Tips & Trik
- Aturan praktis (rule of thumb)
- Perintah/alat yang menghemat waktu
- Pertanyaan yang harus ditanyakan sebelum memilih desain
- 🔐 **Kotak Keamanan:** risiko keamanan yang relevan di topik ini (BL-09)

## 6. ⚠️ Kesalahan Umum & Mitos
| Mitos / Kesalahan | Kenyataan |
|---|---|

## 7. 🛠️ Hands-on (Go / Python + Docker)
**Skenario:** [apa yang dibangun & kenapa]
**Prasyarat:** Docker, Go ≥ x / Python ≥ y
**Struktur:** `lab/` berisi `docker-compose.yml`, kode, skrip ukur.

1. **Jalankan** — `docker compose up --build`
2. **Prediksi** — tulis dulu apa yang kamu kira akan terjadi
3. **Amati** — jalankan skrip ukur; isi tabel hasil:

   | Skenario | Latency p50 | p99 | Error |
   |---|---|---|---|
   | Sebelum | | | |
   | Sesudah | | | |

4. **🔥 Rusakkan sistemnya** — matikan komponen X / tambah latency; catat yang terjadi
5. **Refleksi** — kenapa hasilnya begitu? Cocokkan dengan teori
6. **Bersihkan** — `docker compose down -v`

Kode tersedia dalam **Go** dan **Python** (`lab/go/`, `lab/python/`).
**Tantangan ekstra:** modifikasi lab untuk [variasi].

## 8. 🧠 Cara Mengingat
- **Analogi:** ...
- **Mnemonik / akronim:** ...
- **Gambar mental:** satu diagram yang bisa digambar ulang dalam 1 menit
- **Flashcard:**

  | Pertanyaan | Jawaban |
  |---|---|

## 9. ✅ Key Takeaways
1. ...
2. ... (5–7 poin)

## 10. 📝 Latihan
**Kuis cepat (5 soal)** — pilihan ganda disertai alasan; kunci di bawah.

**Latihan berjenjang**
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | ... |
| ⭐⭐ Coding / Lab | ... |
| ⭐⭐⭐ Desain | ... |

**Whiteboard Drill (10 menit):** gambar [sistem X] tanpa melihat catatan, lalu cocokkan dengan kunci.

**Debat A vs B:** [pilihan A] atau [pilihan B] untuk [kondisi]? Tulis pilihanmu + 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

...

</details>

## 11. 🎤 Pertanyaan Wawancara
| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | ... | ... | ... |

**Pertanyaan lanjutan ("bagaimana kalau…"):** skala ×10, komponen mati, biaya dipangkas setengah.

## 12. 🔗 Lanjut Belajar
- Bab terkait: ...
- Bacaan/video: ...
- 🔍 **Bandingkan sumber** (BL-40): 2–3 tautan (mis. Primer, Karan, SD101, blog engineering) + 1 kalimat di mana mereka berbeda pendapat atau sudah usang.
- Masih ada pertanyaan terbuka? → catat di `BACKLOG.md` dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [ ] Analogi berasal dari kehidupan sehari-hari (warung, antrean, ojek), bukan istilah kuliah. (BL-25)
- [ ] Istilah Inggris dijelaskan dalam bahasa Indonesia saat pertama muncul dan masuk `GLOSSARY.md`. (BL-03)
- [ ] Setiap contoh perusahaan punya sumber primer + tahun. (BL-06)
- [ ] Kotak "Bandingkan sumber" terisi. (BL-40)
- [ ] Lab diuji di mesin bersih 8 GB. (BL-04)
