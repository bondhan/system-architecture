# Rencana Belajar System Design: Basic → Intermediate → Advanced

> Tujuan proyek: memahami system design **secara mendalam, satu topik pada satu waktu**.
> Bahasa: Bahasa Indonesia (istilah teknis tetap dalam bahasa Inggris, dijelaskan saat pertama muncul).
> Target pembaca: lulusan SMA/SMK yang sudah bekerja di IT ±3 tahun, atau lulusan S1 (tidak harus jurusan IT).
> Hal yang perlu dipikirkan lebih dalam / belum pasti → lihat [BACKLOG.md](BACKLOG.md).
> Rencana platform belajar mandiri (daftar, login, lab VM sementara) ada terpisah di [platform/](../platform/README.md).

---

## 1. Prinsip Pembelajaran

1. **Satu pelajaran = satu konsep inti.** Tidak boleh menumpuk 3 topik besar dalam satu bab.
2. **Masalah dulu, solusi kemudian.** Setiap bab dimulai dari "apa yang rusak kalau konsep ini tidak ada?".
3. **Analogi sebelum istilah.** Contoh: cache = catatan kecil di meja, bukan arsip di gudang.
4. **Tradeoff eksplisit.** Tidak ada "solusi terbaik", hanya "cocok untuk kondisi X, mahal di Y".
5. **Tangan kotor.** Setiap bab punya lab Go atau Python + Docker yang bisa dijalankan dalam ≤ 30 menit.
6. **Ukur, jangan percaya.** Lab sebisa mungkin menghasilkan angka (latency, throughput, jumlah error) agar teori terbukti.
7. **Bertahap & berulang.** Konsep lama muncul lagi di bab baru (spaced repetition).

## 2. Asumsi Pengetahuan Awal

| Perlu sudah tahu | Tidak perlu (akan diajarkan) |
|---|---|
| Dasar pemrograman (variabel, fungsi, loop) | Konsep jaringan mendalam |
| Pernah pakai database / SQL sederhana | Sharding, replikasi, konsensus |
| Pernah pakai terminal & Git | Docker (diajarkan dari nol di Basic) |
| Pernah memanggil / membuat API sederhana | Message queue, microservices |

## 3. Struktur Repositori

```
system-architecture/
├── PLAN.md                 # dokumen ini
├── BACKLOG.md              # caveat & hal yang perlu dipikirkan
├── LESSON_TEMPLATE.md      # cetakan setiap bab
├── GLOSSARY.md             # kamus istilah (tumbuh seiring bab)
├── CHEATSHEET.md           # ringkasan angka & rumus penting
├── 01-basic/
│   ├── 01-cara-berpikir-system-design/
│   │   ├── README.md       # isi bab (mengikuti template)
│   │   ├── lab/            # kode Go/Python + Dockerfile + docker-compose.yml
│   │   └── img/            # diagram (Mermaid / gambar)
│   └── ...
├── 02-intermediate/
└── 03-advanced/
```

## 4. Anatomi Satu Pelajaran

Detail lengkap ada di [LESSON_TEMPLATE.md](LESSON_TEMPLATE.md). Ringkasnya:

| # | Bagian | Fungsi |
|---|---|---|
| 1 | 🎯 Tujuan Belajar | 3–5 hasil terukur ("setelah bab ini kamu bisa …") |
| 2 | 🤔 Pemanasan: Tebak Dulu | Pertanyaan pemantik sebelum membaca; jawaban dibuka di akhir |
| 3 | 📖 Teori | Masalah → konsep → cara kerja → diagram → tradeoff |
| 4 | 🏭 Contoh Penerapan Nyata | Bagaimana perusahaan/produk nyata memakainya |
| 5 | 💡 Tips & Trik | Praktik terbaik dan jalan pintas |
| 6 | ⚠️ Kesalahan Umum & Mitos | Jebakan yang sering terjadi |
| 7 | 🛠️ Hands-on (Go/Python + Docker) | Lab terpandu, ada "ekspektasi hasil" dan "eksperimen rusak" |
| 8 | 🧠 Cara Mengingat | Analogi, mnemonik, flashcard |
| 9 | ✅ Key Takeaways | 5–7 poin ringkas |
| 10 | 📝 Latihan | Konsep, coding, dan desain (berjenjang: ⭐ ⭐⭐ ⭐⭐⭐) |
| 11 | 🎤 Pertanyaan Wawancara | Beserta kerangka jawaban & red flag |
| 12 | 🔗 Lanjut Belajar | Bacaan, video, dan bab terkait |

**Elemen interaktif tambahan** (agar pembaca puas & terlibat):

