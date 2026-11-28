# I09 — Rate Limiting & Proteksi API

> **Level:** Intermediate · **Estimasi:** ±4 jam · **Prasyarat:** [B04](../../01-basic/04-desain-api-rest/README.md), [B07](../../01-basic/07-caching/README.md), [B08](../../01-basic/08-load-balancer-reverse-proxy/README.md), [I04](../04-konsistensi-cap-pacelc/README.md)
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

API publik akan dipanggil oleh pengguna yang wajar, oleh skrip yang salah tulis dan mengulang tanpa henti, dan oleh penyerang. Rate limiting membatasi berapa banyak request yang boleh dikirim satu klien dalam satu periode, sehingga satu klien tidak bisa menghabiskan kapasitas yang seharusnya dibagi untuk semua. Bab ini membandingkan algoritma-algoritmanya, lalu membangun rate limiter yang benar saat API berjalan di banyak instance.

Setelah bab ini, kita bisa:
1. **Menjelaskan** algoritma fixed window, sliding window, token bucket, dan leaky bucket, beserta perilakunya saat lonjakan.
2. **Menunjukkan** mengapa rate limiter di memori setiap instance tidak bekerja saat ada beberapa instance.
3. **Membangun** rate limiter terdistribusi dengan Redis dan skrip Lua yang atomik, dan menunjukkan race condition pada versi yang tidak atomik.
4. **Memilih** kunci pembatasan (akun, kunci API, IP) dan respons yang benar (`429`, `Retry-After`).
5. **Menempatkan** rate limiting di antara pertahanan lain (load shedding I08, autentikasi I13).

## 2. 🤔 Pemanasan: Tebak Dulu

API toko Bu Sari berjalan di **dua instance** di belakang load balancer. Tim memasang aturan "maksimal **10 request per detik** per klien", dan setiap instance menghitung request di memorinya sendiri.

Tulis jawabanmu sebelum lanjut:
1. Sebuah skrip mengirim 30 request per detik selama 3 detik. Berapa yang lolos?
2. Tim memindahkan penghitung ke Redis dengan kode "baca angka, kalau di bawah 10 tambah satu". Sebuah skrip mengirim 50 request serentak. Berapa yang lolos?
3. Dengan penghitung per detik kalender ("jendela tetap"), bisakah klien mengirim lebih dari 10 request dalam waktu kurang dari satu detik?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **Sekitar dua kali batas.** Setiap instance hanya melihat separuh request dan masing-masing mengizinkan 10 per detik. Di lab: 70 lolos dalam 3 detik (ideal 30).
2. **Jauh lebih dari 10.** Banyak request membaca angka yang sama (misalnya 3) sebelum ada yang menulis 4, sehingga semuanya merasa masih di bawah batas. Di lab: 30 dari 50 lolos. Pembacaan dan penulisan harus terjadi dalam satu langkah atomik (I04: lost update).
3. **Bisa.** 10 request di akhir detik ke-5 dan 10 request di awal detik ke-6 dihitung di dua jendela berbeda. Di lab: 20 request lolos dalam 0,2 detik. Sliding window mencegahnya (10 lolos), token bucket membatasinya (12 lolos).

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Satu Pengunjung Rakus

Bayangkan prasmanan di acara kantor. Tanpa aturan, satu orang bisa mengambil separuh lauk, dan tamu yang datang belakangan tidak kebagian. Panitia membuat aturan "satu piring per orang per putaran", dan menempatkan petugas di setiap meja. Kalau ada dua meja dan masing-masing petugas hanya mencatat siapa yang sudah mengambil di mejanya, orang yang sama bisa mengambil dua piring. Petugas perlu satu daftar bersama.

> **Rate limiting** adalah membatasi jumlah request yang diterima dari satu klien (akun, kunci API, atau alamat IP) dalam periode waktu tertentu. Request yang melewati batas ditolak, biasanya dengan status `429 Too Many Requests`.

Rate limiting berbeda dari load shedding (I08). Load shedding melindungi server dari **total** beban yang terlalu besar. Rate limiting membagi kapasitas secara **adil antar-klien**, dan melindungi dari klien yang salah atau jahat.

### 3.2 Konsep Inti

#### Empat Algoritma

