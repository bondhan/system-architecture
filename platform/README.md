# Platform Belajar Mandiri (Self-Service Learning Platform)

> Folder ini berisi **rencana** platform web tempat pembaca bisa mendaftar, login, lalu mencoba kelas percobaan (*trial class*) dengan lingkungan praktik sungguhan: sebuah VM sementara yang dibuat otomatis, tempat mereka menjalankan perintah lewat terminal di browser.
> Ini terpisah dari kurikulum di folder `learning/01-basic/`, `02-intermediate/`, `03-advanced/`. Kurikulum adalah **isi**; folder ini adalah **wadah**.
> Status: 🟡 perencanaan. Belum ada kode. Semua angka biaya dan kapasitas adalah asumsi yang harus diganti data nyata.

## Mengapa Platform Ini

Lab kurikulum berjalan di Docker di mesin pembaca. Itu menimbulkan tiga masalah yang sudah tercatat di backlog:
- Mesin pembaca bervariasi dan kadang lemah (BL-04, BL-19).
- Simulasi jaringan sulit di Windows (BL-17).
- Pemasangan Docker menjadi penghalang sebelum pembaca sempat merasakan manfaatnya.

Platform ini memberi **lingkungan siap pakai satu klik**: daftar, login, klik "Coba kelas", lalu terminal terbuka dengan lab B01 sudah siap. Tidak ada yang perlu dipasang.

## Daftar Dokumen

| # | Dokumen | Isi |
|---|---|---|
| 1 | [01-kebutuhan.md](01-kebutuhan.md) | Persona, user story, requirement fungsional dan non-fungsional, di luar cakupan, metrik sukses |
| 2 | [02-arsitektur.md](02-arsitektur.md) | Komponen, diagram, alur utama, state machine sesi lab |
| 3 | [03-opsi-sandbox.md](03-opsi-sandbox.md) | Perbandingan cara membuat VM/lingkungan sementara dan rekomendasi |
| 4 | [04-keamanan-dan-penyalahgunaan.md](04-keamanan-dan-penyalahgunaan.md) | Model ancaman, isolasi, batasan jaringan, kuota, anti-abuse |
| 5 | [05-data-dan-api.md](05-data-dan-api.md) | Model data, endpoint API, format definisi pelajaran |
| 6 | [06-kapasitas-dan-biaya.md](06-kapasitas-dan-biaya.md) | Estimasi kapasitas dengan metode "Hitung" dari B01, model biaya |
| 7 | [07-peta-jalan.md](07-peta-jalan.md) | Fase kerja, tonggak, kriteria selesai, risiko |
| 8 | [08-keputusan-terbuka.md](08-keputusan-terbuka.md) | Keputusan yang masih perlu diambil, opsi, rekomendasi |

## Ringkasan Satu Halaman

```mermaid
flowchart LR
    U[Pengguna] --> W[Web App<br/>daftar, login, kelas]
    W --> A[API<br/>modular monolith]
    A --> DB[(Postgres)]
    A --> Q[(Redis<br/>antrean, rate limit)]
    A --> O[Orchestrator<br/>pool + TTL + admission]
    O --> S[Sandbox VM<br/>lab siap pakai]
    U -- "terminal (WebSocket)" --> G[Terminal Gateway]
    G --> S
```

**Prinsip rancangan** (diambil dari kurikulum kita sendiri):
1. **Mulai sederhana.** Modular monolith, satu database, satu jenis sandbox. Pecah hanya bila angka menuntut (B01, I06).
2. **Angka dulu.** Kapasitas dan biaya dihitung sebelum memilih teknologi (dokumen 6).
3. **Isolasi di level VM.** Pengguna asing menjalankan perintah bebas, jadi batasnya harus kuat (dokumen 3 dan 4).
4. **Semua yang sementara harus punya batas umur.** Setiap VM punya TTL; tidak ada yang hidup selamanya.
5. **Tradeoff tertulis.** Setiap keputusan penting dicatat di dokumen 8 beserta alternatifnya.

## Hubungan dengan Kurikulum
- Kelas percobaan pertama = **lab B01** (layanan Python di Docker + load test). Lihat `01-basic/01-cara-berpikir-system-design/lab/`.
- Platform ini juga **bahan studi kasus** untuk kurikulum itu sendiri (BL-54): ia memuat antrean, rate limiting, autoscaling, isolasi, dan biaya.
- Keputusan platform dicatat di [BACKLOG.md](../learning/BACKLOG.md) bagian G (BL-44 dan seterusnya).
