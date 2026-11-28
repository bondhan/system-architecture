# A08 — Multi-Region, Disaster Recovery & Geo-Distribution

> **Level:** Advanced · **Estimasi:** ±6 jam · **Prasyarat:** [B09](../../01-basic/09-scalability-vertical-horizontal/README.md) (availability), [I01](../../02-intermediate/01-replikasi-database/README.md), [I04](../../02-intermediate/04-konsistensi-cap-pacelc/README.md), [A01](../01-kekeliruan-sistem-terdistribusi/README.md), [A03](../03-konsensus-raft/README.md)
> **Status:** 🟠 DRAF. Lab sudah dijalankan penulis di container Linux (Docker 29.9) pada 28-11-2026, tetapi belum diuji di mesin bersih 8 GB dan belum melewati pilot pembaca (BL-21).

**Checklist progres** (centang saat selesai):
- [ ] Tebak dulu
- [ ] Baca teori (RPO/RTO, strategi DR, availability math)
- [ ] Lab: latency lintas region
- [ ] Lab: region hilang, failover, RPO & RTO
- [ ] Kuis cepat
- [ ] Latihan
- [ ] Flashcard diimpor

---

## 1. 🎯 Tujuan Belajar

Semua bab sebelumnya bisa berjalan di satu data center. Bab ini bertanya: bagaimana kalau **seluruh region** hilang, karena listrik, jaringan, bencana alam, atau kesalahan konfigurasi? Dan bagaimana melayani pengguna di Jakarta dan Singapura dengan cepat tanpa data saling bertentangan?

Setelah bab ini, kita bisa:
1. **Mendefinisikan** RPO dan RTO dan menurunkannya dari kebutuhan bisnis.
2. **Membandingkan** empat strategi DR: backup & restore, pilot light, warm standby, multi-site active/active.
3. **Menghitung** availability gabungan untuk komponen seri dan paralel, serta failover active-passive (BL-31).
4. **Mengukur** harga replikasi sinkron vs asinkron lintas region: latency vs kehilangan data.
5. **Merancang** penempatan data dan lalu lintas multi-region, termasuk data residency dan pencegahan split-brain setelah failover.

## 2. 🤔 Pemanasan: Tebak Dulu

Primary database di Jakarta (jkt), standby di Singapura (sgp). Jarak keduanya disimulasikan 40 ms setiap arah (RTT ±80 ms). Sebuah aplikasi di jkt menulis secepat mungkin, satu per satu.

1. Dengan replikasi **asinkron**, berapa lama satu tulisan dari jkt? Dari aplikasi di sgp ke primary jkt?
2. Region jkt tiba-tiba hilang saat aplikasi sedang menulis ±2.000 tulisan/detik. Berapa tulisan yang sudah dikonfirmasi ke klien tetapi tidak ada di sgp?
3. Dengan replikasi **sinkron**, berapa yang hilang? Berapa lama satu tulisan sekarang?
4. Setelah sgp dipromosikan dan jkt "kembali", apa yang dipercaya jkt tentang dirinya?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **±0,5 ms dari jkt; ±82 ms dari sgp.** Setiap tulisan dari sgp menempuh satu RTT lintas region.
2. **±75 tulisan** (lab: 73, 79, 85 dalam tiga percobaan), setara ±37–44 ms data terakhir: kira-kira setengah RTT, waktu yang dibutuhkan WAL untuk menyeberang.
3. **0 hilang.** Harganya: setiap tulisan dari jkt naik menjadi **±83 ms** karena menunggu sgp mengonfirmasi, dan penulis berurutan hanya sempat menulis 36 tulisan dalam 3 detik (dibanding ±6.000 secara asinkron).
4. **Masih primary.** jkt tidak tahu dirinya sudah digantikan, dan pada mode asinkron ia memegang 73–85 tulisan yang tidak ada di sgp. Kalau ada klien yang masih bisa menjangkaunya, terjadilah split-brain (A01). Inilah yang terjadi pada GitHub 2018.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Gudang Cadangan di Kota Lain

