# B04 — Desain API (REST)

> **Level:** Basic · **Estimasi:** ±5 jam · **Prasyarat:** [B02](../02-jaringan-perjalanan-request/README.md), [B03](../03-client-server-stateless-stateful/README.md)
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

API adalah kontrak antara server kita dan semua yang memanggilnya: aplikasi ponsel, situs web, mitra bisnis, service lain. Kontrak yang buruk sulit diubah, karena begitu ada yang memakainya, setiap perubahan bisa merusak klien yang tidak kita kenal.

Setelah bab ini, kita bisa:
1. **Merancang** endpoint REST dengan resource, method HTTP, dan status code yang tepat.
2. **Menjelaskan** method yang *safe* dan *idempotent*, dan mengapa itu penting saat jaringan tidak andal.
3. **Mengimplementasikan** `Idempotency-Key` agar pembayaran yang diulang tidak menagih dua kali.
4. **Membandingkan** pagination berbasis offset dan berbasis kursor, serta beberapa cara memberi versi API.
5. **Mengenali** risiko keamanan API yang paling umum menurut OWASP.

## 2. 🤔 Pemanasan: Tebak Dulu

Aplikasi toko Bu Sari mengirim `POST /pembayaran` ke server. Server menerima request itu, menagih kartu pelanggan, dan menyimpan catatan pembayaran. Tepat saat jawaban dikirim balik, sinyal ponsel pelanggan hilang selama dua detik. Aplikasi menunggu satu detik, tidak mendapat jawaban, lalu mencoba lagi.

Tulis jawabanmu sebelum lanjut:
1. Berapa kali pelanggan tertagih?
2. Apakah aplikasi bisa tahu bahwa pembayaran pertama sebenarnya berhasil?
3. Kalau aplikasi tidak boleh mencoba lagi, apa akibatnya?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **Dua kali.** Server menganggap request kedua sebagai pembayaran baru. Di lab, dengan 20% jawaban tersangkut, 12 dari 50 pelanggan tertagih lebih dari sekali.
2. **Tidak.** Dari sisi klien, "server belum menerima", "server gagal", dan "server berhasil tetapi jawabannya hilang" terlihat sama: tidak ada jawaban. Ini sifat dasar jaringan, dan akan kembali di I08 dan A01.
3. Pembayaran yang sebenarnya gagal tidak pernah diulang, sehingga pesanan menggantung. Jadi klien **perlu** mencoba lagi, dan server yang harus membuat pengulangan itu aman (bagian 3.2).

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Apa yang Rusak Tanpa Desain API yang Baik?

Bayangkan loket pengiriman paket yang tidak punya nomor resi. Kamu menyerahkan paket, petugas menulisnya di buku, lalu listrik padam sebelum kamu menerima tanda terima. Besok kamu datang lagi dan bertanya, "Paket saya sudah tercatat?" Tanpa nomor resi, petugas tidak bisa memastikan, jadi paketmu dicatat dua kali dan ongkosnya ditagih dua kali.

API tanpa aturan bersama menimbulkan masalah serupa: klien tidak tahu request mana yang aman diulang, kode error yang tidak konsisten membuat klien salah mengambil keputusan, dan setiap perubahan bentuk data merusak aplikasi yang sudah terpasang di ponsel pengguna.

> **REST** (*Representational State Transfer*) adalah gaya merancang API di atas HTTP. Data dimodelkan sebagai **resource** dengan alamat (URL), dan klien memakai **method HTTP** standar untuk membaca atau mengubahnya. Karena aturannya sama untuk semua resource, klien, proxy, dan cache bisa menebak perilaku API tanpa membaca kodenya.

### 3.2 Konsep Inti

#### Resource dan URL

Gunakan **kata benda jamak** untuk koleksi, dan ID untuk satu item. Method HTTP yang menyatakan kata kerjanya.

| Tujuan | Baik | Hindari |
|---|---|---|
| Daftar pesanan | `GET /v1/pesanan` | `GET /ambilSemuaPesanan` |
| Satu pesanan | `GET /v1/pesanan/42` | `GET /pesanan?aksi=lihat&id=42` |
| Buat pesanan | `POST /v1/pesanan` | `POST /buatPesanan` |
| Pembayaran milik pesanan | `GET /v1/pesanan/42/pembayaran` | `GET /pembayaranUntukPesanan42` |