| Algoritma | Cara kerja | Perilaku saat lonjakan | Memori per klien |
|---|---|---|---|
| **Fixed window** | Hitung request per jendela kalender (detik ke-5, detik ke-6, …); tolak kalau melewati batas | Bisa lolos **2× batas** di sekitar pergantian jendela | Satu angka |
| **Sliding window log** | Simpan waktu setiap request; hitung yang terjadi dalam N detik terakhir | Tepat; tidak ada celah di pergantian jendela | Satu catatan per request (mahal untuk batas besar) |
| **Sliding window counter** | Perkiraan: gabungkan hitungan jendela sekarang dan jendela sebelumnya, ditimbang sesuai posisi waktu | Hampir tepat | Dua angka |
| **Token bucket** | Ember berisi token, diisi ulang dengan laju tetap sampai kapasitas; setiap request mengambil satu token | Mengizinkan **ledakan** sampai kapasitas ember, lalu laju rata | Dua angka (token, waktu) |
| **Leaky bucket** | Request masuk antrean yang dikeluarkan dengan laju tetap | Meratakan keluaran; lonjakan menunggu atau dibuang | Antrean |

```mermaid
flowchart LR
    subgraph TB["Token bucket (kapasitas 10, isi ulang 10/detik)"]
      I[isi ulang 10 token/detik] --> E[(ember: maks. 10 token)]
      R[request] -->|ambil 1 token| E
      E -->|token habis| X[429]
    end
```

Token bucket paling sering dipakai untuk API karena perilakunya cocok dengan pengguna sungguhan: aplikasi boleh mengirim beberapa request sekaligus saat halaman dibuka (ledakan kecil), tetapi rata-ratanya dibatasi.

#### Rate Limiter Terdistribusi

Saat API berjalan di beberapa instance (B08), hitungan harus disimpan di tempat bersama, biasanya Redis. Dua syarat:
1. **Atomik.** "Baca, periksa, tambah" harus satu langkah. Redis menjalankan skrip **Lua** secara atomik (tidak ada perintah lain yang menyelip di tengahnya), sehingga seluruh logika algoritma bisa dimasukkan ke satu skrip.
2. **Cepat dan tahan gangguan.** Setiap request menambah satu RTT ke Redis (B02). Kalau Redis mati, putuskan dengan sadar: **fail open** (izinkan semua, API tetap jalan tetapi tanpa perlindungan) atau **fail closed** (tolak semua). Kebanyakan API memilih fail open dengan alarm, kecuali untuk endpoint yang sangat sensitif seperti login.

#### Respons yang Benar

- Status `429 Too Many Requests`.
- Header `Retry-After` (detik) agar klien tahu kapan boleh mencoba lagi (B04, I08).
- Header informasi batas (misalnya `X-RateLimit-Limit`, `X-RateLimit-Remaining`), agar klien yang baik bisa mengatur dirinya.

#### Memilih Kunci

| Kunci | Kelebihan | Kelemahan |
|---|---|---|
| ID akun / kunci API | Adil per pelanggan; bisa berbeda per paket langganan | Hanya untuk request yang terautentikasi |
| Alamat IP | Berlaku juga untuk pengunjung anonim (login, daftar) | Banyak pengguna di balik satu IP (kantor, operator seluler) ikut terkena; penyerang dengan banyak IP lolos |
| Kombinasi (IP + akun + endpoint) | Lebih presisi | Lebih rumit dan lebih banyak kunci di Redis |

### 3.3 Variasi dan Tradeoff

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **Di memori tiap instance** | Tanpa jaringan, sangat cepat | Batas efektif = batas × jumlah instance | Satu instance, atau batas kasar |
| **Redis, fixed window** | Sederhana, murah | Celah 2× di pergantian jendela | Batas yang tidak perlu presisi |
| **Redis, sliding window log** | Tepat | Memori sebanding jumlah request | Batas kecil yang harus tepat (login) |
| **Redis, token bucket** | Ledakan kecil diizinkan, rata-rata dibatasi | Sedikit lebih rumit | API publik pada umumnya |
| **Di API gateway / edge** | Menolak sebelum menyentuh aplikasi | Kurang tahu konteks bisnis | Lapisan pertama untuk semua API |

### 3.4 Angka yang Perlu Diingat

*Hasil lab: batas 10 request/detik per klien, dua instance API.*