Toko Bu Sari menyimpan semua stok di satu gudang. Kalau gudang kebakaran, tokonya tutup. Ia bisa:
- Mencatat stok setiap malam dan menyimpan salinannya di rumah adik (backup).
- Menyewa gudang kecil kosong di kota lain yang siap diisi kalau perlu (pilot light).
- Menjalankan gudang kedua yang lebih kecil, sudah terisi dan bisa melayani sedikit pesanan (warm standby).
- Menjalankan dua gudang penuh yang sama-sama melayani pesanan (active/active).

Setiap pilihan berbeda dalam dua hal: **berapa banyak data yang boleh hilang** dan **berapa lama toko boleh tutup**, dan semakin kecil keduanya, semakin mahal.

### 3.2 RPO dan RTO

Definisi dari whitepaper AWS *Disaster Recovery of Workloads on AWS*:
- **RTO (Recovery Time Objective):** penundaan maksimum yang bisa diterima antara terputusnya layanan dan pulihnya layanan.
- **RPO (Recovery Point Objective):** jumlah waktu maksimum yang bisa diterima sejak titik pemulihan data terakhir. Dengan kata lain, berapa menit data terakhir yang boleh hilang.

Keduanya ditetapkan oleh organisasi, bukan oleh tim teknis sendiri. Pertanyaan untuk pemilik bisnis: "Kalau Jakarta hilang, berapa lama toko boleh tutup, dan berapa menit pesanan terakhir yang boleh hilang?"

```mermaid
flowchart LR
    B[Backup / replika<br/>terakhir] -- "RPO: data yang hilang" --> X((Bencana))
    X -- "RTO: layanan mati" --> P[Layanan<br/>pulih]
```

### 3.3 Empat Strategi DR

| Strategi | Region cadangan | RPO | RTO | Biaya |
|---|---|---|---|---|
| **Backup & restore** | Hanya salinan data (snapshot, backup di object storage) | Jam (jarak antar-backup); bisa mendekati nol dengan replikasi data berkelanjutan | Jam: infrastruktur dibangun ulang dulu | Paling murah |
| **Pilot light** | Data direplikasi terus; server aplikasi mati atau minimal | Detik–menit | Puluhan menit: nyalakan dan perbesar server | Rendah |
| **Warm standby** | Seluruh sistem berjalan dengan kapasitas kecil | Detik | Menit: perbesar kapasitas, alihkan lalu lintas | Sedang |
| **Multi-site active/active** | Semua region melayani penuh | Mendekati nol (bergantung pada replikasi) | Mendekati nol untuk sebagian besar bencana | Paling mahal dan rumit |

Whitepaper AWS mencatat bahwa pilot light tidak bisa melayani request tanpa tindakan tambahan, sedangkan warm standby bisa langsung melayani lalu lintas dengan kapasitas terbatas, dan bahwa active/active adalah pendekatan DR yang paling rumit dan mahal. Untuk kerusakan data (misalnya bug yang menghapus tabel), titik pemulihan selalu sebelum kerusakan ditemukan: replikasi ikut menyalin kerusakannya, jadi backup tetap dibutuhkan di strategi apa pun.

### 3.4 Availability Math (BL-31)

| Availability | Downtime per tahun | Per bulan |
|---|---|---|
| 99% | ±3,65 hari | ±7,2 jam |
| 99,9% | ±8,8 jam | ±43 menit |
| 99,99% | ±53 menit | ±4,3 menit |
| 99,999% | ±5,3 menit | ±26 detik |

