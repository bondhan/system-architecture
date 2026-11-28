# I08 — Resilience: Timeout, Retry, Circuit Breaker, Backpressure

> **Level:** Intermediate · **Estimasi:** ±5 jam · **Prasyarat:** [B08](../../01-basic/08-load-balancer-reverse-proxy/README.md), [B11](../../01-basic/11-message-queue-async/README.md), [I06](../06-microservices-vs-modular-monolith/README.md), [I07](../07-komunikasi-antar-service/README.md)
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

Di I06, satu service yang mati membuat checkout gagal. Masalah yang lebih licik adalah service yang **lambat**: ia tidak menolak request, tetapi menahannya, dan setiap request yang tertahan memakai thread, koneksi, dan memori di pemanggilnya. Dalam hitungan detik, pemanggil kehabisan sumber daya dan ikut tumbang, lalu pemanggil dari pemanggil itu, dan seterusnya. Bab ini membahas pola-pola yang membatasi kerusakan itu, dan bagaimana pola yang sama bisa memperburuk keadaan kalau dipakai sembarangan.

Setelah bab ini, kita bisa:
1. **Menjelaskan** *cascading failure*: bagaimana satu dependensi lambat menjatuhkan seluruh sistem.
2. **Menerapkan** timeout, retry dengan *exponential backoff + jitter*, dan circuit breaker, serta mengukur dampaknya.
3. **Menjelaskan** *retry storm* dan mengapa retry tanpa batas melipatgandakan beban ke service yang sedang sakit.
4. **Menerapkan** bulkhead dan *load shedding* (backpressure) agar satu bagian yang sakit tidak menghabiskan sumber daya bagian lain.
5. **Menjelaskan** gambaran *distributed tracing* (Naik Level).

## 2. 🤔 Pemanasan: Tebak Dulu

Halaman produk toko Bu Sari memanggil service harga. Service yang sama juga melayani halaman "tentang kami" yang tidak memanggil service lain. Server punya 20 slot pekerja. Suatu siang, service harga melambat menjadi **2 detik** per request.

Tulis jawabanmu sebelum lanjut:
1. Apa yang terjadi pada halaman "tentang kami", yang sama sekali tidak memanggil service harga?
2. Tim menambahkan "coba ulang 3 kali kalau gagal". Saat service harga benar-benar mati, berapa kali lipat beban yang ia terima?
3. Apa yang seharusnya terjadi saat service harga mati agar sistem pulih paling cepat?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **Ikut gagal sebagian.** Request halaman produk memakai semua 20 slot sambil menunggu 2 detik, sehingga request "tentang kami" mengantre lalu ditolak. Di lab: 18% request halaman ringan gagal. Dengan timeout 300 ms atau bulkhead (slot terpisah), angkanya turun menjadi 0%.
2. **Empat kali.** Setiap request ke service A menjadi 1 panggilan + 3 coba ulang ke service B. Di lab: B menerima 580 request per detik dengan retry, dibanding 260 tanpa retry. Service yang sedang sakit malah dibanjiri.
3. **Berhenti memanggilnya sementara** dan gagal dengan cepat (circuit breaker), lalu mencoba lagi sesekali. Di lab, circuit breaker membuat B hanya menerima 6 request per detik saat mati, sehingga punya kesempatan pulih, dan service A menjawab gagal dalam ±5 ms, bukan menahan pengguna.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Satu Kasir Lambat, Seluruh Toko Macet

Bayangkan supermarket dengan 20 kasir yang semuanya harus menelepon bagian gudang untuk mengecek harga barang tertentu. Suatu siang, petugas gudang menjawab telepon sangat lambat. Satu per satu kasir tertahan di telepon, antrean memanjang sampai ke pintu, dan pembeli yang hanya ingin membayar sebotol air ikut tertahan. Kalau setiap kasir yang tidak mendapat jawaban langsung menelepon ulang tiga kali, telepon gudang makin tidak bisa diangkat.

