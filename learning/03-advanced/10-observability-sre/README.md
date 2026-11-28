# A10 — Observability Lanjutan & SRE

> **Level:** Advanced · **Estimasi:** ±6 jam · **Prasyarat:** [B12](../../01-basic/12-observability-capstone-url-shortener/README.md), [I08](../../02-intermediate/08-resilience/README.md) (Naik Level tracing), [A09](../09-tail-latency/README.md)
> **Status:** 🟠 DRAF. Lab sudah dijalankan penulis di container Linux (Docker 29.9) pada 28-11-2026, tetapi belum diuji di mesin bersih 8 GB dan belum melewati pilot pembaca (BL-21).

**Checklist progres** (centang saat selesai):
- [ ] Tebak dulu
- [ ] Baca teori (SLI/SLO/error budget, burn rate, tracing, chaos, post-mortem)
- [ ] Lab: cari penyebab ekor latency dengan trace
- [ ] Lab: alert naif vs burn rate
- [ ] Kuis cepat
- [ ] Latihan (termasuk menulis post-mortem)
- [ ] Flashcard diimpor

---

## 1. 🎯 Tujuan Belajar

B12 memasang metrik, log, dan dashboard. A09 menunjukkan bahwa ekor latency menentukan pengalaman. Bab ini menjawab tiga pertanyaan operasional: **seberapa andal** layanan ini harus (SLO), **kapan** seseorang harus dibangunkan (alert), dan **di mana** masalahnya ketika satu request melewati banyak service (tracing). Ditambah dua kebiasaan SRE: chaos engineering dan post-mortem tanpa menyalahkan.

Setelah bab ini, kita bisa:
1. **Mendefinisikan** SLI, SLO, SLA, dan error budget, dan menurunkan SLO dari kebutuhan pengguna.
2. **Menghitung** burn rate dan merancang alert multi-jendela yang tidak berisik.
3. **Memasang** distributed tracing dengan OpenTelemetry dan memakai trace untuk menemukan sumber latency.
4. **Merancang** eksperimen chaos kecil yang aman.
5. **Menulis** post-mortem tanpa menyalahkan yang menghasilkan perbaikan nyata.

## 2. 🤔 Pemanasan: Tebak Dulu

Halaman produk melewati `gateway → katalog → stok`. Setelah deploy, p90 naik dari 9 ms ke 306 ms. Log tiap service terlihat normal.

1. Bagaimana menemukan service mana yang menyebabkan lambat tanpa membaca log tiga service satu per satu?
2. SLO: 99% request sukses dan < 300 ms. Galat 30% terjadi selama **1 detik** saja. Apakah orang jaga harus dibangunkan?
3. Galat 5% terjadi terus selama 30 detik. Alert mana yang lebih dulu menyala: "galat 5 detik terakhir > 1%" atau "burn rate ≥ 2 di jendela 30 detik dan 5 detik"?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **Distributed tracing.** Setiap request membawa trace ID ke semua service; Jaeger menampilkan pohon span-nya. Di lab, 39 trace lambat di Jaeger semuanya punya span `stok / kunci-baris-stok` dengan waktu sendiri ±301 ms.
2. **Tidak.** Lonjakan 1 detik hanya memakai sebagian kecil error budget. Alert naif menyala (t = 40–45 s di lab); alert burn rate tidak.
3. **Alert naif lebih cepat** (lab: t = 62 s, 2 detik setelah galat mulai) dibanding burn rate (t = 64–67 s). Tetapi alert naif juga menyala untuk lonjakan yang tidak penting. Kedua alert sempat padam-nyala (*flapping*) di tengah insiden karena lalu lintas lab kecil, dan alert burn rate juga menyala untuk lonjakan di t = 105 s karena jendela 30 detiknya masih memuat sisa insiden.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Rumah Sakit yang Selalu Memanggil Dokter

Bayangkan alarm rumah sakit yang berbunyi setiap kali satu pasien batuk. Dalam seminggu, dokter jaga berhenti menanggapinya, lalu melewatkan pasien yang benar-benar kritis. Alert yang baik berbunyi hanya saat **pengguna** benar-benar dirugikan dan seseorang bisa melakukan sesuatu. Dan saat berbunyi, dokter butuh rekam medis lengkap, bukan sepuluh catatan terpisah dari sepuluh perawat.