- **Seri** (request butuh A **dan** B): A_total = A₁ × A₂. Load balancer 99,99% × aplikasi 99,9% × database 99,95% ≈ 99,84%. Setiap komponen tambahan menurunkan total.
- **Paralel** (cukup salah satu): A_total = 1 − (1 − A₁)(1 − A₂). Dua region masing-masing 99,9% yang benar-benar independen ≈ 99,9999%. Kenyataannya jauh lebih rendah, karena kegagalan jarang independen (deploy yang sama, konfigurasi DNS yang sama, bug yang sama) dan failover sendiri bisa gagal.
- **Active-passive:** availability ≈ availability region aktif, ditambah peluang failover berhasil dikalikan availability region cadangan, dikurangi downtime selama RTO. Failover yang tidak pernah dilatih sering gagal tepat saat dibutuhkan.

### 3.5 Replikasi Lintas Region: Sinkron vs Asinkron

| | Asinkron | Sinkron |
|---|---|---|
| Commit menunggu | Hanya disk lokal | Standby di region lain menerima dan menyimpan ke disk |
| Latency tulis | Lokal (lab ±0,5 ms) | + RTT lintas region (lab ±83 ms) |
| RPO saat region hilang | Data yang sedang menyeberang (lab ±40 ms) | 0 |
| Kalau standby mati | Primary tetap menulis | Commit menunggu tanpa batas (dokumentasi PostgreSQL: commit bisa tidak pernah selesai), kecuali ada standby sinkron lain atau setelan diubah |

Dokumentasi PostgreSQL menyatakan bahwa menunggu konfirmasi standby menambah keyakinan bahwa perubahan tidak hilang, tetapi juga pasti menambah waktu respons, dengan waktu tunggu minimum sebesar RTT antara primary dan standby. Kompromi yang umum: standby sinkron di **zona lain dalam region yang sama** (RTT 1–2 ms, RPO 0 untuk kegagalan zona), ditambah standby asinkron di **region lain** (RPO detik untuk kegagalan region).

### 3.6 Pola Multi-Region

| Pola | Tulis | Baca | Cocok untuk |
|---|---|---|---|
| **Active-passive** | Hanya region primary | Lokal (bisa basi) atau primary | Kebanyakan aplikasi bisnis; sederhana |
| **Primary per pengguna (*homing*)** | Region "rumah" pengguna | Lokal | Pengguna jarang berpindah; data residency |
| **Active-active dengan konflik** | Di mana saja; konflik digabung (A02, A06) | Lokal | Keranjang, preferensi, data yang bisa digabung |
| **Konsensus global** | Mayoritas region (A03) | Lokal atau dengan lease | Data yang harus konsisten global; latency tulis tinggi |

**Lalu lintas:** DNS berbasis latency atau geolokasi, anycast, dan health check global mengarahkan pengguna ke region terdekat yang sehat. DNS punya TTL dan cache di klien, jadi pengalihan lewat DNS tidak instan.

**Data residency:** sebagian regulasi mewajibkan data tertentu (misalnya data pribadi atau keuangan warga negara) disimpan di wilayah tertentu. *[Perlu verifikasi: aturan berbeda per negara dan sektor, dan berubah; periksa regulasi yang berlaku dengan tim hukum.]* Ini membatasi strategi DR: region cadangan mungkin harus di negara yang sama.

### 3.7 Setelah Failover

- **Fencing region lama:** pastikan primary lama tidak bisa menerima tulisan lagi sebelum atau segera setelah promosi: cabut dari DNS dan load balancer, cabut kredensial, matikan instance, atau pakai term/fencing token (A01, A03). Di lab, jkt "kembali" masih menganggap dirinya primary.
- **Rekonsiliasi:** tulisan yang hanya ada di region lama (lab: 73–85) harus diperiksa: dibuang, digabung manual, atau diputar ulang. GitHub 2018 menghabiskan sebagian besar dari 24 jam gangguannya di sini.
- **Kembali (*failback*):** region lama harus dibangun ulang sebagai standby dari primary baru, bukan sekadar dinyalakan.
- **Latih:** jalankan *game day* berkala. Failover yang hanya ada di dokumen hampir pasti gagal.

