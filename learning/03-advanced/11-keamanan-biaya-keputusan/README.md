# A11 — Arsitektur Keamanan, Biaya & Keputusan

> **Level:** Advanced · **Estimasi:** ±6 jam · **Prasyarat:** [B04](../../01-basic/04-desain-api-rest/README.md) (OWASP), [I06](../../02-intermediate/06-microservices-vs-modular-monolith/README.md), [I13](../../02-intermediate/13-auth-realtime-capstone/README.md), [A08](../08-multi-region-dr/README.md), [A10](../10-observability-sre/README.md)
> **Status:** 🟠 DRAF. Lab sudah dijalankan penulis di container Linux (Docker 29.9) pada 28-11-2026, tetapi belum diuji di mesin bersih 8 GB dan belum melewati pilot pembaca (BL-21).

**Checklist progres** (centang saat selesai):
- [ ] Tebak dulu
- [ ] Baca teori (zero trust, rahasia, multi-tenancy, FinOps, ADR)
- [ ] Lab: mTLS antar-service
- [ ] Lab: Row-Level Security
- [ ] Lab: perkiraan biaya tiga desain
- [ ] Tulis ADR sendiri
- [ ] Kuis cepat
- [ ] Flashcard diimpor

---

## 1. 🎯 Tujuan Belajar

Desain yang benar secara teknis masih bisa ditolak karena tidak aman, terlalu mahal, atau tidak ada yang ingat mengapa ia dipilih. Bab ini membahas tiga kebiasaan arsitek senior: **merancang keamanan sejak awal**, **menghitung biaya sebelum membangun**, dan **menulis keputusan** agar bisa ditinjau ulang.

Setelah bab ini, kita bisa:
1. **Menjelaskan** zero trust dan menerapkannya antar-service dengan mTLS dan otorisasi per identitas.
2. **Mengelola** rahasia dengan benar: tempat penyimpanan, rotasi, dan umur pendek.
3. **Merancang** isolasi multi-tenant dan memilih antara database per tenant, schema per tenant, atau tabel bersama dengan Row-Level Security.
4. **Memperkirakan** biaya bulanan sebuah desain dan biaya per unit bisnis, serta kepekaannya terhadap pertumbuhan.
5. **Menulis** Architecture Decision Record (ADR) yang membandingkan opsi dengan angka.

## 2. 🤔 Pemanasan: Tebak Dulu

1. Service `katalog` dan `pesanan` sama-sama di dalam jaringan internal dan punya sertifikat dari CA perusahaan. Bolehkah `katalog` memanggil `POST /bayar` di service pembayaran?
2. Penyerang membuat sertifikat bernama `pesanan` dari CA miliknya sendiri. Apa yang terjadi?
3. Aplikasi multi-tenant punya bug: kueri `SELECT ... WHERE id = $1` lupa `AND tenant = $2`. Pengguna toko Sari meminta pesanan nomor 3 milik toko Budi. Apa yang ia lihat tanpa dan dengan Row-Level Security?
4. Desain mana yang paling murah untuk 1 juta pesanan per bulan: monolith di 2 VM, 8 microservices di Kubernetes + Kafka, atau serverless? Bagaimana kalau beban 10×?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **Tidak** di desain zero trust. Berada di jaringan internal dan punya sertifikat sah hanya membuktikan **siapa** pemanggilnya; otorisasi per jalur tetap memutuskan. Di lab: `katalog → /bayar` dijawab `403`.
2. **Ditolak saat handshake TLS** (`unknown certificate authority`). Nama di sertifikat tidak berarti apa-apa kalau penerbitnya tidak dipercaya.
3. **Tanpa RLS: data toko Budi bocor**, dan `SELECT count(*)` mengembalikan 20 baris semua tenant. **Dengan RLS:** "tidak ditemukan" dan hanya 10 baris miliknya. Tetapi pemilik tabel yang superuser tetap melihat 20 baris, bahkan dengan `FORCE ROW LEVEL SECURITY`.
4. Dengan harga contoh di lab: **serverless ±$966, monolith ±$1.042, microservices ±$2.453** per bulan. Pada 10×: **monolith ±$5.875, serverless ±$9.658, microservices ±$13.692**. Serverless murah di beban kecil tetapi tumbuh linear dengan jumlah request.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Gedung Kantor dengan Satu Pintu