Solusinya sederhana dan manusiawi: batasi berapa lama menunggu di telepon (**timeout**), jangan langsung menelepon ulang berkali-kali (**backoff**), berhenti menelepon gudang sementara kalau jelas sedang kacau (**circuit breaker**), dan sisihkan beberapa kasir khusus pembeli yang tidak butuh cek harga (**bulkhead**).

> **Resilience** adalah kemampuan sistem tetap memberi layanan yang berguna, walaupun mungkin berkurang, saat sebagian komponennya lambat atau gagal, lalu pulih tanpa campur tangan besar.

### 3.2 Konsep Inti

#### Cascading Failure

```mermaid
flowchart LR
    U[Pengguna] --> A["Service A<br/>20 slot"]
    A -->|"menunggu 2 s"| B["Service B<br/>(lambat)"]
    A -.->|"semua slot terpakai menunggu B"| X["request lain ke A<br/>ikut tertolak"]
```

Hukum Little (B01) menjelaskan mengapa: jumlah request yang sedang diproses = laju × waktu. Kalau waktu tunggu ke B naik dari 10 ms ke 2.000 ms, request yang tertahan di A naik 200 kali, padahal jumlah slot A tetap. Tanpa batas waktu, satu dependensi lambat menghabiskan seluruh kapasitas pemanggilnya.

#### Timeout

Setiap panggilan jaringan harus punya batas waktu. Tanpa timeout, pustaka HTTP banyak bahasa akan menunggu sangat lama atau selamanya. Pilih nilainya dari data: sedikit di atas p99 normal dependensi itu (lab memakai 300 ms untuk service yang normalnya 10 ms), dan jangan lebih lama dari waktu yang masih berguna bagi pengguna.

#### Retry, Backoff, dan Jitter

Retry menolong kegagalan **sesaat** (paket hilang, satu instance restart). Retry yang buruk melipatgandakan beban saat kegagalannya **berkepanjangan**:

| Cara | Beban ke B saat B mati | Catatan |
|---|---|---|
| Tanpa retry | 1× | Kegagalan sesaat langsung terlihat pengguna |
| Retry langsung 3× | **4×** | Retry storm; semua klien mengulang bersamaan |
| Retry 3× dengan backoff + jitter | 4× per request, tetapi tersebar dalam waktu | Mengurangi lonjakan serempak, **tidak** mengurangi jumlah total |
| Retry + circuit breaker / retry budget | Mendekati 0 saat B mati | Retry hanya saat B sehat |

**Exponential backoff** memperpanjang jeda setiap kali gagal (50 ms, 100 ms, 200 ms, …). **Jitter** mengacak jeda itu agar klien-klien tidak mengulang di milidetik yang sama. Versi *full jitter*: tunggu acak antara 0 dan `min(batas, dasar × 2^percobaan)`.

Syarat retry: request harus **aman diulang** (idempotent, B04). Dan retry hanya di **satu lapisan**: kalau A, B, dan C masing-masing mengulang 3×, satu kegagalan di C menghasilkan 4 × 4 × 4 = 64 panggilan.

#### Circuit Breaker

```mermaid
stateDiagram-v2
    [*] --> Tertutup
    Tertutup --> Terbuka: N kegagalan beruntun
    Terbuka --> SetengahTerbuka: setelah jeda (mis. 2 s)
    SetengahTerbuka --> Tertutup: panggilan uji berhasil
    SetengahTerbuka --> Terbuka: panggilan uji gagal
```

- **Tertutup:** panggilan berjalan normal; kegagalan dihitung.
- **Terbuka:** panggilan langsung ditolak tanpa menyentuh B (*fail fast*). Pengguna mendapat jawaban cepat (error atau *fallback*, misalnya harga dari cache), dan B tidak dibebani.
- **Setengah terbuka:** setelah jeda, beberapa panggilan uji dibiarkan lewat untuk melihat apakah B sudah pulih.