### 3.8 Kapan Multi-Region Tidak Perlu

Sebagian besar sistem cukup dengan **multi-zona dalam satu region** (B09) ditambah backup lintas region. Multi-region menggandakan biaya, menambah kerumitan konsistensi, dan memperbanyak cara gagal. Layak kalau RTO/RPO bisnis memang menuntutnya, pengguna tersebar di benua berbeda, atau regulasi mengharuskannya.

## 4. 🏭 Contoh Penerapan Nyata

**AWS US-EAST-1, 7 Desember 2021.** Aktivitas otomatis untuk menambah kapasitas sebuah layanan AWS memicu perilaku tak terduga dari banyak klien di jaringan internal, sehingga lonjakan koneksi membebani perangkat jaringan antara jaringan internal dan jaringan utama AWS. Retry yang gagal mundur dengan benar membuat kemacetan bertahan. Kejadian dimulai pukul 7:30 PST; kemacetan membaik signifikan pukul 13:34 PST dan semua perangkat jaringan pulih pukul 14:22 PST, sementara beberapa layanan baru pulih penuh sore harinya. AWS menyatakan beban kerja pelanggan tidak terdampak langsung oleh masalah jaringan internal itu, tetapi layanan yang bergantung pada API dan kontrol di region itu terganggu. Pelajarannya untuk bab ini: satu region bisa terganggu berjam-jam, dan kegagalan sering berasal dari otomasi dan retry, bukan bencana alam (I08).
Sumber: ["Summary of the AWS Service Event in the Northern Virginia (US-EAST-1) Region"](https://aws.amazon.com/message/12721/), AWS, 10 Desember 2021.

**GitHub, 21 Oktober 2018** (dibahas di A01). Failover lintas pantai yang dipicu partisi 43 detik meninggalkan tulisan di Pantai Timur yang belum tereplikasi ke Pantai Barat. Perbaikannya antara lain mencegah promosi primary melintasi batas region. Sumber: ["October 21 post-incident analysis"](https://github.blog/news-insights/company-news/oct21-post-incident-analysis/), GitHub, 2018.

**Strategi DR.** Sumber definisi RPO/RTO dan empat strategi: [AWS: Disaster Recovery Options in the Cloud](https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-options-in-the-cloud.html) dan [Business Continuity Plan](https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/business-continuity-plan-bcp.html).

☁️ **Di cloud:** replika database lintas region (Aurora Global Database, Cloud SQL cross-region replica, Azure SQL geo-replication), database multi-region (Cloud Spanner, CockroachDB, Cosmos DB), routing global (Route 53 latency/failover routing, Cloud DNS + global load balancer, Azure Front Door), dan layanan DR terkelola (AWS Elastic Disaster Recovery, Azure Site Recovery). Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Mulai dari RPO/RTO per layanan**, bukan dari teknologi. Pembayaran mungkin RPO 0; katalog produk boleh RPO 1 jam.
- **Ukur lag replikasi lintas region** sebagai metrik dan beri alert; lag itu adalah RPO-mu saat ini.
- **Detektor kegagalan yang sabar.** Lab menunggu 2 detik gagal terus sebelum failover; di produksi biasanya puluhan detik sampai menit, agar gangguan sesaat tidak memicu failover lintas region (GitHub 2018).
- **Fencing sebelum promosi**, dan otomatiskan langkah-langkahnya dalam runbook yang diuji.
- **Backup tetap wajib**, terpisah dari replikasi, karena replikasi menyalin kesalahan dan penghapusan.
- **Latih failover dan failback secara berkala**, dan ukur RTO nyata, bukan RTO di dokumen.
- **Hati-hati dengan dependensi tersembunyi:** DNS, layanan identitas, registry image, atau API kontrol yang hanya ada di region yang mati.
- 🔐 **Kotak Keamanan:** region cadangan butuh kontrol keamanan yang sama: kunci enkripsi dan rahasia harus tersedia di sana (kunci KMS yang hanya ada di region mati membuat backup tidak bisa dibuka), log audit tetap berjalan, dan akses darurat (*break-glass*) terdokumentasi dan diaudit. Replikasi lintas region harus terenkripsi. Kata sandi di lab ada di `.env.example` dan hanya untuk mesin lokal; lab tidak menerbitkan port apa pun.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Replikasi = backup" | Replikasi menyalin `DROP TABLE` dalam milidetik; backup tetap perlu |
| "Asinkron lintas region tidak kehilangan data" | Lab: ±75 tulisan yang sudah dikonfirmasi hilang |
| "Sinkron lintas region gratis" | Setiap commit + RTT (lab ±83 ms); kalau standby mati, commit bisa menunggu tanpa batas |
| "Dua region 99,9% = 99,9999%" | Hanya kalau kegagalan independen dan failover selalu berhasil |
| "Setelah failover selesai" | Primary lama harus di-fence dan datanya direkonsiliasi |

## 7. 🛠️ Hands-on (Go + PostgreSQL + Toxiproxy + Docker)

**Skenario:** dua "region". `db-jkt` adalah primary; `db-sgp` adalah standby streaming dari jkt. Semua lalu lintas lintas region (replikasi dan aplikasi sgp → primary jkt) lewat Toxiproxy dengan latency 40 ms setiap arah. Aplikasi di jkt juga lewat Toxiproxy (tanpa latency) agar "region jkt hilang" bisa disimulasikan dengan memutus semua jalurnya sekaligus. Mode sinkron mengatur `synchronous_standby_names = 'sgp'` di primary.
**Prasyarat:** Docker Desktop. Go tidak perlu dipasang. Lab memakai kurang dari 600 MB RAM dan tidak menerbitkan port ke mesin.
**Struktur:** [lab/](lab/) berisi `cmd/alat/main.go` (pengukur latency, simulasi bencana, failover, audit RPO), `init-primary.sh` dan `replika-entrypoint.sh` (replikasi streaming, dari I01), `toxiproxy.json`, `Dockerfile`, dan `docker-compose.yml`.

### Langkah 1: Jalankan
Dari folder `lab/`:
```bash
docker compose up -d --wait
docker compose build alat
docker compose run --rm --no-deps alat smoke      # harus mencetak: smoke test LULUS
```

### Langkah 2: Prediksi (tulis dulu!)
Isi tabel di Langkah 3 dan 4 dengan tebakanmu.

### Langkah 3: Amati (latency)
```bash
docker compose run --rm --no-deps alat latensi asinkron
docker compose run --rm --no-deps alat latensi sinkron
```

| Operasi | Asinkron | Sinkron |
|---|---|---|
| Tulis dari jkt ke primary jkt | | |
| Tulis dari sgp ke primary jkt | | |
| Baca dari sgp ke primary jkt | | |
| Baca dari sgp ke standby sgp | | |

### Langkah 4: Amati (region hilang)
Failover mengubah standby menjadi primary secara permanen, jadi mulai bersih sebelum setiap percobaan:
```bash
docker compose down -v && docker compose up -d --wait
docker compose run --rm --no-deps alat bencana asinkron
docker compose down -v && docker compose up -d --wait
docker compose run --rm --no-deps alat bencana sinkron
```

| Mode | Tulisan dikonfirmasi sebelum bencana | RPO (tulisan hilang) | RTO | Tulisan yang hanya ada di jkt |
|---|---|---|---|---|
| Asinkron | | | | |
| Sinkron | | | | |

<details><summary>Hasil uji penulis (buka setelah mengisi tabelmu)</summary>

**Latency (median 50 operasi):**

| Operasi | Asinkron | Sinkron |
|---|---|---|
| Tulis dari jkt ke primary jkt | 0,5 ms | 82,8 ms |
| Tulis dari sgp ke primary jkt | 82,3 ms | 164,4 ms |
| Baca dari sgp ke primary jkt | 81,1 ms | 81,2 ms |
| Baca dari sgp ke standby sgp | 0,1 ms | 0,1 ms |

**Region hilang (tiga percobaan asinkron, dua sinkron):**

| Mode | Dikonfirmasi sebelum bencana | RPO | RTO | Hanya ada di jkt |
|---|---|---|---|---|
| Asinkron | 5.992 / 6.250 / 6.440 | 73 / 85 / 79 tulisan (±37–44 ms data) | ±2,12 s | sama dengan RPO |
| Sinkron | 36 / 36 | 0 | ±2,12 s | 0 |

Contoh keluaran asinkron:
```
t=3.0 s  REGION JKT HILANG (6440 tulisan sudah dikonfirmasi ke klien)
t=5.0 s  tulisan gagal terus selama 2 detik → promosikan sgp menjadi primary
t=5.1 s  tulisan pertama berhasil di sgp: RTO ±2121 ms
RPO: 79 tulisan yang sudah dikonfirmasi ke klien tidak ada di sgp (nomor 6362–6440, ±37 ms data pada laju 2147 tulisan/detik)
jkt kembali terlihat: masih menganggap dirinya primary = true; memegang 79 tulisan yang tidak ada di sgp
```

Pengamatan:
- RTO hampir seluruhnya waktu deteksi (2 detik) yang dipilih penulis; promosi PostgreSQL sendiri ±100 ms. Di produksi, deteksi yang sabar, DNS, dan pemanasan aplikasi membuat RTO jauh lebih lama.
- RPO asinkron ≈ data yang sedang menyeberang: ±40 ms, kira-kira setengah RTT.
- Mode sinkron menurunkan throughput penulis berurutan dari ±2.000 menjadi ±12 tulisan/detik. Banyak penulis paralel memulihkan throughput, tetapi latency setiap tulisan tetap ±RTT.
- Penulis menemukan versi pertama alat ini mengukur RTO ±115 ms karena proxy yang dimatikan langsung menolak koneksi, sehingga "3 kegagalan berturut-turut" terjadi seketika. Itu contoh baik mengapa detektor berbasis jumlah kegagalan saja berbahaya.

</details>

### Langkah 5: 🔥 Rusakkan Sistemnya
Setelah mengubah kode, jalankan `docker compose build alat` lagi.
1. **Standby sinkron mati.** Dengan mode sinkron, matikan standby: `docker compose stop db-sgp`, lalu coba tulis lewat `alat latensi sinkron`. Apa yang terjadi, dan setelan apa yang mengubahnya?
2. **Detektor tidak sabar.** Ubah syarat failover menjadi 200 ms dan tambahkan gangguan singkat: matikan proxy `app_jkt` selama 500 ms lalu nyalakan lagi (lewat API Toxiproxy dari dalam alat). Apakah terjadi failover yang tidak perlu? Apa akibatnya bagi tulisan setelah jkt kembali?
3. **Tanpa fencing.** Setelah `bencana asinkron`, tulis satu baris lagi ke jkt (lewat `app_jkt`) dan satu ke sgp. Sekarang ada dua primary dengan data berbeda. Bagaimana kamu mendeteksi dan mencegahnya?

### Langkah 6: Refleksi
- Untuk pembayaran dan untuk katalog produk, mode replikasi lintas region apa yang kamu pilih, dan apa RPO/RTO-nya?
- Mengapa RTO di lab tidak bisa dipakai sebagai RTO produksi?
- Apa saja yang harus terjadi agar jkt boleh dipakai lagi?

### Langkah 7: Bersihkan
```bash
docker compose down -v
```

**Tantangan ekstra:** tambahkan standby kedua `db-jkt2` di "zona lain" Jakarta (latency 1 ms) sebagai standby sinkron, dan jadikan sgp asinkron. Ukur latency tulis dan RPO untuk dua bencana: zona jkt mati (promosikan jkt2) dan seluruh region jkt mati (promosikan sgp).

## 8. 🧠 Cara Mengingat

- **Analogi:** gudang cadangan di kota lain: salinan catatan, gudang kosong siap pakai, gudang kecil yang sudah jalan, atau dua gudang penuh.
- **Mnemonik:** **PoTi** → RP**O** = data yang **Po**tong (hilang), RT**O** = **Ti**dur (layanan mati).
- **Gambar mental:** garis waktu RPO/RTO di 3.2 dan tabel strategi di 3.3.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Definisi RTO? | Penundaan maksimum yang bisa diterima dari terputusnya sampai pulihnya layanan |
| Definisi RPO? | Waktu maksimum yang bisa diterima sejak titik pemulihan data terakhir (data yang boleh hilang) |
| Empat strategi DR? | Backup & restore, pilot light, warm standby, multi-site active/active |
| Availability seri? | Dikalikan: A₁ × A₂ |
| Availability paralel? | 1 − (1 − A₁)(1 − A₂), kalau independen |
| Harga replikasi sinkron lintas region? | Setiap commit + RTT; commit tertahan kalau standby mati |
| Apa yang wajib setelah failover? | Fencing primary lama, rekonsiliasi data, failback sebagai standby |

## 9. ✅ Key Takeaways

1. RPO dan RTO adalah keputusan bisnis; pilih strategi DR dari keduanya, bukan sebaliknya.
2. Replikasi asinkron lintas region kehilangan data yang sedang menyeberang; sinkron menambah RTT ke setiap commit.
3. Availability paralel hanya setinggi rumusnya kalau kegagalan independen dan failover benar-benar dilatih.
4. Failover bukan akhir: primary lama harus di-fence dan datanya direkonsiliasi.
5. Kebanyakan sistem cukup multi-zona + backup lintas region; multi-region dipakai karena kebutuhan nyata.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Bisnis menerima toko tutup maksimal 1 jam dan kehilangan pesanan maksimal 5 menit. Ini berarti…
   a) RPO 1 jam, RTO 5 menit · b) RTO 1 jam, RPO 5 menit · c) SLA 99,9% · d) Tidak ada hubungannya