Dulu, kantor dijaga satpam di pintu depan; siapa pun yang sudah di dalam bebas ke mana saja. Kalau satu orang berhasil masuk (tamu palsu, laptop terinfeksi), seluruh gedung terbuka. Kantor modern memeriksa kartu di **setiap** pintu ruangan, dan kartu karyawan bagian gudang tidak membuka ruang keuangan. Itulah perbedaan keamanan perimeter dan zero trust.

### 3.2 Zero Trust

NIST SP 800-207 (Agustus 2020) menggambarkan zero trust sebagai memindahkan pertahanan dari perimeter jaringan yang statis ke pengguna, aset, dan sumber daya, tanpa kepercayaan implisit kepada aset atau akun pengguna hanya karena lokasi fisik atau jaringannya.

Prinsip praktisnya:
- **Setiap service punya identitas** yang bisa diverifikasi (sertifikat mTLS, token workload seperti SPIFFE), bukan alamat IP.
- **Setiap panggilan diautentikasi dan diotorisasi**, termasuk antar-service di jaringan internal (lab: daftar izin per jalur).
- **Hak minimum** (*least privilege*): `katalog` hanya boleh membaca status, bukan menagih.
- **Kredensial berumur pendek** dan dirotasi otomatis (lab: sertifikat 24 jam).
- **Asumsikan sudah dibobol** (*assume breach*): rancang agar satu service yang diretas tidak membuka semuanya, dan catat semua akses.

**mTLS (mutual TLS):** di TLS biasa, hanya server yang menunjukkan sertifikat. Di mTLS, klien juga, dan server memeriksa bahwa sertifikat klien diterbitkan CA yang dipercaya. Identitas pemanggil diambil dari sertifikat itu. Service mesh (Istio, Linkerd) mengotomatiskan penerbitan dan rotasi sertifikat ini. *[Medium confidence untuk rincian setiap mesh; periksa dokumentasinya.]*

### 3.3 Rahasia (Secrets)

| Praktik buruk | Praktik baik |
|---|---|
| Kata sandi di kode atau di repo | Penyimpan rahasia (Vault, AWS Secrets Manager, GCP Secret Manager, Azure Key Vault) |
| Satu kunci API dipakai bertahun-tahun | Rotasi terjadwal; kredensial dinamis berumur pendek |
| Rahasia di variabel lingkungan yang terlihat di `docker inspect` dan log crash | File yang di-mount dengan izin ketat, atau diambil saat runtime |
| Semua service memakai akun database yang sama | Akun per service dengan hak minimum (lab: peran `aplikasi` hanya `SELECT`) |
| Kunci enkripsi disimpan di samping data | Kunci di KMS/HSM, terpisah dari data, dengan akses yang diaudit |

Kurikulum ini selalu menaruh kata sandi lab di `.env.example` dan menandainya "hanya untuk lab lokal". Di produksi, pindai repo untuk rahasia yang bocor (secret scanning) dan cabut yang terlanjur ter-commit; menghapus commit tidak cukup karena salinannya mungkin sudah ada di mana-mana.

### 3.4 Multi-Tenancy

| Model | Isolasi | Biaya per tenant | Operasi | Cocok untuk |
|---|---|---|---|---|
| **Database per tenant** | Paling kuat | Paling mahal | Migrasi dan backup × jumlah tenant | Sedikit tenant besar, regulasi ketat |
| **Schema per tenant** | Sedang | Sedang | Migrasi per schema | Puluhan sampai ratusan tenant |
| **Tabel bersama + kolom `tenant`** | Bergantung pada kode (atau RLS) | Paling murah | Satu migrasi | Ribuan tenant kecil (SaaS umum) |

Di tabel bersama, satu bug kueri sudah cukup untuk membocorkan data antar-tenant (BOLA, B04). **Row-Level Security** di PostgreSQL menambahkan filter di database itu sendiri. Menurut dokumentasi PostgreSQL:
- Begitu RLS diaktifkan, semua akses normal harus diizinkan oleh kebijakan; tanpa kebijakan, berlaku *default-deny* (tidak ada baris terlihat).
- Pemilik tabel biasanya melewati RLS, kecuali tabel diatur `FORCE ROW LEVEL SECURITY`.
- **Superuser dan peran dengan atribut `BYPASSRLS` selalu melewati RLS.** Aplikasi tidak boleh tersambung sebagai superuser atau pemilik tabel.