| Uji | memori | fixed | naif (tak atomik) | sliding | token |
|---|---|---|---|---|---|
| 30 rps selama 3 s (ideal 30) | 70 | 38 | 40 | 30 | 39 |
| 50 request serentak (ideal 10) | 27 | 10 | **30** | 10 | 16 |
| 10 + 10 request berjarak 0,2 s melewati pergantian detik | 20 | **20** | 20 | **10** | 12 |

Token bucket "melebihi" 30 pada uji pertama karena ember awalnya penuh (10 token) lalu diisi 10 per detik selama 3 detik: perilaku yang memang diinginkan, bukan kesalahan.

> 🔎 **Naik Level (opsional):** cari tahu cara kerja sliding window counter: perkiraan jumlah request = hitungan jendela sekarang + hitungan jendela sebelumnya × (sisa porsi jendela sebelumnya yang masih tercakup). Implementasikan sebagai algoritma kelima di `pembatas.py` dan bandingkan dengan `sliding` pada uji pergantian detik. Berapa besar kesalahan perkiraannya?

## 4. 🏭 Contoh Penerapan Nyata

**Stripe dan empat jenis pembatas (2017).** Stripe menjelaskan bahwa mereka menjalankan empat jenis pembatas di produksi: dua rate limiter dan dua *load shedder*. Yang paling penting adalah **request rate limiter**, yang memakai algoritma **token bucket**: setiap pengguna punya ember, setiap request mengambil satu token, token diisi ulang perlahan, dan request ditolak saat ember kosong. Dua load shedder lainnya menjaga agar trafik penting (misalnya pembayaran) tetap terlayani saat sistem sedang tertekan, dengan mengorbankan trafik yang kurang penting.
Sumber: Paul Tarjan, ["Scaling your API with rate limiters"](https://stripe.com/blog/rate-limiters), Stripe Blog, 2017. Penulis membaca kutipan dan ringkasan tulisan ini, bukan seluruh teksnya.

**Cloudflare dan rate limiting di jutaan domain (2017).** Saat Cloudflare menawarkan rate limiting untuk semua pelanggannya, mereka menghadapi masalah bahwa server-server di jaringan tepi mereka dirancang sebisa mungkin mandiri, padahal rate limiting butuh hitungan yang dibagi antar-banyak server. Tulisan mereka membahas pilihan antara jendela tetap dan jendela geser, dan bagaimana menghitung banyak hal secara efisien di skala sebesar itu.
Sumber: Julien Desgats, ["How we built rate limiting capable of scaling to millions of domains"](https://blog.cloudflare.com/counting-things-a-lot-of-different-things/), Cloudflare Blog, 7 Juni 2017. Penulis belum memverifikasi rumus dan angka akurasi di tulisan itu.

☁️ **Di cloud:** rate limiting tersedia di API gateway terkelola (Amazon API Gateway usage plans, Apigee, Azure API Management) dan di layanan WAF/edge (AWS WAF rate-based rules, Cloudflare, Google Cloud Armor). Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Simpan hitungan di tempat bersama** saat ada lebih dari satu instance, dan pastikan operasinya atomik (skrip Lua, atau perintah tunggal seperti `INCR`).
- **Pakai token bucket untuk API publik**, sliding window untuk endpoint sensitif dengan batas kecil (login, reset kata sandi).
- **Beri batas berlapis**: per detik untuk ledakan, per jam atau per hari untuk total.
- **Kirim `429` dengan `Retry-After`**, dan dokumentasikan batasnya agar klien bisa mematuhinya.
- **Tentukan perilaku saat Redis mati** (fail open atau fail closed) dan pasang alarm.
- **Siapkan cara mematikan atau melonggarkan pembatas dengan cepat** (Stripe menyebutnya sebagai salah satu pelajaran), karena aturan yang salah bisa memblokir pelanggan sungguhan.
- **Batasi di beberapa lapisan**: kasar di edge/gateway, halus di aplikasi yang tahu konteks bisnis.
- 🔐 **Kotak Keamanan:** rate limiting adalah pertahanan utama terhadap tebak kata sandi (*brute force*), pengisian kredensial curian (*credential stuffing*), dan pengambilan data massal (*scraping*). Untuk login, batasi per akun **dan** per IP, karena penyerang bisa mencoba satu kata sandi umum di banyak akun dari banyak IP. Jangan percaya header seperti `X-Forwarded-For` yang dikirim langsung oleh klien sebagai kunci IP (B08); ambil dari proxy tepercaya. Kunci `X-Klien` di lab ini hanya untuk percobaan dan mudah dipalsukan.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Pembatas di memori cukup" | Dengan N instance, batas efektif menjadi N kali (lab: 70 vs 30) |
| "Baca lalu tambah di Redis sudah aman" | Tanpa operasi atomik, request serentak menyelip (lab: 30 dari 50 lolos) |
| "Fixed window menegakkan batas dengan tepat" | Di pergantian jendela, 2× batas bisa lolos dalam waktu singkat |
| "Batas per IP adil" | Banyak pengguna berbagi satu IP; penyerang memakai banyak IP |
| "Rate limiting menggantikan load shedding" | Rate limiting membagi adil antar-klien; total beban tetap bisa melampaui kapasitas |
| "Klien akan berhenti saat menerima 429" | Klien yang buruk mengulang segera. Beri `Retry-After`, dan siapkan pertahanan di lapisan lebih depan |

## 7. 🛠️ Hands-on (Python + Redis + Nginx + Docker)

**Skenario:** API berjalan di dua instance di belakang Nginx, dengan batas 10 request per detik per klien. Kita mengganti algoritma pembatas dan mengujinya dengan tiga pola trafik: rata 30 rps, ledakan 50 request serentak, dan request di sekitar pergantian detik.
**Prasyarat:** Docker Desktop. Lab memakai kurang dari 300 MB RAM.
**Struktur:** [lab/](lab/) berisi `pembatas.py` (lima algoritma, tiga skrip Lua), `api.py`, `uji.py`, `nginx.conf`, dan `smoke_test.py`.

> 🔐 Hanya load balancer yang diterbitkan, ke `127.0.0.1:8080`. Kalau kamu mengubah berkas `.py`, jalankan `docker compose build`.
> PowerShell: ganti `ALGO=nilai docker compose ...` dengan `$env:ALGO="nilai"; docker compose ...`.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Isi tabel di 3.4 dengan tebakanmu sebelum menjalankan apa pun.

### Langkah 3: Amati
Untuk setiap algoritma (`memori`, `fixed`, `naif`, `sliding`, `token`):
```bash
ALGO=memori docker compose up -d --wait
docker compose run --rm --no-deps alat uji.py --pola rata --rps 30 --durasi 3
docker compose run --rm --no-deps alat uji.py --pola ledakan
docker compose run --rm --no-deps alat uji.py --pola batas
```
Beri jeda sekitar 1 detik di antara uji agar hitungan jendela sebelumnya tidak terbawa.

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

Lihat tabel di bagian 3.4. Ringkasnya:
- `memori`: sekitar 2× batas, karena dua instance masing-masing menghitung sendiri.
- `fixed` (Redis, atomik): tepat untuk ledakan (10 dari 50), tetapi 20 lolos dalam 0,2 detik di pergantian detik.
- `naif` (Redis, tidak atomik): 30 dari 50 lolos saat ledakan; race condition yang sama dengan lost update di I04.
- `sliding`: tepat di semua uji, termasuk pergantian detik (10).
- `token`: mengizinkan ledakan awal sebesar kapasitas ember, lalu rata 10/detik; di pergantian detik, 10 + 2 token yang terisi dalam 0,2 detik.

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
1. **Redis mati.** Dengan `ALGO=token`, jalankan `docker compose stop redis` lalu `uji.py --pola ledakan`. Apa yang terjadi: semua ditolak, semua lolos, atau error? Ubah `api.py` agar memilih fail open (izinkan) saat Redis error, dan ulangi.
2. **Klien memalsukan identitas.** `uji.py` memakai header `X-Klien: penguji`. Ubah agar setiap request memakai nilai acak. Berapa yang lolos sekarang? Apa artinya bagi kunci yang bisa dikendalikan klien?
3. **Batas besar dengan sliding log.** Ubah `BATAS=10000` dengan `ALGO=sliding`, kirim beban rata, lalu periksa memori Redis (`docker compose exec redis redis-cli info memory`). Bandingkan dengan `token`.

### Langkah 5: Refleksi
- Mengapa `naif` gagal hanya pada uji ledakan, tetapi tampak benar pada uji rata?
- Untuk endpoint login, algoritma dan kunci apa yang kamu pilih? Untuk API pencarian produk?
- Apa perbedaan peran rate limiting di bab ini dan load shedding di I08?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** tambahkan header `X-RateLimit-Remaining` yang benar untuk algoritma `token` (kembalikan jumlah token tersisa dari skrip Lua), lalu tulis klien di `uji.py` yang memperlambat dirinya sendiri saat sisa token kecil. Berapa request yang ditolak sekarang?

## 8. 🧠 Cara Mengingat

- **Analogi:** petugas prasmanan. Fixed window: "satu piring per putaran", tetapi orang yang mengambil di akhir putaran dan awal putaran berikutnya dapat dua. Token bucket: setiap orang punya kupon yang bertambah satu tiap beberapa saat, maksimal 10 kupon di saku. Dua meja dengan dua petugas butuh satu daftar bersama (Redis), dan petugas harus menulis di daftar saat itu juga (atomik).
- **Mnemonik:** **F-S-T-L** → **F**ixed window, **S**liding window, **T**oken bucket, **L**eaky bucket. "Fase Satu Token Lewat."
- **Gambar mental:** ember token dengan keran pengisian dan lubang pengambilan.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Status HTTP untuk request yang dibatasi? | 429 Too Many Requests, dengan Retry-After |
| Kelemahan fixed window? | Hingga 2× batas di sekitar pergantian jendela |
| Keunggulan token bucket? | Mengizinkan ledakan kecil sampai kapasitas, rata-rata dibatasi |
| Mengapa pembatas di memori gagal dengan banyak instance? | Setiap instance menghitung sendiri; batas efektif × jumlah instance |
| Mengapa butuh skrip Lua di Redis? | Agar baca-periksa-tulis atomik |
| Apa itu fail open dan fail closed? | Saat pembatas tidak tersedia: izinkan semua vs tolak semua |
| Kunci yang baik untuk API terautentikasi? | ID akun atau kunci API |
| Beda rate limiting dan load shedding? | Adil per klien vs melindungi total kapasitas |

## 9. ✅ Key Takeaways

1. Rate limiting membagi kapasitas secara adil antar-klien dan melindungi dari klien yang salah atau jahat.
2. Fixed window sederhana tetapi punya celah di pergantian jendela; sliding window tepat; token bucket mengizinkan ledakan kecil dan paling umum untuk API.
3. Dengan banyak instance, hitungan harus disimpan bersama dan diperbarui secara atomik.
4. Pilih kunci dengan hati-hati: akun/kunci API untuk yang terautentikasi, IP hanya bila perlu, dan jangan percaya kunci yang bisa dipalsukan klien.
5. Balas dengan `429` dan `Retry-After`, dan tentukan perilaku saat penyimpanan hitungan mati.
6. Rate limiting melengkapi, bukan menggantikan, load shedding dan autentikasi.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Tiga instance API, masing-masing membatasi 100 request/menit di memori. Batas efektif untuk satu klien yang request-nya dibagi rata?
   a) 100 · b) 300 · c) 33 · d) Tak terbatas