2. Load balancer 99,99%, aplikasi 99,9%, database 99,9%, semua seri. Availability total kira-kira…
   a) 99,99% · b) 99,9% · c) 99,79% · d) 99,999%
3. Strategi dengan region cadangan yang menjalankan seluruh sistem dalam kapasitas kecil?
   a) Backup & restore · b) Pilot light · c) Warm standby · d) Active/active
4. Replikasi sinkron Jakarta–Tokyo (RTT 70 ms). Dampak paling langsung?
   a) RPO naik · b) Setiap commit bertambah ±70 ms · c) Baca lebih lambat · d) Tidak ada
5. Setelah failover ke region cadangan, langkah yang paling penting sebelum region lama dipakai lagi?
   a) Menyalakannya kembali · b) Fencing dan membangunnya ulang sebagai standby dari primary baru · c) Menghapus backup · d) Mengubah DNS TTL

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Untuk toko Bu Sari, tetapkan RPO/RTO untuk pembayaran, katalog, keranjang, dan riwayat chat, lalu pilih strategi DR dan mode replikasi masing-masing |
| ⭐⭐ Coding / Lab | Kerjakan "Rusakkan Sistemnya" nomor 1 dan 2, lalu tantangan ekstra |
| ⭐⭐⭐ Desain | Rancang layanan e-wallet untuk pengguna di Indonesia dan Singapura dengan aturan bahwa data pengguna Indonesia harus berada di Indonesia. Tentukan penempatan data, homing pengguna, strategi DR per negara, dan apa yang terjadi saat region Jakarta hilang |

