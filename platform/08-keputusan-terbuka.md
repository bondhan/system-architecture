# 8. Keputusan Terbuka

> Bahas satu per satu, seperti saat kita menelusuri backlog. Setiap keputusan: opsi, rekomendasi, alasan. Catat hasilnya di kolom **Keputusan** dan di [BACKLOG.md](../learning/BACKLOG.md) bagian G.
> Prioritas: **P1** menentukan arah (putuskan sebelum fase 0 selesai) · **P2** penting · **P3** bisa menyusul.

| ID | Prio | Topik | Keputusan |
|---|:-:|---|---|
| BL-44 | P1 | Bangun sendiri, beli layanan lab, atau hibrida? | _belum_ |
| BL-45 | P1 | Backend sandbox untuk MVP | _belum_ |
| BL-46 | P1 | Penyedia hosting dan wilayah | _belum_ |
| BL-47 | P2 | Teknologi (bahasa, kerangka kerja, frontend) | _belum_ |
| BL-48 | P1 | Pendekatan autentikasi | _belum_ |
| BL-49 | P1 | Kebijakan trial dan anti-penyalahgunaan | _belum_ |
| BL-50 | P1 | Spike teknis (dokumen 3.5) | _belum_ |
| BL-51 | P2 | Hukum, privasi, syarat penggunaan | _belum_ |
| BL-52 | P3 | Model bisnis setelah trial | _belum_ |
| BL-53 | P2 | Format konten kelas dan pengecekan langkah | _belum_ |
| BL-54 | P3 | Jadikan platform sebagai studi kasus kurikulum | _belum_ |

---

## BL-44: Bangun, Beli, atau Hibrida?

| Opsi | Keunggulan | Kelemahan |
|---|---|---|
| **Bangun semua** | Kendali penuh, belajar mendalam, cocok sebagai studi kasus | Waktu terbanyak, beban operasi dan keamanan di pundak kita |
| **Beli layanan lab pihak ketiga** (tanam/tautkan lab) | Tercepat, keamanan ditangani vendor | Biaya per pengguna, keterbatasan kustomisasi, ketergantungan vendor, belum tentu mendukung Bahasa Indonesia atau alur kita |
| **Hibrida**: bangun aplikasi (akun, kelas, progres), beli atau sewa lapisan sandbox | Kendali atas pengalaman belajar, sandbox tidak perlu dibangun | Perlu integrasi, tetap ada biaya vendor |

**Rekomendasi:** putuskan **setelah spike** (BL-50). Mulai dari bangun penuh dengan *sandbox driver* (dokumen 3.4), karena driver memungkinkan berpindah ke layanan pihak ketiga tanpa menulis ulang aplikasi. Jika spike menunjukkan operasi sandbox terlalu berat, pindah ke hibrida.
*Yang perlu dicek:* produk lab pihak ketiga yang ada (fitur, harga, bahasa, dukungan Docker/VM). Belum diverifikasi.

## BL-45: Backend Sandbox MVP
Opsi dan perbandingan di [03-opsi-sandbox.md](03-opsi-sandbox.md).
**Rekomendasi:** VM penuh via API cloud (opsi D) dengan pool hangat kecil. Alasan: isolasi terkuat untuk pengguna asing ber-`sudo`, Docker berjalan wajar, paling sedikit komponen yang harus dibangun. Tradeoff: biaya per sesi lebih tinggi dan waktu siap lebih lama; ditutup dengan pool hangat dan TTL pendek. Pindah ke microVM pada fase 3 bila angka menuntut.

## BL-46: Hosting dan Wilayah
| Opsi | Catatan |
|---|---|
| Cloud global besar | Layanan lengkap, kuota dan dokumentasi baik, biaya cenderung lebih tinggi |
| Penyedia VM yang lebih murah/sederhana | Biaya lebih rendah, fitur lebih sedikit (jaringan, kontrol akses, API) |
| Penyedia lokal Indonesia | Latensi dan residensi data lebih baik untuk pengguna lokal; API dan fitur bervariasi |
| Server sendiri (bare metal) | Biaya terendah pada skala, opsi microVM, tetapi beban operasi tertinggi |

**Rekomendasi:** pilih berdasarkan hasil spike pada dua kandidat: (1) kemampuan API dan jaringan privat/egress terkontrol, (2) latensi dari Indonesia, (3) tarif dan penagihan per detik/menit/jam. Pastikan ada **batas pengeluaran** yang bisa ditetapkan. Belum ada rekomendasi vendor spesifik karena butuh data.