#### Method: Safe dan Idempotent

| Method | Fungsi | Safe? | Idempotent? |
|---|---|---|---|
| `GET` | Membaca | Ya | Ya |
| `PUT` | Mengganti seluruh resource dengan isi yang dikirim | Tidak | Ya |
| `DELETE` | Menghapus | Tidak | Ya |
| `PATCH` | Mengubah sebagian | Tidak | Tidak dijamin |
| `POST` | Membuat resource baru atau menjalankan aksi | Tidak | **Tidak** |

- **Safe** berarti tidak mengubah apa pun di server. Request ini boleh di-cache dan di-prefetch.
- **Idempotent** berarti mengirim request yang sama satu kali atau sepuluh kali menghasilkan keadaan akhir yang sama. `DELETE /pesanan/42` dua kali tetap berakhir dengan pesanan 42 terhapus. `POST /pembayaran` dua kali menghasilkan dua pembayaran.

Klien yang baik mencoba ulang request idempotent tanpa ragu. Untuk `POST`, server harus menyediakan cara agar pengulangan aman.

#### Idempotency-Key: Nomor Resi untuk Request

```mermaid
sequenceDiagram
    participant K as Klien
    participant S as Server
    participant D as Database
    K->>S: POST /v1/pembayaran<br/>Idempotency-Key: 7f3a...
    S->>D: kunci 7f3a ada? Tidak.<br/>Catat pembayaran + simpan jawaban di bawah 7f3a (satu transaksi)
    S--xK: jawaban hilang di jalan
    K->>S: POST /v1/pembayaran (ulang)<br/>Idempotency-Key: 7f3a...
    S->>D: kunci 7f3a ada? Ya.
    S-->>K: 201 + jawaban yang SAMA (tidak menagih lagi)
```

Aturannya:
1. Klien membuat **satu kunci acak untuk satu niat** (misalnya UUID untuk "bayar pesanan 42") dan memakainya di semua percobaan ulang niat itu.
2. Server menyimpan kunci dan jawabannya **dalam transaksi yang sama** dengan pembayarannya. Kalau disimpan terpisah, crash di antara keduanya membuat kunci tidak berguna.
3. Kalau kunci yang sama datang dengan isi berbeda, tolak (`422`). Itu tanda bug di klien.
4. Kunci disimpan untuk jangka waktu terbatas, misalnya 24 jam, lalu dibuang.

#### Status Code yang Paling Sering Dipakai

| Kode | Arti | Contoh | Boleh diulang klien? |
|---|---|---|---|
| `200 OK` | Berhasil | `GET` pesanan | — |
| `201 Created` | Resource baru dibuat | `POST` pesanan; sertakan header `Location` | — |
| `204 No Content` | Berhasil tanpa isi | `DELETE` | — |
| `400 Bad Request` | Request rusak (JSON salah format) | | Tidak, perbaiki dulu |
| `401 Unauthorized` | Belum login atau token tidak sah | | Setelah login |
| `403 Forbidden` | Sudah login, tetapi tidak berhak | | Tidak |
| `404 Not Found` | Resource tidak ada | | Tidak |
| `409 Conflict` | Bentrok dengan keadaan saat ini | stok habis, versi data sudah berubah | Setelah membaca ulang |
| `422 Unprocessable Content` | Format benar, isi tidak valid | total negatif | Tidak |
| `429 Too Many Requests` | Kena batas laju (I09) | | Ya, setelah jeda (`Retry-After`) |
| `500` / `502` / `503` / `504` | Masalah di server atau di belakangnya | | Ya, untuk request idempotent atau ber-kunci, dengan jeda yang makin panjang |

Kelompok 4xx berarti "klien yang salah"; kelompok 5xx berarti "server yang salah". Pembedaan ini menentukan apakah klien sebaiknya mencoba lagi.

#### Pagination: Offset atau Kursor

| Cara | Contoh | Keunggulan | Kelemahan |
|---|---|---|---|
| **Offset** | `GET /pesanan?limit=20&offset=40` | Mudah, bisa lompat ke halaman ke-N | Database tetap membaca dan membuang 40 baris pertama, makin lambat di halaman jauh. Data yang masuk di tengah membuat item bergeser, sehingga ada yang terlewat atau muncul dua kali |
| **Kursor** | `GET /pesanan?limit=20&setelah=1040` | Cepat di halaman mana pun (pakai index, B05); stabil walau ada data baru | Tidak bisa lompat ke halaman ke-N; urutan harus berdasarkan kolom unik |

