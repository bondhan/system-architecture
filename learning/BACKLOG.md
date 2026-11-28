# Backlog: Caveat & Hal yang Perlu Dipikirkan Mendalam

> Tempat menaruh hal yang **tidak boleh mengganggu alur bab**, tetapi penting untuk dikunjungi ulang.
> Cara pakai: tambah baris baru dengan ID `BL-xx`, ubah status saat ditangani, dan rujuk ID tersebut dari bab terkait.

**Status:** 🟡 Terbuka · 🔵 Sedang dikerjakan · 🟢 Selesai · ⚪ Ditunda
**Prioritas:** P1 (blokir penulisan) · P2 (penting) · P3 (nice to have)

## A. Keputusan Proyek (perlu diputuskan sebelum/awal penulisan)

| ID | Topik | Pertanyaan / Caveat | Prio | Status |
|---|---|---|---|---|
| BL-01 | Bahasa lab | Go vs Python: tulis keduanya di semua bab (biaya 2×) atau pilih satu per bab? Usulan: Python untuk Basic, Go untuk Advanced, keduanya bila murah. **Keputusan:** Python untuk Basic & Intermediate, Go untuk Advanced; bahasa lain ditambah hanya bila murah. | P1 | 🟢 |
| BL-02 | Format penerbitan | Cukup Markdown di GitHub, atau diterbitkan sebagai situs (mkdocs / Docusaurus) agar `<details>` dan Mermaid selalu tampil baik? **Keputusan:** Markdown di GitHub dulu (GitHub merender Mermaid dan `<details>`); tinjau mkdocs-material setelah pilot B01 bila pembaca mengeluh. | P2 | 🟢 |
| BL-03 | Gaya istilah | Seberapa jauh menerjemahkan istilah (mis. "sharding" → "pemecahan data")? Usulan: pertahankan istilah Inggris + penjelasan Indonesia. **Keputusan:** istilah Inggris dipertahankan + penjelasan Indonesia saat pertama muncul; kelola di `GLOSSARY.md`. | P2 | 🟢 |
| BL-04 | Lingkungan pembaca | Pembaca Windows/Mac/Linux, RAM 8 GB? Uji lab Kafka & Elasticsearch yang berat di mesin kecil. **Keputusan:** target minimum 8 GB RAM; lab berat memakai profil compose "ringan" dengan batas memori (lihat BL-19); uji di mesin 8 GB sungguhan. | P1 | 🟢 |
| BL-05 | Lisensi & atribusi | Pilih lisensi konten dan kode; cara mengutip sumber (buku DDIA, blog engineering perusahaan). **Keputusan:** ditunda; wajib dipilih sebelum rilis publik pertama. Aturan atribusi sumber lihat `SOURCES.md`. | P3 | ⚪ |

## B. Caveat Konten (perlu dipikirkan lebih dalam)