- **Tebak Dulu → Buka Jawaban** (`<details>`): prediksi sebelum melihat hasil.
- **Eksperimen "Rusakkan Sistemnya"**: matikan container / tambah latency, amati dampak.
- **Kuis Cepat 5 soal** (pilihan ganda + alasan) di akhir bab.
- **Debat A vs B**: dua pilihan desain, pembaca memilih lalu membandingkan dengan analisis.
- **Checklist Progres** (`- [ ]`) di awal bab untuk dicentang.
- **Whiteboard Drill 10 menit**: gambar desain tanpa melihat catatan, lalu cocokkan dengan kunci.
- **Rubrik Penilaian Diri** untuk latihan desain.
- **Flashcard** (format tabel Q/A, siap diimpor ke Anki).
- **Diagram Mermaid** di setiap bab agar visual dan mudah diedit.
- **"Naik Level"**: tantangan opsional untuk yang ingin lebih dalam.
- **🔐 Kotak Keamanan** (BL-09): risiko keamanan yang relevan di bab itu (OWASP dasar di B04, rahasia/kredensial di lab, authN/authZ di I13, zero trust & multi-tenancy di A11).
- **☁️ Di cloud** (BL-10): satu baris pemetaan alat lab ke layanan cloud, merujuk [CLOUD_MAPPING.md](CLOUD_MAPPING.md).

## 5. Peta Besar Kurikulum

```mermaid
flowchart LR
    B[Level 1 · Basic<br/>Fondasi & building blocks] --> I[Level 2 · Intermediate<br/>Skala & keandalan]
    I --> A[Level 3 · Advanced<br/>Konsistensi, konsensus, skala global]
    B -.capstone.-> C1[URL Shortener]
    I -.capstone.-> C2[Chat / Notifikasi / News Feed]
    A -.capstone.-> C3[Payment / Distributed KV / Multi-region]
```

Estimasi tempo: **1 bab ≈ 1 minggu** (4–6 jam: baca 1,5 jam, lab 1,5 jam, latihan 1–2 jam, review 30 menit).
Total ±37 bab ≈ 9–10 bulan santai; bisa dipadatkan menjadi 4–5 bulan.

---

## 6. LEVEL 1 — BASIC (12 bab)

**Sasaran level:** mampu menjelaskan bagaimana satu request mengalir dari browser sampai database dan kembali, memahami building block utama, dan mendesain sistem sederhana (satu layanan + database + cache) dengan estimasi kapasitas kasar.

| Bab | Judul | Objective utama | Hands-on (Go/Python + Docker) | Studi kasus / contoh |
|---|---|---|---|---|
| B01 | Cara Berpikir System Design | Membedakan functional vs non-functional requirement; kerangka 4 langkah (requirement → estimasi → desain → tradeoff) | Setup lingkungan: Docker, Go/Python, repo lab; "hello service" dalam container | Warung → toko online: apa yang berubah saat pelanggan 100× lipat |
| B02 | Jaringan & Perjalanan Sebuah Request | Menjelaskan DNS, TCP, HTTP/HTTPS, TLS secara ringkas | Ukur waktu DNS/TCP/TLS/TTFB dengan `curl -w`; kecilkan jaringan dengan `tc` di container | Mengapa halaman lambat padahal server cepat |
| B03 | Client-Server, Stateless vs Stateful | Mengerti kenapa stateless memudahkan scaling | Server dengan session di memori vs di Redis; matikan 1 instance | Keranjang belanja hilang saat server restart |
| B04 | Desain API (REST) | Resource, verb, status code, idempotency, pagination, versioning | API CRUD Go/Python + OpenAPI; uji idempotency dengan retry | API pemesanan: kenapa pembayaran bisa terpotong dua kali |
| B05 | Database Relasional & Indexing | ACID, normalisasi, index B-tree, query plan | PostgreSQL di Docker; `EXPLAIN ANALYZE` sebelum/sesudah index pada 1 juta baris | Pencarian pelanggan dari 8 detik → 5 ms |
| B06 | Database NoSQL & Memilih Penyimpanan | Key-value, document, wide-column, graph; kapan memilih apa | Bandingkan PostgreSQL vs MongoDB vs Redis untuk satu skenario data | Profil pengguna vs sesi vs relasi pertemanan |
| B07 | Caching | Cache-aside, write-through, TTL, eviction (LRU), cache stampede | Redis cache-aside; ukur hit ratio & latency; simulasikan stampede | Cache halaman produk saat flash sale |
| B08 | Load Balancer & Reverse Proxy | Algoritma (round-robin, least-conn), health check, L4 vs L7 | Nginx/HAProxy + 3 instance; matikan 1 instance, amati failover | Satu server kewalahan → tiga server berbagi beban |
| B09 | Scalability: Vertical vs Horizontal | Bottleneck, stateless scaling, hukum Amdahl (versi sederhana); availability "nines", seri vs paralel (BL-31) | Load test (`hey`/`k6`/`locust`) sebelum & sesudah scale out | Antrean kasir: tambah kasir vs kasir lebih cepat |
| B10 | Estimasi Kapasitas (Back-of-the-envelope) | QPS, storage, bandwidth, "angka yang harus dihafal"; unique ID generation (BL-32) | Script kalkulator kapasitas (Go/Python) + validasi dengan load test mini | Estimasi untuk Twitter-mini dan WhatsApp-mini |
| B11 | Message Queue Dasar & Async Processing | Producer/consumer, decoupling, retry, dead-letter queue | RabbitMQ/Redis Streams: worker kirim email async; matikan worker, pesan tetap aman | Checkout cepat, email konfirmasi menyusul |
| B12 | Observability Dasar + **Capstone: URL Shortener** | Log, metric, health check; menyatukan semua building block | Prometheus + Grafana dasar; bangun URL shortener lengkap (API + DB + cache + LB) | Bitly-mini: desain, estimasi, implementasi, load test |

