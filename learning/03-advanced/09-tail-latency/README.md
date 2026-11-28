# A09 — Performa di Skala Besar: Tail Latency & Capacity Planning

> **Level:** Advanced · **Estimasi:** ±5 jam · **Prasyarat:** [B09](../../01-basic/09-scalability-vertical-horizontal/README.md), [B10](../../01-basic/10-estimasi-kapasitas/README.md), [B12](../../01-basic/12-observability-capstone-url-shortener/README.md) (persentil), [I08](../../02-intermediate/08-resilience/README.md)
> **Status:** 🟠 DRAF. Lab sudah dijalankan penulis di container Linux (Docker 29.9) pada 28-11-2026, tetapi belum diuji di mesin bersih 8 GB dan belum melewati pilot pembaca (BL-21). Angka bergantung pada CPU dan beban mesin; bandingkan pola, bukan angka mutlak.

**Checklist progres** (centang saat selesai):
- [ ] Tebak dulu
- [ ] Baca teori
- [ ] Lab: fan-out, hedging, antrean, load shedding
- [ ] Kuis cepat
- [ ] Latihan
- [ ] Flashcard diimpor

---

## 1. 🎯 Tujuan Belajar

B12 memperkenalkan p50, p95, dan p99. Bab ini menjelaskan mengapa di sistem besar, persentil ekor (*tail*) lebih penting daripada rata-rata, mengapa latency melonjak jauh sebelum server "penuh", dan bagaimana merencanakan kapasitas dengan angka, bukan perasaan.