Lab memakai kursor: jawaban menyertakan `kursor_berikut`, dan klien mengirimkannya kembali untuk halaman berikutnya.

#### Versi API

| Cara | Contoh | Catatan |
|---|---|---|
| Di URL | `/v1/pesanan`, `/v2/pesanan` | Paling mudah dilihat dan di-debug |
| Di header | `X-GitHub-Api-Version: 2022-11-28` | URL tetap bersih; versi bisa berbasis tanggal |
| Tanpa versi, hanya perubahan yang kompatibel | Menambah field boleh, menghapus atau mengganti arti field tidak | Paling murah, tetapi butuh disiplin |

Apa pun caranya, aturannya sama: **menambah field opsional itu aman; menghapus field, mengganti tipe, atau mengubah arti adalah perubahan yang merusak** (*breaking change*) dan butuh versi baru.

#### Kontrak Tertulis: OpenAPI

OpenAPI adalah format standar (YAML atau JSON) untuk menuliskan endpoint, parameter, bentuk data, dan status code. Dari satu berkas, kita bisa membuat dokumentasi interaktif, kode klien, dan pengujian kontrak. Framework seperti FastAPI membuatnya otomatis dari kode; lab ini menampilkannya di `/docs`.

### 3.3 Variasi dan Tradeoff: REST Bukan Satu-satunya

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **REST + JSON** | Dipahami semua orang, mudah di-cache, alatnya banyak | Bisa butuh banyak request untuk satu layar; bentuk data ditentukan server | API publik, aplikasi web dan ponsel |
| **GraphQL** | Klien meminta field yang dibutuhkan saja dalam satu request | Cache HTTP lebih sulit; query mahal perlu dibatasi | Banyak jenis klien dengan kebutuhan data berbeda |
| **gRPC** | Biner, cepat, kontrak ketat (Protobuf) | Sulit dipanggil langsung dari browser | Komunikasi antar-service (I07) |

### 3.4 Angka yang Perlu Diingat

| Besaran | Nilai kasar | Catatan |
|---|---|---|
| Masa simpan Idempotency-Key | jam sampai hari (umumnya 24 jam) | Cukup panjang untuk semua percobaan ulang |
| Ukuran halaman pagination | 20–100 item | Batasi maksimum di server agar klien tidak meminta sejuta baris |
| Batas waktu klien untuk API interaktif | 1–10 detik | Lebih pendek dari kesabaran pengguna, lebih panjang dari p99 server |
| Percobaan ulang | 2–4 kali, jeda makin panjang | Jeda yang sama untuk semua klien menimbulkan "badai retry" (I08) |

> 🔎 **Naik Level (opsional):** bagaimana kalau dua request dengan kunci yang sama tiba **bersamaan** di dua server berbeda? Lab ini memakai satu kunci global (aman tapi tidak bisa diskalakan). Sistem sungguhan menyimpan kunci dengan status "sedang diproses" memakai *unique constraint* di database, dan menjawab `409` kepada request kedua sampai yang pertama selesai. Baca seri tulisan Brandur Leach tentang idempotency key di Postgres (tautan di bagian 12).

## 4. 🏭 Contoh Penerapan Nyata