**Debat A vs B:** *Pilihan A:* warm standby di region lain dengan replikasi asinkron (RPO detik, RTO 15 menit). *Pilihan B:* active/active di dua region dengan database multi-region berbasis konsensus. Untuk toko online dengan omzet Rp2 miliar per hari, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-c (0,9999 × 0,999 × 0,999 ≈ 0,9979) · 3-c · 4-b · 5-b.

**Debat A vs B (analisis ringkas):** Omzet Rp2 miliar/hari ≈ Rp83 juta/jam. Region yang hilang beberapa kali dalam beberapa tahun dengan RTO 15 menit berarti kerugian puluhan juta per kejadian, ditambah beberapa detik pesanan yang harus direkonsiliasi. B menghilangkan sebagian besar itu, tetapi biayanya: infrastruktur ganda, latency tulis lintas region di setiap transaksi, tim yang paham database terdistribusi, dan cara gagal baru. Bandingkan kerugian yang dihindari dengan biaya tahunan B; untuk banyak toko di skala ini, A yang dilatih rutin lebih masuk akal, dengan data pembayaran di standby sinkron antar-zona.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| RPO/RTO diturunkan dari kebutuhan bisnis | |
| Strategi DR dipilih dengan alasan biaya | |
| Availability math benar dan realistis | |
| Tradeoff sinkron/asinkron dengan angka | |
| Fencing dan rekonsiliasi setelah failover | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Bagaimana sistemmu bertahan kalau satu region mati? | RPO/RTO, strategi DR, replikasi, routing, fencing, latihan | "Cloud sudah menanganinya" |
| 2 | Sinkron atau asinkron lintas region? | Latency vs RPO, angka RTT, standby sinkron intra-region | Tidak menyebut latency |
| 3 | Hitung availability sistem ini | Seri dikalikan, paralel dengan asumsi independen, kritik asumsinya | Menjumlahkan persentase |
| 4 | Active-active atau active-passive? | Konflik data, biaya, kebutuhan latency pengguna, kerumitan | Selalu active-active |