Setelah bab ini, kita bisa:
1. **Menjelaskan** mengapa fan-out memperbesar tail latency, dan menghitung peluangnya.
2. **Menerapkan** hedged request dan menghitung biaya tambahannya.
3. **Menjelaskan** hubungan utilisasi dan latency dengan teori antrean dasar (M/M/1, Little's Law).
4. **Merancang** load shedding agar sistem yang kelebihan beban tetap melayani sebagian pengguna dengan baik.
5. **Menyusun** rencana kapasitas dengan headroom yang beralasan dan mengukur beban tanpa *coordinated omission*.

## 2. 🤔 Pemanasan: Tebak Dulu

Sebuah backend menjawab dalam 5 ms, tetapi 1% request lambat 200 ms (GC pause, disk lambat, tetangga berisik di mesin yang sama).

1. Halaman produk memanggil 100 backend seperti ini secara paralel dan menunggu semuanya. Berapa persen halaman yang lambat (≥ 200 ms)?
2. Kalau request yang belum dijawab setelah 20 ms dikirim ulang ke replika lain, berapa p99 sekarang, dan berapa persen request tambahan?
3. Server dengan satu worker berkapasitas 500 request/detik. Pada 250 request/detik (50%), p99 ±19 ms. Berapa p99 pada 450 request/detik (90%)?
4. Beban naik ke 600 request/detik (120%). Mana yang melayani lebih banyak pengguna dalam target 100 ms: menerima semua request, atau menolak saat antrean sudah berisi 20?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **±63%** (teori 1 − 0,99¹⁰⁰ = 63,4%; lab: 65%). p50 halaman pun menjadi 201 ms. Satu backend yang "99% cepat" membuat mayoritas halaman lambat.
2. **p99 ±8 ms** (dari ±200 ms), dengan hanya **±1% request tambahan**. Hanya request yang memang lambat yang dikirim ulang.
3. **±70–95 ms** di lab (teori M/M/1: ±92 ms). Utilisasi naik 1,8×, p99 naik ±4–5×. Mendekati 100%, latency naik tanpa batas.
4. **Menolak.** Tanpa batas, antrean terus tumbuh: p50 ±0,6 detik dan hanya ±36 request/detik selesai dalam 100 ms. Dengan batas 20, 15% request ditolak cepat, tetapi ±506 request/detik selesai dalam target (p99 60 ms).

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Antrean Kasir Saat Gajian

Satu kasir melayani rata-rata satu pembeli per 2 menit. Saat pembeli datang setiap 4 menit (50%), antrean jarang ada. Saat pembeli datang setiap 2,2 menit (90%), hampir selalu ada antrean panjang, padahal kasir "masih punya 10% waktu luang". Kedatangan dan lama layanan **tidak rata**: kadang tiga pembeli datang bersamaan, kadang satu pembeli membayar dengan uang receh. Variasi itu yang membuat antrean meledak sebelum kasir benar-benar 100% sibuk.

Dan kalau belanja bulanan butuh antre di lima kasir berbeda (fan-out), peluang terjebak di kasir yang lambat jauh lebih besar daripada di satu kasir.

> **Tail latency** adalah latency di persentil tinggi (p99, p99,9): waktu yang dialami request paling lambat. Di sistem dengan banyak komponen dan banyak request per pengguna, ekor ini yang menentukan pengalaman.

### 3.2 Mengapa Ekor Penting

- **Fan-out:** request pengguna yang memanggil K backend dan menunggu semuanya lambat kalau **salah satu** lambat. Peluangnya 1 − (1 − p)^K. Dengan p = 1%: K = 10 → 9,6%; K = 100 → 63%.
- **Banyak request per sesi:** pengguna yang memuat 50 aset per halaman hampir pasti mengalami p99 setiap kali.
- **Pengguna terbaik sering paling lambat:** akun dengan data terbanyak (keranjang besar, riwayat panjang) sering memicu request paling berat.
- **Rata-rata menyembunyikan masalah:** di lab, p50 tetap 5 ms padahal 1% request 40× lebih lambat.

Jeffrey Dean dan Luiz André Barroso membahas ini dalam "The Tail at Scale" (*Communications of the ACM*, 2013), dengan gagasan sistem yang *tail-tolerant*: bukan menghilangkan semua sumber variasi, tetapi merancang agar sistem tetap cepat meskipun variasi itu ada. *[High confidence bahwa artikel ini membahas hedged request dan contoh fan-out 100 server; penulis hanya bisa membaca abstraknya, jadi angka di dalam artikel tidak dikutip di sini.]*

### 3.3 Teknik Tail-Tolerant

| Teknik | Ide | Biaya |
|---|---|---|
| **Hedged request** | Kirim ke replika lain kalau belum ada jawaban setelah X ms (misalnya p95); pakai jawaban pertama | ±(100 − persentil X)% request tambahan; hanya untuk operasi idempotent |
| **Tied request** | Kirim ke dua replika sekaligus dengan tanda; replika yang mulai lebih dulu membatalkan yang lain | Lebih rumit; butuh dukungan server |
| **Timeout + retry dengan budget** | Batasi retry agar tidak memperparah beban (I08) | Bisa memperparah antrean kalau tanpa batas |
| **Kurangi fan-out** | Gabungkan data, cache hasil, kirim ke lebih sedikit partisi | Desain data |
| **Isolasi** | Pisahkan beban berat (batch, laporan) dari beban interaktif | Lebih banyak sumber daya |
| **Hasil parsial** | Jawab dengan 98 dari 100 shard kalau 2 sisanya lambat | Hasil kurang lengkap (pencarian, rekomendasi) |

### 3.4 Teori Antrean Dasar

**Little's Law:** L = λ × W. Rata-rata jumlah request di sistem = laju kedatangan × rata-rata waktu di sistem. 500 request/detik × 0,2 detik = 100 request sedang diproses sekaligus. Berguna untuk ukuran pool koneksi dan jumlah worker.

**Utilisasi:** ρ = λ / μ (laju kedatangan / laju layanan).

**M/M/1** (kedatangan acak Poisson, waktu layanan acak eksponensial, satu server):
- Rata-rata waktu di sistem W = S / (1 − ρ), dengan S = rata-rata waktu layanan.
- Waktu di sistem berdistribusi eksponensial, sehingga p99 ≈ W × ln(100) ≈ 4,6 × W.

| ρ | W (S = 2 ms) | p99 teori | p99 lab |
|---|---|---|---|
| 50% | 4 ms | 18 ms | 18–23 ms |
| 70% | 6,7 ms | 31 ms | 30–31 ms |
| 80% | 10 ms | 46 ms | 54–67 ms |
| 90% | 20 ms | 92 ms | 68–145 ms |
| 95% | 40 ms | 184 ms | 71–159 ms |

Pada beban rendah, lab cocok dengan teori hampir persis. Mendekati 100%, hasil sangat bervariasi antar-percobaan: antrean butuh waktu lama untuk mencapai keadaan stabil, dan satu ledakan kedatangan bisa mendominasi run 6 detik. Pelajaran praktisnya sama: **jangan merencanakan utilisasi rata-rata di atas ±70%** untuk layanan interaktif, karena di atas itu p99 naik sangat cepat dan tidak bisa diprediksi.

### 3.5 Load Shedding

Saat beban melebihi kapasitas, antrean tanpa batas berarti **semua** pengguna menunggu lama, dan banyak yang menyerah lalu mencoba lagi (beban makin besar). Lebih baik menolak sebagian dengan cepat:
- **Batas antrean / concurrency:** tolak (HTTP 503 atau 429) kalau antrean penuh (lab).
- **Deadline:** buang request yang sudah melewati batas waktu klien sebelum diproses; jawabannya toh tidak akan dipakai.
- **Prioritas:** tolak beban yang kurang penting dulu (prefetch, analitik) sebelum checkout.
- **Adaptif:** sesuaikan batas berdasarkan latency yang terukur.

Yang diukur adalah **goodput**: request yang selesai dalam target, bukan sekadar yang diterima.

### 3.6 Capacity Planning

1. **Ukur** kapasitas satu instance dengan load test sampai p99 melewati SLO (bukan sampai error).
2. **Perkirakan** beban puncak dari data (B10): rata-rata × faktor puncak, plus pertumbuhan.
3. **Tetapkan headroom:** target utilisasi pada puncak, misalnya ≤ 60–70%, plus cadangan untuk kehilangan satu zona (N+1, B09).
4. **Hitung** jumlah instance = beban puncak / (kapasitas per instance × target utilisasi), dibulatkan ke atas, plus cadangan zona.
5. **Validasi** dengan load test pada skala itu dan pantau terus; rencana kapasitas adalah dokumen hidup.

**Coordinated omission:** generator beban yang menunggu jawaban sebelum mengirim request berikutnya (*closed-loop*) diam-diam mengirim lebih sedikit saat server lambat, sehingga tidak mengukur request yang "seharusnya" dikirim selama server macet. Hasilnya p99 terlihat jauh lebih baik dari kenyataan. Lab memakai beban *open-loop*: request dikirim sesuai jadwal Poisson, dan latency diukur dari jadwal kirim.

### 3.7 Kapan Tidak Perlu

Layanan dengan sedikit pengguna, tanpa fan-out, dan tanpa SLO ketat jarang butuh hedging atau model antrean. Mulailah dengan mengukur p99 (B12); kalau p99 sudah jauh di bawah target, prioritas lain lebih penting.

## 4. 🏭 Contoh Penerapan Nyata

**"The Tail at Scale" (Google, 2013).** Jeffrey Dean dan Luiz André Barroso, *Communications of the ACM* 56, hlm. 74–80, 2013. Abstraknya membuka dengan pengamatan bahwa sistem yang merespons dalam 100 milidetik terasa lebih lancar dan alami bagi pengguna, dan memperkenalkan istilah *latency tail-tolerant* untuk sistem yang tetap responsif meskipun komponennya kadang lambat. Artikel ini menjadi rujukan utama untuk hedged request dan efek fan-out.
Sumber: [Google Research: The Tail at Scale](https://research.google/pubs/the-tail-at-scale/). *[Isi lengkap tidak bisa diakses penulis (ACM 403); bandingkan klaim bab ini dengan artikelnya.]*

**Kasus dari bab sebelumnya:** AWS US-EAST-1 2021 (A08) memperlihatkan retry yang tidak terkendali mempertahankan kemacetan jaringan, alasan yang sama mengapa load shedding dan budget retry penting.

☁️ **Di cloud:** load test terkelola (Azure Load Testing, Distributed Load Testing on AWS), autoscaling berdasarkan latency atau antrean (KEDA, target tracking), dan load shedding di gateway (rate limit, concurrency limit di Envoy). Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Pantau p99 dan p99,9 per endpoint**, bukan hanya rata-rata, dan lihat histogramnya.
- **Hedging hanya untuk operasi idempotent** (baca), dengan ambang di sekitar p95 terukur, dan batasi agar tidak lebih dari beberapa persen beban.
- **Target utilisasi interaktif ±50–70%**; layanan batch boleh lebih tinggi.
- **Batasi antrean dan concurrency** di setiap lapisan; tolak dengan cepat dan beri `Retry-After`.
- **Teruskan deadline** dari klien ke seluruh rantai panggilan (gRPC deadline, header timeout), dan buang pekerjaan yang sudah kedaluwarsa.
- **Load test open-loop** (k6 dengan executor *arrival-rate*, wrk2, Vegeta) agar tidak terkena coordinated omission. *[Medium confidence untuk nama fitur di masing-masing alat; periksa dokumentasinya.]*
- 🔐 **Kotak Keamanan:** load shedding juga pertahanan terhadap serangan beban (DoS). Pastikan permintaan dari pengguna yang sudah login dan transaksi penting tidak ditolak lebih dulu dari lalu lintas anonim, dan rate limit per klien (I09) berjalan sebelum antrean. Load test terhadap sistem pihak ketiga atau produksi butuh izin tertulis; lab ini hanya membebani container lokal dan tidak menerbitkan port.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Rata-rata latency 6 ms, berarti cepat" | 1% request 200 ms membuat 63% halaman dengan fan-out 100 lambat |
| "Server baru penuh di 100% CPU" | p99 sudah naik ±5× di 90% utilisasi (lab dan teori M/M/1) |
| "Menerima semua request lebih ramah pengguna" | Lab 120%: tanpa batas hanya ±36/detik selesai tepat waktu; dengan batas ±506/detik |
| "Hedging menggandakan beban" | Dengan ambang yang tepat hanya ±1% request tambahan (lab) |
| "Load test kami menunjukkan p99 bagus" | Generator closed-loop menyembunyikan lonjakan (coordinated omission) |

## 7. 🛠️ Hands-on (Go + Docker)

**Skenario:** dua replika backend (`b1`, `b2`) dengan dua endpoint. `/kerja` menjawab dalam 5 ms, tetapi 1% request (`P_LAMBAT`) lambat 200 ms. `/antre` dilayani oleh **satu** worker dengan waktu layanan acak eksponensial rata-rata 2 ms (kapasitas ±500 request/detik); `?batas=N` menolak request kalau antrean sudah berisi N. `alat` adalah generator beban open-loop.
**Prasyarat:** Docker Desktop. Go tidak perlu dipasang. Lab memakai kurang dari 200 MB RAM, tetapi worker `/antre` memakai satu inti CPU penuh selama eksperimen. Tidak ada port yang diterbitkan.
**Struktur:** [lab/](lab/) berisi `cmd/svc/main.go` (backend), `cmd/alat/main.go` (fan-out, hedging, antrean, shedding), `Dockerfile`, dan `docker-compose.yml`.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke      # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Isi tabel di Langkah 3 dengan tebakanmu.

### Langkah 3: Amati
```bash
docker compose run --rm --no-deps alat fanout      # ±1 menit
docker compose run --rm --no-deps alat hedging     # ±1 menit
docker compose run --rm --no-deps alat antrean     # ±40 detik
docker compose run --rm --no-deps alat shedding    # ±40 detik
```

| Eksperimen | Prediksimu | Hasil |
|---|---|---|
| Fan-out K = 100: % halaman ≥ 200 ms | | |
| Hedging 20 ms: p99 dan request tambahan | | |
| Antrean 90%: p99 | | |
| 120% tanpa batas: goodput/detik | | |
| 120% batas 20: goodput/detik | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

**Fan-out** (400 request pengguna per K):
```
K    p50       p95       p99       request pengguna ≥ 200 ms  teori 1−0,99^K
1       5.4 ms    5.5 ms  200.7 ms      2.0%                    1.0%
5       5.6 ms    6.0 ms  201.3 ms      3.8%                    4.9%
10      5.8 ms  201.2 ms  201.7 ms      8.0%                    9.6%
50      7.0 ms  202.1 ms  202.8 ms     40.2%                   39.5%
100   201.4 ms  202.8 ms  203.8 ms     65.0%                   63.4%
```

**Hedging** (2.000 request per mode):
```
tanpa hedging                         p50 5.4 ms  p99 200.5 ms  p99.9 200.9 ms  tambahan 0.0%
hedging setelah 50 ms ke replika lain p50 5.4 ms  p99  55.8 ms  p99.9  56.4 ms  tambahan 1.1%
hedging setelah 20 ms ke replika lain p50 5.4 ms  p99   8.0 ms  p99.9  26.3 ms  tambahan 1.0%
hedging setelah 10 ms ke replika lain p50 5.4 ms  p99   7.5 ms  p99.9  15.9 ms  tambahan 0.8%
```

**Antrean** (dua percobaan, lihat juga tabel di 3.4):
```
utilisasi   p50 (run 1 / 2)    p99 (run 1 / 2)     teori p99
50%         3.7 / 3.7 ms       19.4 / 23.5 ms      18.4 ms
70%         5.7 / 5.2 ms       30.8 / 30.1 ms      30.7 ms
80%         9.7 / 9.2 ms       62.1 / 67.2 ms      46.1 ms
90%        17.7 / 17.5 ms      68.0 / 95.3 ms      92.1 ms
95%        99.3 / 16.2 ms     158.9 / 70.9 ms     184.2 ms
```

**Shedding** (600 request/detik selama 6 detik, SLO 100 ms):
```
tanpa batas antrean   diterima 3589  ditolak 0    p50 624 ms  p99 1328 ms  goodput  36/detik
batas antrean 20      diterima 3035  ditolak 524  p50  29 ms  p99   60 ms  goodput 506/detik
```

Pengamatan:
- Fan-out mengikuti rumus 1 − 0,99^K dengan baik; p50 halaman di K = 100 sudah 201 ms.
- Hedging dengan ambang 10–20 ms (di atas p99 normal 5,5 ms) memangkas p99 dari 200 ms ke 8 ms dengan ±1% beban tambahan. Ambang 50 ms tetap membantu, tetapi p99 tidak bisa di bawah 50 ms.
- Versi pertama backend memakai `time.Sleep` untuk waktu layanan; overhead-nya membuat kapasitas nyata jauh di bawah 500/detik dan antrean meledak di 80%. Penulis menggantinya dengan *busy-wait* agar waktu layanan tepat. Pelajaran: ukur kapasitas nyata, jangan percaya angka di atas kertas.
- Mendekati saturasi, run 6 detik sangat bervariasi (95%: p50 99 ms vs 16 ms). Load test yang terlalu pendek di beban tinggi menyesatkan.

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
Setelah mengubah kode atau variabel, jalankan `docker compose up -d --build --wait` dan `docker compose build alat` lagi.
1. **Lebih banyak request lambat.** `P_LAMBAT=0.05 docker compose up -d --wait`, lalu ulangi `fanout` dan `hedging`. Berapa persen request tambahan dengan hedging 20 ms sekarang?
2. **Closed-loop.** Ubah `bebanTerbuka` agar setiap goroutine menunggu jawaban sebelum mengirim request berikutnya (misalnya 1 goroutine), lalu ulangi `antrean` di 90%. Bandingkan p99 dengan open-loop. Inilah coordinated omission.
3. **Batas yang terlalu kecil.** Ubah batas di `shedding` menjadi 2 dan 200. Bagaimana jumlah ditolak, p99, dan goodput berubah?

### Langkah 5: Refleksi
- Halamanmu memanggil 30 service. Berapa p99 maksimum yang boleh dimiliki setiap service agar p95 halaman di bawah 300 ms?
- Mengapa hedging tidak cocok untuk `POST /pembayaran`?
- Kalau satu instance melayani 500 request/detik pada p99 < 100 ms dan puncak 6.000 request/detik di 3 zona, berapa instance yang kamu sediakan?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** tambahkan deadline: klien mengirim header `Batas-Waktu` (misalnya 100 ms), dan worker membuang request yang sudah melewati batasnya sebelum diproses. Ulangi `shedding` tanpa batas antrean tetapi dengan deadline, dan bandingkan goodput dengan batas antrean 20.

## 8. 🧠 Cara Mengingat

- **Analogi:** antrean kasir saat gajian; belanja bulanan yang harus antre di banyak kasir.
- **Mnemonik:** **EKOR** → **E**kor (p99) lebih penting dari rata-rata, **K**ali-lipat dengan fan-out, **O**ngkos antrean meledak mendekati 100%, **R**em dengan load shedding.
- **Gambar mental:** tabel M/M/1 di 3.4: ρ 50% → 90% membuat p99 ±5×.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Peluang request fan-out ke K backend lambat? | 1 − (1 − p)^K |
| Apa itu hedged request? | Kirim ke replika lain kalau belum ada jawaban setelah ambang; pakai yang pertama |
| Little's Law? | L = λ × W |
| Rata-rata waktu di M/M/1? | S / (1 − ρ) |
| p99 M/M/1 kira-kira? | 4,6 × rata-rata |
| Apa itu goodput? | Request yang selesai dalam target, bukan sekadar diterima |
| Apa itu coordinated omission? | Generator beban closed-loop berhenti mengirim saat server lambat sehingga p99 terlihat lebih baik |

## 9. ✅ Key Takeaways

1. Di sistem besar, ekor latency menentukan pengalaman; fan-out membuat p99 komponen menjadi p50 halaman.
2. Hedged request memangkas ekor dengan biaya kecil, untuk operasi idempotent.
3. Latency naik tajam jauh sebelum 100% utilisasi; rencanakan headroom.
4. Saat kelebihan beban, menolak dengan cepat menghasilkan lebih banyak pengguna yang terlayani tepat waktu.
5. Ukur dengan beban open-loop dan run yang cukup panjang; angka kapasitas di atas kertas sering salah.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Setiap backend punya 0,5% request lambat. Halaman memanggil 200 backend. Peluang halaman lambat kira-kira…
   a) 0,5% · b) 10% · c) 63% · d) 95%
