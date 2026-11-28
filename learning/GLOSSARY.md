# Glosarium

> Istilah teknis tetap dalam bahasa Inggris, dijelaskan dalam bahasa Indonesia (BL-03). Tumbuh seiring bab. Urut abjad.

| Istilah | Penjelasan | Bab |
|---|---|---|
| 301 / 302 | Pengalihan permanen (boleh di-cache klien) / sementara (selalu lewat server). | B12 |
| 429 Too Many Requests | Status HTTP untuk request yang melewati batas laju, biasanya disertai Retry-After. | I09 |
| ACID | Empat jaminan transaksi: Atomicity, Consistency, Isolation, Durability. | B05 |
| ack (acknowledgement) | Tanda dari consumer bahwa pesan selesai diproses sehingga boleh dihapus. | B11 |
| active-passive / active-active | Satu melayani dan satu siaga vs semua melayani bersamaan. | B09 |
| Active/active (multi-site) | semua region melayani lalu lintas penuh | A08 |
| ADR (Architecture Decision Record) | dokumen pendek per keputusan arsitektur: konteks, keputusan, status, konsekuensi | A11 |
| Alert multi-jendela | alert yang butuh burn rate tinggi di jendela panjang dan pendek sekaligus | A10 |
| Anti-entropy | sinkronisasi latar belakang antar-replika untuk data yang tidak dibaca | A06 |
| Antrean virtual | antrean di depan sistem yang melepas pengguna dengan laju terkendali | A12 |
| API gateway | Satu pintu masuk untuk klien: routing, autentikasi, rate limit, request ID. | I06 |
| Arsitektur kappa | satu jalur stream; hitung ulang dengan replay log | A07 |
| Arsitektur lambda | jalur stream cepat + jalur batch yang menghitung ulang | A07 |
| asinkron | Pekerjaan yang dikerjakan belakangan tanpa ditunggu oleh pengirimnya. | B11 |
| at-least-once / at-most-once | Jaminan pesan diproses paling tidak sekali (bisa ganda) / paling banyak sekali (bisa hilang). | B11 |
| Autentikasi (AuthN) | membuktikan identitas pemanggil | I13 |
| autoscaling | Menambah/mengurangi instance otomatis berdasarkan beban. | B09 |
| availability | Seberapa besar bagian waktu sistem bisa melayani; mis. "tersedia 99,9%". | B01 |
| availability seri / paralel | Seri: A1 × A2 × …; paralel: 1 − (1 − A1)(1 − A2)…, dengan asumsi kegagalan independen. | B09 |
| B-Tree / B+Tree | pohon halaman berukuran tetap; data diubah di tempat; baca cepat | A05 |
| backoff | Jeda yang makin panjang di antara percobaan ulang. | B11 |
| Backup & restore | strategi DR: hanya salinan data; pulih dengan membangun ulang | A08 |
| BASE | Basically Available, Soft state, Eventual consistency. | I04 |
| Batch processing | pemrosesan kumpulan data terbatas sekaligus | A07 |
| block storage | Disk mentah berisi blok bernomor yang diformat OS; untuk database dan disk sistem. | I10 |
| Bloom filter | struktur probabilistik yang menjawab 'pasti tidak ada' atau 'mungkin ada' | A05 |
| BM25 | Algoritma relevansi bawaan Lucene/Elasticsearch/OpenSearch; perbaikan TF-IDF. | I11 |
| BOLA (Broken Object Level Authorization) | Celah saat server tidak memeriksa hak pemanggil atas objek yang diminta lewat ID. | B04 |
| bottleneck | Bagian sistem dengan kapasitas paling kecil terhadap beban; menentukan batas seluruh sistem. | B01 |
| breaking change | Perubahan API yang merusak klien lama, mis. menghapus field atau mengubah tipenya. | B04 |
| bucket | Wadah objek di object storage. | I10 |
| bulkhead | Kolam sumber daya terpisah per dependensi atau jenis request. | I08 |
| Burn rate | seberapa cepat error budget habis relatif terhadap SLO | A10 |
| Byzantine failure | node mengirim data salah atau berbohong, sengaja atau karena bug | A01 |
| cache | Penyimpanan cepat berisi salinan data dari sumber yang lebih lambat. | B07 |
| cache hit / miss | Data ditemukan di cache (hit) atau harus diambil dari sumber (miss). | B07 |
| cache stampede (thundering herd) | Banyak request serentak mengisi ulang kunci yang sama setelah miss, membanjiri sumber. | B07 |
| cache-aside | Aplikasi cek cache; saat miss, baca sumber lalu simpan ke cache. | B07 |
| Cache-Control | Header HTTP yang mengatur apakah, oleh siapa, dan berapa lama respons boleh di-cache. | I10 |
| CAP | Saat partisi jaringan, sistem tersalin harus memilih consistency (linearizable) atau availability. | I04 |
| cascading failure | Kegagalan atau kelambatan satu komponen merambat menjatuhkan pemanggilnya. | I08 |
| CDC (change data capture) | Membaca perubahan dari log database untuk diteruskan ke sistem lain. | I11 |
| CDN (content delivery network) | Jaringan server cache di dekat pengguna yang menyajikan salinan konten. | I10 |
| Chaos engineering | eksperimen kegagalan terkendali dengan hipotesis dan blast radius kecil | A10 |
| circuit breaker | Mekanisme yang berhenti memanggil dependensi yang gagal untuk sementara (tertutup/terbuka/setengah terbuka). | I08 |
| Clock drift | laju jam yang menyimpang sehingga selisihnya terus bertambah | A02 |
| Clock skew | selisih jam antara dua mesin | A02 |
| Commit (Raft) | entri log yang sudah tersimpan di mayoritas node | A03 |
| connection draining | Mengeluarkan server dari giliran dan menunggu request berjalan selesai sebelum dimatikan. | B08 |
| consistency | Seberapa akurat/sama data yang dilihat pengguna berbeda. | B01 |
| consistent hashing | Pemetaan kunci ke node di mana menambah/menghapus satu node hanya memindahkan ±1/N kunci. | I03 |
| consumer group | Kumpulan konsumen yang membagi partisi; setiap grup membaca semua event secara mandiri. | I05 |
| consumer idempotent | Consumer yang menghasilkan akibat sama walau pesan yang sama diproses berkali-kali. | B11 |
| consumer lag | Offset akhir partisi dikurangi offset yang sudah di-commit grup. | I05 |
| Context propagation | meneruskan trace ID antar-service (header traceparent) | A10 |
| cookie | Data kecil (±4 KB) yang disimpan browser dan dikirim ulang di setiap request ke domain yang sama. | B03 |
| Coordinated omission | kesalahan ukur load test closed-loop yang menyembunyikan lonjakan latency | A09 |
| CQRS | Memisahkan model tulis (perintah) dari model baca (dioptimalkan untuk query). | I05 |
| CrashLoopBackOff | Status pod yang terus crash dan di-restart dengan jeda yang makin panjang. | I12 |
| CRDT | struktur data yang penggabungan konfliknya otomatis dan deterministik | A06 |
| credential stuffing | Mencoba pasangan email/kata sandi curian dari kebocoran lain secara massal. | I09 |
| Daftar preferensi | N node berbeda pertama searah jarum jam dari posisi kunci di cincin | A06 |
| Data residency | kewajiban menyimpan data tertentu di wilayah tertentu | A08 |
| database-per-service | Setiap service memiliki dan menjadi satu-satunya pengakses datanya. | I06 |
| dead-letter queue (DLQ) | Antrean penampung pesan yang menyerah setelah batas percobaan. | B11 |
| deadline (gRPC) | Batas waktu yang ikut diteruskan ke panggilan-panggilan berikutnya. | I07 |
| Debezium | alat CDC open source untuk PostgreSQL, MySQL, dan lainnya | A04 |
| Deployment (Kubernetes) | Objek yang menjaga jumlah replika pod dan mengatur rolling update. | I12 |
| desired state / reconciliation loop | Keadaan yang diinginkan ditulis di YAML; controller terus menyamakan kenyataan dengannya. | I12 |
| Detektor kegagalan (failure detector) | mekanisme heartbeat dan timeout untuk menebak apakah node mati | A01 |
| distributed monolith | Service terpisah yang tetap harus di-deploy bersama atau berbagi database. | I06 |
| DNS (Domain Name System) | Sistem yang menerjemahkan nama domain (mis. `toko.id`) menjadi alamat IP. Jawabannya di-cache selama TTL. | B02 |
| document database | Database yang menyimpan objek JSON/BSON bersarang (mis. MongoDB). | B06 |
| Dual write | menulis ke database dan mengirim event tanpa transaksi bersama; salah satunya bisa hilang | A04 |
| durability | Jaminan data yang sudah disimpan tidak hilang. | B01 |
| edge / origin | Server cache dekat pengguna / sumber asli konten. | I10 |
| effectively once | At-least-once ditambah pemrosesan idempotent. | I05 |
| egress | Data yang keluar dari jaringan penyedia cloud; sering dikenai biaya. | I10 |
| Election timeout | batas waktu tanpa heartbeat sebelum follower mencalonkan diri | A03 |
| Error budget | 100% dikurangi SLO: ketidakandalan yang boleh terjadi | A10 |
| estimasi back-of-the-envelope | Perhitungan kasar dengan asumsi tertulis untuk mendapatkan orde besaran kebutuhan sistem. | B10 |
| etcd | penyimpanan kunci-nilai berbasis Raft; menyimpan data API server Kubernetes | A03 |
| event sourcing | Menyimpan semua event sebagai sumber kebenaran; keadaan dihitung dengan memutar ulang. | I05 |
| eventual consistency | Semua salinan akhirnya sama bila tulisan berhenti, tanpa janji kapan. | I04 |
| eviction (LRU, LFU) | Pengusiran entri saat cache penuh: yang paling lama tak dipakai (LRU) atau paling jarang (LFU). | B07 |
| evolusi skema | Mengubah kontrak data tanpa merusak pengirim/penerima versi lama. | I07 |
| exactly-once (Kafka) | Pemrosesan tepat sekali untuk baca-proses-tulis di dalam Kafka dengan transaksi; bukan untuk efek samping eksternal. | I05 |
| Exactly-once efektif | efek setiap event terjadi tepat sekali meski pesan diproses ulang | A07 |
| EXPLAIN ANALYZE | Perintah yang menjalankan query dan menampilkan rencana eksekusi serta waktunya. | B05 |
| exponential backoff | Jeda retry yang memanjang eksponensial (50, 100, 200 ms, …). | I08 |
| fail open / fail closed | Saat pengaman tidak tersedia: izinkan semua / tolak semua. | I09 |
| Failback | mengembalikan layanan ke region asal setelah failover | A08 |
| failover | Menjadikan replika primary baru saat primary lama mati. | I01 |
| fallback | Jawaban pengganti saat dependensi gagal (mis. data dari cache). | I08 |
| Fan-out | satu request memanggil banyak backend dan menunggu jawabannya | A09 |
| faset (facet) | Jumlah hasil per kategori yang ditampilkan sebagai filter pencarian. | I11 |
| fencing (pemagaran) | Memastikan node lama tidak bisa lagi bertindak (dimatikan atau diisolasi) sebelum penggantinya aktif. | I01 |
| Fencing token | nomor yang terus naik untuk setiap leader; penyimpanan menolak tulisan bernomor lama | A01 |
| file storage | Folder dan berkas bersama lewat protokol jaringan (NFS, SMB). | I10 |
| FinOps | praktik kolaboratif mengelola nilai dan biaya cloud | A11 |
| fixed window | Penghitung per jendela kalender; bisa lolos 2× batas di pergantian jendela. | I09 |
| Flash sale | penjualan dengan permintaan ekstrem dalam waktu sangat singkat | A12 |
| fsync | Perintah memaksa data benar-benar tertulis ke disk; dasar durability. | B10 |
| full-text search | Pencarian berdasarkan kata di dalam teks dengan hasil diurutkan berdasarkan relevansi. | I11 |
| fuzzy matching | Mencocokkan kata yang berbeda sedikit huruf (jarak edit); menaikkan recall dan hasil salah. | I11 |
| Game day | latihan terencana mensimulasikan kegagalan untuk menguji pemulihan | A08 |
| Geohash | kode string untuk kotak wilayah; awalan sama berarti wilayah berdekatan | I13 |
| GIN index | Jenis index PostgreSQL untuk nilai bertumpuk seperti tsvector (inverted index). | I11 |
| golden signals | Empat sinyal utama: latency, traffic, errors, saturation. | B12 |
| Goodput | request yang selesai dalam target layanan | A09 |
| graph database | Database simpul dan sisi untuk menelusuri hubungan banyak langkah (mis. Neo4j). | B06 |
| GraphQL | Bahasa query API di mana klien menyebut field yang dibutuhkan dalam satu request. | I07 |
| gRPC | Kerangka RPC di atas HTTP/2 dengan kontrak .proto dan pesan Protocol Buffers. | I07 |
| H3 | indeks spasial heksagonal hierarkis dari Uber | A12 |
| handshake (jabat tangan) | Pertukaran pesan awal untuk membuka koneksi atau menyepakati enkripsi sebelum data dikirim. | B02 |
| Happened-before | relasi sebab-akibat antar-kejadian (Lamport 1978) | A02 |
| hash ring | Lingkaran nilai hash; kunci milik node pertama searah jarum jam. | I03 |
| Headroom | kapasitas cadangan di atas beban puncak yang direncanakan | A09 |
| health check | Pemeriksaan berkala (aktif) atau dari request sungguhan (pasif) untuk menentukan server sehat. | B08 |
| Hedged request | request cadangan ke replika lain setelah ambang; jawaban pertama dipakai | A09 |
| high cardinality | Label metrik dengan nilai sangat banyak sehingga jumlah deret waktu meledak. | B12 |
| Hinted handoff | node penitip meneruskan data ke replika asli saat ia hidup lagi | A06 |
| histogram (metrik) | Hitungan kejadian per ember nilai; dasar perkiraan persentil di Prometheus. | B12 |
| hit ratio | Persentase hit dari semua permintaan. Beban sumber = Q × (1 − h). | B07 |
| horizontal scaling (scale out) | Menambah kapasitas dengan menambah mesin dan membagi beban. | B09 |
| hot key | Satu kunci yang menerima porsi request sangat besar. | I03 |
| hot shard | Shard yang menanggung beban jauh di atas rata-rata. | I02 |
| HPA (HorizontalPodAutoscaler) | Mengubah jumlah replika berdasarkan metrik seperti CPU. | I12 |
| HTTP/2, HTTP/3 | Versi HTTP yang menjalankan banyak request di satu koneksi (HTTP/2) dan berjalan di atas QUIC/UDP dengan jabat tangan gabungan (HTTP/3). | B02 |
| hukum Amdahl | Percepatan = 1 / ((1 − p) + p / n); bagian yang tidak bisa dibagi menentukan batas. | B09 |
| Hybrid logical clock (HLC) | jam yang menggabungkan jam fisik dan penghitung logis | A02 |
| Idempotency-Key | Header berisi nilai unik per niat, agar server mengenali dan tidak menggandakan request yang diulang. | B04 |
| idempotent | Mengirim request yang sama berkali-kali menghasilkan keadaan akhir yang sama dengan sekali. | B04 |
| index B-tree | Struktur pohon terurut yang membuat pencarian =, rentang, dan awalan jauh lebih cepat. | B05 |
| index gabungan (composite index) | Index atas beberapa kolom; efektif mulai dari kolom paling kiri. | B05 |
| invalidasi cache | Menghapus atau memperbarui salinan di cache saat data asli berubah. | B07 |
| inverted index | Peta dari setiap kata ke daftar dokumen yang mengandungnya. | I11 |
| isolation level | Tingkat perlindungan antar-transaksi serentak (READ COMMITTED, REPEATABLE READ, SERIALIZABLE). | I04 |
| Jam monotonik | jam yang selalu maju; dipakai untuk mengukur durasi di satu mesin | A02 |
| Jendela (window) | potongan waktu untuk agregasi: tumbling, sliding, session | A07 |
| jitter | Sedikit nilai acak yang ditambahkan (mis. pada TTL atau jeda retry) agar kejadian tidak serempak. | B07 |
| JSONB | Tipe kolom PostgreSQL untuk menyimpan dan meng-index dokumen JSON. | B06 |
| JWT (JSON Web Token) | token berisi klaim yang ditandatangani; isinya bisa dibaca siapa pun | I13 |
| Kafka | Platform event streaming yang menyimpan event dalam log append-only yang dibaca banyak pembaca. | I05 |
| keep-alive | Membiarkan koneksi tetap terbuka agar request berikutnya tidak perlu jabat tangan ulang. | B02 |
| key-value store | Penyimpanan kunci → nilai, dicari hanya dengan kunci (mis. Redis). | B06 |
| kind | Alat untuk menjalankan cluster Kubernetes lokal di dalam container Docker. | I12 |
| Kompaksi | menggabungkan SSTable, menyimpan versi terbaru, membuang versi lama dan tombstone | A05 |
| Kompensasi | aksi bisnis yang membatalkan efek langkah saga sebelumnya | A04 |
| Konsensus | membuat node sepakat tentang satu nilai atau urutan nilai meski sebagian gagal | A03 |
| Koreografi | service bereaksi terhadap event satu sama lain tanpa pengatur pusat | A04 |
| Kubernetes | Sistem orkestrasi container open source berbasis desired state. | I12 |
| Kuorum mayoritas | ⌊N/2⌋+1 node; dua mayoritas selalu beririsan | A03 |
| Kuorum R/W | jumlah replika yang harus menjawab baca (R) dan mengonfirmasi tulis (W) | A06 |
| L4 / L7 | Lapisan transport (IP, port, per koneksi) vs lapisan aplikasi (HTTP, per request). | B08 |
| Lamport clock | penghitung logis yang menjaga urutan sebab-akibat | A02 |
| Last-write-wins (LWW) | aturan konflik: versi dengan cap waktu terbesar menang, yang lain dibuang | A02 |
| latency | Waktu dari request dikirim sampai jawaban diterima. | B01 |
| leader-follower (primary-replica) | Semua tulis ke primary; replika menerima perubahan dan melayani baca. | I01 |
| Leaderless replication | setiap node boleh menerima tulisan; tidak ada leader | A06 |
| Leadership transfer | leader memindahkan kepemimpinan ke node lain sebelum berhenti | A03 |
| leaky bucket | Antrean yang dikeluarkan dengan laju tetap untuk meratakan lonjakan. | I09 |
| Lease | hak eksklusif berumur pendek, misalnya menawarkan pengemudi ke satu penumpang | A12 |
| Least privilege | setiap identitas hanya diberi hak minimum yang dibutuhkan | A11 |
| least-connections | Algoritma yang mengirim request ke server dengan koneksi aktif paling sedikit. | B08 |
| linearizability (strong consistency) | Setiap bacaan melihat tulisan terbaru yang sudah selesai, seolah hanya ada satu salinan. | I04 |
| Little's Law | L = λ × W: jumlah di sistem = laju kedatangan × waktu di sistem | A09 |
| liveness / readiness | Health check 'proses hidup?' (restart bila gagal) vs 'siap melayani?' (keluarkan dari LB bila gagal). | B12 |
| load balancer | Komponen yang membagi request ke beberapa server dan menjauhi server yang tidak sehat. | B08 |
| Load shedding | menolak sebagian beban dengan cepat saat kelebihan kapasitas | A09 |
| load shedding / backpressure | Menolak request baru dengan cepat saat kapasitas penuh daripada mengantre tanpa batas. | I08 |
| log terstruktur | Catatan kejadian dalam format yang bisa dibaca mesin (mis. JSON). | B12 |
| Long polling | klien bertanya dan server menahan jawaban sampai ada data atau batas waktu | I13 |
| lost update | Dua transaksi baca-ubah-tulis; tulisan salah satunya hilang. | I04 |
| LSM-Tree | struktur log-structured: WAL + memtable + SSTable + kompaksi; tulis cepat | A05 |
| Lua (skrip Redis) | Skrip yang dijalankan Redis secara atomik, tanpa perintah lain yang menyelip. | I09 |
| M/M/1 | model antrean: kedatangan Poisson, layanan eksponensial, satu server | A09 |
| Memtable | struktur terurut di memori yang menampung tulisan terbaru LSM | A05 |
| Merkle tree | pohon hash untuk menemukan perbedaan data tanpa mengirim semuanya | A06 |
| message queue (antrean pesan) | Perantara yang menyimpan pesan dari producer sampai diproses consumer. | B11 |
| metrik | Angka agregat dari waktu ke waktu (counter, gauge, histogram). | B12 |
| microservices | Fungsi dijalankan sebagai service terpisah yang di-deploy sendiri dan berkomunikasi lewat jaringan. | I06 |
| Model kegagalan | asumsi tentang cara komponen boleh gagal: crash-stop, crash-recovery, omission, timing, Byzantine | A01 |
| modular monolith | Monolit dengan modul berbatas jelas yang ditegakkan; satu deploy, satu transaksi. | I06 |
| monolit | Aplikasi yang di-deploy sebagai satu unit. | I06 |
| mTLS | TLS dua arah: klien dan server sama-sama membuktikan identitas dengan sertifikat. | I07 |
| mTLS (mutual TLS) | TLS di mana klien juga menunjukkan sertifikat dan diverifikasi | A11 |
| Multi-tenancy | satu sistem melayani banyak pelanggan (tenant) dengan data terpisah | A11 |
| N+1 | Kapasitas cukup walaupun satu komponen mati. | B09 |
| near-real-time | Dokumen baru bisa dicari setelah refresh, bukan seketika. | I11 |
| nines | Cara menyebut availability: 99,9% = tiga nines (±8,8 jam downtime/tahun). | B09 |
| normalisasi / denormalisasi | Menyimpan setiap fakta di satu tempat vs sengaja menyalin data demi kecepatan baca atau catatan historis. | B05 |
| NoSQL | Keluarga database non-relasional: key-value, document, wide-column, graph. | B06 |
| OAuth 2.0 | protokol otorisasi terdelegasi yang menghasilkan access token bercakupan terbatas | I13 |
| object storage | Penyimpanan objek utuh dalam bucket lewat HTTP API (S3); murah, awet, skala besar. | I10 |
| observability | Kemampuan memahami isi sistem dari data yang dikeluarkannya: log, metrik, trace. | B12 |
| offset | Nomor urut event di dalam satu partisi. | I05 |
| OpenAPI | Format standar untuk menuliskan kontrak API (endpoint, parameter, bentuk data). | B04 |
| OpenID Connect (OIDC) | lapisan autentikasi di atas OAuth 2.0 ("masuk dengan Google") | I13 |
| OpenTelemetry | Standar terbuka untuk mengumpulkan trace, metrik, dan log. | I08 |
| optimistic concurrency | Ubah hanya jika versi baris belum berubah; jika berubah, baca ulang dan coba lagi. | I04 |
| orde besaran | Tingkat besarnya angka dalam pangkat sepuluh (puluhan, ribuan, jutaan). | B10 |
| Orkestrasi | satu pengatur memberi tahu setiap service langkah yang harus dijalankan | A04 |
| orkestrasi / koreografi | Satu pengatur memanggil langkah berurutan / setiap service bereaksi terhadap event. | I06 |
| orkestrasi container | Mengelola banyak container di banyak mesin secara otomatis (penempatan, pemulihan, scaling, update). | I12 |
| Otorisasi (AuthZ) | memutuskan apakah identitas boleh melakukan aksi tertentu pada sumber daya tertentu | I13 |
| over-fetching | Klien menerima lebih banyak data daripada yang dibutuhkan. | I07 |
| Overselling | menjual lebih banyak dari stok; di lab, satu kursi untuk banyak pembeli | A12 |
| p50 / p95 / p99 | Persentil latency: 95% request lebih cepat dari p95. Lebih jujur daripada rata-rata. | B01 |
| PACELC | Saat Partisi: A atau C; Else (normal): Latency atau Consistency. | I04 |
| pagination (offset / kursor) | Membagi daftar panjang menjadi halaman. Kursor memakai posisi item terakhir; offset melompati N item. | B04 |
| paradoks ulang tahun | Peluang tabrakan ID acak tumbuh dengan kuadrat jumlah ID: ±n² / (2 × ruang). | B10 |
| Partial failure | sebagian sistem gagal sementara bagian lain tetap berjalan tanpa tahu pasti apa yang terjadi | A01 |
| partisi jaringan | Sebagian node tidak bisa berkomunikasi dengan sebagian lain. | I04 |
| partisi vertikal / federation | Memecah tabel atau fungsi ke database berbeda. | I02 |
| partition (Kafka) | Potongan topik; log terurut tersendiri. Event berkunci sama masuk partisi yang sama. | I05 |
| pengguna aktif harian (DAU) | Jumlah pengguna unik yang memakai sistem dalam sehari. | B10 |
| Penyimpan rahasia (secret manager) | layanan untuk menyimpan, membagikan, dan merotasi rahasia | A11 |
| Pilot light | strategi DR: data direplikasi, server minimal atau mati | A08 |
| PKCE | pelengkap alur Authorization Code agar kode yang dicegat tidak bisa ditukar penyerang | I13 |
| Pod | Unit terkecil Kubernetes: satu/lebih container yang berbagi jaringan; bisa diganti kapan saja. | I12 |
| Post-mortem tanpa menyalahkan | analisis insiden yang fokus pada sistem dan tindakan, bukan pelaku | A10 |
| presigned URL | URL bertanda tangan untuk satu objek, satu operasi, dan waktu terbatas. | I10 |
| PreVote | tahap sebelum pemilihan Raft agar node yang kembali tidak memaksa leader sehat mundur | A03 |
| producer / consumer | Pengirim pesan ke antrean / pemroses pesan dari antrean (worker). | B11 |
| Protocol Buffers (Protobuf) | Format pesan biner berbasis nomor field, didefinisikan dalam berkas .proto. | I07 |
| publish/subscribe (pub/sub) | Pola di mana setiap subscriber menerima salinan pesan. | B11 |
| publisher confirms | Konfirmasi dari broker bahwa pesan dari producer sudah diterima. | B11 |
| Quadtree | pembagian peta menjadi empat kotak secara berulang sesuai kepadatan titik | I13 |
| Raft | algoritma konsensus dengan pemilihan leader ber-term dan replikasi log | A03 |
| RAID | Penggabungan beberapa disk untuk kecepatan dan/atau toleransi disk rusak; bukan backup. | I10 |
| range sharding / hash sharding | Shard ditentukan rentang nilai kunci / hash kunci. | I02 |
| rasio baca:tulis | Perbandingan jumlah operasi baca dan tulis; sangat menentukan desain. | B10 |
| rate limiting | Membatasi jumlah request dari satu klien dalam periode tertentu; kelebihan ditolak 429. | I09 |
| Read amplification | jumlah pembacaan disk per kueri | A05 |
| Read repair | memperbaiki replika tertinggal setelah baca | A06 |
| read-your-writes | Jaminan pengguna selalu melihat tulisannya sendiri. | I01 |
| rebalancing | Pembagian ulang partisi saat konsumen bergabung, keluar, atau mati. | I05 |
| rendezvous hashing | Untuk setiap kunci, pilih node dengan skor hash(kunci+node) tertinggi. | I03 |
| replication lag | Jarak waktu/posisi antara primary dan replika. | I01 |
| replikasi | Menyimpan salinan data yang sama di beberapa server. | I01 |
| replikasi sinkron / asinkron | COMMIT menunggu replika / tidak menunggu replika. | I01 |
| request ID | Penanda unik satu request yang dibawa ke semua log agar bisa dicocokkan. | B12 |
| requests / limits | Sumber daya yang dijamin untuk penjadwalan / batas atas pemakaian container. | I12 |
| requirement fungsional | *Apa* yang dilakukan sistem (fitur). | B01 |
| requirement non-fungsional | *Seberapa baik* sistem melakukannya (latency, availability, dsb.). | B01 |
| resharding | Mengubah jumlah atau tata letak shard dan memindahkan data. | I02 |
| resilience | Kemampuan tetap memberi layanan berguna saat sebagian komponen lambat/gagal, lalu pulih sendiri. | I08 |
| REST | Gaya merancang API di atas HTTP: data sebagai resource ber-URL, method HTTP sebagai kata kerja. | B04 |
| retensi (retention) | Berapa lama event disimpan sebelum dihapus. | I05 |
| retry budget | Batas porsi request tambahan yang boleh berasal dari retry. | I08 |
| retry storm | Retry dari banyak klien atau lapisan yang melipatgandakan beban ke service yang sedang sakit. | I08 |
| reverse proxy | Server di depan server aplikasi yang menerima request atas nama mereka (TLS, cache, routing). | B08 |
| rolling update | Mengganti pod lama dengan versi baru secara bertahap. | I12 |
| round-robin | Algoritma bergiliran: 1, 2, 3, 1, 2, 3. | B08 |
| Row-Level Security (RLS) | filter baris yang ditegakkan database berdasarkan kebijakan | A11 |
| RPC (remote procedure call) | Memanggil fungsi di proses lain lewat jaringan seolah fungsi lokal. | I07 |
| RPO (Recovery Point Objective) | jumlah data terakhir (dalam waktu) yang boleh hilang | A08 |
| RPO / RTO | Berapa banyak data boleh hilang / berapa lama layanan boleh mati saat bencana. | I01 |
| RTO (Recovery Time Objective) | penundaan maksimum yang bisa diterima sampai layanan pulih | A08 |
| RTT (round trip time) | Waktu pesan pergi dari klien ke server dan kembali. Dibatasi jarak dan kecepatan cahaya. | B02 |
| safe method | Method HTTP yang tidak mengubah apa pun di server (GET, HEAD). | B04 |
| Saga | urutan transaksi lokal, masing-masing dengan kompensasi | A04 |
| saturation | Seberapa penuh sumber daya yang paling terbatas; biasanya naik paling awal. | B12 |
| scalability | Kemampuan sistem menangani beban lebih besar dengan menambah sumber daya. | B01 |
| scatter-gather | Query dikirim ke semua shard lalu hasilnya digabung. | I02 |
| schema validation | Aturan bentuk data yang ditegakkan database, mis. $jsonSchema di MongoDB. | B06 |
| Self time | durasi span dikurangi durasi anak-anaknya | A10 |
| semi-sinkron | COMMIT menunggu paling tidak satu dari beberapa replika, biasanya dengan batas waktu. | I01 |
| Seq Scan / Index Scan | Membaca seluruh tabel vs melompat lewat index ke baris yang dicari. | B05 |
| Server-Sent Events (SSE) | aliran event satu arah dari server ke klien lewat satu koneksi HTTP | I13 |
| Service (Kubernetes) | Alamat stabil di depan pod; membagi trafik ke pod yang ready. | I12 |
| service boundary | Batas tanggung jawab dan data sebuah service, idealnya mengikuti kemampuan bisnis. | I06 |
| session ID (ID sesi) | Penanda acak di cookie yang merujuk ke data sesi pengguna. Siapa pun yang memegangnya bisa menyamar sebagai pengguna itu. | B03 |
| shard key (kunci partisi) | Kolom yang menentukan baris disimpan di shard mana. | I02 |
| shard logis | Banyak partisi tetap yang dipetakan ke server fisik agar resharding cukup memindahkan partisi utuh. | I02 |
| sharding (partisi horizontal) | Memecah baris satu tabel ke beberapa server; setiap server memegang sebagian data. | I02 |
| Sibling | versi-versi bersamaan yang disimpan berdampingan menunggu digabung | A02 |
| single point of failure (SPOF) | Komponen tunggal yang, jika mati, mematikan seluruh sistem. | B08 |
| SKIP LOCKED | klausa PostgreSQL untuk melewati baris yang sedang dikunci transaksi lain | A12 |
| SLA | janji kontraktual tentang keandalan dengan konsekuensi | A10 |
| sliding window | Menghitung request dalam N detik terakhir yang bergeser terus; tanpa celah pergantian jendela. | I09 |
| Sloppy quorum | menghitung node sehat di luar daftar preferensi saat replika asli mati | A06 |
| snapshot isolation | Setiap transaksi melihat potret database saat ia mulai (REPEATABLE READ di PostgreSQL). | I04 |
| Snowflake ID | ID 64-bit terurut waktu: stempel waktu + nomor mesin + urutan, dibuat tanpa koordinasi. | B10 |
| Space amplification | ukuran file di disk dibagi ukuran data | A05 |
| span | Potongan kerja dengan waktu mulai/selesai dalam sebuah trace. | I08 |
| split-brain | Dua server sama-sama bertindak sebagai primary dan menerima tulisan. | I01 |
| SQL injection | Serangan dengan menyisipkan SQL lewat input yang dirangkai langsung ke query. Dicegah dengan parameter query. | B05 |
| SSTable | file berisi pasangan kunci-nilai terurut yang tidak diubah setelah ditulis | A05 |
| state | Data yang harus diingat di antara dua request (login, isi keranjang, langkah formulir). | B03 |
| stateful / stateless | Server stateful menyimpan state di dirinya sendiri; server stateless tidak, sehingga request boleh dilayani instance mana pun. | B03 |
| status code | Angka tiga digit di jawaban HTTP: 2xx berhasil, 4xx kesalahan klien, 5xx kesalahan server. | B04 |
| sticky session (session affinity) | Load balancer selalu mengirim pengguna yang sama ke server yang sama. | B03 |
| Stream processing | pemrosesan data yang terus mengalir dengan hasil yang terus diperbarui | A07 |
| Tahanan kursi (hold) | kursi dikunci sementara untuk satu pembeli selama pembayaran | A12 |
| Tail latency | latency di persentil tinggi (p99, p99,9) | A09 |
| TCP | Protokol transport yang andal: data tiba berurutan, yang hilang dikirim ulang. Butuh jabat tangan 1 RTT. | B02 |
| Term | nomor periode kepemimpinan di Raft yang terus naik | A03 |
| Tetangga berisik (noisy neighbor) | satu tenant menghabiskan sumber daya bersama | A11 |
| TF-IDF | Skor relevansi: sering muncul di dokumen (TF) dan jarang di koleksi (IDF). | I11 |
| throughput | Jumlah pekerjaan yang diselesaikan per satuan waktu, mis. request per detik (rps). | B01 |
| timeout | Batas waktu menunggu jawaban sebelum menyerah. | I08 |
| TLS | Protokol enkripsi di balik HTTPS. Jabat tangan TLS 1.2 butuh 2 RTT, TLS 1.3 butuh 1 RTT. | B02 |
| TLS termination | Mengakhiri TLS di load balancer; sertifikat dipasang di sana. | B08 |
| token bucket | Ember token yang diisi ulang dengan laju tetap; setiap request mengambil satu token. | I09 |
| tokenisasi / stemming | Memecah teks menjadi kata / memotong kata ke bentuk dasarnya. | I11 |
| Tombstone | penanda hapus di LSM | A05 |
| topic | Nama aliran event di Kafka. | I05 |
| Toxiproxy | proxy TCP untuk menyuntikkan gangguan jaringan (putus, lambat) dalam pengujian | A01 |
| Trace | kumpulan span dengan trace ID yang sama | A10 |
| trace (distributed tracing) | Rekaman perjalanan satu request melewati banyak service. | B12 |
| Transactional outbox | event ditulis ke tabel outbox dalam transaksi yang sama dengan datanya, lalu dikirim relay | A04 |
| transaksi | Sekumpulan perubahan yang di-COMMIT utuh atau dibatalkan (ROLLBACK) semua. | B05 |
| Transaksi terdistribusi | satu aksi bisnis yang mengubah data di beberapa sistem terpisah | A04 |
| TrueTime | API waktu Spanner yang menyatakan ketidakpastian jam sebagai rentang | A02 |
| TTFB (time to first byte) | Waktu sejak request dikirim sampai byte pertama jawaban diterima. | B02 |
| TTL (time to live) | Batas waktu sebuah data boleh disimpan di cache sebelum harus diambil ulang. | B02 |
| Two-phase commit (2PC) | protokol prepare lalu commit yang dipimpin koordinator; memblokir saat koordinator mati | A04 |
| URL berversi | Konten baru diberi URL baru agar salinan lama di cache tidak dipakai. | I10 |
| Utilisasi (ρ) | laju kedatangan dibagi laju layanan | A09 |
| UUID (v4, v7) | ID 128-bit; v4 acak, v7 diawali stempel waktu sehingga terurut. | B10 |
| Vector clock | vektor penghitung per node yang bisa mendeteksi kejadian bersamaan | A02 |
| vertical scaling (scale up) | Menambah kapasitas dengan membuat satu mesin lebih besar. | B09 |
| virtual node (vnode) | Satu node fisik ditempatkan di banyak titik ring agar beban rata. | I03 |
| Waktu event | kapan kejadian terjadi di perangkat asal | A07 |
| waktu layanan (service time, S) | Lama satu worker mengerjakan satu request. Kapasitas ≈ 1 / S. | B01 |
| Waktu proses | jam mesin saat event diproses | A07 |
| WAL (write-ahead log) | Log perubahan yang ditulis ke disk sebelum diterapkan; dasar durability dan replikasi PostgreSQL. | I01 |
| Warm standby | strategi DR: sistem lengkap berjalan dengan kapasitas kecil | A08 |
| Watermark | pernyataan bahwa waktu event aliran sudah mencapai t; event lebih tua dianggap terlambat | A07 |
| WebSocket | koneksi dua arah yang panjang, dibuka lewat upgrade dari HTTP | I13 |
| wide-column | Database dengan kunci partisi dan kolom terurut; cocok untuk tulis masif dan baca rentang (mis. Cassandra). | B06 |
| worker | Satu jalur kerja yang memproses request (thread, proses, atau kasir dalam analogi). | B01 |
| write amplification | Satu perubahan logis memicu banyak penulisan fisik (mis. ke setiap index). | B05 |
| write skew | Dua transaksi membaca kondisi sama lalu mengubah baris berbeda; gabungannya melanggar aturan. | I04 |
| write-through / write-behind | Tulis ke cache dan sumber bersamaan / tulis ke cache dulu, ke sumber belakangan. | B07 |
| Zero trust | tanpa kepercayaan implisit karena lokasi jaringan; setiap akses diautentikasi dan diotorisasi | A11 |