Masalah lain multi-tenancy: **tetangga berisik** (satu tenant menghabiskan sumber daya; atasi dengan kuota dan rate limit per tenant, I09), kunci enkripsi per tenant, dan kemampuan menghapus semua data satu tenant.

### 3.5 Biaya dan FinOps

FinOps Foundation mendefinisikan FinOps sebagai kerangka operasional dan praktik budaya yang memaksimalkan nilai bisnis teknologi, memungkinkan keputusan berbasis data tepat waktu, dan menciptakan akuntabilitas finansial lewat kolaborasi tim engineering, keuangan, dan bisnis.

Cara memperkirakan biaya sebuah desain:
1. **Daftar komponen** dari diagram arsitektur.
2. **Satuan biaya** setiap komponen: per jam (VM, database, load balancer), per GB (penyimpanan, data keluar), per juta request (serverless, API gateway).
3. **Kalikan dengan estimasi beban** (B10).
4. **Hitung biaya per unit bisnis:** per 1.000 pesanan, per pengguna aktif. Ini angka yang dimengerti pemilik bisnis.
5. **Uji kepekaan:** bagaimana biaya berubah pada 10× beban, dan komponen mana yang mendominasi.

Biaya yang sering terlupa: data keluar (*egress*), lalu lintas antar-zona dan antar-region (A08), log dan trace (A10), backup, lingkungan staging, dan **waktu orang** untuk mengoperasikan sistem yang rumit.

### 3.6 Architecture Decision Record (ADR)

Michael Nygard mengusulkan ADR pada 2011: dokumen pendek per keputusan penting, disimpan bersama kode, dengan bagian:
- **Judul:** frasa kata benda pendek.
- **Konteks:** kekuatan yang berperan (teknis, politis, sosial, kondisi proyek).
- **Keputusan:** respons terhadap kekuatan itu, dalam kalimat aktif ("Kami akan…").
- **Status:** diusulkan, diterima, atau digantikan oleh ADR lain.
- **Konsekuensi:** keadaan setelah keputusan diterapkan, positif dan negatif.

ADR yang baik menyebut opsi yang ditolak dan alasannya, memakai angka (biaya, latency, SLO), dan menyatakan **kapan keputusan harus ditinjau ulang**. Contoh lengkap: [contoh-adr-0001-arsitektur-toko.md](contoh-adr-0001-arsitektur-toko.md).

### 3.7 Kapan Tidak Perlu

Aplikasi internal kecil dengan satu tim tidak butuh service mesh atau penyimpan rahasia berkluster; cukup layanan rahasia terkelola dan akun per aplikasi. ADR tidak perlu untuk setiap pilihan pustaka, hanya untuk keputusan yang mahal diubah: database, batas service, model tenancy, penyedia cloud.

## 4. 🏭 Contoh Penerapan Nyata

