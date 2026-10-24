# 4. Keamanan dan Penyalahgunaan

> Kita memberi orang tak dikenal sebuah komputer dengan akses internet dan hak admin, secara gratis. Anggap sebagian dari mereka akan mencoba menyalahgunakannya. Rancang untuk itu sejak awal.

## 4.1 Aset yang Dilindungi
1. Akun dan data pengguna (email, hash kata sandi, progres).
2. Kredensial dan jaringan internal (akun cloud, database, kunci SSH gateway).
3. Anggaran (tagihan cloud).
4. Reputasi (alamat IP kita tidak boleh dipakai menyerang pihak lain).
5. Pengguna lain (sesi mereka tidak boleh bocor).

## 4.2 Model Ancaman

| # | Ancaman | Skenario | Mitigasi |
|---|---|---|---|
| T1 | **Kabur dari sandbox** | Pengguna mengeksploitasi kernel/hypervisor untuk menjangkau host atau VM lain | Isolasi VM (bukan container bersama), host dan image di-patch, VM tidak dipakai ulang antar pengguna, VM di subnet terpisah tanpa rute ke VM lain |
| T2 | **Pencurian kredensial cloud** | Dari dalam VM, pengguna membaca layanan metadata instans untuk mengambil token | Blokir akses ke alamat metadata dari VM, atau wajibkan versi metadata yang aman; **VM tidak diberi peran/identitas cloud** |
| T3 | **Pergerakan lateral** | VM menjangkau database, API internal, atau VM lain | Jaringan sandbox terpisah; aturan firewall menolak semua kecuali lalu lintas dari gateway dan ke proxy/mirror |
| T4 | **Penyalahgunaan egress** | Penambangan kripto, spam email, pemindaian port, DDoS dari VM kita | Egress hanya lewat proxy dengan **allowlist** domain (mirror paket, registri image); blokir port SMTP dan port umum lain; batas bandwidth; TTL pendek |
| T5 | **Kehabisan sumber daya** | Fork bomb, pengisian disk, penggunaan CPU 100% terus-menerus | Ukuran VM tetap dan kecil, batas disk, TTL dan idle timeout, pemantauan CPU berkelanjutan yang memicu penghentian otomatis |
| T6 | **Akun massal / pengulangan trial** | Pengguna membuat banyak akun untuk VM gratis | Verifikasi email, captcha, rate limit per IP, batas trial per akun, deteksi pola (domain email sekali pakai, banyak akun dari satu IP) |
| T7 | **Pembajakan sesi terminal** | Pihak lain menebak URL/token terminal | Token sekali pakai berumur pendek terikat ke pengguna dan sesi; WSS saja; gateway memeriksa kepemilikan |
| T8 | **Serangan web umum** | XSS, CSRF, SQL injection, brute force login | Kerangka kerja dengan perlindungan bawaan, cookie `HttpOnly`/`Secure`/`SameSite`, query berparameter, rate limit login, kunci akun bertahap, header keamanan |
| T9 | **Pengambilalihan akun** | Kebocoran kata sandi, tebak-tebakan | Hash kata sandi dengan algoritma modern berbiaya tinggi (mis. argon2id), pemeriksaan kata sandi yang umum bocor, opsi login sosial/MFA kelak, reset kata sandi lewat token berumur pendek |
| T10 | **Lonjakan biaya** | Serangan atau viral mendadak membuat banyak VM | Admission control, batas global sesi, plafon anggaran dengan peringatan dan **kill switch**, batas harian pendaftaran |
| T11 | **Kebocoran data dari log** | Kata sandi atau token tercatat di log | Jangan mencatat rahasia; redaksi; retensi log terbatas |
| T12 | **Konten ilegal / pelanggaran** | VM dipakai menyimpan atau menyebar konten terlarang | Syarat penggunaan, TTL, tanpa penyimpanan permanen, mekanisme laporan dan penutupan akun |

## 4.3 Lapisan Pertahanan (defense in depth)

```mermaid
flowchart LR
    A[Pengguna] --> B[Captcha + verifikasi email]
    B --> C[Rate limit + kuota]
    C --> D[Admission control]
    D --> E[VM terisolasi hypervisor]
    E --> F[Jaringan privat tanpa IP publik]
    F --> G[Egress via proxy allowlist]
    G --> H[TTL + idle + reaper + kill switch]
```

Tidak ada satu lapisan yang dianggap cukup. Bila satu bocor, lapisan lain membatasi dampaknya.

## 4.4 Aturan Jaringan Sandbox (ringkas)

| Arah | Aturan |
|---|---|
| Gateway → VM | Hanya SSH, hanya dari alamat gateway |
| VM → VM | **Ditolak** |
| VM → jaringan internal (database, API) | **Ditolak** |
| VM → metadata instans cloud | **Ditolak** |
| VM → mirror paket/registri | Diizinkan |
| VM → internet lain | Hanya lewat proxy dengan allowlist; selebihnya ditolak |
| Internet → VM | **Ditolak** (VM tanpa IP publik) |

## 4.5 Kuota dan Rate Limit (nilai awal **(A)**)

| Batas | Nilai awal |
|---|---|
| Pendaftaran per IP | 5 per jam |
| Percobaan login gagal | 5 per 15 menit per akun dan per IP, lalu jeda bertahap |
| Permintaan mulai sesi | 3 per jam per akun |
| Sesi bersamaan per akun | 1 |
| Trial per kelas per akun | 1 |
| Sesi bersamaan global | Ditetapkan dari dokumen 6 |
| Pendaftaran global per hari | Plafon, bisa dinaikkan manual |
| Ukuran VM | Tetap (mis. 1 vCPU, 2 GB RAM, disk kecil) |
| Durasi sesi | 30 menit + 15 menit sekali; idle 10 menit |

## 4.6 Privasi dan Hukum (perlu ditinjau ahlinya)
- Kumpulkan **seminimal mungkin**: email, hash kata sandi, progres, catatan teknis sesi.
- Tulis **kebijakan privasi** dan **syarat penggunaan** (larangan penambangan, spam, serangan) sebelum peluncuran publik.
- Pengguna di Indonesia: tinjau kewajiban di bawah undang-undang pelindungan data pribadi yang berlaku (periksa teks resmi dan konsultasikan; dokumen ini bukan nasihat hukum).
- Tentukan masa retensi data dan prosedur hapus akun.
- Sediakan kontak penyalahgunaan (abuse contact).

## 4.7 Pemantauan Keamanan
- Catat: pendaftaran, login (sukses/gagal), pembuatan dan akhir sesi, penghentian paksa, keputusan admin.
- Peringatan: lonjakan pendaftaran, lonjakan egress ditolak, CPU berkelanjutan tinggi pada banyak VM, biaya harian melewati ambang.
- Latihan insiden ringan: simulasikan "banyak VM menambang" dan latih kill switch.

## 4.8 Daftar Periksa Sebelum Peluncuran Publik
- [ ] VM tidak punya identitas/kredensial cloud; metadata terblokir
- [ ] Egress hanya lewat proxy allowlist; SMTP diblokir
- [ ] VM saling terisolasi; tidak ada rute ke jaringan internal
- [ ] Reaper dan rekonsiliasi teruji (matikan orchestrator, pastikan VM tetap dibersihkan)
- [ ] Plafon anggaran dan kill switch teruji
- [ ] Rate limit dan captcha aktif
- [ ] Hash kata sandi modern; cookie aman; header keamanan
- [ ] Kebijakan privasi dan syarat penggunaan terbit
- [ ] Uji penetrasi dasar atau tinjauan oleh orang lain