Pengaturan ambang itu penting. Breaker di lab terbuka setelah 5 kegagalan **beruntun**. Saat B gagal 30% secara acak, rangkaian 5 kegagalan cukup sering terjadi sehingga breaker sering terbuka, dan tingkat gagal malah naik dari 31% ke 55%. Breaker yang baik biasanya memakai **persentase kegagalan dalam jendela waktu** dengan jumlah request minimum.

#### Bulkhead dan Load Shedding

- **Bulkhead** (sekat kapal) memisahkan kolam sumber daya per dependensi atau per jenis request: slot untuk halaman yang memanggil B tidak bisa menghabiskan slot halaman lain. Di lab, dengan bulkhead, halaman ringan sukses 9.635 kali tanpa satu pun gagal walaupun B sangat lambat.
- **Load shedding** / **backpressure**: saat penuh, tolak request baru dengan cepat (`503`, `429`) daripada mengantre tanpa batas. Antrean yang tak terbatas hanya membuat setiap request terlambat dan akhirnya gagal juga. Di lab, request yang tidak mendapat slot dalam 1 detik langsung ditolak.

### 3.3 Variasi dan Tradeoff

| Pola | Melindungi dari | Biaya / risiko |
|---|---|---|
| **Timeout** | Dependensi lambat menahan sumber daya | Terlalu pendek: request sah ikut gagal; terlalu panjang: tidak melindungi |
| **Retry** | Kegagalan sesaat | Retry storm; aksi ganda kalau tidak idempotent |
| **Backoff + jitter** | Retry serempak | Latency request yang diulang lebih panjang |
| **Circuit breaker** | Membebani dependensi yang sakit; menahan pengguna | Ambang yang salah membuat breaker terbuka terlalu sering |
| **Bulkhead** | Satu bagian menghabiskan semua sumber daya | Kapasitas dibagi; kolam yang terlalu kecil membatasi bagian sehat |
| **Load shedding** | Antrean tanpa batas | Sebagian pengguna ditolak (tetapi cepat dan jujur) |
| **Fallback** | Pengguna melihat error | Data bisa basi (harga dari cache), dan fallback sendiri bisa gagal |

### 3.4 Angka yang Perlu Diingat

*Hasil satu mesin lab: 30 klien, 2/3 membuka halaman produk (memanggil B), 1/3 halaman ringan.*

| Skenario | Halaman produk gagal | Halaman ringan gagal | Beban ke B |
|---|---|---|---|
| B lambat 2 s, tanpa timeout | 0% (tetapi p50 2 s) | 18% | 10/detik |
| B lambat 2 s, timeout 300 ms | 100% (cepat, ±0,3 s) | 0% | 52/detik |
| B lambat 2 s, bulkhead | 50% | 0% (9.635 sukses) | 6/detik |
| B mati, timeout saja | 100% | 0% | 260/detik (1×) |
| B mati, retry langsung 3× | 100% | 0% | 580/detik (4×) |
| B mati, circuit breaker | 100% dalam ±5 ms | 0% | 6/detik |
| B gagal 30%, timeout saja / retry / breaker | 31% / 1% / 55% | 0% | 1× / 1,4× / 0,6× |

> 🔎 **Naik Level (opsional): Distributed tracing (BL-07).** Saat satu request melewati A, B, dan C, log dan metrik per service tidak menjawab "di service mana waktu request ini habis?". *Distributed tracing* memberi setiap request sebuah **trace ID** yang ikut diteruskan di header ke setiap service, dan setiap service mencatat **span** (potongan kerja dengan waktu mulai dan selesai). Alat seperti **OpenTelemetry** (standar untuk mengumpulkan trace, metrik, dan log) dan **Jaeger** (untuk menyimpan dan menampilkan trace) menyusun span-span itu menjadi satu garis waktu. Coba tambahkan header `traceparent` (standar W3C Trace Context) di `layanan_a.py` yang diteruskan ke B, lalu cari tahu cara memasang OpenTelemetry Python dengan eksportir ke Jaeger. Pembahasan penuh tracing, SLI/SLO, dan alarm ada di A10.

