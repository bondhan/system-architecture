# 5. Model Data dan API

> Rancangan awal untuk MVP. Nama tabel dan endpoint bisa berubah saat implementasi.

## 5.1 Model Data

```mermaid
erDiagram
    PENGGUNA ||--o{ SESI_LAB : memulai
    PENGGUNA ||--o{ PROGRES : memiliki
    PENGGUNA ||--o{ TOKEN_VERIFIKASI : menerima
    KELAS ||--o{ LANGKAH : berisi
    KELAS ||--o{ SESI_LAB : dijalankan_di
    SESI_LAB ||--o{ PROGRES : mencatat
    SESI_LAB ||--o{ UMPAN_BALIK : menerima
    PENGGUNA ||--o{ LOG_AUDIT : menghasilkan

    PENGGUNA {
        uuid id PK
        string email UK
        string hash_sandi
        bool email_terverifikasi
        string peran "pelajar | admin"
        string status "aktif | ditangguhkan"
        timestamp dibuat_pada
    }
    KELAS {
        string id PK "mis. b01-trial"
        string judul
        string versi
        string spesifikasi_sandbox "ukuran + versi image"
        int durasi_menit
        bool trial
    }
    LANGKAH {
        string id PK
        string kelas_id FK
        int urutan
        string judul
        string isi_markdown
        string pengecekan "opsional: skrip validasi"
    }
    SESI_LAB {
        uuid id PK
        uuid pengguna_id FK
        string kelas_id FK
        string status "REQUESTED..DESTROYED"
        string alasan_akhir
        string sandbox_id
        timestamp diminta_pada
        timestamp siap_pada
        timestamp kedaluwarsa_pada
        timestamp dihancurkan_pada
    }
    PROGRES {
        uuid id PK
        uuid pengguna_id FK
        string langkah_id FK
        uuid sesi_id FK
        timestamp selesai_pada
    }
    UMPAN_BALIK {
        uuid id PK
        uuid sesi_id FK
        int skor_kejelasan
        string catatan
    }
    TOKEN_VERIFIKASI {
        uuid id PK
        uuid pengguna_id FK
        string hash_token
        string jenis "verifikasi_email | reset_sandi"
        timestamp kedaluwarsa_pada
        timestamp dipakai_pada
    }
    LOG_AUDIT {
        uuid id PK
        uuid pengguna_id FK
        string aksi
        string detail
        timestamp waktu
    }
```

Catatan desain:
- Token verifikasi **disimpan sebagai hash**, bukan teks asli.
- `SESI_LAB.status` hanya boleh berubah lewat state machine (dokumen 2.4).
- Satu indeks unik parsial: maksimal **satu sesi aktif per pengguna** (status bukan `DESTROYED/FAILED/CANCELLED`).
- Progres menempel ke pengguna dan langkah, bukan ke VM, sehingga bertahan setelah VM dihapus.

## 5.2 Endpoint API (MVP)

| Metode | Path | Fungsi | Auth |
|---|---|---|---|
| POST | `/api/daftar` | Registrasi (email, kata sandi, captcha) | Tidak |
| GET | `/api/verifikasi` | Verifikasi email lewat token | Tidak |
| POST | `/api/masuk` | Login, menetapkan cookie sesi | Tidak |
| POST | `/api/keluar` | Logout | Ya |
| POST | `/api/lupa-sandi` · `/api/reset-sandi` | Reset kata sandi | Tidak |
| GET | `/api/saya` | Profil dan kuota tersisa | Ya |
| GET | `/api/kelas` | Daftar kelas | Opsional |
| GET | `/api/kelas/{id}` | Detail kelas dan langkah | Ya |
| POST | `/api/sesi-lab` | Mulai sesi (idempoten per pengguna: bila sudah ada sesi aktif, kembalikan sesi itu) | Ya |
| GET | `/api/sesi-lab/{id}` | Status, posisi antrean, sisa waktu | Ya (pemilik) |
| POST | `/api/sesi-lab/{id}/perpanjang` | Perpanjang sekali | Ya (pemilik) |
| DELETE | `/api/sesi-lab/{id}` | Akhiri sesi | Ya (pemilik) |
| POST | `/api/sesi-lab/{id}/token-terminal` | Token sekali pakai untuk WebSocket | Ya (pemilik) |
| POST | `/api/sesi-lab/{id}/langkah/{langkah}/cek` | Jalankan pengecekan langkah di VM | Ya (pemilik) |
| POST | `/api/sesi-lab/{id}/umpan-balik` | Kirim umpan balik | Ya (pemilik) |
| GET | `/admin/sesi` · POST `/admin/sesi/{id}/hentikan` | Lihat dan hentikan sesi | Admin |
| POST | `/admin/kill-switch` | Tutup pendaftaran/trial sementara | Admin |
| GET | `/healthz` | Kesehatan layanan | Tidak |

Prinsip dari kurikulum yang dipakai di sini (B04): sumber daya dan kata kerja HTTP yang konsisten, kode status yang benar, **idempotensi** pada pembuatan sesi (klik dua kali tidak membuat dua VM), dan error yang seragam.

WebSocket: `WSS /terminal?token=...` (gateway; bukan bagian API biasa).

## 5.3 Definisi Kelas (konten sebagai kode)

Konten kelas ditulis sebagai berkas di repositori sehingga bisa direview dan diberi versi, lalu dimuat ke database saat deploy.

```yaml
id: b01-trial
judul: "B01 — Cara Berpikir System Design (Percobaan)"
versi: "0.1.0"
trial: true
durasi_menit: 30
sandbox:
  ukuran: kecil            # 1 vCPU, 2 GB (A)
  image: lab-b01@versi-1   # image emas berversi
langkah:
  - id: jalankan-layanan
    judul: "Jalankan layanan"
    isi: |
      Dari folder lab, jalankan:
      docker compose up -d --build --wait
    cek: "curl -fs localhost:8080/health"      # dijalankan di VM; kode keluar 0 = lulus
  - id: ukur-kapasitas
    judul: "Ukur kapasitas"
    isi: |
      ...
    cek: "test -s ~/hasil/median.txt"
```

Catatan: skrip `cek` dijalankan di dalam VM pengguna oleh agen, dengan batas waktu, dan **hasilnya tidak dipercaya** untuk hal penting (pengguna bisa memalsukannya). Cukup untuk umpan balik belajar, bukan untuk sertifikasi.
