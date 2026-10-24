# 1. Kebutuhan

> Langkah **Tanya** dari kerangka Tanya → Hitung → Gambar → Timbang. Asumsi ditandai **(A)** dan harus dikoreksi.

## 1.1 Persona

| Persona | Deskripsi | Yang dibutuhkan |
|---|---|---|
| **Pembelajar** | Lulusan SMA/SMK yang bekerja di IT ±3 tahun, atau lulusan S1 non-IT. Mungkin tidak punya laptop kuat atau belum memasang Docker | Mencoba praktik tanpa instalasi, panduan jelas, tidak takut merusak |
| **Admin / pengelola** | Penulis kurikulum (kamu) | Melihat penggunaan, mematikan sesi bermasalah, mengelola pelajaran, mengontrol biaya |
| **Pelaku penyalahgunaan** | Pengguna yang ingin memakai VM gratis untuk menambang kripto, spam, atau serangan | (Dihalangi; lihat dokumen 4) |

## 1.2 User Story (MVP)

| ID | Sebagai | Saya ingin | Agar |
|---|---|---|---|
| US-1 | Pengunjung | Mendaftar dengan email dan kata sandi | Memiliki akun |
| US-2 | Pengunjung | Memverifikasi email saya | Akun saya sah dan penyalahgunaan berkurang |
| US-3 | Pengguna | Login dan logout, serta mereset kata sandi | Mengakses akun dengan aman |
| US-4 | Pengguna | Melihat daftar kelas dan kelas percobaan | Memilih yang mau dicoba |
| US-5 | Pengguna | Menekan "Mulai kelas percobaan" dan mendapat terminal dalam waktu singkat | Langsung praktik tanpa memasang apa pun |
| US-6 | Pengguna | Membaca panduan langkah di samping terminal | Tahu apa yang harus diketik |
| US-7 | Pengguna | Melihat sisa waktu sesi dan memperpanjang sekali | Tidak terkejut saat sesi berakhir |
| US-8 | Pengguna | Mengakhiri sesi sendiri | Tidak membuang kuota |
| US-9 | Pengguna | Menyimpan progres (langkah selesai) | Melanjutkan kelak, walau VM sudah dihapus |
| US-10 | Pengguna | Mengisi umpan balik singkat setelah sesi | Membantu memperbaiki kelas |
| US-11 | Admin | Melihat sesi aktif dan mematikannya | Mengendalikan biaya dan penyalahgunaan |
| US-12 | Admin | Menutup pendaftaran atau trial sementara (kill switch) | Menghadapi lonjakan atau serangan |

## 1.3 Requirement Fungsional (MVP)
- Registrasi, verifikasi email, login, logout, reset kata sandi.
- Katalog kelas; satu kelas percobaan (B01).
- Membuat sandbox VM sesuai definisi kelas, menampilkan terminal di browser.
- Panduan langkah berdampingan dengan terminal, disertai pengecekan hasil langkah (opsional di MVP, wajib di fase 2).
- Batas waktu sesi, batas idle, penghancuran otomatis.
- Kuota per akun (jumlah trial, sesi bersamaan).
- Panel admin minimal: daftar sesi, tombol hentikan, kill switch.

## 1.4 Requirement Non-Fungsional (target awal, dalam angka) **(A)**

| Aspek | Target | Alasan |
|---|---|---|
| Waktu dari klik "Mulai" sampai terminal siap (p95) | ≤ 20 detik dengan pool hangat; ≤ 90 detik tanpa pool | Pengguna meninggalkan halaman bila menunggu lama |
| Ketersediaan web dan login | 99,5% per bulan | Layanan percobaan; bukan sistem kritis |
| Durasi sesi trial | 30 menit, perpanjangan satu kali 15 menit; batas idle 10 menit | Mengendalikan biaya |
| Sesi bersamaan per akun | 1 | Mencegah monopoli sumber daya |
| Trial per akun | 1 kali per kelas (di MVP) | Mengendalikan biaya |
| Sesi bersamaan global | Dibatasi oleh *admission control*; kelebihan masuk antrean dengan estimasi waktu tunggu | Biaya terbatas |
| Latency ketikan di terminal (p95) | ≤ 150 ms dari wilayah pengguna **(A)** | Terminal terasa responsif |
| Data pengguna | Hanya yang perlu: email, hash kata sandi, progres | Privasi, minimalisasi |
| Isolasi | Tidak ada sesi yang bisa membaca atau menjangkau sesi lain atau sistem internal | Keamanan (dokumen 4) |
| Biaya per trial | Terukur dan dibatasi (anggaran bulanan sebagai plafon keras) | Hindari tagihan tak terduga |
| Dapat dipulihkan | Bila VM mati di tengah sesi, pengguna bisa memulai ulang tanpa menghabiskan kuota | Kegagalan infrastruktur bukan salah pengguna |

## 1.5 Di Luar Cakupan (MVP)
- Pembayaran, langganan, sertifikat.
- Kelas langsung dengan instruktur, forum, komentar.
- Penyimpanan permanen file pengguna di VM (VM sengaja sementara).
- Banyak wilayah (multi-region) dan banyak penyedia cloud.
- Aplikasi mobile; cukup web yang responsif.
- Pengeditan kode berbasis IDE penuh di browser (hanya terminal dan panduan).

## 1.6 Metrik Sukses **(A)**
| Metrik | Target awal |
|---|---|
| Konversi: daftar → mulai trial | ≥ 50% |
| Penyelesaian trial (mencapai langkah akhir) | ≥ 40% |
| Waktu sampai terminal siap (p95) | sesuai 1.4 |
| Sesi gagal karena infrastruktur | < 2% |
| Biaya rata-rata per trial | di bawah plafon yang ditetapkan di dokumen 6 |
| Skor kejelasan pada umpan balik | ≥ 4 dari 5 |

## 1.7 Pertanyaan Klarifikasi yang Belum Terjawab
Dicatat di [08-keputusan-terbuka.md](08-keputusan-terbuka.md): target jumlah pengguna, anggaran bulanan, penyedia hosting, apakah akan berbayar kelak, dan bahasa antarmuka.
