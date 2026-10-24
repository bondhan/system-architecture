# Matriks Cakupan: Sumber vs Bab

> Status: ✅ tercakup · 🟡 tipis (disebut tapi belum cukup) · ❌ belum ada.
> P = system-design-primer · K = karanpratapsingh · S = system-design-101 (kategori).
> Dibuat dari daftar isi/ringkasan sumber, bukan dari pembacaan penuh (lihat BL-42). Sumber: [SOURCES.md](SOURCES.md).

## A. Topik Konsep

| Topik | P | K | S | Bab kita | Status | Tindakan |
|---|:-:|:-:|:-:|---|:-:|---|
| Performance vs scalability, latency vs throughput | ✓ | ✓ | ✓ | B09, A09 | ✅ | — |
| DNS, TCP/UDP, HTTP, OSI | ✓ | ✓ | ✓ | B02 | ✅ | — |
| CDN | ✓ | ✓ | ✓ | I10 | ✅ | — |
| Load balancer, reverse proxy | ✓ | ✓ | ✓ | B08 | ✅ | — |
| Caching (cache-aside, write-through/behind, refresh-ahead) | ✓ | ✓ | ✓ | B07 | ✅ | Pastikan write-behind & refresh-ahead tercakup |
| SQL, NoSQL, indexing, normalisasi | ✓ | ✓ | ✓ | B05, B06 | ✅ | — |
| Replikasi, sharding, federation, denormalisasi | ✓ | ✓ | ✓ | I01, I02 | 🟡 | Federation belum disebut; tambah di I02 |
| Consistent hashing | ◐ | ✓ | ✓ | I03 | ✅ | — |
| CAP, PACELC | ✓ | ✓ | ✓ | I04 | ✅ | BL-13 |
| Weak/eventual/strong consistency, ACID vs BASE | ✓ | ✓ | ✓ | I04 | 🟡 | **BL-33** |
| Fail-over, availability "nines", seri vs paralel | ✓ | ✓ | ✓ | B09, A08 | 🟡 | **BL-31** |
| Message queue, task queue, back pressure | ✓ | ✓ | ✓ | B11, I08 | ✅ | — |
| Kafka, pub/sub, delivery semantics | ◐ | ✓ | ✓ | I05 | ✅ | BL-14 |
| Event sourcing, CQRS | — | ✓ | ✓ | I05 | ❌ | **BL-34** |
| Microservices vs monolit, service discovery | ✓ | ✓ | ✓ | I06 | ✅ | — |
| API gateway, orchestration vs choreography | — | ✓ | ✓ | I06, I07 | 🟡 | **BL-37** |
| REST, gRPC, GraphQL | ✓ | ✓ | ✓ | B04, I07 | 🟡 | GraphQL belum disebut; tambah di I07 |
| WebSocket, SSE, long polling | — | ✓ | ✓ | I13 | ✅ | — |
| Circuit breaker, idempotency, rate limiting | — | ✓ | ✓ | B04, I08, I09 | ✅ | — |
| SLA/SLO/SLI | — | ✓ | ◐ | A10 | ✅ | — |
| Disaster recovery | — | ✓ | ✓ | A08 | ✅ | — |
| Distributed transactions (2PC, saga) | — | ✓ | ✓ | A04 | ✅ | — |
| Geohashing, quadtree | — | ✓ | ✓ | — | ❌ | **BL-35** |
| Unique ID generation | ◐ | — | ✓ | — | ❌ | **BL-32** |
| Block/file/object storage, RAID, HDFS | — | ✓ | ✓ | I10 | 🟡 | **BL-36** |
| VM & container, Kubernetes | — | ✓ | ✓ | B01 (Docker), I12 | ✅ | I12 bab Kubernetes dasar (BL-08) |
| OAuth2/OIDC, SSO, TLS/mTLS | ✓ | ✓ | ✓ | B02, I13 | 🟡 | BL-09 (kotak Keamanan di tiap level) |
| Estimasi kapasitas, tabel angka latensi | ✓ | ✓ | ✓ | B10 | ✅ | BL-15 |
| Consensus, clock, storage engine, stream processing | — | — | ◐ | A01–A07 | ✅ | Kita lebih dalam dari sumber |
| ML/AI systems | — | — | ✓ | — | ❌ | BL-11 (tetap ditunda) |

## B. Studi Kasus

| Studi kasus | P | K | S | Level kita | Status |
|---|:-:|:-:|:-:|---|:-:|
| URL shortener / Pastebin | ✓ | ✓ | ✓ | Basic capstone | ✅ |
| Chat (WhatsApp) | ref | ✓ | ✓ | Intermediate capstone | ✅ |
| News feed / Twitter | ✓ | ✓ | ✓ | Intermediate | ✅ |
| Rate limiter | ref | ◐ | ✓ | I09 | ✅ |
| Web crawler | ✓ | — | ✓ | Intermediate | ❌ BL-38 |
| Video streaming (Netflix) | — | ✓ | ✓ | Advanced | ✅ |
| Ride-hailing (Uber) | — | ✓ | ✓ | Advanced | ✅ (butuh geohash, BL-35) |
| Payment system | — | — | ✓ | Advanced | ✅ |
| Top-K, autocomplete, trending | ref | — | ✓ | Intermediate | ❌ BL-38 |
| Dropbox / file sync, Google Docs | ref | — | ✓ | Advanced | 🟡 (Docs sudah, Dropbox belum) BL-38 |
| Stock exchange | ref | — | ✓ | Advanced | ❌ BL-38 (opsional) |
| Mint (agregasi keuangan), social graph | ✓ | — | — | — | Tidak diambil |
| OO design (parking lot, LRU, dll.) | ✓ | — | — | — | Di luar cakupan |

## C. Pola Pedagogi

| Pola | Asal | Di rencana kita | Tindakan |
|---|---|---|---|
| Metode wawancara 4 langkah | P | B01 (kerangka 4 langkah) | Selaraskan istilah |
| Kerangka studi kasus tetap | K | Belum ada varian template | BL-39 |
| Bottleneck sebagai pertanyaan | K | Sebagian di "Pertanyaan lanjutan" | BL-39 |
| Flashcard Anki | P | Tabel Q/A | BL-24 |
| Jadwal belajar short/medium/long | P | Belum | BL-43 |
| Visual satu-halaman | S | Mermaid di tiap bab | Sudah sejalan |
| Daftar arsitektur & blog engineering | P, S | "Contoh Penerapan Nyata" | BL-06, BL-40 |