| ID | Topik | Pertanyaan / Caveat | Bab terkait | Prio | Status |
|---|---|---|---|---|---|
| BL-06 | Akurasi contoh perusahaan | "Contoh penerapan nyata" harus diverifikasi dari sumber primer (blog engineering, paper). Jangan mengarang detail arsitektur. **Keputusan:** setiap klaim contoh nyata wajib punya sumber primer + tahun; detail yang tak bisa diverifikasi dibuang atau diberi tanda "diperkirakan"; indeks agregator (mis. SD101) tidak boleh jadi sumber kutipan. | Semua | P1 | 🟢 |
| BL-07 | Posisi observability | Dasar di B12, lanjutan di A10. Apakah tracing perlu dimajukan ke Intermediate (I08)? **Keputusan:** pengantar tracing (OpenTelemetry/Jaeger) sebagai "Naik Level" di I08; SLI/SLO, alert, dan chaos tetap di A10. | B12, I08, A10 | P2 | 🟢 |
| BL-08 | Kubernetes | Belum ada di kurikulum. Perlu bab khusus (orkestrasi, autoscaling) atau cukup lampiran? **Keputusan:** bab baru I12 "Orkestrasi Container & Kubernetes Dasar" di Intermediate (sebelum capstone, yang kini I13); total 37 bab. Lab memakai cluster lokal ringan (kind/minikube); uji di mesin 8 GB (BL-04, BL-19). | I06, I12, A08 | P2 | 🟢 |
| BL-09 | Keamanan | Hanya satu bab di Advanced + auth di I13. Cukupkah? Pertimbangkan OWASP dasar sejak Basic. **Keputusan:** "Kotak Keamanan" di bab yang relevan di setiap level (ditambahkan ke LESSON_TEMPLATE & PLAN §4), tanpa bab baru. | B04, I13, A11 | P2 | 🟢 |
| BL-10 | Cloud vs on-prem | Contoh memakai alat open source di Docker; bagaimana memetakan ke layanan cloud (RDS, SQS, S3)? Buat tabel pemetaan. **Keputusan:** satu file bersama `CLOUD_MAPPING.md` (tumbuh seiring bab); tiap bab menambah satu baris "Di cloud". Nama layanan diverifikasi saat menulis bab. | Semua | P2 | 🟢 |
| BL-11 | Machine learning / AI systems | Desain sistem untuk ML (feature store, serving, vector DB, RAG) tidak dicakup. Perlu level tambahan? | — | P3 | 🟡 |
| BL-12 | Data engineering | Data warehouse, OLAP, ETL hanya tersentuh di A07. Perlu bab sendiri? | A07 | P3 | 🟡 |
| BL-13 | Teori vs praktik CAP | CAP sering disalahpahami. Pastikan I04 membahas PACELC dan nuansa "C" di CAP vs "C" di ACID. **Keputusan:** I04 mengajarkan PACELC sebagai materi utama; membedakan "C" CAP (linearizability) dari "C" ACID; CAP dipahami hanya sebagai pilihan C atau A saat terjadi partisi; tambahkan baris mitos di tabel Kesalahan Umum. | I04 | P2 | 🟢 |
| BL-14 | Exactly-once | Klaim "exactly-once" Kafka punya batasan. Verifikasi ulang kondisi yang benar sebelum menulis I05/A07. **Keputusan:** verifikasi ke dokumentasi Kafka terbaru sebelum menulis; ajarkan "effectively once" = at-least-once + consumer idempotent; lab menunjukkan duplikasi; jelaskan batas transaksi Kafka (efek samping eksternal). Status tetap terbuka sampai verifikasi dilakukan saat menulis I05. **Hasil (28-11-2026):** I05 dan A07 mengajarkan efek tepat-sekali (offset dalam transaksi yang sama dengan hasil, atau sink idempotent); lab A07 mengukur 100 duplikat at-least-once vs 0 dengan offset di Postgres. Sumber yang terbaca: artikel Confluent 2017 (sebagian lewat ringkasan); halaman semantik di dokumentasi Kafka tidak bisa dibuka penulis. | I05, A07 | P2 | 🟢 |
| BL-15 | Angka latensi | Angka "latency numbers every programmer should know" sudah usang; tentukan sumber & tahun, tandai sebagai perkiraan. **Keputusan:** CHEATSHEET memakai orde besaran (rentang, bukan angka tepat) + sumber & tahun + tanda "perkiraan"; lab B10 meminta pembaca mengukur beberapa angka di mesinnya sendiri (baca memori, disk, jaringan di host yang sama). | B10, CHEATSHEET | P2 | 🟢 |

## C. Caveat Teknis Lab