**Definisi selesai Level 1:** pembaca dapat menggambar desain URL shortener dari ingatan dalam 15 menit, menyebut 3 tradeoff, dan mengestimasi QPS/storage-nya.

---

## 7. LEVEL 2 — INTERMEDIATE (13 bab)

**Sasaran level:** mampu mendesain sistem yang tumbuh melewati satu mesin database/server, tahan gangguan sebagian, dan memilih tradeoff konsistensi vs ketersediaan secara sadar.

| Bab | Judul | Objective utama | Hands-on | Studi kasus / contoh |
|---|---|---|---|---|
| I01 | Replikasi Database | Leader-follower, replication lag, read-your-writes | PostgreSQL primary + replica di Docker; amati lag & failover manual | Laporan membaca dari replica, data "tertinggal" |
| I02 | Partitioning & Sharding | Range vs hash sharding, hot shard, resharding | Sharding sederhana di aplikasi (Go/Python) ke 3 container DB | Tabel pesanan 2 miliar baris |
| I03 | Consistent Hashing | Masalah `mod N`, virtual node | Implementasi hash ring + visualisasi distribusi key | Cache cluster bertambah node tanpa badai cache miss |
| I04 | Konsistensi, CAP & PACELC | Weak/eventual/strong consistency, ACID vs BASE, isolation level, anomali (BL-33) | Demo dirty/non-repeatable read & lost update di PostgreSQL | Stok barang & saldo: kapan boleh "agak telat" |
| I05 | Event-Driven & Message Broker (Kafka) | Topic, partition, consumer group, at-least/at-most/exactly-once; event sourcing & CQRS sebagai "Naik Level" (BL-34) | Kafka (KRaft) di Docker; consumer group & rebalancing; duplikasi pesan | Pipeline order → inventory → notifikasi |
| I06 | Microservices vs Modular Monolith | Service boundary, kapan TIDAK perlu microservices; API gateway, orkestrasi vs koreografi (BL-37) | Pecah monolith kecil jadi 2 service + API Gateway | Mengapa banyak startup kembali ke monolith |
| I07 | Komunikasi Antar-Service (REST, gRPC, Async) | Sync vs async, schema/contract, versioning | Layanan gRPC Go/Python + Protobuf; bandingkan ukuran & latency vs JSON | Order service memanggil payment service |
| I08 | Resilience: Timeout, Retry, Circuit Breaker, Backpressure | Cascading failure, retry storm, idempotency, bulkhead; pengantar distributed tracing (OpenTelemetry/Jaeger) sebagai "Naik Level" (BL-07) | Layanan yang sengaja lambat/gagal; terapkan circuit breaker; ukur dampak | Satu service lambat menjatuhkan semuanya |
| I09 | Rate Limiting & Proteksi API | Token bucket, leaky bucket, sliding window | Rate limiter terdistribusi dengan Redis (Lua) | Melindungi API publik dari scraper |
| I10 | CDN, Object Storage & Media Delivery | Edge caching, signed URL, invalidation; block/file/object storage & RAID singkat (BL-36) | SeaweedFS (S3-compatible; awalnya MinIO, lihat BL-56) + presigned URL + Nginx cache sebagai "CDN" | Upload & tayang foto/video produk |
| I11 | Search & Indexing | Inverted index, relevansi, trade-off indexing near-real-time | Elasticsearch/OpenSearch di Docker; bandingkan dengan `LIKE '%kata%'` | Pencarian produk marketplace |
| I12 | Orkestrasi Container & Kubernetes Dasar (BL-08) | Pod, Deployment, Service, health check (liveness/readiness), autoscaling (HPA), rolling update; kapan K8s berlebihan | Cluster lokal ringan (kind/minikube): deploy layanan dari I06, scale out, matikan pod, rolling update; profil hemat memori | Mengapa layanan "hidup lagi sendiri" setelah crash |
| I13 | Autentikasi/Otorisasi + Real-time + **Capstone** | Session vs JWT, OAuth2/OIDC; WebSocket vs SSE vs polling; capstone chat/notifikasi; "Naik Level": geohash & quadtree (BL-35) | Login JWT; chat WebSocket multi-instance dengan Redis pub/sub | Sistem notifikasi / chat 1:1 & grup |