**Stripe dan Idempotency-Key (2017).** Stripe memproses pembayaran untuk banyak bisnis, jadi pembayaran ganda karena jaringan putus adalah masalah nyata, bukan teori. Dalam tulisannya, Brandur Leach menjelaskan bahwa API Stripe bersama satu server pemanggilnya sudah merupakan sistem terdistribusi, dan jaringan di antara keduanya tidak andal. Jawabannya adalah header `Idempotency-Key` pada endpoint `POST`: klien mengirim nilai unik, dan percobaan ulang dengan nilai yang sama tidak menagih lagi. Konvensi ini kemudian banyak ditiru dan menjadi dasar draf standar IETF untuk header yang sama.
Sumber: Brandur Leach, ["Designing robust and predictable APIs with idempotency"](https://stripe.com/blog/idempotency), Stripe Blog, Februari 2017, dan dokumentasi [Idempotent requests](https://docs.stripe.com/api/idempotent_requests).

**GitHub dan versi berbasis tanggal (2022).** GitHub mulai memberi versi pada REST API-nya dengan header `X-GitHub-Api-Version` yang bernilai tanggal, misalnya `2022-11-28`. Versi baru hanya dibuat untuk perubahan yang merusak; perubahan yang kompatibel tetap masuk ke versi yang ada. Request tanpa header memakai versi dasar `2022-11-28`, dan versi lama tetap didukung paling tidak 24 bulan setelah versi baru terbit. Skema ini hanya berlaku untuk REST API, tidak untuk GraphQL API dan webhook mereka.
Sumber: ["To infinity and beyond: enabling the future of GitHub's REST API with API versioning"](https://github.blog/2022-11-28-to-infinity-and-beyond-enabling-the-future-of-githubs-rest-api-with-api-versioning/), GitHub Blog, 28 November 2022, dan dokumentasi [API versions](https://docs.github.com/en/rest/about-the-rest-api/api-versions).

☁️ **Di cloud:** API biasanya diletakkan di belakang API gateway terkelola (Amazon API Gateway, Google Cloud API Gateway/Apigee, Azure API Management) yang menangani autentikasi, batas laju, dan dokumentasi. Kita bahas gateway di I06, lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Rancang API dari sudut pandang klien.** Tulis dulu contoh request dan response untuk layar yang paling penting, baru tulis kodenya.
- **Satu format error untuk semua endpoint**, misalnya `{"detail": "...", "kode": "STOK_HABIS"}`. Klien bisa menangani error tanpa membaca teks pesan.
- **Validasi semua input di server**, termasuk panjang string dan batas angka. Validasi di aplikasi klien bisa dilewati.
- **Kembalikan `Location` setelah `201`** agar klien tahu alamat resource barunya.
- **Batasi `limit` di server.** Tanpa batas, satu klien bisa meminta sejuta baris dan menjatuhkan database.
- **Jangan ubah arti field yang sudah ada.** Tambahkan field baru dan biarkan yang lama sampai versi berikutnya.
- 🔐 **Kotak Keamanan:** dalam OWASP API Security Top 10 (2023), risiko nomor satu (API1) adalah [*Broken Object Level Authorization*](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) (tersedia juga [versi bahasa Indonesia](https://owasp.org/API-Security/editions/2023/id/0xa1-broken-object-level-authorization/)): server tidak memeriksa apakah pemanggil berhak atas objek yang diminta. Lab ini sengaja punya celah itu: siapa pun bisa membuka `GET /v1/pesanan/1`, `/2`, `/3`, dan seterusnya. Di sistem sungguhan, setiap endpoint yang menerima ID harus memeriksa kepemilikan, tidak cukup hanya "sudah login". ID berurutan membuat celah ini mudah ditemukan, tetapi ID acak tidak menggantikan pemeriksaan hak akses. Autentikasi dan otorisasi dibahas penuh di I13.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Klien tidak boleh retry `POST`" | Klien perlu retry karena jaringan tidak andal. Server yang harus membuat retry itu aman dengan Idempotency-Key |
| "Selalu kembalikan `200` lalu tulis error di body" | Proxy, cache, monitoring, dan klien membaca status code. `200` untuk error membuat semuanya salah menilai |
| "Timeout berarti request gagal" | Timeout berarti klien **tidak tahu**. Request mungkin sudah berhasil di server |
| "Idempotency-Key cukup disimpan di cache" | Kalau cache hilang, perlindungannya hilang. Simpan di tempat yang sama dengan data, dalam transaksi yang sama |
| "Offset pagination cukup untuk semua kasus" | Untuk tabel besar dan data yang terus bertambah, offset lambat dan tidak stabil |
| "Menambah field wajib di request itu perubahan kecil" | Klien lama tidak mengirim field itu, jadi semua request mereka gagal. Itu perubahan yang merusak |

## 7. 🛠️ Hands-on (Python + Docker)

**Skenario:** API toko (FastAPI + SQLite) dengan endpoint pesanan dan pembayaran. Kita menyalakan gangguan: 20% jawaban pembayaran "tersangkut" lebih lama dari batas waktu klien, **setelah** pembayaran tercatat. Klien mencoba ulang hingga 4 kali. Kita hitung berapa pelanggan yang tertagih lebih dari sekali, dengan dan tanpa Idempotency-Key.
**Prasyarat:** Docker Desktop (lab memakai kurang dari 200 MB RAM).
**Struktur:** [lab/](lab/) berisi `api.py` (API), `bayar.py` (klien dengan retry), dan `smoke_test.py`.

> 🔐 Port hanya diterbitkan ke `127.0.0.1`. API ini sengaja tidak punya autentikasi (lihat Kotak Keamanan); jangan dibuka ke jaringan.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait
docker compose run --rm --no-deps alat smoke_test.py     # harus mencetak: smoke test LULUS
```
Buka `http://localhost:8000/docs` di browser. Itu dokumentasi OpenAPI yang dibuat otomatis. Coba `POST /v1/pesanan` dari halaman itu, lalu `GET /v1/pesanan`.

### Langkah 2: Prediksi (tulis dulu!)
Dengan 20% jawaban tersangkut dan 50 pembayaran, perkirakan berapa pelanggan yang tertagih lebih dari sekali tanpa Idempotency-Key. Lalu, berapa dengan Idempotency-Key?

### Langkah 3: Amati
```bash
PUTUS_PERSEN=20 docker compose up -d --wait
docker compose run --rm --no-deps alat bayar.py --pesanan 50
docker compose run --rm --no-deps alat bayar.py --pesanan 50 --kunci
```

| Skenario | Percobaan ulang | Pelanggan tertagih > 1 kali |
|---|---|---|
| Tanpa Idempotency-Key | | |
| Dengan Idempotency-Key | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

| Skenario | Percobaan ulang | Pelanggan tertagih > 1 kali |
|---|---|---|
| Tanpa Idempotency-Key | 15 | 12 dari 50 |
| Dengan Idempotency-Key | 9 | 0 dari 50 |

Jumlah percobaan ulang berbeda antar-putaran karena gangguannya acak. Yang penting: tanpa kunci, hampir setiap percobaan ulang yang menyusul jawaban tersangkut menjadi tagihan ganda; dengan kunci, tidak ada satu pun.

</details>

### Langkah 4: 🔥 Rusakkan Sistemnya
1. **Kunci yang salah tempat.** Buka `bayar.py` dan pindahkan baris `kunci = str(uuid.uuid4())` ke **dalam** perulangan `for percobaan`, sehingga setiap percobaan memakai kunci baru. Bangun ulang (`docker compose up -d --build --wait`) dan ukur lagi dengan `--kunci`. Apa yang terjadi, dan mengapa?
2. **Gangguan lebih parah.** Ulangi Langkah 3 dengan `PUTUS_PERSEN=50`.
3. **Intip pesanan orang lain.** Dengan browser, buka `http://localhost:8000/v1/pesanan/1` sampai `/5`. Inilah celah *Broken Object Level Authorization* dari Kotak Keamanan.

<details><summary>Yang terjadi di langkah 1</summary>

Tagihan ganda kembali muncul. Server hanya bisa mengenali pengulangan kalau kuncinya sama. Kunci baru di setiap percobaan sama saja dengan tanpa kunci. Satu kunci untuk satu **niat**, bukan untuk satu **request**.

</details>

### Langkah 5: Refleksi
- Mengapa server menyimpan pembayaran dan kunci dalam satu transaksi? Apa yang bisa terjadi kalau server crash di antara dua penyimpanan terpisah?
- Klien dengan kunci tetap melakukan percobaan ulang. Siapa yang menanggung "biaya" percobaan ulang itu?
- Mengapa `GET /v1/pesanan/{id}` boleh diulang tanpa kunci?

### Langkah 6: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** tambahkan endpoint `DELETE /v1/pesanan/{id}` yang benar-benar idempotent (`204` untuk penghapusan pertama dan berikutnya, atau `404` untuk berikutnya; tentukan pilihanmu dan tulis alasannya). Lalu tambahkan masa kedaluwarsa 24 jam untuk baris di tabel `idempotensi`.

## 8. 🧠 Cara Mengingat

- **Analogi:** Idempotency-Key adalah nomor resi. Kalau kamu ragu paketmu sudah tercatat, tunjukkan nomor resi yang sama. Petugas cukup mencari, tidak mencatat ulang.
- **Mnemonik status code:** **2xx** "beres", **4xx** "kamu yang salah", **5xx** "kami yang salah". Hanya 5xx (dan 429) yang layak dicoba lagi.
- **Gambar mental:** diagram urutan di 3.2, dengan tanda silang di panah jawaban pertama dan "jawaban yang SAMA" di panah kedua.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Apa arti idempotent? | Mengirim request yang sama berkali-kali menghasilkan keadaan akhir yang sama dengan sekali |
| Method mana yang tidak idempotent? | `POST` (dan `PATCH` tidak dijamin) |
| Mengapa timeout berbahaya untuk `POST`? | Klien tidak tahu apakah server sudah memproses; retry bisa menggandakan aksi |
| Dua aturan Idempotency-Key? | Satu kunci untuk satu niat; simpan kunci + jawaban dalam transaksi yang sama dengan datanya |
| Beda 401 dan 403? | 401: belum terautentikasi. 403: terautentikasi tetapi tidak berhak |
| Kapan pakai 422? | Format request benar tetapi isinya tidak valid |
| Keunggulan pagination kursor? | Cepat di halaman jauh dan stabil saat data bertambah |
| Contoh breaking change? | Menghapus field, mengubah tipe atau arti field, menambah field wajib di request |
| Risiko API nomor satu menurut OWASP 2023? | Broken Object Level Authorization: tidak memeriksa hak atas objek yang diminta |

## 9. ✅ Key Takeaways

1. REST memodelkan data sebagai resource dengan URL, dan memakai method HTTP standar sebagai kata kerja.
2. Jaringan tidak andal, jadi klien harus mencoba ulang. Timeout berarti "tidak tahu", bukan "gagal".
3. `GET`, `PUT`, dan `DELETE` idempotent. `POST` tidak, jadi lindungi dengan Idempotency-Key yang disimpan dalam transaksi yang sama.
4. Status code adalah bagian kontrak: 4xx untuk kesalahan klien, 5xx untuk kesalahan server, dan hanya 5xx dan 429 yang layak diulang.
5. Pagination kursor lebih cepat dan stabil daripada offset untuk data besar.
6. Menambah field opsional aman; perubahan lain yang merusak butuh versi baru.
7. Setiap endpoint yang menerima ID harus memeriksa hak akses atas objek itu.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Mana yang idempotent?
   a) `POST /pesanan` · b) `DELETE /pesanan/42` · c) `POST /pembayaran` · d) `POST /email/kirim`