2. Ambang hedging yang wajar adalah sekitar…
   a) p10 · b) p50 · c) p95 · d) 10 detik
3. Server melayani 800 request/detik dengan rata-rata 50 ms di sistem. Berapa request sedang diproses rata-rata?
   a) 16 · b) 40 · c) 160 · d) 800
4. Utilisasi naik dari 50% ke 90% di server M/M/1. Rata-rata waktu di sistem naik…
   a) 1,8× · b) 2× · c) 5× · d) Tidak berubah
5. Saat beban 150% kapasitas, mana yang paling baik untuk pengguna?
   a) Antrean tanpa batas · b) Tolak cepat sebagian dan layani sisanya tepat waktu · c) Restart server · d) Matikan monitoring

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Toko Bu Sari: puncak 3.000 request/detik, satu instance aman 400 request/detik pada p99 < 150 ms, 3 zona, harus tahan kehilangan satu zona. Hitung jumlah instance dan utilisasi saat normal dan saat satu zona hilang |
| ⭐⭐ Coding / Lab | Kerjakan "Rusakkan Sistemnya" nomor 2 dan tantangan ekstra (deadline) |
| ⭐⭐⭐ Desain | Pencarian produk mem-fan-out ke 50 shard indeks (I11). Rancang cara menjaga p99 < 200 ms: hedging, hasil parsial, replika per shard, batas fan-out, dan apa yang ditampilkan ke pengguna kalau 2 shard terlambat |

