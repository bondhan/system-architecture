# 2. Arsitektur

> Langkah **Gambar**: mulai dari yang paling sederhana yang memenuhi kebutuhan, lalu tambah komponen hanya bila perlu.

## 2.1 Versi 0: Yang Paling Sederhana
Satu aplikasi web + satu database + pembuatan VM lewat API penyedia cloud. Cukup untuk menguji gagasan dengan puluhan pengguna. Patah pertama: **waktu pembuatan VM** (puluhan detik) dan **biaya VM yang menganggur**. Karena itu versi 1 menambah *pool hangat* dan *reaper*.

## 2.2 Versi 1: Arsitektur MVP

```mermaid
flowchart TB
    subgraph Klien
        B[Browser<br/>halaman kelas + xterm.js]
    end

    subgraph Control["Control Plane (modular monolith)"]
        WEB[Web App]
        API[API<br/>identity · katalog · sesi · progres · admin]
        ORCH[Orchestrator<br/>pool manager · admission control · reaper]
        GW[Terminal Gateway<br/>WebSocket ⇄ SSH]
    end

    subgraph Data
        PG[(PostgreSQL)]
        RD[(Redis<br/>antrean · rate limit · lock)]
    end

    subgraph SandboxNet["Jaringan Sandbox (privat, terisolasi)"]
        VM1[VM lab 1]
        VM2[VM lab 2]
        PX[Egress Proxy<br/>allowlist]
        MIR[Registry/Package Mirror]
    end

    CLOUD[(API Cloud / Hypervisor)]

    B -- HTTPS --> WEB
    B -- HTTPS --> API
    B -- "WSS terminal" --> GW
    API --> PG
    API --> RD
    API --> ORCH
    ORCH --> CLOUD
    CLOUD --> VM1
    CLOUD --> VM2
    GW -- "SSH (kunci sementara)" --> VM1
    GW --> VM2
    VM1 --> PX --> Internet((Internet))
    VM1 --> MIR
```

### Komponen

| Komponen | Tugas | Catatan |
|---|---|---|
| **Web App** | Landing, daftar, login, dasbor, halaman kelas (panduan kiri, terminal kanan) | Terminal memakai pustaka xterm.js |
| **API (modular monolith)** | Modul: `identity`, `katalog`, `sesi`, `progres`, `admin`. Satu deployable, batas modul jelas | Pecah menjadi service hanya bila angka menuntut (I06) |
| **Orchestrator** | (1) menjaga **pool hangat** VM siap pakai, (2) **admission control** (batas global dan antrean), (3) **reaper** yang menghancurkan VM melewati TTL/idle, (4) rekonsiliasi: VM yatim di cloud yang tidak ada di database dihancurkan | Bisa berupa worker terpisah dalam kode yang sama |
| **Terminal Gateway** | Menerima WebSocket dari browser, memeriksa token sesi, membuka SSH ke VM dengan kunci sementara, meneruskan byte dua arah | VM **tidak** punya IP publik; hanya gateway yang bisa menjangkaunya |
| **PostgreSQL** | Pengguna, kelas, sesi lab, progres, audit | Sumber kebenaran |
| **Redis** | Antrean permintaan, rate limit, lock sesi, hitungan kuota cepat | Dapat hilang tanpa merusak data (rekonstruksi dari Postgres) |
| **Egress Proxy** | Satu-satunya jalan keluar VM ke internet; hanya domain yang diizinkan | Dokumen 4 |
| **Mirror** | Cermin paket/registri image agar VM tidak mengunduh dari internet bebas | Mempercepat dan mengamankan |
| **Image VM "emas"** | Image terpasang Docker, Compose, dan image Docker lab yang sudah ditarik sebelumnya (mis. `python:3.12.7-slim-bookworm`) | Dibangun otomatis, berversi |

## 2.3 Alur Utama

### Alur A: Daftar dan Login
```mermaid
sequenceDiagram
    participant U as Pengguna
    participant API
    participant DB as Postgres
    participant M as Layanan Email
    U->>API: POST /daftar (email, kata sandi, token captcha)
    API->>DB: simpan pengguna (belum terverifikasi, hash kata sandi)
    API->>M: kirim tautan verifikasi (token sekali pakai, kedaluwarsa)
    U->>API: GET /verifikasi?token=...
    API->>DB: tandai terverifikasi
    U->>API: POST /masuk
    API-->>U: cookie sesi (HttpOnly, Secure, SameSite)
```