2. Klien mengirim `POST /pembayaran` dan mendapat timeout. Apa yang **pasti** diketahui klien?
   a) Pembayaran gagal · b) Pembayaran berhasil · c) Tidak ada yang pasti · d) Server mati
3. Pengguna mengirim formulir dengan total `-5000`. Status code paling tepat?
   a) 200 · b) 404 · c) 422 · d) 500
4. Tabel pesanan berisi 50 juta baris. Klien ingin halaman ke-10.000. Cara mana yang lebih cepat di database?
   a) `offset=200000` · b) kursor `setelah=<id terakhir>` · c) sama saja · d) ambil semua lalu potong di klien
5. Perubahan mana yang **tidak** merusak klien lama?
   a) Menghapus field `alamat` · b) Mengubah `total` dari angka menjadi string · c) Menambah field opsional `catatan` di response · d) Menjadikan `telepon` wajib di request

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Rancang endpoint REST (method, URL, status code sukses dan gagal) untuk fitur: melihat produk, menambah ulasan produk, mengubah ulasan sendiri, menghapus ulasan sendiri |
| ⭐⭐ Coding / Lab | Ubah `bayar.py` agar jeda sebelum percobaan ulang makin panjang (0,2 s, 0,4 s, 0,8 s) dengan sedikit acak. Ukur ulang. Apa yang berubah pada jumlah percobaan ulang dan lama total? |
| ⭐⭐⭐ Desain | Rancang API "transfer saldo antar-pengguna" untuk dompet digital. Tentukan endpoint, bentuk request, status code, cara menangani retry, dan apa yang terjadi jika dua transfer dari akun yang sama tiba bersamaan |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar alur Idempotency-Key: klien, server, database, jawaban yang hilang, dan percobaan ulang. Tulis dua aturan penyimpanannya di samping gambar.