## 4. 🏭 Contoh Penerapan Nyata

**AWS dan exponential backoff dengan jitter (2015).** Marc Brooker dari AWS menulis analisis tentang klien-klien yang bersaing mengakses sumber daya yang sama dan mengulang saat gagal. Simulasinya menunjukkan bahwa backoff eksponensial **tanpa** jitter adalah pilihan paling buruk karena klien tetap mengulang serempak, dan membandingkan beberapa jenis jitter ("full", "equal", "decorrelated"). Pada pembaruan 2023, tulisan itu mencatat bahwa setelah delapan tahun, pendekatan ini masih menjadi dasar cara Amazon membangun pustaka klien yang tahan gangguan.
Sumber: Marc Brooker, ["Exponential Backoff And Jitter"](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/), AWS Architecture Blog, 2015 (diperbarui 2023), dan artikel lanjutan di Amazon Builders' Library tentang timeout, retry, dan backoff dengan jitter.

**Netflix Hystrix dan isolasi dependensi (2012).** Netflix mengalami bahwa satu dependensi backend yang melambat bisa membuat semua sumber daya di semua server jenuh dalam hitungan detik. Mereka membangun dan membuka kode Hystrix, pustaka yang membungkus setiap panggilan ke dependensi dengan timeout, circuit breaker, kolam thread terpisah per dependensi (bulkhead), dan fallback, sehingga kegagalan satu dependensi tidak merambat. Hystrix sejak itu tidak lagi dikembangkan aktif, tetapi pola-polanya menjadi standar dan diteruskan oleh pustaka lain (misalnya Resilience4j di Java) serta *service mesh*.
Sumber: [README Netflix/Hystrix](https://github.com/Netflix/Hystrix) dan [wiki arsitekturnya](https://github.com/Netflix/Hystrix/wiki/Architecture); liputan [InfoQ, Desember 2012](https://www.infoq.com/news/2012/12/netflix-hystrix-fault-tolerance). Status pengembangan diambil dari README; periksa versi terbarunya.

☁️ **Di cloud:** *service mesh* dan API gateway terkelola sering menyediakan timeout, retry, dan circuit breaking di tingkat infrastruktur (misalnya AWS App Mesh/VPC Lattice, Google Cloud Service Mesh, Istio di Kubernetes). SDK cloud resmi umumnya sudah memakai backoff dengan jitter. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Setiap panggilan jaringan wajib punya timeout.** Cari panggilan tanpa timeout di kodemu; itu bom waktu.
- **Timeout pemanggil harus lebih panjang dari timeout yang dipanggil**, dan semuanya lebih pendek dari kesabaran pengguna. Lebih baik lagi: teruskan *deadline* (I07).
- **Retry di satu lapisan saja**, hanya untuk request idempotent, dengan backoff + jitter, dan dengan **anggaran retry** (misalnya maksimal 10% request tambahan).
- **Atur circuit breaker dengan persentase kegagalan dalam jendela waktu**, bukan hanya kegagalan beruntun, dan uji dengan pola kegagalan sungguhan.
- **Siapkan fallback yang masuk akal**: harga dari cache, rekomendasi umum, atau pesan jujur "fitur ini sedang tidak tersedia".
- **Pisahkan kolam koneksi dan thread per dependensi** (bulkhead), terutama untuk dependensi yang tidak penting.
- **Tolak dengan cepat saat penuh** (`503` dengan `Retry-After`), jangan mengantre tanpa batas.
- **Uji dengan merusak dependensi secara sengaja**, seperti di lab, sebelum dependensi itu rusak sendiri (A10: chaos engineering).
- 🔐 **Kotak Keamanan:** pola-pola ini juga pertahanan terhadap serangan. Penyerang bisa sengaja memanggil endpoint yang paling lambat untuk menghabiskan slot (*slow request attack*). Timeout, bulkhead, load shedding, dan pembatasan laju (I09) membatasi dampaknya. Sebaliknya, retry otomatis tanpa batas di klienmu bisa membuat sistemmu ikut membanjiri layanan pihak ketiga dan diblokir.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Service lambat lebih baik daripada service mati" | Service lambat menahan sumber daya pemanggil dan bisa menjatuhkan seluruh sistem (lab: halaman yang tidak berhubungan ikut gagal 18%) |
| "Retry membuat sistem lebih andal" | Saat kegagalan berkepanjangan, retry melipatgandakan beban (lab: 4×) |
| "Backoff mengurangi jumlah retry" | Backoff menyebarkan retry dalam waktu; jumlahnya tetap. Untuk mengurangi, pakai breaker atau anggaran retry |
| "Circuit breaker selalu membantu" | Ambang yang salah membuatnya terbuka terlalu sering (lab: gagal 55% vs 31% tanpa breaker) |
| "Antrean yang panjang lebih ramah daripada menolak" | Antrean tanpa batas membuat semua request terlambat dan akhirnya gagal juga |
| "Timeout default pustaka sudah cukup" | Banyak pustaka bawaannya menunggu sangat lama atau tanpa batas |

## 7. 🛠️ Hands-on (Python + Docker)

**Skenario:** service A (20 slot pekerja) melayani `/produk` (memanggil service B) dan `/ringan` (tidak memanggil B). Perilaku B diubah saat berjalan: lambat, gagal sebagian, atau gagal total. A dijalankan dengan strategi berbeda, dengan dan tanpa bulkhead.
**Prasyarat:** Docker Desktop. Lab memakai kurang dari 300 MB RAM.
**Struktur:** [lab/](lab/) berisi `layanan_a.py` (strategi: `polos`, `timeout`, `retry`, `backoff`, `breaker`; `BULKHEAD=ya/tidak`), `layanan_b.py`, `atur_b.py`, `beban.py` (beban campuran dan beban yang diterima B), dan `smoke_test.py`.

> 🔐 Hanya service A yang diterbitkan, ke `127.0.0.1:8080`. Kalau kamu mengubah berkas `.py`, jalankan `docker compose build`.
> PowerShell: ganti `VAR=nilai docker compose ...` dengan `$env:VAR="nilai"; docker compose ...`.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Untuk setiap skenario di Langkah 3 dan 4, tebak tingkat gagal halaman produk dan halaman ringan, serta beban yang diterima B dibanding jumlah request ke halaman produk.

### Langkah 3: Amati (B lambat 2 detik)
```bash
STRATEGI=polos docker compose up -d --wait
docker compose run --rm --no-deps alat atur_b.py --lambat 2000
docker compose run --rm --no-deps alat beban.py --durasi 8

STRATEGI=timeout docker compose up -d --wait
docker compose run --rm --no-deps alat beban.py --durasi 8

STRATEGI=polos BULKHEAD=ya docker compose up -d --wait
docker compose run --rm --no-deps alat beban.py --durasi 8
```
(Perilaku B tetap tersimpan selama container B tidak di-restart.)

| Skenario | /produk gagal, p50 | /ringan gagal, p99 | Beban ke B |
|---|---|---|---|
| Tanpa timeout | | | |
| Timeout 300 ms | | | |
| Tanpa timeout, bulkhead | | | |

### Langkah 4: 🔥 Rusakkan Sistemnya (B gagal)
```bash
docker compose run --rm --no-deps alat atur_b.py --lambat 10 --gagal 100
for s in timeout retry backoff breaker; do
  STRATEGI=$s docker compose up -d --wait
  docker compose run --rm --no-deps alat beban.py --durasi 8
done
```
Ulangi dengan `--gagal 30`.

| Strategi | B gagal 100%: beban ke B | B gagal 30%: /produk gagal | B gagal 30%: beban ke B |
|---|---|---|---|
| timeout | | | |
| retry | | | |
| backoff | | | |
| breaker | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi kedua tabel)</summary>

