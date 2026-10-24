# Sumber Rujukan & Cara Memakainya

> Tiga repositori ini adalah **bahan rujukan**, bukan bahan yang disalin. Semua teks, diagram, dan kode di bab ditulis sendiri.
> Pemetaan topik ke bab ada di [COVERAGE.md](COVERAGE.md). Item tindak lanjut ada di [BACKLOG.md](BACKLOG.md) (BL-31 dan seterusnya).

## 1. Ringkasan Sumber

| Sumber | Isi | Dipakai untuk | Lisensi |
|---|---|---|---|
| [donnemartin/system-design-primer](https://github.com/donnemartin/system-design-primer) | README panjang: indeks topik, panduan belajar per jadwal (short/medium/long), metode wawancara 4 langkah, 8 desain terselesaikan, 6 desain OO, deck Anki, lampiran angka latensi, arsitektur & blog engineering perusahaan | Daftar cakupan, kerangka jawaban wawancara, daftar bacaan arsitektur nyata | CC BY 4.0 (boleh diadaptasi dengan atribusi) |
| [ByteByteGoHq/system-design-101](https://github.com/ByteByteGoHq/system-design-101) | Hanya **indeks** ±400 tautan ke panduan visual ByteByteGo, 15 kategori | "Pendapat kedua" visual per topik; daftar studi kasus perusahaan nyata (Real World Case Studies) untuk bagian "Contoh Penerapan Nyata" | CC BY-NC-ND 4.0 (**tanpa turunan**: hanya tautkan, jangan salin/adaptasi) |
| [karanpratapsingh/system-design](https://github.com/karanpratapsingh/system-design) | 5 bab: konsep + 5 studi kasus (URL Shortener, WhatsApp, Twitter, Netflix, Uber) dengan kerangka tetap | Kerangka studi kasus, pertanyaan bottleneck, topik yang belum ada di rencana | CC BY-NC-ND 4.0 (file LICENSE repo; **tanpa turunan**: hanya tautkan) |

> Catatan keandalan: isi tiap sumber dibaca lewat ringkasan otomatis; sebagian bagian Karan (Uber, WhatsApp, URL Shortener) hanya berupa ringkasan, dan format SD101 disimpulkan dari judul. Verifikasi isi penuh ditunda (BL-42).

## 2. Cara Memakai per Bab (rutinitas)

1. **Tebak dulu** sendiri (tanpa membuka sumber).
2. **Baca cepat** perlakuan topik di ketiga sumber (≤ 30 menit).
3. **Tulis penjelasan & lab sendiri.**
4. **Verifikasi contoh perusahaan** ke sumber primer (blog engineering / paper), bukan hanya judul di SD101 (BL-06).
5. **Isi kotak "Bandingkan sumber"** di bab: 2–3 tautan + 1 kalimat tentang di mana sumber berbeda pendapat atau sudah usang (BL-40).
6. **Buat flashcard sendiri.** Deck Anki Primer hanya dipakai sebagai pembanding (BL-24).

## 3. Kerangka Studi Kasus (dari Karan, untuk capstone)

Requirements (fungsional, non-fungsional, tambahan) → Estimasi (traffic, storage, bandwidth) → Model data → Desain API → Desain tingkat tinggi → Desain detail → **Bottleneck sebagai pertanyaan** ("bagaimana kalau service ini mati?", "apakah gateway jadi single point of failure?").
Digabung dengan metode 4 langkah Primer (use case & asumsi → desain tingkat tinggi → komponen inti → skala). Varian template: BL-39.

## 4. Jalur Cepat (dari tabel jadwal Primer)

Untuk pembaca dengan waktu terbatas: baca indeks topik + beberapa arsitektur nyata + metode wawancara; kerjakan sebagian studi kasus. Detail jalur ini: BL-43 (terkait BL-22).

## 5. Aturan Atribusi

- SD101: tautkan saja. Jangan menyalin teks atau menggambar ulang diagramnya.
- Primer: boleh mengadaptasi, wajib menyebut sumber.
- Karan: CC BY-NC-ND 4.0, sama dengan SD101. Hanya tautkan; kerangka studi kasus kita adalah desain sendiri yang terinspirasi, bukan salinan.
- Untuk semua: tulis ulang dengan kata dan diagram sendiri; cantumkan sumber di "Lanjut Belajar".