**NIST SP 800-207, Zero Trust Architecture (Agustus 2020).** Ditulis oleh Scott Rose, Oliver Borchert, Stu Mitchell, dan Sean Connelly. Abstraknya menggambarkan zero trust sebagai pergeseran pertahanan dari perimeter jaringan statis ke pengguna, aset, dan sumber daya, tanpa kepercayaan implisit berdasarkan lokasi fisik atau jaringan.
Sumber: [NIST SP 800-207](https://csrc.nist.gov/pubs/sp/800/207/final).

**PostgreSQL Row Security Policies.** Dokumentasi resmi menjelaskan default-deny, pengecualian pemilik tabel dengan `FORCE`, dan bahwa superuser serta peran `BYPASSRLS` selalu melewati RLS, persis yang terlihat di lab.
Sumber: [PostgreSQL 16: Row Security Policies](https://www.postgresql.org/docs/16/ddl-rowsecurity.html).

**ADR.** Michael Nygard, ["Documenting Architecture Decisions"](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions), Cognitect, 15 November 2011.

**FinOps.** [FinOps Foundation: What is FinOps?](https://www.finops.org/introduction/what-is-finops/)

☁️ **Di cloud:** identitas workload (IAM roles for service accounts, GKE Workload Identity, Azure Managed Identity), penyimpan rahasia (AWS Secrets Manager, GCP Secret Manager, Azure Key Vault), KMS, service mesh terkelola, dan alat biaya (AWS Cost Explorer dan Pricing Calculator, Google Cloud Pricing Calculator, Azure Pricing Calculator). Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Identitas, bukan IP.** Aturan firewall berbasis IP rusak saat pod pindah (I12) dan tidak membedakan service.
- **Otorisasi per jalur atau per aksi** di setiap service, dengan daftar izin yang bisa diaudit.
- **Sertifikat dan token berumur pendek**, dirotasi otomatis; kredensial yang tidak pernah kedaluwarsa adalah utang keamanan.
- **Aplikasi tersambung ke database dengan peran khusus** tanpa superuser, tanpa `BYPASSRLS`, dan bukan pemilik tabel.
- **Uji isolasi tenant secara otomatis:** tes yang mencoba membaca data tenant lain di setiap endpoint.
- **Tag setiap sumber daya cloud** dengan tim, layanan, dan lingkungan agar biaya bisa dilacak.
- **Hitung biaya per unit bisnis** dan pantau trennya; biaya total naik itu wajar kalau biaya per pesanan turun.
- **Simpan ADR di repo**, beri nomor, dan tautkan dari kode atau README layanan.
- 🔐 **Kotak Keamanan:** kunci privat sertifikat di lab ditulis dengan izin `0600` ke volume Docker yang hanya dipakai lab, dan service membaca volume itu secara read-only. Kata sandi peran `aplikasi` di `init.sql` dan kata sandi pemilik di `.env.example` hanya untuk lab lokal. Lab tidak menerbitkan port apa pun. Di produksi, CA internal dikelola oleh layanan PKI atau mesh, bukan skrip.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Di dalam VPC sudah aman" | Satu service yang diretas bisa memanggil semua service lain; zero trust memeriksa setiap panggilan |
| "Sertifikat sah berarti boleh" | Autentikasi ≠ otorisasi (lab: `katalog → /bayar` 403) |
| "RLS melindungi dari semua akun" | Superuser dan `BYPASSRLS` selalu melewati RLS, bahkan dengan `FORCE` (lab) |
| "Serverless selalu lebih murah" | Murah di beban kecil; tumbuh linear per request (lab: termahal kedua pada 10×) |
| "Microservices lebih murah karena bisa di-scale per service" | Biaya dasar (node, Kafka, banyak database, observability) tinggi; lab: ±2,4× monolith |
| "Keputusan sudah jelas, tidak perlu ditulis" | Dua tahun kemudian tidak ada yang ingat alasannya, dan keputusan diulang atau dibalik tanpa data |

## 7. 🛠️ Hands-on (Go + PostgreSQL + Docker)

**Skenario:** tiga bagian.
1. **mTLS:** service `pembayaran` hanya menerima koneksi mTLS dengan sertifikat dari CA internal, dan memeriksa daftar izin per jalur: `/bayar` hanya untuk `pesanan`, `/status` untuk `pesanan` dan `katalog`. `alat sertifikat` membuat CA internal, sertifikat server dan klien, serta sertifikat `pesanan` dari CA penyusup.
2. **RLS:** tabel `pesanan` berisi 20 baris untuk dua tenant. Aplikasi tersambung sebagai peran `aplikasi` (bukan pemilik) dan menjalankan kueri dengan bug: lupa filter tenant.
3. **Biaya:** perkiraan biaya bulanan tiga desain dengan harga **contoh** di `cmd/alat/harga-contoh.json`.

**Prasyarat:** Docker Desktop. Go tidak perlu dipasang. Lab memakai kurang dari 400 MB RAM dan tidak menerbitkan port ke mesin.
**Struktur:** [lab/](lab/) berisi `cmd/svc/main.go` (service pembayaran mTLS), `cmd/alat/main.go` (sertifikat, mtls, rls, biaya), `cmd/alat/harga-contoh.json`, `init.sql` (tabel, peran, kebijakan RLS), `Dockerfile`, dan `docker-compose.yml`.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --build --wait db
docker compose up -d pembayaran
docker compose build alat
docker compose run --rm --no-deps alat smoke      # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Isi kolom prediksi di tabel Langkah 3 sampai 5.

### Langkah 3: Amati (mTLS)
```bash
docker compose run --rm --no-deps alat mtls
```

| Pemanggil | Prediksi | Hasil |
|---|---|---|
| HTTP biasa | | |
| TLS tanpa sertifikat klien | | |
| `pesanan` dari CA penyusup | | |
| `katalog` → `/bayar` | | |
| `katalog` → `/status` | | |
| `pesanan` → `/bayar` | | |

### Langkah 4: Amati (RLS)
```bash
docker compose run --rm --no-deps alat rls
```

### Langkah 5: Amati (biaya)
```bash
docker compose run --rm --no-deps alat biaya
```
Ubah angka di `cmd/alat/harga-contoh.json` dengan harga dari kalkulator penyedia yang kamu pakai, lalu `docker compose build alat` dan jalankan lagi.

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

**mTLS:**
```
HTTP biasa tanpa TLS                         HTTP 400 Client sent an HTTP request to an HTTPS server.
TLS tanpa sertifikat klien                   DITOLAK saat koneksi: certificate required
sertifikat 'pesanan' dari CA penyusup        DITOLAK saat koneksi: unknown certificate authority
sertifikat sah 'katalog' → /bayar            HTTP 403 katalog tidak boleh memanggil /bayar
sertifikat sah 'katalog' → /status           HTTP 200 ok: katalog memanggil /status
sertifikat sah 'pesanan' → /bayar            HTTP 200 ok: pesanan memanggil /bayar
```

**RLS:**
```
tanpa RLS            sebagai toko-sari minta pesanan 3: BOCOR: "pesanan 3" milik toko-budi | SELECT count(*): 20 baris
dengan RLS           sebagai toko-sari minta pesanan 3: tidak ditemukan                    | SELECT count(*): 10 baris
dengan RLS           tenant tidak diatur → 0 baris (gagal tertutup)
dengan RLS           tersambung sebagai pemilik tabel (superuser=true) → 20 baris
dengan RLS + FORCE   pemilik superuser setelah FORCE ROW LEVEL SECURITY → 20 baris (superuser selalu melewati RLS)
```

**Biaya** (harga contoh; 1 juta pesanan/bulan, 300 juta request, egress 2 TB):

| Desain | 1× | per 1.000 pesanan | 10× | per 1.000 pesanan |
|---|---|---|---|---|
| A. Monolith modular | $1.042 | $1,04 | $5.875 | $0,59 |
| B. Microservices + Kubernetes + Kafka | $2.453 | $2,45 | $13.692 | $1,37 |
| C. Serverless + NoSQL | $966 | $0,97 | $9.658 | $0,97 |

Pengamatan:
- Versi pertama alat tidak benar-benar mengirim sertifikat penyusup: klien TLS Go hanya mengirim sertifikat yang penerbitnya ada di daftar CA yang diminta server, sehingga pesan galatnya "certificate required". Setelah klien dipaksa mengirimnya, server menolak dengan "unknown certificate authority". Uji keamanan harus memastikan serangan benar-benar terjadi.
- Penulis awalnya mengira `FORCE ROW LEVEL SECURITY` akan membatasi pemilik tabel. Ternyata pemilik di lab adalah superuser (`POSTGRES_USER` di image resmi), yang selalu melewati RLS. Pelajaran: periksa atribut peran yang dipakai aplikasimu.
- Di model biaya ini, komponen terbesar desain A dan B adalah database dan node; di C adalah API gateway dan waktu eksekusi fungsi, yang naik tepat 10× bersama request. Model ini menyederhanakan banyak hal (diskon pemakaian berkomitmen, tier gratis, ukuran instance yang sebenarnya); gunakan untuk membandingkan struktur biaya, bukan sebagai anggaran.

</details>

### Langkah 6: 🔥 Rusakkan Sistemnya
Setelah mengubah kode, jalankan `docker compose up -d --build pembayaran` dan `docker compose build alat` lagi.
1. **Kepercayaan berbasis jaringan.** Ubah `ClientAuth` menjadi `tls.NoClientCert` dan izinkan semua pemanggil. Siapa yang sekarang bisa memanggil `/bayar`?
2. **Aplikasi sebagai pemilik.** Di `rls`, ganti koneksi aplikasi dengan koneksi pemilik (`lab`). Apa yang terjadi pada isolasi tenant?
3. **Biaya tersembunyi.** Tambahkan lalu lintas antar-zona ke desain B (misalnya 20 TB/bulan antar-service × harga contoh $0,01/GB) dan log 1 TB/bulan. Seberapa besar perubahannya?

### Langkah 7: Tulis ADR
Baca [contoh-adr-0001-arsitektur-toko.md](contoh-adr-0001-arsitektur-toko.md), lalu tulis ADR 0002 untuk keputusan model multi-tenancy toko mitra (database per tenant vs schema per tenant vs tabel bersama + RLS), dengan angka biaya dan risiko dari bab ini.

### Langkah 8: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** tambahkan rotasi sertifikat: `alat sertifikat` menerbitkan sertifikat baru berumur 1 menit, dan service pembayaran memuat ulang sertifikatnya tanpa restart (`tls.Config.GetCertificate`). Uji bahwa sertifikat klien lama ditolak setelah kedaluwarsa.

## 8. 🧠 Cara Mengingat

- **Analogi:** gedung kantor yang memeriksa kartu di setiap pintu ruangan, bukan hanya di pintu depan.
- **Mnemonik:** **IRIT** → **I**dentitas per service, **R**ahasia berumur pendek, **I**solasi tenant di database, **T**ulis keputusan (ADR) dengan angka biaya.
- **Gambar mental:** tabel model multi-tenancy di 3.4 dan tabel biaya di hasil lab.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Inti zero trust? | Tidak ada kepercayaan implisit karena lokasi jaringan; setiap akses diautentikasi dan diotorisasi |
| Beda TLS dan mTLS? | mTLS: klien juga menunjukkan sertifikat dan diverifikasi |
| Siapa yang melewati RLS PostgreSQL? | Superuser dan BYPASSRLS selalu; pemilik tabel kecuali FORCE |
| Tiga model multi-tenancy? | Database per tenant, schema per tenant, tabel bersama + kolom tenant |
| Biaya yang sering terlupa? | Egress, lalu lintas antar-zona/region, log/trace, staging, waktu orang |
| Bagian ADR (Nygard)? | Judul, konteks, keputusan, status, konsekuensi |
| Metrik biaya untuk bisnis? | Biaya per unit bisnis (per 1.000 pesanan, per pengguna aktif) |

## 9. ✅ Key Takeaways

1. Zero trust: identitas per service, otorisasi per aksi, kredensial berumur pendek, dan asumsi bahwa sebagian sistem sudah dibobol.
2. Rahasia disimpan di penyimpan rahasia, dirotasi, dan tidak pernah di kode atau log.
3. Isolasi tenant sebaiknya ditegakkan di lapisan yang tidak bisa dilewati bug aplikasi, dengan peran database yang tepat.
4. Bandingkan desain dengan biaya per unit bisnis dan kepekaan terhadap pertumbuhan, bukan hanya total bulan ini.
5. Tulis ADR untuk keputusan yang mahal diubah, lengkap dengan opsi yang ditolak dan pemicu peninjauan ulang.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Sertifikat klien sah dari CA internal atas nama `laporan` memanggil `DELETE /pengguna`. Apa yang harus diputuskan server?
   a) Izinkan karena sertifikatnya sah · b) Periksa apakah `laporan` berhak atas aksi itu · c) Tolak semua DELETE · d) Cek alamat IP