**B lambat 2 detik**

| Skenario | /produk gagal, p50 | /ringan gagal, p99 | Beban ke B |
|---|---|---|---|
| Tanpa timeout | 0%, 2.029 ms | **18%**, 1.084 ms | 10/detik |
| Timeout 300 ms | 100%, 312 ms | 0%, 49 ms | 52/detik |
| Tanpa timeout, bulkhead | 50%, 1.089 ms | 0%, 18 ms | 6/detik |

Tanpa timeout, halaman ringan ikut gagal karena slotnya dihabiskan request yang menunggu B. Timeout dan bulkhead sama-sama melindungi halaman ringan, dengan cara berbeda: timeout melepaskan slot lebih cepat, bulkhead memisahkan slot.

**B gagal**

| Strategi | B gagal 100%: beban ke B | B gagal 30%: /produk gagal | B gagal 30%: beban ke B |
|---|---|---|---|
| timeout | 260/detik (1,0×) | 31% | 1,0× |
| retry | **580/detik (4,0×)** | **1%** | 1,4× |
| backoff | 266/detik (4,0× per request, tersebar) | 1% | 1,4× |
| breaker | **6/detik** | **55%** | 0,6× |

- Saat B mati total, retry memberi B empat kali beban. Backoff tidak mengurangi jumlah retry per request; ia memperlambat setiap request sehingga laju totalnya lebih rendah. Breaker hampir menghentikan beban ke B.
- Saat B gagal 30% secara acak, retry sangat berguna (dari 31% ke 1%), tetapi breaker dengan ambang "5 kegagalan beruntun" terlalu sering terbuka dan memperburuk keadaan. Pola yang tepat bergantung pada jenis kegagalannya.