2. Algoritma mana yang mengizinkan ledakan kecil lalu membatasi laju rata-rata?
   a) Fixed window · b) Sliding window log · c) Token bucket · d) Tanpa pembatas
3. Kode: `n = GET k; if n < 10: SET k n+1`. Masalahnya?
   a) Lambat · b) Tidak atomik, request serentak bisa melewati batas · c) Memakai terlalu banyak memori · d) Tidak ada
4. Untuk endpoint login, kunci pembatasan yang paling baik?
   a) Hanya IP · b) Hanya akun · c) Akun dan IP · d) Header `User-Agent`
5. Header apa yang memberi tahu klien kapan boleh mencoba lagi?
   a) `Location` · b) `Retry-After` · c) `Cache-Control` · d) `ETag`

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Rancang aturan rate limiting untuk API toko dengan tiga paket langganan (gratis, standar, premium) dan tiga jenis endpoint (baca katalog, buat pesanan, login). Tentukan algoritma, kunci, dan batas masing-masing |
| ⭐⭐ Coding / Lab | Implementasikan sliding window counter (Naik Level) di `pembatas.py` dan bandingkan hasilnya dengan `sliding` dan `fixed` pada ketiga pola |
| ⭐⭐⭐ Desain | Rancang rate limiter untuk API dengan 50.000 request per detik di tiga region. Pertimbangkan latency ke Redis, apakah hitungan dibagi antar-region, toleransi terhadap ketidaktepatan, perilaku saat Redis mati, dan cara menyebarkan perubahan aturan |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar garis waktu dua jendela tetap dan tunjukkan celah 2× di pergantiannya. Gambar ember token dengan kapasitas dan laju isi ulang, lalu tulis skrip Lua token bucket dalam pseudokode.