**Debat A vs B:** *Pilihan A:* versi di URL (`/v1`, `/v2`). *Pilihan B:* versi berbasis tanggal di header, seperti GitHub. Untuk API publik yang dipakai ratusan mitra dengan aplikasi yang jarang diperbarui, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-c · 3-c · 4-b · 5-c.

**Latihan ⭐ (contoh):** `GET /v1/produk/{id}` (200, 404) · `POST /v1/produk/{id}/ulasan` (201, 422, 401) · `PATCH /v1/ulasan/{id}` (200, 403 kalau bukan pemilik, 404) · `DELETE /v1/ulasan/{id}` (204, 403, 404).

**Latihan ⭐⭐⭐ (kerangka kunci):** `POST /v1/transfer` dengan `Idempotency-Key` wajib; body `{dari, ke, jumlah}`; 201 berhasil, 409 saldo tidak cukup atau transfer bersamaan bentrok, 422 jumlah tidak valid, 403 bukan pemilik akun asal. Kunci dan transfer disimpan dalam satu transaksi; saldo dikunci per akun (dibahas di I04). Endpoint `GET /v1/transfer/{id}` agar klien bisa memeriksa status.

**Debat A vs B (analisis ringkas):** versi URL (A) paling mudah dipahami mitra dan terlihat di log. Versi tanggal di header (B) membuat perubahan lebih kecil dan sering lebih mudah dikelola, dan default bisa ditetapkan untuk klien yang tidak mengirim header. Untuk mitra yang jarang memperbarui aplikasi, yang paling penting adalah masa dukungan versi lama yang panjang dan tertulis, apa pun skemanya. Jawaban yang menyebut masa dukungan dan cara mengumumkan penghentian versi bernilai lebih tinggi.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Method dan status code tepat | |
| Menangani retry dan timeout dengan benar | |
| Menyebut pemeriksaan hak akses | |
| Menyebut kompatibilitas atau versi | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Bagaimana mencegah pembayaran ganda saat klien retry? | Idempotency-Key per niat, disimpan bersama hasil dalam satu transaksi, jawaban sama untuk pengulangan, tolak isi berbeda, masa simpan | "Klien jangan retry" |
| 2 | Apa beda PUT dan PATCH? Mana yang idempotent? | PUT mengganti seluruh resource dan idempotent; PATCH mengubah sebagian dan tidak dijamin idempotent | Menganggap keduanya sama |
| 3 | Bagaimana merancang pagination untuk feed yang terus bertambah? | Kursor berdasarkan kolom unik yang terurut (id, waktu + id), batas limit, kursor berikut di response | Offset tanpa menyebut masalahnya |
| 4 | Bagaimana mengubah API tanpa merusak klien lama? | Perubahan aditif, field opsional, versi untuk perubahan merusak, masa dukungan, pengumuman penghentian | "Kita ubah saja lalu kabari klien" |
| 5 | Risiko keamanan apa yang paling sering di API? | BOLA/IDOR: periksa kepemilikan objek di setiap endpoint; validasi input; batas laju | Hanya menyebut "pakai HTTPS" |