</details>

### Langkah 5: Refleksi
- Mengapa timeout membuat halaman produk gagal 100%, tetapi tetap merupakan pilihan yang lebih baik daripada tanpa timeout?
- Gabungkan retry (untuk kegagalan acak) dan breaker (untuk kegagalan total). Bagaimana ambang breaker sebaiknya diatur agar keduanya tidak saling mengganggu?
- Apa fallback yang masuk akal untuk halaman produk saat service harga tidak tersedia?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** ubah `Breaker` agar terbuka berdasarkan persentase kegagalan dalam 10 detik terakhir (misalnya > 50% dari minimal 20 panggilan), lalu ulangi skenario B gagal 30% dan 100%. Bisakah kamu mendapatkan tingkat gagal mendekati strategi retry saat 30%, dan beban mendekati breaker saat 100%?

## 8. 🧠 Cara Mengingat

- **Analogi:** kasir yang menelepon gudang. Batasi lama menunggu di telepon (timeout), jangan langsung menelepon ulang serempak (backoff + jitter), berhenti menelepon sementara kalau gudang jelas kacau (circuit breaker), sisihkan kasir khusus pembeli yang tidak butuh cek harga (bulkhead), dan tutup antrean saat sudah penuh (load shedding).
- **Mnemonik:** **T-R-B-B-L** → **T**imeout, **R**etry (dengan backoff + jitter), **B**reaker, **B**ulkhead, **L**oad shedding. "Tolong Rem Bila Bahaya Lewat."
- **Gambar mental:** diagram status circuit breaker (tertutup → terbuka → setengah terbuka) dan dua kolam slot terpisah.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Apa itu cascading failure? | Kegagalan atau kelambatan satu komponen merambat dan menjatuhkan pemanggil-pemanggilnya |
| Mengapa service lambat berbahaya? | Ia menahan thread/koneksi pemanggil; menurut Hukum Little, request yang tertahan naik sebanding waktu tunggu |
| Berapa beban ke B dengan retry 3× saat B mati? | 4× |
| Apa fungsi jitter? | Mengacak jeda retry agar klien tidak mengulang serempak |
| Apakah backoff mengurangi jumlah retry? | Tidak; ia menyebarkannya dalam waktu |
| Tiga status circuit breaker? | Tertutup, terbuka, setengah terbuka |
| Apa itu bulkhead? | Kolam sumber daya terpisah per dependensi atau jenis request |
| Apa itu load shedding? | Menolak request baru dengan cepat saat penuh, daripada mengantre tanpa batas |
| Syarat request boleh di-retry? | Idempotent, dan retry hanya di satu lapisan |
| Apa yang dicatat distributed tracing? | Trace ID per request dan span per langkah di setiap service |