**Pertanyaan lanjutan ("bagaimana kalau…"):** DNS failover terlambat karena TTL? Region cadangan kekurangan kapasitas saat semua pelanggan cloud pindah bersamaan? Kunci enkripsi hanya ada di region yang mati?

## 12. 🔗 Lanjut Belajar

Bab berikutnya, **A09: Performa di Skala Besar: Tail Latency & Capacity Planning**, melihat masalah yang lebih halus dari region yang hilang: 1% request yang lambat dan bagaimana ia merambat di sistem besar.

- Bacaan primer: [AWS: Disaster Recovery of Workloads on AWS](https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-options-in-the-cloud.html); [PostgreSQL 16: Synchronous Replication](https://www.postgresql.org/docs/16/warm-standby.html#SYNCHRONOUS-REPLICATION); [AWS US-EAST-1 event summary](https://aws.amazon.com/message/12721/) (2021).
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): bagian availability in numbers, fail-over (active-passive, active-active), dan replication
  → *system-design* (karanpratapsingh): bagian "Availability", "Disaster Recovery" *[perlu verifikasi judul bagian]*, dan "Geohashing"
  → *system-design-101* (ByteByteGo): panduan tentang DR dan multi-region *[perlu verifikasi]*
  donnemartin punya tabel "availability in numbers" yang mirip 3.4; bab ini menambahkan pengukuran RPO/RTO yang bisa diulang. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (gudang cadangan di kota lain). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (AWS 2021, GitHub 2018, whitepaper AWS, dokumentasi PostgreSQL 16). (BL-06)
- [x] Availability math seri/paralel dan active-passive. (BL-31)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Kotak Keamanan: kunci dan rahasia di region cadangan, break-glass. (BL-09)
- [x] Lab Go (BL-01) dijalankan penulis di container Linux; hasil dicantumkan.
- [ ] Lab diuji di mesin bersih 8 GB, termasuk Docker Desktop Windows/Mac. (BL-04)
- [ ] Pilot dengan pembaca. (BL-21)