| ID | Topik | Pertanyaan / Caveat | Prio | Status |
|---|---|---|---|---|
| BL-16 | Reproduksibilitas | Kunci versi image & dependensi; sediakan `Makefile` / skrip uji otomatis tiap lab (CI via GitHub Actions). **Keputusan:** versi image/dependensi dikunci; tiap lab punya `make test` (smoke test dengan asersi keluaran); GitHub Actions menjalankan lab ringan di setiap PR, lab berat terjadwal/manual. | P2 | 🟢 |
| BL-17 | Simulasi jaringan di Docker Desktop (Windows) | `tc`/`netem` tidak selalu tersedia; evaluasi Toxiproxy sebagai pengganti lintas-platform. **Keputusan:** Toxiproxy jadi default; `tc`/`netem` hanya "Naik Level" opsional di Linux. | P1 | 🟢 |
| BL-18 | Hasil benchmark tidak stabil | Load test di laptop berisik; tentukan cara menyampaikan "tren, bukan angka mutlak". **Keputusan:** langkah pemanasan, ulang N kali (mis. 5), laporkan median + sebaran; ekspektasi ditulis sebagai arah ("sesudah jelas lebih rendah"), bukan angka mutlak; sertakan catatan "cara membaca hasil". | P2 | 🟢 |
| BL-19 | Lab berat | Kafka, Elasticsearch, multi-node DB: sediakan profil "ringan" dan batas memori di compose. **Keputusan:** `docker compose --profile light` dengan `mem_limit` dan mode single-node; kebutuhan RAM ditulis di awal lab; bila tetap tak jalan, sediakan keluaran terekam ("cukup lihat") agar bab tetap bisa dilanjutkan. | P2 | 🟢 |
| BL-20 | Keamanan lab | Jangan commit kredensial; gunakan `.env.example`; peringatkan jangan ekspos port lab ke internet. **Keputusan:** `.env.example` (`.env` di-gitignore); port dipublikasikan hanya ke `127.0.0.1`; spanduk peringatan di README lab; secret scanner (mis. gitleaks) di CI. | P2 | 🟢 |

## D. Pedagogi & Evaluasi

| ID | Topik | Pertanyaan / Caveat | Prio | Status |
|---|---|---|---|---|
| BL-21 | Validasi dengan pembaca nyata | Uji bab pilot (B01) ke 2–3 orang target; ukur waktu pengerjaan & bagian yang membingungkan. **Keputusan:** 2–3 pembaca target mengerjakan B01 dengan pencatatan waktu per bagian + formulir umpan balik (titik macet, apa yang bisa digambar ulang); revisi template sebelum menulis B02+. Formulir: `PILOT_FEEDBACK_FORM.md` (draf). Draf B01 sudah ada di `01-basic/01-cara-berpikir-system-design/`, tetapi lab belum diuji (Docker engine tidak berjalan saat ditulis) sehingga pilot belum bisa dimulai. **Pembaruan 28-11-2026:** atas keputusan pemilik proyek, seluruh 37 bab (B01–B12, I01–I13, A01–A12) ditulis sebelum pilot. Lab B01 kini sudah dijalankan penulis (bug `--no-deps` diperbaiki). Pilot dengan 2–3 pembaca tetap belum dilakukan; revisi template yang mungkin muncul dari pilot akan berdampak ke semua bab. | P1 | 🔵 |
| BL-22 | Tingkat kesulitan A04–A06 | Saga/Raft/Dynamo berat untuk lulusan SMA+3 tahun. Perlu "jalur ringan" (analogi + tanpa kode Raft) dan "jalur dalam"? **Keputusan:** dua jalur, Jalur Ringan (analogi, diagram, menjalankan etcd yang sudah ada, tanpa mengimplementasikan Raft) dan Jalur Dalam (mini-Raft / KV store); pembaca memilih. Jalur Ringan juga menjadi dasar jalur cepat (BL-43). | P1 | 🟢 |
| BL-23 | Wawancara tiruan | Bagaimana pembaca berlatih sendirian? Pertimbangkan prompt untuk AI sebagai pewawancara + rubrik penilaian. | P3 | 🟡 |
| BL-24 | Anki / flashcard | Format ekspor otomatis dari tabel flashcard ke CSV Anki. | P3 | 🟡 |
| BL-25 | Bahasa inklusif | Hindari asumsi latar belakang (mis. istilah kuliah). Cek ulang tiap analogi agar dikenal pembaca SMA/SMK. **Keputusan:** daftar periksa ditambahkan ke kedua template + diverifikasi lewat formulir pilot. | P2 | 🟢 |

## E. Ide Masa Depan (di luar v1.0)

| ID | Ide | Status |
|---|---|---|
| BL-26 | Level 4 "Spesialisasi": ML systems, data platform, game backend, fintech | ⚪ |
| BL-27 | Pustaka diagram interaktif / simulator (mis. simulasi cache & load balancer di browser) | ⚪ |
| BL-28 | Versi bahasa Inggris | ⚪ |
| BL-29 | Komunitas: diskusi mingguan, sesi review desain bersama | ⚪ |
| BL-30 | Bank pertanyaan wawancara terpisah, dikelompokkan per perusahaan/peran | ⚪ |

