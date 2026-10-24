# 3. Opsi Sandbox: Bagaimana Membuat "VM Sementara"

> Inilah keputusan teknis terpenting. Pengguna asing akan menjalankan **perintah bebas**, termasuk Docker, jadi pilihan isolasi menentukan keamanan dan biaya.

## 3.1 Apa yang Dibutuhkan Lab Kita

Dari lab B01 dan rencana kurikulum:
- **Docker dan Docker Compose** berjalan di dalam lingkungan (B01 memakai `docker compose`).
- Kelas lanjutan: beberapa container, jaringan antar container, simulasi gangguan jaringan (Toxiproxy), kelak cluster lokal ringan (kind/minikube) di I12.
- Pengguna mendapat hak `root`/`sudo` di dalam lingkungannya, supaya bisa berlatih bebas.
- Waktu hidup pendek (30–60 menit), tanpa data permanen.

Konsekuensi: lingkungan **tidak cukup** berupa satu container biasa, karena menjalankan Docker di dalam container memerlukan hak istimewa yang melemahkan isolasi.

## 3.2 Opsi

| # | Opsi | Isolasi | Waktu siap | Biaya relatif | Kompleksitas membangun | Cocok untuk Docker/K8s di dalamnya |
|---|---|---|---|---|---|---|
| A | **Container biasa** (Docker/Podman) per pengguna | Lemah: kernel dipakai bersama | Detik | Termurah | Rendah | Buruk: butuh mode privileged atau akses socket |
| B | **Container dengan runtime tersandbox** (mis. gVisor) | Sedang: kernel pengguna ditiru sebagian | Detik | Rendah | Sedang | Terbatas: kompatibilitas Docker-in-sandbox perlu diuji |
| C | **Container/Pod rootless dengan sysbox atau sejenisnya** | Sedang | Detik | Rendah | Sedang | Baik untuk Docker-in-container tanpa privileged, tetapi kernel tetap bersama |
| D | **VM penuh via API cloud** (satu VM kecil per sesi) | **Kuat**: batas hypervisor | Puluhan detik sampai menit; cepat bila pool hangat | Tertinggi per sesi, tetapi hanya selama sesi | **Terendah di antara opsi VM** | Sangat baik: lingkungan Linux utuh |
| E | **MicroVM** (mis. Firecracker/Cloud Hypervisor) di host sendiri | **Kuat**: batas hypervisor | Sekitar satu detik sampai beberapa detik | Rendah per sesi, tetapi host harus mendukung virtualisasi (KVM) | Tinggi: kita mengurus host, jaringan, image, penjadwalan | Sangat baik |
| F | **Layanan lab pihak ketiga** (beli, bukan bangun) | Tergantung vendor | Tergantung vendor | Per pengguna/langganan | Terendah | Tergantung vendor |

> Nama produk di tabel adalah contoh kategori; **fitur, harga, dan kompatibilitasnya perlu diverifikasi** saat spike (BL-50). Dokumen ini tidak menjamin detail tiap produk.

## 3.3 Perbandingan Kriteria Penting

| Kriteria | A | B | C | D | E | F |
|---|:-:|:-:|:-:|:-:|:-:|:-:|
| Aman untuk pengguna asing bebas `sudo` | ✗ | △ | △ | ✓ | ✓ | ? |
| Docker/Compose berjalan wajar di dalamnya | ✗ | △ | ✓ | ✓ | ✓ | ? |
| Cepat siap | ✓ | ✓ | ✓ | △ (✓ dengan pool) | ✓ | ? |
| Biaya rendah pada skala besar | ✓ | ✓ | ✓ | △ | ✓ | ✗ |
| Mudah dibangun oleh tim kecil | ✓ | △ | △ | ✓ | ✗ | ✓ |
| Tidak mengunci pada satu vendor | ✓ | ✓ | ✓ | △ | ✓ | ✗ |

✓ baik · △ sedang atau bersyarat · ✗ buruk · ? bergantung vendor.

## 3.4 Rekomendasi: Bertahap Lewat "Sandbox Driver"

Bungkus pembuatan lingkungan di balik **satu antarmuka** (sandbox driver) sehingga backend bisa diganti tanpa mengubah bagian lain:

```
SandboxDriver:
  buat(spec)        -> sandbox_id
  tunggu_siap(id)   -> alamat privat + cara masuk
  hancurkan(id)
  daftar()          -> semua sandbox yang ada (untuk rekonsiliasi)
```

| Fase | Driver | Alasan |
|---|---|---|
| **MVP** | **D: VM penuh via API cloud**, dengan **pool hangat** kecil | Isolasi terkuat, terbaik untuk Docker di dalamnya, paling mudah dibangun. Biaya per sesi tinggi, tetapi volume awal kecil dan dapat dikendalikan kuota |
| **Fase 3 (bila biaya/kecepatan menuntut)** | **E: microVM** di host sendiri atau instans yang mendukung virtualisasi | Waktu siap cepat dan biaya per sesi lebih rendah, tetapi beban operasional lebih besar |
| Alternatif | **F: beli** bila membangun ternyata terlalu mahal waktunya | Putuskan setelah spike (BL-44) |

**Mengapa bukan A/B/C untuk MVP?** Pengguna asing dengan `sudo` dan Docker, di kernel yang dipakai bersama, menaikkan risiko yang belum perlu kita ambil. Opsi C patut diuji ulang di fase 3 sebagai jalan tengah.

## 3.5 Spike yang Harus Dilakukan Sebelum Memutuskan (BL-50)

Tujuan: mengganti asumsi dengan angka. Hasil dicatat di tabel ini.

| Pertanyaan | Cara uji | Hasil |
|---|---|---|
| Berapa lama VM kecil dari image emas siap dipakai di penyedia pilihan? | Buat 20 VM berturut-turut, ukur p50 dan p95 | |
| Apakah Docker + image lab B01 berjalan baik di VM 1 vCPU / 2 GB? | Jalankan lab B01 penuh di dalamnya, jalankan load test | |
| Berapa biaya per jam, dan apakah ada penagihan minimum per menit/jam? | Baca dokumentasi harga penyedia; uji dengan akun kecil | |
| Apakah penyedia membatasi jumlah VM/API rate? | Baca kuota akun; uji pembuatan massal kecil | |
| Berapa lama terminal browser (xterm.js ⇄ WebSocket ⇄ SSH) terasa responsif dari Indonesia? | Prototipe gateway; ukur latency ketikan | |
| Apakah pool hangat memangkas waktu siap menjadi ≤ 20 detik? | Pool 3 VM, ambil satu, ukur | |
| Bisakah egress dibatasi (allowlist) di jaringan penyedia? | Konfigurasi proxy + firewall, uji | |

## 3.6 Image "Emas" (golden image)
- Dibangun otomatis dari skrip (mis. Packer atau setara), diberi versi, dites sebelum dipakai.
- Berisi: OS minimal tetap (versi dikunci), Docker, Docker Compose, **image Docker lab sudah di-pull**, pengguna non-root dengan `sudo` terbatas bila perlu, agen kesehatan, konfigurasi SSH (hanya login kunci, hanya dari gateway).
- Tidak berisi kredensial apa pun. Akses ke metadata instans cloud diblokir (dokumen 4).
- Diperbarui berkala untuk patch keamanan; versi lama dihapus.