### 3.2 SLI, SLO, SLA, Error Budget

| Istilah | Arti | Contoh |
|---|---|---|
| **SLI** (*indicator*) | Ukuran yang dilihat dari sisi pengguna | % request `/produk` yang sukses dan < 300 ms |
| **SLO** (*objective*) | Target internal untuk SLI dalam jendela waktu | 99% selama 30 hari |
| **SLA** (*agreement*) | Janji kontraktual dengan konsekuensi (denda, kredit) | 99,5%, kalau tidak, kredit 10% |
| **Error budget** | 100% − SLO: ketidakandalan yang boleh terjadi | 1% dari request dalam 30 hari |

Buku SRE Google menggambarkan error budget sebagai selisih antara SLO dan 100%: "anggaran" ketidakandalan yang tersisa untuk periode itu, yang disepakati bersama oleh tim produk dan tim operasi. Kalau anggaran masih ada, tim boleh mengambil risiko (deploy lebih sering, eksperimen). Kalau habis, prioritas bergeser ke keandalan.

Memilih SLO:
- Mulai dari apa yang **dirasakan pengguna**: halaman berhasil dimuat, checkout selesai, pesan terkirim (I13).
- Jangan 100%: itu tidak mungkin dan membuat setiap perubahan menakutkan.
- SLO lebih ketat dari SLA, agar ada ruang sebelum melanggar kontrak.
- Pakai persentil dan sukses sebagai satu SLI ("baik" = sukses **dan** cukup cepat), seperti di lab.

### 3.3 Burn Rate dan Alert Multi-Jendela

**Burn rate** adalah seberapa cepat layanan menghabiskan error budget, relatif terhadap SLO. Burn rate 1 berarti budget tepat habis di akhir periode SLO; burn rate 10 berarti habis dalam sepersepuluh periode.

burn rate = rasio galat yang terukur / (1 − SLO)

Dengan SLO 99%, galat 5% berarti burn rate 5.

**Alert multi-jendela, multi-burn-rate** dari SRE Workbook Google (untuk SLO 99,9% dengan periode 30 hari):

| Tingkat | Jendela panjang | Jendela pendek | Burn rate | Budget terpakai |
|---|---|---|---|---|
| Page (bangunkan orang) | 1 jam | 5 menit | 14,4 | 2% |
| Page | 6 jam | 30 menit | 6 | 5% |
| Tiket (kerjakan di jam kerja) | 3 hari | 6 jam | 1 | 10% |

- **Jendela panjang** memastikan masalahnya cukup besar untuk berarti (lonjakan singkat tidak memicu page).
- **Jendela pendek** memastikan budget **masih** terbakar saat alert menyala, sehingga alert padam beberapa menit setelah masalah selesai, bukan satu jam kemudian. Panduannya: jendela pendek ±1/12 jendela panjang.

Lab memakai jendela yang diperkecil (30 s dan 5 s, burn rate 2) agar terlihat dalam dua menit. Dengan lalu lintas kecil (20 request/detik), jendela 5 detik hanya berisi 100 request, sehingga satu-dua galat membuat alert padam-nyala; di produksi, jendela yang lebih panjang dan lalu lintas yang lebih besar mengurangi efek ini.

### 3.4 Distributed Tracing

- **Span** adalah satu unit kerja atau operasi: panggilan HTTP, kueri database, fungsi penting. Span punya nama, waktu mulai, durasi, atribut, status, dan induk.
- **Trace** adalah kumpulan span dengan trace ID yang sama, tersusun sebagai pohon dari request awal sampai panggilan terdalam.
- **Context propagation:** trace ID dan span induk dikirim antar-service lewat header (W3C `traceparent`), sehingga span dari service berbeda bisa disusun menjadi satu trace. Dokumentasi OpenTelemetry menyebutnya konsep inti yang memungkinkan distributed tracing.

```mermaid
gantt
    dateFormat x
    axisFormat %L ms
    section gateway
    GET /produk           :0, 307
    auth-sesi             :0, 1
    section katalog
    GET /info             :1, 306
    baca-cache-produk     :1, 4
    susun-respons         :305, 306
    section stok
    GET /cek              :4, 305
    kunci-baris-stok (chaos) :4, 305
```