2. Aplikasi multi-tenant dengan RLS tersambung ke PostgreSQL sebagai superuser. Akibatnya?
   a) RLS tetap berlaku · b) RLS dilewati; isolasi bergantung pada kode lagi · c) Kueri gagal · d) Lebih cepat dan tetap aman
3. Kunci API ter-commit ke repo publik lalu commit-nya dihapus. Langkah yang benar?
   a) Selesai · b) Cabut dan ganti kuncinya, lalu periksa log pemakaian · c) Ubah nama repo · d) Tunggu
4. Desain serverless murah di beban sekarang. Risiko biaya terbesarnya?
   a) Biaya tetap tinggi · b) Biaya tumbuh linear dengan request · c) Tidak ada · d) Butuh VM
5. Bagian ADR yang menjelaskan dampak positif dan negatif keputusan?
   a) Konteks · b) Status · c) Konsekuensi · d) Judul

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Gambar diagram service toko Bu Sari dan tulis tabel izin: service mana boleh memanggil endpoint mana. Tandai panggilan yang hari ini terlalu longgar |
| ⭐⭐ Coding / Lab | Kerjakan "Rusakkan Sistemnya" nomor 2 dan 3, lalu tantangan ekstra (rotasi sertifikat) |
| ⭐⭐⭐ Desain | Tulis ADR 0002 (model multi-tenancy) untuk 2.000 toko mitra, 20 di antaranya besar (40% data), dengan kebutuhan ekspor dan penghapusan data per tenant. Sertakan biaya per tenant, risiko tetangga berisik, dan pemicu peninjauan ulang |