**Debat A vs B:** *Pilihan A:* rate limiting hanya di API gateway berdasarkan IP. *Pilihan B:* rate limiting di aplikasi berdasarkan akun, dengan Redis. Untuk API marketplace dengan aplikasi mobile dan mitra, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-c · 3-b · 4-c · 5-b.

**Debat A vs B (analisis ringkas):** pengguna aplikasi mobile sering berbagi IP (operator seluler, jaringan kantor), sehingga A berisiko memblokir banyak pengguna sah sekaligus, sementara penyerang dengan banyak IP lolos. B adil per pelanggan dan bisa berbeda per paket mitra, tetapi request sudah sampai ke aplikasi sebelum ditolak. Jawaban terbaik biasanya keduanya: batas kasar per IP di gateway untuk menahan banjir, dan batas per akun di aplikasi untuk keadilan dan paket langganan.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Algoritma dipilih sesuai perilaku lonjakan | |
| Kunci dipilih dengan sadar risiko pemalsuan dan IP bersama | |
| Atomisitas dan penyimpanan bersama disebut | |
| Respons 429/Retry-After dan perilaku saat gagal disebut | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Rancang rate limiter untuk API | Requirement (per apa, berapa), algoritma, penyimpanan bersama, atomisitas, respons, perilaku saat gagal | Langsung kode tanpa requirement |
| 2 | Bandingkan token bucket dan sliding window | Ledakan vs ketepatan; memori; kegunaan | Tidak tahu perbedaannya |
| 3 | Bagaimana rate limiting bekerja di 10 instance? | Hitungan di Redis, Lua atomik, RTT tambahan, fail open/closed | Hitungan di memori tiap instance |
| 4 | Bagaimana melindungi endpoint login? | Batas per akun dan per IP, sliding window, penundaan bertahap, CAPTCHA, deteksi | Hanya per IP |
| 5 | Apa yang terjadi kalau Redis pembatas mati? | Putuskan fail open atau fail closed per endpoint; alarm; cadangan di gateway | Tidak terpikir |

