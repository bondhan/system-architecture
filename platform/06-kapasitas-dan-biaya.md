# 6. Kapasitas dan Biaya

> Langkah **Hitung** dari kerangka B01. Semua angka masuk **asumsi (A)**: ganti dengan data nyata setelah spike (BL-50) dan peluncuran terbatas. Tidak ada harga cloud di sini karena harga berubah dan harus dibaca dari sumber resmi.

## 6.1 Rumus yang Dipakai

Dari B01 dan *Hukum Little*:

```
sesi bersamaan rata-rata  =  laju mulai sesi (sesi/jam)  ×  durasi rata-rata sesi (jam)
sesi bersamaan puncak     =  rata-rata  ×  faktor puncak
```

Analoginya sama dengan kasir di kafe: banyaknya "pelanggan di dalam" ditentukan oleh seberapa sering mereka datang dan seberapa lama mereka tinggal.

## 6.2 Contoh Perhitungan (angka fiktif untuk latihan)

| Asumsi (A) | Nilai |
|---|---|
| Trial dimulai per hari | 200 |
| Jam aktif per hari | 12 |
| Durasi rata-rata sesi nyata | 25 menit ≈ 0,42 jam (banyak yang berhenti sebelum 30 menit) |
| Faktor puncak | 5× (misalnya setelah promosi di media sosial) |
| Ukuran VM | 1 vCPU, 2 GB |

Hitungan:
- Laju rata-rata = 200 / 12 ≈ **16,7 sesi/jam**
- Bersamaan rata-rata = 16,7 × 0,42 ≈ **7 sesi**
- Bersamaan puncak = 7 × 5 ≈ **35 sesi**
- Sumber daya puncak = 35 vCPU dan 70 GB RAM (belum termasuk pool hangat dan margin)

Dengan margin 1,5× untuk lonjakan dan pool hangat: sekitar **50 VM** harus dimungkinkan secara kuota akun cloud, walau tidak semuanya menyala sepanjang waktu.

> Pelajaran: yang menentukan kapasitas adalah **puncak dan lama sesi**, bukan jumlah pendaftar per hari. Memperpendek TTL dari 30 ke 20 menit memangkas kebutuhan puncak sekitar sepertiga.

## 6.3 Pool Hangat: Tradeoff Biaya vs Kecepatan

| Ukuran pool | Waktu siap | Biaya menganggur | Cocok untuk |
|---|---|---|---|
| 0 | Terlama (pembuatan VM) | Nol | Uji coba awal, beban sangat jarang |
| Kecil tetap (mis. 3) | Cepat untuk kedatangan biasa | Kecil tapi terus-menerus | MVP |
| Dinamis (mengikuti laju kedatangan) | Cepat, biaya efisien | Butuh logika prediksi | Fase 3 |

Aturan awal: ukuran pool target = laju kedatangan per menit × waktu pembuatan VM (dalam menit) × margin. Contoh: 16,7/jam ≈ 0,28/menit; waktu buat 1 menit; margin 3 → **~1 VM**, minimal 2–3 untuk lonjakan kecil.

## 6.4 Model Biaya

```
biaya per sesi  =  (durasi VM hidup)  ×  (tarif per jam VM)
                +  biaya penyimpanan image/snapshot
                +  biaya data keluar (egress)
                +  biaya layanan pendukung (email, domain, captcha, monitoring)

biaya pool      =  jumlah VM hangat  ×  tarif per jam  ×  jam aktif
biaya bulanan   =  Σ biaya sesi  +  biaya pool  +  infrastruktur tetap (control plane, database, gateway)
```

Isi tabel setelah spike:

| Komponen | Satuan | Tarif | Perkiraan volume/bulan | Biaya |
|---|---|---|---|---|
| VM lab (1 vCPU / 2 GB) | per jam | | | |
| Pool hangat | per jam | | | |
| Control plane (API + gateway + worker) | per bulan | | | |
| Database terkelola | per bulan | | | |
| Redis | per bulan | | | |
| Egress | per GB | | | |
| Email transaksional | per ribu email | | | |
| Domain, TLS, DNS | per tahun | | | |
| Monitoring/logging | per bulan | | | |
| **Total** | | | | |

**Biaya per pengguna trial** = total bulanan ÷ jumlah trial. Bandingkan dengan nilai yang ingin dicapai (konversi ke kelas berbayar, atau sekadar anggaran edukasi).

## 6.5 Pengendali Biaya (wajib dari MVP)
1. **Plafon anggaran bulanan** dan peringatan di 50%, 80%, 100%.
2. **Admission control**: batas sesi bersamaan global; kelebihan masuk antrean.
3. **Kill switch** manual dan otomatis (saat anggaran harian terlampaui).
4. **TTL keras** dan **idle timeout**; VM tidak pernah menunggu selamanya.
5. **Reaper dan rekonsiliasi** untuk VM yatim.
6. **Label biaya** pada setiap VM (`sesi_id`, `kelas_id`) agar tagihan bisa ditelusuri.
7. **Ukuran VM tetap dan kecil** serta image yang sudah berisi dependensi (menghemat waktu dan egress).

## 6.6 Kapasitas Komponen Lain (kasar **(A)**)

| Komponen | Beban | Catatan |
|---|---|---|
| API | Puluhan request/detik pada puncak | Satu instans kecil cukup di MVP |
| Terminal Gateway | Satu koneksi WebSocket per sesi aktif, lalu lintas kecil | Puluhan sampai ratusan koneksi per instans; uji saat spike |
| Database | Operasi rendah (pendaftaran, sesi, progres) | Satu instans kecil + backup |
| Egress proxy / mirror | Terbesar saat banyak sesi mulai bersamaan | Image sudah berisi dependensi untuk menekan lalu lintas |

Titik patah pertama yang diperkirakan: **kuota VM dan laju pembuatan VM di akun cloud**, lalu **biaya**, bukan API atau database.