**Pertanyaan lanjutan ("bagaimana kalau…"):** dua request dengan kunci sama tiba bersamaan di dua server? Tabel kunci tumbuh 100 juta baris per hari? Mitra besar menolak memperbarui aplikasinya selama tiga tahun?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**B05: Database Relasional & Indexing**), kita melihat ke dalam database yang menyimpan pesanan dan kunci idempotensi ini, dan mengapa transaksi serta index begitu penting. Konsep dari bab ini akan kembali di I07 (gRPC dan GraphQL), I08 (retry dengan jeda dan badai retry), I09 (status 429 dan rate limiting), dan I13 (autentikasi dan otorisasi).

- Bacaan primer: Brandur Leach, ["Implementing Stripe-like Idempotency Keys in Postgres"](https://brandur.org/idempotency-keys), dan halaman [OWASP API Security Project](https://owasp.org/projects/api-security-project) (daftar Top 10 2023).
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian "Representational state transfer (REST)" dan perbandingan RPC vs REST
  → *system-design* (karanpratapsingh): bab REST, GraphQL, dan gRPC
  → *system-design-101* (ByteByteGo): kategori "API and web development" (desain API, idempotency, status code)
  Sumber-sumber ini banyak membahas bentuk API. Bab ini menekankan apa yang terjadi saat jaringan gagal di tengah request, dan membuktikannya lewat lab. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (nomor resi paket). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Stripe 2017, GitHub 2022). (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Kotak Keamanan: OWASP API Top 10 (BL-09).
- [x] Lab dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