**Debat A vs B:** *Pilihan A:* naikkan jumlah instance sampai utilisasi puncak 40%. *Pilihan B:* utilisasi puncak 75% dengan hedging dan load shedding. Untuk layanan checkout, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-c (1 − 0,995²⁰⁰ ≈ 63%) · 2-c · 3-b (800 × 0,05) · 4-c (2/(1−0,9) ÷ 2/(1−0,5) = 5) · 5-b.

**⭐ Kunci:** 3.000 / 400 = 7,5 → minimal 8 instance saat semua zona hidup. Agar tetap aman saat satu zona hilang, 2 zona tersisa harus menampung 3.000: 8 instance di 2 zona → total 12 instance (4 per zona), utilisasi normal 3.000 / (12 × 400) ≈ 63% dari kapasitas aman, dan 94% saat satu zona hilang. Pertimbangkan 15 instance kalau 94% dianggap terlalu dekat batas.

**Debat A vs B (analisis ringkas):** Checkout menghasilkan uang dan tidak idempotent secara alami, sehingga hedging terbatas pada baca (stok, harga). A lebih mahal tetapi memberi p99 stabil dan ruang untuk lonjakan tak terduga. B efisien, tetapi load shedding berarti sebagian pembeli ditolak saat puncak, yang pada checkout berarti kehilangan penjualan. Banyak tim memilih headroom besar untuk checkout dan B untuk halaman katalog dan rekomendasi.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Fan-out dan peluang ekor dihitung | |
| Hedging dengan ambang dan biaya | |
| Teori antrean dan headroom | |
| Load shedding dan goodput | |
| Rencana kapasitas dengan cadangan zona | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Mengapa p99 lebih penting dari rata-rata? | Fan-out, banyak request per pengguna, pengguna terberat | "Rata-rata cukup" |
| 2 | Bagaimana mengurangi tail latency? | Hedging, kurangi fan-out, isolasi, hasil parsial, deadline | Hanya "tambah server" |
| 3 | Berapa server yang kamu butuhkan? | Ukur kapasitas per instance, puncak, headroom, N+1 zona | Menebak angka |
| 4 | Apa yang terjadi saat beban melebihi kapasitas? | Antrean meledak, retry storm, load shedding, prioritas | "Autoscaling akan menanganinya" |