## F. Hasil Analisis Sumber (system-design-primer, system-design-101, karanpratapsingh)

Lihat [SOURCES.md](SOURCES.md) dan [COVERAGE.md](COVERAGE.md). Topik kecil dilebur ke bab yang ada (bukan bab baru).

| ID | Topik | Tindakan | Bab terkait | Prio | Status |
|---|---|---|---|---|---|
| BL-31 | Matematika availability | Tambah "nines", availability seri vs paralel, fail-over active-passive/active-active. **Keputusan:** dilebur ke B09 dan A08 (tercatat di PLAN); isi ditulis bersama bab. | B09, A08 | P2 | 🟢 |
| BL-32 | Unique ID generation | Tambah (auto-increment, UUID, Snowflake-style, kolisi). **Keputusan:** dilebur ke B10 (dengan rujukan di I02). | B10, I02 | P2 | 🟢 |
| BL-33 | Kosakata konsistensi | Weak/eventual/strong secara eksplisit; ACID vs BASE. **Keputusan:** dilebur ke I04. | I04 | P2 | 🟢 |
| BL-34 | Event sourcing & CQRS | Tambah sebagai bagian/"Naik Level". **Keputusan:** "Naik Level" di I05. | I05 | P2 | 🟢 |
| BL-35 | Geohash & quadtree | "Naik Level" untuk pencarian lokasi; dibutuhkan studi kasus ride-hailing. **Keputusan:** "Naik Level" di I13, dipakai di studi kasus ride-hailing. | I13, A12 | P2 | 🟢 |
| BL-36 | Dasar storage | Block/file/object storage, RAID; HDFS cukup disebut. **Keputusan:** satu tabel perbandingan block/file/object + catatan "Naik Level" (RAID sebagai sidebar singkat) di I10. | I10 | P3 | 🟢 |
| BL-37 | API gateway & orkestrasi vs koreografi | Tambah di bab microservices/komunikasi. **Keputusan:** API gateway + orkestrasi vs koreografi di I06; GraphQL di I07. | I06, I07 | P2 | 🟢 |
| BL-38 | Perluas bank studi kasus | Web crawler, top-K/autocomplete, Dropbox; stock exchange opsional. **Keputusan:** semua empat ditambahkan; web crawler dan top-K/autocomplete di Intermediate, Dropbox dan bursa saham (opsional) di Advanced. | Bank kasus (PLAN §9) | P2 | 🟢 |
| BL-39 | Varian template studi kasus | Kerangka Karan + metode 4 langkah Primer; bottleneck sebagai pertanyaan. **Keputusan:** file terpisah `CASE_STUDY_TEMPLATE.md` (draf sudah dibuat, menunggu tinjauan) | LESSON_TEMPLATE | P1 | 🔵 |
| BL-40 | Kotak "Bandingkan sumber" | 2–3 tautan + satu kalimat beda pendapat/usang, per bab. **Keputusan:** di bagian 12 "Lanjut Belajar" pada LESSON_TEMPLATE (sudah ada sebagai bagian 8 di CASE_STUDY_TEMPLATE). | LESSON_TEMPLATE | P2 | 🟢 |
| BL-41 | Verifikasi lisensi | Konfirmasi lisensi repo Karan; patuhi CC BY-NC-ND pada SD101 (hanya tautkan). **Hasil:** file LICENSE repo Karan = CC BY-NC-ND 4.0 (sama dengan SD101); Primer = CC BY 4.0 (menurut README; GitHub API melaporkan NOASSERTION untuk ketiganya). Karan & SD101: hanya tautkan. | Semua | P1 | 🟢 |
| BL-42 | Verifikasi isi penuh sumber | Baca penuh panduan SD101 / studi kasus Karan; ditunda sampai dibutuhkan per bab | Semua | P3 | ⚪ |
| BL-43 | Jalur cepat | Jalur belajar pendek berdasarkan tabel jadwal Primer; terkait BL-22 | PLAN §11 | P3 | 🟡 |

---

## G. Platform Belajar Mandiri (lihat folder [platform/](platform/README.md))

Rencana platform (daftar, login, kelas percobaan dengan VM sementara). Detail opsi dan rekomendasi: [platform/08-keputusan-terbuka.md](platform/08-keputusan-terbuka.md).