## 9. ✅ Key Takeaways

1. Service yang lambat lebih berbahaya daripada service yang mati, karena menahan sumber daya pemanggilnya.
2. Setiap panggilan jaringan wajib punya timeout.
3. Retry menolong kegagalan sesaat tetapi melipatgandakan beban saat kegagalan berkepanjangan. Pakai backoff + jitter, satu lapisan, dan anggaran retry.
4. Circuit breaker menghentikan beban ke dependensi yang sakit dan membuat kegagalan cepat, asalkan ambangnya cocok dengan pola kegagalan.
5. Bulkhead mencegah satu bagian menghabiskan sumber daya bagian lain; load shedding menolak dengan cepat saat penuh.
6. Uji pola-pola ini dengan merusak dependensi secara sengaja.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Service A punya 50 thread. Panggilan ke B biasanya 20 ms, tiba-tiba menjadi 5 detik. A menerima 100 request/detik yang memanggil B. Apa yang terjadi tanpa timeout?
   a) Tidak ada masalah · b) Semua thread A tertahan dalam waktu kurang dari satu detik dan request lain ikut gagal · c) B menjadi lebih cepat · d) A otomatis menambah thread
2. A, B, dan C masing-masing mengulang 3× saat gagal. C mati. Berapa panggilan ke C untuk satu request pengguna?
   a) 3 · b) 4 · c) 12 · d) 64
3. Mana yang **tidak** dikurangi oleh exponential backoff?
   a) Lonjakan retry serempak · b) Jumlah retry per request · c) Laju retry per detik · d) Beban puncak
4. Circuit breaker sedang terbuka. Apa yang terjadi pada panggilan baru?
   a) Dikirim ke B · b) Langsung ditolak atau diberi fallback tanpa menyentuh B · c) Diantrekan · d) Dikirim ulang 3×
5. Halaman "tentang kami" ikut lambat saat service rekomendasi bermasalah, padahal tidak memakainya. Pola yang paling tepat?
   a) Retry · b) Bulkhead · c) Cache · d) Sharding

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Untuk halaman checkout yang memanggil service harga, stok, ongkir, dan rekomendasi, tentukan timeout, kebijakan retry, apakah memakai breaker, dan fallback untuk masing-masing. Mana yang boleh gagal tanpa menggagalkan checkout? |
| ⭐⭐ Coding / Lab | Kerjakan tantangan ekstra (breaker berbasis persentase). Lalu tambahkan fallback: saat breaker terbuka, `/produk` mengembalikan harga terakhir yang berhasil diambil (simpan di memori) dengan tanda `"basi": true`. Ukur ulang tingkat gagal |
| ⭐⭐⭐ Desain | Sebuah layanan pembayaran pihak ketiga kadang lambat 10 detik dan membatasi 100 panggilan per detik. Rancang integrasinya untuk checkout dengan puncak 300 checkout per detik: timeout, retry (ingat idempotensi pembayaran, B04), antrean (B11), breaker, dan apa yang dilihat pengguna |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar A → B dengan 20 slot, lalu tunjukkan apa yang terjadi saat B lambat dengan dan tanpa timeout dan bulkhead. Gambar diagram status circuit breaker, dan tulis rumus beban retry untuk tiga lapisan.