## BL-47: Teknologi
| Lapisan | Rekomendasi awal | Alasan |
|---|---|---|
| Backend | Python (FastAPI) atau Go | Python selaras dengan lab Basic dan cepat dibangun; Go bagus untuk gateway dan orchestrator |
| Database | PostgreSQL | Relasional, matang, cocok untuk data berstruktur dan batasan unik |
| Redis | Antrean ringan, rate limit, lock | Sederhana |
| Frontend | Aplikasi web biasa dengan xterm.js untuk terminal | Pustaka terminal yang umum dipakai |
| Infrastruktur | Docker Compose di awal, IaC (mis. Terraform) untuk jaringan sandbox | Reproduksibel |
| Antrean pekerjaan | Mulai dengan worker sederhana + Redis; broker lebih berat hanya bila perlu | Hindari komponen berlebihan |

**Rekomendasi:** modular monolith, satu repositori, satu database. Pilih bahasa yang paling nyaman dikuasai tim; tidak ada pilihan "benar" di sini. Putuskan P2.

## BL-48: Autentikasi
| Opsi | Keunggulan | Kelemahan |
|---|---|---|
| Layanan identitas terkelola | Aman, fitur lengkap (MFA, reset, OAuth), cepat | Biaya/ketergantungan, data pengguna di pihak lain |
| Pustaka auth di aplikasi sendiri | Kendali penuh, tanpa vendor | Tanggung jawab keamanan besar; mudah salah |
| Login sosial saja (Google/GitHub) | Tanpa mengelola kata sandi | Tidak semua target pembaca punya/mau akun itu; ketergantungan penyedia |

**Rekomendasi:** email + kata sandi dengan verifikasi, ditambah login sosial opsional, memakai **pustaka/layanan yang sudah teruji**. Jangan menulis algoritma kripto sendiri. Hash kata sandi: algoritma modern (mis. argon2id). Jangan simpan token verifikasi dalam bentuk asli.

## BL-49: Kebijakan Trial dan Anti-Penyalahgunaan
Nilai awal ada di [04 bagian 4.5](04-keamanan-dan-penyalahgunaan.md).
**Rekomendasi:** 1 trial per kelas per akun, 30 menit + 15 perpanjangan, 1 sesi bersamaan, email terverifikasi + captcha, egress allowlist, plafon harian, kill switch. Tentukan juga: apakah trial dibuka untuk semua atau dengan undangan di awal (disarankan **undangan/daftar tunggu** saat pilot untuk mengendalikan biaya).

## BL-50: Spike Teknis
Tabel pertanyaan ada di [03 bagian 3.5](03-opsi-sandbox.md). Kerjakan sebelum memutuskan BL-44 hingga BL-46. Keluaran: tabel terisi + catatan keputusan.

## BL-51: Hukum, Privasi, Syarat Penggunaan
Butuh: kebijakan privasi, syarat penggunaan (larangan penyalahgunaan), prosedur hapus akun, kontak penyalahgunaan, tinjauan kepatuhan pelindungan data pribadi yang berlaku. **Rekomendasi:** konsultasi singkat dengan ahli hukum sebelum peluncuran publik; selama pilot, batasi pada peserta terundang dengan persetujuan jelas.

## BL-52: Model Bisnis Setelah Trial
Opsi: gratis selamanya (edukasi), freemium (trial gratis + kelas berbayar), langganan, pembayaran per kelas. **Rekomendasi:** tunda sampai ada data penggunaan; rancang struktur data agar menambah pembayaran tidak mengubah model sesi.

## BL-53: Format Konten dan Pengecekan Langkah
Rencana di [05 bagian 5.3](05-data-dan-api.md): YAML di repositori, langkah dengan skrip pengecekan yang dijalankan di VM. **Pertanyaan:** apakah panduan langkah cukup berupa Markdown yang sama dengan bab kurikulum (satu sumber kebenaran), atau format terpisah? **Rekomendasi:** hasilkan definisi kelas **dari** bab kurikulum bila memungkinkan agar tidak ada dua salinan yang bisa berselisih.

## BL-54: Platform sebagai Studi Kasus Kurikulum
Platform ini memuat topik antrean, rate limiting, autoscaling, isolasi, biaya, dan observability. **Rekomendasi:** setelah fase 1, tulis `CASE_STUDY_TEMPLATE.md` untuk "Platform lab on-demand" sebagai studi kasus tingkat Intermediate atau Advanced, memakai data nyata dari spike dan pilot.