> **Catatan:** Observability lanjutan (distributed tracing, SLI/SLO) disebar sebagai "Naik Level" di I05–I08 dan dibahas penuh di Level 3 (lihat backlog `BL-07`).

**Definisi selesai Level 2:** pembaca dapat mendesain chat/news feed/notifikasi untuk jutaan pengguna, menjelaskan kapan memilih konsistensi vs ketersediaan, dan menunjukkan bagaimana sistem bertahan saat satu komponen mati.

---

## 8. LEVEL 3 — ADVANCED (12 bab)

**Sasaran level:** memahami masalah fundamental sistem terdistribusi (waktu, konsensus, partial failure), mampu menalar korektness, dan mendesain sistem skala besar/multi-region dengan tradeoff biaya.

| Bab | Judul | Objective utama | Hands-on | Studi kasus / contoh |
|---|---|---|---|---|
| A01 | Delapan Kekeliruan Sistem Terdistribusi & Failure Model | Partial failure, network partition, crash vs Byzantine | Simulasi partisi jaringan dengan `tc`/Toxiproxy | Split-brain: dua "leader" aktif bersamaan |
| A02 | Waktu & Urutan Kejadian | Clock skew, Lamport & vector clock, hybrid logical clock | Implementasi Lamport/vector clock; demo konflik penulisan | Mengapa timestamp server tidak bisa dipercaya |
| A03 | Konsensus: Raft | Leader election, log replication, quorum | Mini-Raft (Go) / jalankan etcd 3 node, matikan leader | etcd/Consul di balik Kubernetes |
| A04 | Distributed Transactions: 2PC, Saga, Outbox, CDC | Konsistensi lintas service tanpa transaksi global | Saga orchestration + Outbox + Debezium (opsional) | Pesan tiket: bayar berhasil, kursi gagal dipesan |
| A05 | Storage Engine Internals | B-Tree vs LSM-Tree, WAL, compaction, write amplification | Mini LSM / amati RocksDB-LevelDB; benchmark tulis vs baca | Mengapa Cassandra cepat menulis |
| A06 | Distributed KV Store (Dynamo-style) | Quorum R/W, hinted handoff, anti-entropy, CRDT | Bangun KV store 3 node dengan quorum (Go) | Keranjang belanja ala Dynamo |
| A07 | Stream Processing & Data Pipeline | Batch vs stream, windowing, exactly-once, lambda/kappa | Pipeline Kafka → consumer agregasi → hasil realtime | Dashboard penjualan realtime, deteksi fraud |
| A08 | Multi-Region, DR & Geo-Distribution | RPO/RTO, active-active vs active-passive, fail-over & availability math lanjutan (BL-31), data residency | Simulasi 2 "region" dengan latency buatan & failover | Layanan tetap hidup saat satu region mati |
| A09 | Performa di Skala Besar: Tail Latency & Capacity Planning | p99, queueing theory dasar, load shedding, hedged request | Load test dengan analisis p50/p95/p99; coba hedged request | Mengapa 1% request lambat merusak pengalaman |
| A10 | Observability Lanjutan & SRE | SLI/SLO/error budget, tracing, alert yang bermakna, chaos engineering | OpenTelemetry + Jaeger/Tempo; eksperimen chaos kecil | Post-mortem tanpa menyalahkan |
| A11 | Arsitektur Keamanan, Biaya & Keputusan | Zero trust, secrets, multi-tenancy, FinOps, ADR | Tulis ADR; estimasi biaya cloud untuk satu desain | Memilih antara 3 desain dengan biaya & risiko berbeda |
| A12 | **Capstone** Studi Kasus Skala Besar | Mendesain end-to-end & mempertahankan tradeoff | Pilih 1: Payment system / Ticket booking / Google-Docs-collab / Video streaming | Presentasi desain + tanya-jawab ala wawancara |