### Alur B: Mulai Kelas Percobaan
```mermaid
sequenceDiagram
    participant U as Browser
    participant API
    participant O as Orchestrator
    participant P as Pool VM
    participant G as Terminal Gateway
    U->>API: POST /sesi-lab (kelas = b01-trial)
    API->>API: cek kuota, verifikasi email, rate limit
    API->>O: minta sandbox
    alt ada VM hangat
        O->>P: ambil 1 VM, beri label sesi
    else pool kosong, kapasitas tersedia
        O->>P: buat VM baru (lambat)
    else kapasitas penuh
        O-->>API: antre (posisi + estimasi)
    end
    O-->>API: VM siap (alamat privat + kunci sementara)
    API-->>U: token terminal sekali pakai
    U->>G: WSS /terminal?token=...
    G->>P: SSH ke VM
    G-->>U: terminal terbuka
```

### Alur C: Berakhirnya Sesi
Pemicu: pengguna menekan "Selesai", waktu habis (TTL), idle melewati batas, admin menghentikan, atau error.
1. Orchestrator mengubah status sesi menjadi `EXPIRING`, gateway menutup WebSocket.
2. VM dihancurkan (bukan dipakai ulang; VM yang sudah dipakai pengguna dianggap tidak tepercaya).
3. Status akhir, alasan akhir, dan lama pakai dicatat untuk biaya dan analisis.
4. Pool diisi ulang agar jumlah VM hangat kembali ke target.

## 2.4 State Machine Sesi Lab

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> QUEUED: kapasitas penuh
    REQUESTED --> PROVISIONING: kapasitas ada
    QUEUED --> PROVISIONING: slot kosong
    QUEUED --> CANCELLED: pengguna batal / kedaluwarsa antre
    PROVISIONING --> READY: VM siap + cek kesehatan lulus
    PROVISIONING --> FAILED: gagal / timeout
    READY --> ACTIVE: terminal tersambung
    READY --> EXPIRING: tidak pernah tersambung
    ACTIVE --> EXPIRING: selesai / TTL / idle / admin
    FAILED --> [*]
    CANCELLED --> [*]
    EXPIRING --> DESTROYED: VM dihapus
    DESTROYED --> [*]
```

Aturan: hanya transisi di atas yang sah, dan setiap transisi dicatat. Sesi `FAILED` karena infrastruktur **tidak** mengurangi kuota pengguna.

## 2.5 Kegagalan dan Penanganannya (langkah **Timbang**)

| Pertanyaan | Dampak | Penanganan |
|---|---|---|
| Orchestrator mati di tengah? | VM yatim terus berbiaya | Rekonsiliasi berkala; semua VM diberi label `sesi_id` dan `kedaluwarsa_pada`; VM melewati batas dihancurkan oleh pekerja pembersih terpisah |
| API cloud lambat atau menolak? | Sesi gagal dibuat | Retry dengan backoff, lalu `FAILED` tanpa memotong kuota; kill switch bila berulang |
| Lonjakan pendaftaran? | Biaya dan antrean membengkak | Admission control, antrean dengan estimasi, batas harian, kill switch |
| Gateway mati? | Terminal terputus | Pengguna menyambung ulang ke sesi yang sama selama VM masih ada (gateway tanpa state per sesi; state di Redis/Postgres) |
| Database mati? | Tidak bisa login/mulai sesi | Backup berkala, pemulihan terdokumentasi; sesi aktif tetap jalan sampai TTL |
| VM macet tak merespons? | Pengguna terjebak | Cek kesehatan berkala; tombol "mulai ulang lab" membuat VM baru |
| Pengguna menutup tab? | VM menganggur | Idle timer (tanpa input N menit) dan TTL tegas |

## 2.6 Mengapa Bukan Microservices (dulu)
Satu tim kecil, beban belum terbukti, dan komponen yang berbeda profil beban (gateway terminal) cukup dipisah sebagai proses sendiri tanpa memecah domain. Syarat untuk memecah lebih lanjut: angka kapasitas di dokumen 6 menuntutnya, atau tim bertambah. Keputusan ini selaras dengan I06.