**Pertanyaan lanjutan ("bagaimana kalau…"):** autoscaling butuh 3 menit, lonjakan datang dalam 10 detik? GC pause 300 ms setiap menit? Satu pengguna besar membuat 30% beban?

## 12. 🔗 Lanjut Belajar

Bab berikutnya, **A10: Observability Lanjutan & SRE**, mengubah angka-angka di bab ini menjadi SLI, SLO, dan error budget, lalu menambah distributed tracing untuk menemukan **di mana** ekor latency berasal.

- Bacaan primer: Jeffrey Dean & Luiz André Barroso, ["The Tail at Scale"](https://research.google/pubs/the-tail-at-scale/), *Communications of the ACM*, 2013.
- Buku: Martin Kleppmann, *Designing Data-Intensive Applications*, bagian tentang persentil dan "tail latency amplification". *[High confidence untuk topik; nomor bab perlu dicek di edisimu.]*
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian "Performance vs scalability" dan "Latency vs throughput", serta tabel "latency numbers every programmer should know"
  → *system-design* (karanpratapsingh): bagian "Latency and throughput" dan "Availability"
  → *system-design-101* (ByteByteGo): panduan tentang angka latency dan load balancing *[perlu verifikasi]*
  Sumber-sumber ini membahas latency vs throughput secara umum; bab ini menambahkan tail amplification, teori antrean, dan load shedding yang diukur. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (antrean kasir saat gajian). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (The Tail at Scale 2013, hanya abstrak terverifikasi). (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Kotak Keamanan: load shedding sebagai pertahanan beban, izin load test. (BL-09)
- [x] Lab Go (BL-01) dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