**Debat A vs B:** *Pilihan A:* service mesh (mTLS otomatis untuk semua service). *Pilihan B:* mTLS manual hanya untuk service pembayaran dan identitas, sisanya token antar-service. Untuk 12 service dan tim 8 orang, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-b · 3-b · 4-b · 5-c.

**Debat A vs B (analisis ringkas):** Service mesh memberi mTLS, rotasi sertifikat, dan kebijakan izin yang seragam tanpa mengubah kode, tetapi menambah komponen yang harus dipahami, diupgrade, dan di-debug, serta overhead latency dan memori per pod. B lebih sederhana tetapi tidak seragam: service yang terlupa menjadi celah. Untuk 12 service di Kubernetes dengan tim 8 orang, mesh terkelola dari penyedia cloud sering menjadi kompromi; tanpa Kubernetes atau tanpa orang yang bisa mengoperasikan mesh, B dengan pustaka bersama lebih realistis.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Zero trust: identitas dan otorisasi per panggilan | |
| Rahasia dikelola dengan benar | |
| Model multi-tenancy dipilih dengan alasan | |
| Biaya per unit bisnis dan kepekaan | |
| ADR lengkap dengan opsi ditolak dan pemicu tinjauan | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Bagaimana mengamankan komunikasi antar-service? | Identitas workload, mTLS, otorisasi per aksi, rotasi, audit | "Semuanya di VPC" |
| 2 | Bagaimana mengisolasi data tenant? | Pilih model; RLS atau filter terpusat; peran DB; tes isolasi | "Developer harus ingat filter" |
| 3 | Berapa biaya desainmu per bulan? | Komponen × satuan × beban; per unit bisnis; kepekaan 10× | Tidak bisa memperkirakan |
| 4 | Bagaimana kamu mendokumentasikan keputusan arsitektur? | ADR: konteks, opsi, keputusan, konsekuensi, pemicu tinjauan | "Di kepala tim" |