| ID | Topik | Pertanyaan | Prio | Status |
|---|---|---|---|---|
| BL-44 | Bangun, beli, atau hibrida | Putuskan setelah spike; mulai dengan sandbox driver agar bisa berpindah | P1 | 🟡 |
| BL-45 | Backend sandbox MVP | Usulan: VM penuh via API cloud + pool hangat; microVM di fase 3 | P1 | 🟡 |
| BL-46 | Hosting dan wilayah | Pilih berdasarkan hasil spike: API/jaringan, latensi dari Indonesia, tarif | P1 | 🟡 |
| BL-47 | Teknologi | Modular monolith, PostgreSQL, Redis, xterm.js; bahasa menurut keahlian tim | P2 | 🟡 |
| BL-48 | Autentikasi | Email + kata sandi terverifikasi, login sosial opsional, pustaka/layanan teruji | P1 | 🟡 |
| BL-49 | Kebijakan trial dan anti-abuse | 1 trial/kelas/akun, 30+15 menit, undangan saat pilot | P1 | 🟡 |
| BL-50 | Spike teknis | Isi tabel di platform/03-opsi-sandbox.md bagian 3.5 | P1 | 🟡 |
| BL-51 | Hukum dan privasi | Kebijakan privasi, syarat penggunaan, tinjauan pelindungan data pribadi | P2 | 🟡 |
| BL-52 | Model bisnis | Tunda sampai ada data penggunaan | P3 | ⚪ |
| BL-53 | Format konten kelas | Hasilkan definisi kelas dari bab kurikulum agar satu sumber kebenaran | P2 | 🟡 |
| BL-54 | Platform sebagai studi kasus | Tulis setelah fase 1 memakai data nyata | P3 | ⚪ |

---

## H. Caveat dari Penulisan Bab (28-11-2026)

| ID | Topik | Pertanyaan / Caveat | Bab terkait | Prio | Status |
|---|---|---|---|---|---|
| BL-55 | Lab I12 belum pernah dijalankan | Pengunduhan kind/kubectl tidak diizinkan di lingkungan penulis, sehingga lab Kubernetes I12 ditulis tanpa dijalankan (status bab 🔴). Perlu dijalankan di mesin dengan kind atau minikube, lalu hasilnya diisi. | I12 | P1 | 🟡 |
| BL-56 | MinIO diganti SeaweedFS | Tag image MinIO yang dikunci tidak bisa diunduh saat lab I10 diuji; lab memakai SeaweedFS (kompatibel S3) dan PLAN serta CLOUD_MAPPING disesuaikan. Tinjau ulang kalau MinIO kembali tersedia dengan tag yang stabil. | I10 | P3 | 🟢 |
| BL-57 | Uji semua lab di mesin bersih 8 GB | Semua lab dijalankan penulis di container Linux dengan Docker 29.9, bukan di Docker Desktop Windows/Mac dengan RAM 8 GB. Lab terberat: I05/A07 (Kafka), I11 (OpenSearch), A10 (Jaeger). Angka performa (A05, A09) akan berbeda di disk dan CPU lain. | Semua, terutama I05, I11, A05, A07, A09, A10 | P1 | 🟡 |
| BL-58 | Sumber yang hanya terbaca sebagian | Beberapa sumber hanya terbaca abstrak atau ringkasannya: "The Tail at Scale" (A09, ACM 403), makalah Sagas (A04), O'Neil LSM-Tree (A05), sebagian dokumentasi Flink dan PostgreSQL SELECT (A07, A12). Klaim terkait sudah diberi label keyakinan; baca teks lengkap sebelum rilis. | A04, A05, A07, A09, A12 | P2 | 🟡 |
| BL-59 | Kotak "Bandingkan sumber" Level 3 | Judul bagian di Karan dan SD101 untuk bab A01–A12 sebagian besar belum diverifikasi (ditandai *perlu verifikasi*). Lanjutan BL-42. | A01–A12 | P3 | ⚪ |

## Cara Menangani Item Backlog
1. Pilih item P1 dulu → putuskan → catat keputusan di kolom status atau tautkan ke ADR singkat.
2. Item yang memengaruhi bab dirujuk di bab terkait: `> Lihat BL-xx`.
3. Tinjau backlog di setiap *review pekan* (setiap 4 bab).