**Definisi selesai Level 3:** pembaca dapat membawakan sesi desain 45 menit untuk sistem besar, menalar failure mode, mengutarakan tradeoff dengan angka, dan menulis ADR.

---

## 9. Bank Studi Kasus (dipakai berulang di banyak bab)

| Level | Studi kasus |
|---|---|
| Basic | URL shortener, pastebin, to-do API, penghitung pengunjung |
| Intermediate | Chat, notifikasi, news feed, rate limiter, marketplace search, upload foto, web crawler, top-K/autocomplete (BL-38) |
| Advanced | Sistem pembayaran, pemesanan tiket, kolaborasi dokumen, video streaming, ride-hailing, KV store terdistribusi, sinkronisasi file ala Dropbox, bursa saham (opsional) (BL-38) |

> Sumber rujukan dan cara memakainya: [SOURCES.md](SOURCES.md). Peta cakupan topik: [COVERAGE.md](COVERAGE.md).

## 10. Standar Kualitas Lab (Go / Python + Docker)

- Bisa dijalankan dengan **satu perintah**: `docker compose up --build`.
- Bahasa lab (BL-01): **Python** untuk Basic & Intermediate, **Go** untuk Advanced; bahasa lain ditambahkan hanya bila murah.
- Ada `README` lab: prasyarat, langkah, **ekspektasi output**, cara membersihkan (`docker compose down -v`).
- Ada skrip pengukuran (load test / benchmark) dan **tabel hasil kosong** untuk diisi pembaca.
- Versi image dikunci (jangan `latest`) agar hasil reproducible.
- Tidak butuh akun cloud berbayar. Spesifikasi minimum: 8 GB RAM, Docker Desktop.
- Lab berat memakai `--profile light` + `mem_limit`; sediakan keluaran terekam bila tetap tak jalan (BL-19).
- Setiap lab punya `make test` (smoke test); CI GitHub Actions untuk lab ringan, terjadwal untuk lab berat (BL-16).
- Simulasi jaringan memakai Toxiproxy; `tc`/`netem` hanya Naik Level di Linux (BL-17).
- Benchmark: pemanasan, ulang N kali, laporkan median + sebaran, ekspektasi berupa arah bukan angka (BL-18).
- Keamanan lab: `.env.example`, port hanya ke `127.0.0.1`, secret scan di CI (BL-20).

## 11. Cara Menilai Diri (Progress & Review)

- **Setelah tiap bab:** kuis 5 soal + whiteboard drill 10 menit.
- **Setiap 4 bab:** *review pekan* — ulang flashcard, gambar ulang 1 desain dari memori.
- **Akhir level:** capstone + wawancara tiruan (rekam diri sendiri, nilai dengan rubrik).
- Jadwal ulang flashcard: hari ke-1, 3, 7, 14, 30.

## 12. Rencana Eksekusi Penulisan (urutan pengerjaan)

| Fase | Pekerjaan | Keluaran |
|---|---|---|
| 0 | Finalisasi template, glosarium awal, cheatsheet angka | `LESSON_TEMPLATE.md`, `GLOSSARY.md`, `CHEATSHEET.md` |
| 1 | Tulis **B01 sebagai pilot** lengkap (semua bagian + lab), minta review pembaca | Bab contoh yang menjadi standar |
| 2 | Revisi template berdasarkan pilot | Template v2 |
| 3 | Tulis B02–B12 (satu per satu, tiap bab di-commit terpisah) | Level 1 selesai |
| 4 | Tulis I01–I13 | Level 2 selesai |
| 5 | Tulis A01–A12 | Level 3 selesai |
| 6 | Polesan: konsistensi istilah, tautan antar-bab, uji ulang semua lab di mesin bersih | Rilis v1.0 |

**Aturan kerja:** satu bab = satu commit/PR; bab dianggap selesai bila semua bagian template terisi **dan** lab sudah diuji di mesin bersih.

## 13. Risiko & Mitigasi

| Risiko | Mitigasi |
|---|---|
| Bab terlalu padat / teoritis | Batas 1 konsep inti; wajib ada lab dan analogi |
| Lab rusak karena versi image berubah | Kunci versi; uji ulang tiap rilis |
| Terjemahan istilah membingungkan | Pakai istilah Inggris + penjelasan Indonesia; kelola di `GLOSSARY.md` |
| Cakupan melebar tanpa akhir | Hal di luar cakupan masuk `BACKLOG.md`, bukan ke bab |
| Pembaca bosan membaca panjang | Elemen interaktif tiap 1–2 layar; kuis dan "tebak dulu" |