**Debat A vs B:** *Pilihan A:* retry 3× dengan backoff + jitter di semua panggilan antar-service. *Pilihan B:* tanpa retry, tetapi dengan circuit breaker dan fallback. Untuk service rekomendasi (tidak penting) dan service stok (penting), mana yang kamu pilih untuk masing-masing? Tulis alasannya, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b (Hukum Little: 100/detik × 5 detik = 500 request tertahan, jauh di atas 50 thread) · 2-d (4 × 4 × 4) · 3-b · 4-b · 5-b.

**Debat A vs B (analisis ringkas):** untuk rekomendasi, B lebih cocok: gagal cepat dengan fallback "produk populer", tanpa membebani service yang sakit. Retry tidak sepadan untuk fitur yang tidak penting. Untuk stok, kegagalan sesaat sebaiknya diulang (sedikit, dengan backoff + jitter), karena checkout butuh jawabannya, tetapi tetap dibarengi breaker agar saat stok benar-benar mati, checkout gagal cepat dengan pesan jujur, bukan menahan pengguna dan membanjiri service stok. Jawaban yang membedakan berdasarkan pentingnya dependensi bernilai lebih tinggi.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Setiap panggilan punya timeout yang beralasan | |
| Retry dibatasi, idempotent, dengan backoff + jitter | |
| Breaker/bulkhead dipakai sesuai pentingnya dependensi | |
| Fallback dan pengalaman pengguna disebut | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Satu service lambat menjatuhkan seluruh sistem. Mengapa, dan bagaimana mencegahnya? | Sumber daya tertahan (Hukum Little); timeout, bulkhead, breaker, load shedding | "Tambah server" |
| 2 | Bagaimana merancang kebijakan retry? | Hanya idempotent, satu lapisan, backoff + jitter, anggaran retry, batas jumlah | "Retry sampai berhasil" |
| 3 | Jelaskan circuit breaker | Tiga status, fail fast, uji pemulihan, pengaturan ambang | Hanya menyebut nama |
| 4 | Apa itu retry storm? | Retry melipatgandakan beban ke service yang sedang sakit; perkalian antar-lapisan | Tidak tahu |
| 5 | Bagaimana tahu di mana waktu sebuah request habis di 10 service? | Distributed tracing: trace ID, span, OpenTelemetry | "Lihat log satu per satu" |

**Pertanyaan lanjutan ("bagaimana kalau…"):** fallback juga gagal? Breaker terbuka di semua instance sekaligus? Dependensi adalah database, bukan service HTTP?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**I09: Rate Limiting & Proteksi API**), kita membatasi berapa banyak request yang boleh dikirim seorang klien, pertahanan di pintu depan yang melengkapi pola-pola di bab ini. Konsep dari bab ini akan kembali di A09 (tail latency, hedged request, load shedding lanjutan) dan A10 (tracing, SLO, chaos engineering).

- Bacaan primer: Marc Brooker, ["Exponential Backoff And Jitter"](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/) dan wiki [Hystrix: How it Works / Architecture](https://github.com/Netflix/Hystrix/wiki/Architecture).
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian "Back pressure" di "Asynchronism"
  → *system-design* (karanpratapsingh): bab "Circuit breaker"
  → *system-design-101* (ByteByteGo): panduan tentang circuit breaker, retry, dan pola ketahanan
  Sumber-sumber ini menjelaskan setiap pola secara terpisah. Bab ini mengukur interaksinya dan menunjukkan bahwa pola yang sama bisa memperburuk keadaan kalau dipakai untuk jenis kegagalan yang salah (retry saat mati total, breaker beruntun saat gagal acak). Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (kasir yang menelepon gudang). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber + tahun (AWS 2015/2023, Netflix Hystrix 2012). (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Pengantar distributed tracing (OpenTelemetry/Jaeger) sebagai Naik Level. (BL-07)
- [x] Kotak Keamanan: slow request attack, retry ke pihak ketiga. (BL-09)
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