**Pertanyaan lanjutan ("bagaimana kalau…"):** satu tenant menghabiskan 60% CPU database? Auditor meminta bukti siapa mengakses data pelanggan? Tagihan cloud naik 3× bulan ini tanpa penjelasan?

## 12. 🔗 Lanjut Belajar

Bab terakhir, **A12: Capstone Studi Kasus Skala Besar**, menggabungkan seluruh Level 3: merancang sistem besar end-to-end, mempertahankan tradeoff dengan angka, dan menulis ADR untuk keputusan utamanya.

- Bacaan primer: [NIST SP 800-207](https://csrc.nist.gov/pubs/sp/800/207/final); [PostgreSQL 16: Row Security Policies](https://www.postgresql.org/docs/16/ddl-rowsecurity.html); [Documenting Architecture Decisions](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions) (2011); [What is FinOps?](https://www.finops.org/introduction/what-is-finops/).
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian security singkat dan tautan ke panduan keamanan
  → *system-design* (karanpratapsingh): bagian "OAuth 2.0 and OpenID Connect", "SSL, TLS, mTLS", dan "Single Sign-On" *[perlu verifikasi judul bagian mTLS]*
  → *system-design-101* (ByteByteGo): panduan tentang keamanan API, HTTPS, dan biaya cloud *[perlu verifikasi]*
  Bab ini menambahkan uji mTLS dan RLS yang bisa diulang serta model biaya tiga desain. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (kartu di setiap pintu ruangan). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (NIST 2020, dokumentasi PostgreSQL 16, Nygard 2011, FinOps Foundation). (BL-06)
- [x] Zero trust & multi-tenancy sesuai PLAN (BL-09).
- [x] Contoh ADR lengkap.
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Kotak Keamanan: kunci privat lab, kata sandi lab. (BL-09)
- [x] Lab Go (BL-01) dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