**Waktu sendiri** (*self time*) sebuah span = durasinya dikurangi durasi anak-anaknya. Span dengan waktu sendiri terbesar biasanya tempat masalahnya. Lab menghitungnya otomatis lewat API Jaeger.

**Sampling:** menyimpan semua trace di sistem besar mahal. Pilihan umum: *head sampling* (putuskan di awal, misalnya 1%) atau *tail sampling* (simpan trace yang lambat atau galat setelah selesai). Lab menyimpan semua trace.

**OpenTelemetry** adalah standar terbuka untuk trace, metrik, dan log, dengan SDK di banyak bahasa dan protokol OTLP untuk mengirim data ke backend mana pun (Jaeger, Tempo, layanan cloud).

### 3.5 Chaos Engineering

Chaos engineering adalah eksperimen terkendali untuk membuktikan bahwa sistem bertahan dari kegagalan yang **pasti** akan terjadi:
1. Tetapkan **keadaan normal** yang terukur (SLI).
2. Buat **hipotesis**: "kalau stok lambat 300 ms untuk 10% request, p99 halaman naik tetapi tidak ada galat."
3. Suntikkan gangguan yang **kecil dan bisa dihentikan** (lab: endpoint `/chaos`; A01: Toxiproxy).
4. Bandingkan dengan keadaan normal; hentikan kalau SLO terancam.
5. Perbaiki yang ditemukan, lalu ulangi dengan cakupan lebih besar.

Mulai di lingkungan uji, lalu produksi dengan *blast radius* kecil (satu persen lalu lintas, satu zona), di jam kerja, dengan orang yang siap.

### 3.6 Post-Mortem Tanpa Menyalahkan

Setelah insiden, tulis dokumen yang menjawab: apa yang terjadi (garis waktu), dampaknya (pengguna, SLO, uang), akar penyebab dan faktor pendukung, apa yang berjalan baik, apa yang bisa lebih baik, dan **tindakan** dengan pemilik dan tenggat. "Tanpa menyalahkan" berarti fokus pada sistem dan proses yang membuat kesalahan manusia mungkin terjadi, bukan pada siapa yang menekan tombol. Orang yang takut disalahkan menyembunyikan informasi, dan sistem tidak pernah membaik.

Contoh post-mortem publik yang dibahas di kurikulum ini: GitHub 2018 (A01, A08), Cloudflare 2017 (A02), AWS 2021 (A08).

### 3.7 Kapan Tidak Perlu

Aplikasi satu service dengan sedikit pengguna cukup dengan metrik dasar, log, dan satu alert ketersediaan (B12). Tracing mulai bernilai saat request melewati tiga service atau lebih; SLO formal bernilai saat ada pengguna yang bergantung pada layanan dan tim yang harus memutuskan antara fitur dan keandalan.

## 4. 🏭 Contoh Penerapan Nyata