**Pertanyaan lanjutan ("bagaimana kalau…"):** batas harus berlaku global di tiga region? Satu pelanggan besar butuh batas khusus? Klien mengirim dari 10.000 IP berbeda?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**I10: CDN, Object Storage & Media Delivery**), kita memindahkan berkas besar dan konten statis ke tempat yang lebih murah dan lebih dekat ke pengguna. Konsep dari bab ini akan kembali di I13 (autentikasi sebagai dasar kunci per akun), A09 (load shedding dan antrean prioritas), dan A11 (pertahanan berlapis dan biaya penyalahgunaan).

- Bacaan primer: dokumentasi Redis tentang [scripting dengan Lua](https://redis.io/docs/latest/develop/interact/programmability/eval-intro/).
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): rate limiter dirujuk sebagai soal desain (dengan tautan ke bacaan luar)
  → *system-design* (karanpratapsingh): bab "Rate Limiting" (algoritma dan tantangan sistem terdistribusi)
  → *system-design-101* (ByteByteGo): panduan tentang algoritma rate limiting
  Karan dan SD101 memuat daftar algoritma yang sama. Bab ini menambahkan pengukuran celah fixed window, efek banyak instance, dan race condition pada versi yang tidak atomik. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (petugas prasmanan). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Stripe 2017, Cloudflare 2017); bagian yang tidak terverifikasi ditandai. (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Kotak Keamanan: brute force, credential stuffing, kunci yang bisa dipalsukan. (BL-09)
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