**Google SRE Workbook: Alerting on SLOs.** Bab ini mendefinisikan burn rate sebagai seberapa cepat, relatif terhadap SLO, layanan menghabiskan error budget, dan merekomendasikan konfigurasi multi-jendela untuk SLO 99,9%: page pada burn rate 14,4 di jendela 1 jam dan 5 menit (2% budget), page pada burn rate 6 di jendela 6 jam dan 30 menit (5%), dan tiket pada burn rate 1 di jendela 3 hari dan 6 jam (10%). Jendela pendek ditambahkan agar alert hanya menyala selama budget masih terbakar, dan padam lebih cepat setelah masalah selesai.
Sumber: ["Alerting on SLOs"](https://sre.google/workbook/alerting-on-slos/), *The Site Reliability Workbook*, Google.

**Google SRE Book: Embracing Risk.** Menjelaskan error budget yang disepakati tim produk dan tim SRE dari SLO, sebagai anggaran ketidakandalan yang tersisa untuk satu kuartal.
Sumber: ["Embracing Risk"](https://sre.google/sre-book/embracing-risk/), *Site Reliability Engineering*, Google.

**OpenTelemetry.** Dokumentasi konsep trace mendefinisikan span sebagai satu unit kerja atau operasi yang menjadi bahan penyusun trace, dan context propagation sebagai konsep inti yang memungkinkan span dari mana pun disusun menjadi satu trace.
Sumber: [OpenTelemetry: Traces](https://opentelemetry.io/docs/concepts/signals/traces/).

☁️ **Di cloud:** AWS X-Ray dan CloudWatch Application Signals (SLO), Google Cloud Trace dan Cloud Monitoring SLO, Azure Monitor Application Insights; backend tracing terkelola yang menerima OTLP: Grafana Cloud Tempo, Honeycomb, Datadog. Chaos: AWS Fault Injection Service, Azure Chaos Studio. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Alert pada gejala yang dirasakan pengguna** (SLI), bukan penyebab (CPU 80%). CPU tinggi tanpa dampak pengguna adalah dashboard, bukan page.
- **Setiap alert harus bisa ditindaklanjuti** dan punya runbook. Alert yang selalu diabaikan harus dihapus atau diubah.
- **Pakai burn rate multi-jendela** untuk page; alert ambang sederhana untuk tiket.
- **Instrumentasi otomatis dulu** (otelhttp, otelgrpc, driver database), lalu tambah span manual di bagian kode yang penting (lab: `kunci-baris-stok`).
- **Hubungkan tiga sinyal:** taruh trace ID di setiap baris log, dan *exemplar* trace di metrik latency, agar dari grafik bisa langsung ke trace yang lambat.
- **Tail sampling** untuk menyimpan semua trace yang galat dan lambat, dan sampel kecil sisanya.
- **Error budget policy tertulis:** apa yang terjadi kalau budget habis (misalnya hanya perbaikan keandalan sampai pulih).
- 🔐 **Kotak Keamanan:** trace dan log sering tanpa sengaja memuat data sensitif: token di URL (I13), nomor HP di atribut span, isi request. Saring atribut di SDK atau collector, jangan merekam header `Authorization`, dan batasi akses ke backend observability seketat akses ke database. Endpoint chaos di lab tidak diautentikasi dan hanya bisa dijangkau di jaringan Docker; di produksi, alat fault injection harus dikendalikan ketat dan diaudit. UI Jaeger diterbitkan hanya ke `127.0.0.1:16686`.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "SLO kami 100%" | Tidak mungkin; setiap deploy menjadi menakutkan dan budget tidak bisa dipakai |
| "Alert setiap kali galat > 1%" | Menyala untuk lonjakan 1 detik yang tidak berarti (lab: t = 40 s) |
| "Burn rate menghilangkan semua alert palsu" | Jendela panjang yang masih memuat insiden bisa menyalakannya lagi (lab: t = 105 s); lalu lintas kecil membuat jendela pendek berisik |
| "Log sudah cukup" | Tanpa trace ID, menghubungkan log tiga service untuk satu request sangat lambat |
| "Chaos engineering berarti merusak produksi secara acak" | Eksperimen terkendali dengan hipotesis, blast radius kecil, dan tombol berhenti |
| "Post-mortem mencari siapa yang salah" | Mencari kondisi sistem yang memungkinkan kesalahan, dan memperbaikinya |

## 7. 🛠️ Hands-on (Go + OpenTelemetry + Jaeger + Docker)

**Skenario:** tiga service Go, `gateway → katalog → stok`, diinstrumentasi dengan OpenTelemetry (otelhttp untuk HTTP masuk dan keluar, ditambah span manual) dan mengirim trace ke Jaeger lewat OTLP/HTTP. Service `stok` punya endpoint `/chaos` untuk menyuntikkan latency atau galat saat berjalan. `alat` menghasilkan lalu lintas, membaca trace dari API Jaeger, dan mensimulasikan dua aturan alert.
**Prasyarat:** Docker Desktop. Go tidak perlu dipasang. Lab memakai kurang dari 700 MB RAM. Hanya UI Jaeger yang diterbitkan, ke `127.0.0.1:16686`.
**Struktur:** [lab/](lab/) berisi `cmd/svc/main.go` (tiga service + chaos), `cmd/alat/main.go` (jejak dan slo), `Dockerfile`, dan `docker-compose.yml`.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke      # harus mencetak: smoke test LULUS
```
Buka http://127.0.0.1:16686, pilih service `gateway`, dan klik *Find Traces* untuk melihat trace dari smoke test.

### Langkah 2: Prediksi (tulis dulu!)
Untuk `jejak`: berapa trace yang lambat, dan span mana penyebabnya? Untuk `slo`: kapan setiap alert menyala, dan berapa kali?

### Langkah 3: Amati (tracing)
```bash
docker compose run --rm --no-deps alat jejak
```
Lalu buka satu trace lambat di UI Jaeger (filter *Min Duration* 200ms) dan cari span-nya sendiri.

<details><summary>Hasil uji penulis</summary>

```
chaos: lambat_p=0.10 lambat_ms=300 galat_p=0.00
300 request ke gateway: p50 9.2 ms, p90 306.6 ms, p99 308.8 ms
trace gateway dengan durasi ≥ 200 ms di Jaeger: 39
span dengan waktu sendiri terbesar di setiap trace lambat:
  stok / kunci-baris-stok                  39 trace
  median waktu sendiri span itu: 301 ms
```
39 dari 300 (13%) sedikit di atas 10% yang disuntikkan, sesuai variasi acak. Span `kueri-stok` di service stok juga diberi atribut `chaos.lambat=true`, terlihat di UI Jaeger.

</details>

### Langkah 4: Amati (alert)
```bash
docker compose run --rm --no-deps alat slo        # ±2 menit
```
Jadwal: 30 detik normal agar jendela 30 detik penuh; lonjakan galat 30% selama 1 detik di t = 40 s dan t = 105 s; galat 5% terus-menerus di t = 60–90 s. SLO 99% (sukses dan < 300 ms).

| Alert | Prediksi: menyala kapan? | Hasil |
|---|---|---|
| Naif: galat 5 detik terakhir > 1% | | |
| Burn rate ≥ 2 di jendela 30 s dan 5 s | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

Dua percobaan:
```
hasil: 2400 request, 34 buruk (1.42%) → error budget terpakai 142% dalam 120 detik
  naif        4 kali menyala: [t=40–45 s] [t=62–71 s] [t=72–92 s] [t=105–110 s]
  burn rate   3 kali menyala: [t=64–70 s] [t=77–92 s] [t=105–110 s]
hasil: 2400 request, 39 buruk (1.62%) → error budget terpakai 162% dalam 120 detik
  naif        3 kali menyala: [t=40–45 s] [t=62–95 s] [t=105–110 s]
  burn rate   3 kali menyala: [t=67–70 s] [t=72–95 s] [t=105–110 s]
```
Pengamatan:
- Lonjakan di t = 40 s: alert naif menyala 5 detik; burn rate tidak, karena jendela 30 detik hanya ±1% galat (burn rate ±1).
- Insiden t = 60–90 s: naif menyala 2 detik setelah mulai, burn rate 4–7 detik. Burn rate lebih lambat, tetapi itu harga dari tidak menyala untuk lonjakan.
- Lonjakan di t = 105 s: **keduanya** menyala. Jendela 30 detik burn rate masih memuat sisa insiden (t = 76–90 s), sehingga lonjakan kecil cukup untuk melewati ambang. Ini kelemahan nyata yang dikurangi dengan jendela pendek yang lebih panjang atau syarat durasi (`for:` di Prometheus).
- Kedua alert sempat padam-nyala di tengah insiden: 100 request per 5 detik terlalu sedikit untuk rasio yang stabil.
- Versi pertama lab tanpa pemanasan membuat alert burn rate menyala untuk lonjakan pertama, karena jendela 30 detik belum penuh di awal. Di sistem yang berjalan lama, jendela selalu penuh.
- Error budget **untuk lab ini** habis lebih dari 100% dalam 2 menit, karena gangguannya sengaja besar. Dengan SLO 30 hari, 30 detik galat 5% hanya memakai sebagian kecil budget.

</details>

### Langkah 5: 🔥 Rusakkan Sistemnya
Setelah mengubah kode, jalankan `docker compose up -d --build --wait` dan `docker compose build alat` lagi.
1. **Konteks tidak diteruskan.** Di `cmd/svc/main.go`, ganti `klien` dengan `http.Client` biasa tanpa `otelhttp.NewTransport`. Ulangi `jejak`. Bagaimana trace di Jaeger berubah, dan bisakah alat masih menemukan penyebabnya?
2. **Hipotesis chaos.** Tulis hipotesis untuk `galat_p=0.2` di stok: berapa persen galat di gateway? Ubah katalog agar mencoba ulang sekali ke stok saat galat (dengan batas waktu), lalu uji hipotesismu. Apa yang terjadi pada latency?
3. **Alert yang lebih baik.** Ubah aturan burn rate di `slo` agar butuh menyala 3 detik berturut-turut sebelum dianggap aktif. Berapa episode yang tersisa, dan berapa detik deteksi bertambah?

### Langkah 6: Refleksi
- Untuk halaman checkout toko Bu Sari, apa SLI dan SLO-mu? Berapa menit galat penuh per bulan yang diizinkan budget itu?
- Alert mana di tim kamu (atau yang kamu bayangkan) yang akan kamu hapus setelah bab ini?
- Mengapa trace ID di log mempercepat penanganan insiden?

### Langkah 7: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** tambahkan metrik Prometheus (B12) berupa histogram latency per service dengan exemplar trace ID, lalu tulis aturan alert burn rate multi-jendela dalam PromQL untuk SLO 99,9% sesuai tabel di 3.3.

## 8. 🧠 Cara Mengingat

- **Analogi:** alarm rumah sakit yang memanggil dokter hanya untuk pasien kritis, dan rekam medis lengkap (trace) saat ia datang.
- **Mnemonik:** **SIBuK** → **S**LI dari sisi pengguna, **I**zin gagal = error budget, **Bu**rn rate untuk alert, **K**onteks (trace ID) diteruskan ke mana-mana.
- **Gambar mental:** gantt trace di 3.4 dan tabel burn rate di 3.3.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Beda SLI, SLO, SLA? | Ukuran, target internal, janji kontraktual |
| Error budget untuk SLO 99,9% per 30 hari? | 0,1% ≈ 43 menit galat penuh |
| Definisi burn rate? | Seberapa cepat budget habis relatif terhadap SLO; galat / (1 − SLO) |
| Mengapa alert multi-jendela? | Jendela panjang: masalah cukup besar; jendela pendek: masih terbakar sekarang |
| Apa itu span dan trace? | Satu unit kerja; kumpulan span dengan trace ID yang sama |
| Fungsi context propagation? | Meneruskan trace ID antar-service agar span tersusun menjadi satu trace |
| Lima langkah chaos engineering? | Keadaan normal, hipotesis, suntik gangguan kecil, bandingkan, perbaiki |
| Inti post-mortem tanpa menyalahkan? | Perbaiki sistem dan proses, bukan mencari siapa yang salah |

## 9. ✅ Key Takeaways

1. SLO mengubah "keandalan" menjadi angka yang bisa diperdagangkan dengan kecepatan fitur lewat error budget.
2. Alert pada gejala pengguna dengan burn rate multi-jendela; terima sedikit keterlambatan deteksi demi alert yang jarang palsu.
3. Distributed tracing menunjukkan di mana waktu dihabiskan; ia hanya bekerja kalau konteks diteruskan di setiap panggilan.
4. Chaos engineering adalah eksperimen dengan hipotesis dan batas, bukan perusakan acak.
5. Post-mortem tanpa menyalahkan menghasilkan perbaikan sistem; tanpa tindakan berpemilik, ia hanya cerita.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. SLO 99,9% per 30 hari. Kira-kira berapa menit galat penuh yang diizinkan?
   a) 4 · b) 43 · c) 432 · d) 0
2. SLO 99,9% dan galat terukur 1,44%. Burn rate-nya?
   a) 1,44 · b) 14,4 · c) 144 · d) 0,1
3. Alert yang paling baik untuk membangunkan orang?
   a) CPU > 80% · b) Burn rate tinggi di jendela panjang dan pendek · c) Ada satu galat 500 · d) Disk 70%
4. Trace di Jaeger hanya menampilkan span gateway, padahal request juga melewati katalog dan stok. Penyebab paling mungkin?
   a) Jaeger rusak · b) Konteks (header traceparent) tidak diteruskan · c) Sampling 100% · d) Terlalu banyak span
5. Bagian terpenting post-mortem agar insiden tidak terulang?
   a) Nama orang yang salah · b) Tindakan perbaikan dengan pemilik dan tenggat · c) Panjang dokumen · d) Tangkapan layar dashboard

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Tentukan SLI dan SLO untuk tiga perjalanan pengguna toko Bu Sari (cari produk, checkout, chat penjual), lalu hitung error budget per bulan dalam menit dan dalam jumlah request (asumsikan 2 juta request/bulan per perjalanan) |
| ⭐⭐ Coding / Lab | Kerjakan "Rusakkan Sistemnya" nomor 1 dan 3, lalu tantangan ekstra (PromQL) |
| ⭐⭐⭐ Desain | Tulis post-mortem tanpa menyalahkan untuk insiden fiktif: deploy konfigurasi cache yang salah membuat checkout galat 12% selama 25 menit. Sertakan garis waktu, dampak terhadap SLO dan uang, akar penyebab, faktor pendukung (mengapa tidak terdeteksi di staging, mengapa alert lambat), dan 5 tindakan dengan pemilik |

**Debat A vs B:** *Pilihan A:* SLO 99,99% untuk semua endpoint. *Pilihan B:* SLO 99,9% untuk checkout dan 99% untuk rekomendasi produk. Untuk tim 6 orang, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b (0,1% × 30 × 24 × 60 ≈ 43) · 2-b (1,44% / 0,1%) · 3-b · 4-b · 5-b.

**Debat A vs B (analisis ringkas):** 99,99% berarti ±4 menit per bulan untuk semuanya, termasuk fitur yang pengguna tidak peduli kalau sesekali gagal. Tim 6 orang akan menghabiskan waktu menjaga rekomendasi seketat pembayaran, dan setiap deploy menjadi berisiko. B menempatkan keandalan di tempat yang menghasilkan uang dan membebaskan budget untuk eksperimen di fitur lain. SLO berbeda per perjalanan pengguna adalah praktik yang umum.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| SLI dari sisi pengguna dan SLO yang realistis | |
| Error budget dan burn rate dihitung | |
| Alert multi-jendela dirancang | |
| Tracing dan context propagation | |
| Post-mortem tanpa menyalahkan dengan tindakan | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Bagaimana menetapkan SLO? | Perjalanan pengguna, SLI baik/total, data historis, lebih ketat dari SLA, error budget policy | "99,999% karena bagus" |
| 2 | Bagaimana merancang alert yang tidak berisik? | Gejala, burn rate multi-jendela, runbook, hapus alert tak berguna | Alert pada setiap metrik |
| 3 | Request lambat melewati 8 service. Bagaimana mencari penyebabnya? | Trace, waktu sendiri per span, exemplar dari metrik, log dengan trace ID | "Cek log satu per satu" |
| 4 | Ceritakan insiden yang kamu tangani | Garis waktu, dampak, mitigasi, akar penyebab, tindakan, tanpa menyalahkan | Menyalahkan orang |

**Pertanyaan lanjutan ("bagaimana kalau…"):** lalu lintas sangat kecil di malam hari (rasio galat berisik)? Tracing di sistem asinkron lewat Kafka (A07)? Biaya menyimpan trace terlalu mahal?

## 12. 🔗 Lanjut Belajar

Bab berikutnya, **A11: Arsitektur Keamanan, Biaya & Keputusan**, membahas tiga hal yang menentukan apakah desain diterima: keamanan (zero trust, rahasia, multi-tenancy), biaya cloud, dan cara mendokumentasikan keputusan (ADR).

- Bacaan primer: [SRE Workbook: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/); [SRE Book: Embracing Risk](https://sre.google/sre-book/embracing-risk/); [OpenTelemetry: Traces](https://opentelemetry.io/docs/concepts/signals/traces/).
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): tidak membahas SLO dan tracing secara khusus
  → *system-design* (karanpratapsingh): bagian "SLA, SLO, SLI" dan "Monitoring" *[perlu verifikasi judul bagian]*
  → *system-design-101* (ByteByteGo): panduan tentang logging, tracing, metrik, dan SLA/SLO *[perlu verifikasi]*
  Bab ini menambahkan pengukuran alert naif vs burn rate dan pencarian penyebab lewat API trace. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (alarm rumah sakit). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer (SRE Workbook, SRE Book, dokumentasi OpenTelemetry). (BL-06)
- [x] SLI/SLO/error budget, alert, chaos sesuai keputusan BL-07.
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Kotak Keamanan: data sensitif di trace dan log, kontrol alat chaos. (BL-09)
- [x] Lab Go (BL-01) dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
