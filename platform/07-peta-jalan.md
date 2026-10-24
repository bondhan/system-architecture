# 7. Peta Jalan

> Estimasi waktu mengasumsikan **1–2 pengembang paruh waktu** dan berupa perkiraan kasar. Setiap fase punya kriteria selesai yang bisa diuji. Jangan lanjut ke fase berikutnya bila kriteria belum terpenuhi.
> **Perubahan penting:** Fase 0 kini adalah **validasi permintaan** dengan alat yang sudah ada (tanpa membangun platform). Kode platform baru ditulis bila gerbang di akhir Fase 0 terpenuhi.

```mermaid
flowchart LR
    F0["Fase 0<br/>Validasi permintaan<br/>3–4 minggu"] --> G{"Gerbang<br/>bangun / beli / tunda"}
    G -- bangun --> F1["Fase 1<br/>Spike teknis + MVP trial B01<br/>8–10 minggu"]
    G -- beli --> B["Pakai layanan lab<br/>pihak ketiga"]
    G -- tunda --> T["Fokus ke kurikulum"]
    F1 --> F2["Fase 2<br/>Mesin pelajaran<br/>4–6 minggu"]
    F2 --> F3["Fase 3<br/>Skala + biaya<br/>6–10 minggu"]
    F3 --> F4["Fase 4<br/>Komersial (opsional)<br/>terbuka"]
```

## Fase 0: Validasi Permintaan (3–4 minggu)

**Tujuan:** membuktikan bahwa pembaca nyata membutuhkan lingkungan praktik siap pakai, **sebelum** membangun orchestrator, gateway, dan panel admin. Hipotesis yang diuji:

> Kami percaya bahwa pembaca yang menerima lab B01 tanpa instalasi akan menyelesaikannya jauh lebih sering daripada yang harus memasang Docker sendiri, karena instalasi adalah hambatan utama. Bila tidak, platform tidak memecahkan masalah yang nyata.

**Cara uji (tanpa kode platform):**
1. **Lingkungan siap pakai dengan alat yang sudah ada.** Siapkan lab B01 sebagai devcontainer yang bisa dibuka lewat Codespaces atau Gitpod. Sebagai pembanding atau cadangan, coba layanan lab pihak ketiga (opsi F di dokumen 3).
2. **Dua kelompok pembanding** (10–20 orang total, dari target persona di 1.1):
   - Kelompok A: lab tanpa instalasi (tombol "Open in").
   - Kelompok B: lab dengan panduan instalasi Docker/WSL2 sendiri.
3. **Ukur** menggunakan [PILOT_FEEDBACK_FORM.md](../learning/PILOT_FEEDBACK_FORM.md): penyelesaian lab, waktu sampai langkah pertama berhasil, titik berhenti, dan alasan berhenti.
4. **Wawancara singkat** (15 menit) dengan yang berhenti: apakah hambatannya instalasi, isi kurikulum, waktu, atau hal lain?
5. **Daftar tunggu** di halaman sederhana: "Ingin lingkungan praktik tanpa instalasi? Daftar." Hitung pendaftar sebagai sinyal permintaan.
6. **Spike teknis kecil** (hanya bila hasil awal positif): jalankan tabel di dokumen 3.5 untuk bagian yang menentukan biaya, yaitu waktu siap VM dan biaya per jam. Ini menjawab BL-50 dengan angka.

**Gerbang akhir Fase 0 (putusan bangun / beli / tunda):**

| Sinyal | Bangun | Beli | Tunda |
|---|---|---|---|
| Kelompok A menyelesaikan lab jauh lebih sering dari B (selisih ≥ 20 poin persentase) | ✓ | ✓ | ✗ |
| Alasan berhenti kelompok B didominasi instalasi/mesin | ✓ | ✓ | ✗ |
| Pendaftar daftar tunggu ≥ 30 orang yang bukan kenalan | ✓ | ✓ | ✗ |
| Alat yang ada (Codespaces/layanan lab) sudah cukup memuaskan | ✗ | ✓ | |
| Anggaran bulanan tetap ditetapkan dan sanggup ditanggung | wajib | wajib | |
| Satu orang jelas bertanggung jawab atas operasi dan penyalahgunaan | wajib | | |
| Minimal 3 kelas dengan lab sudah direncanakan atau ditulis (bukan hanya B01) | ✓ | | |

Aturan keputusan:
- **Bangun** hanya bila alat yang ada **tidak cukup** (biaya, kontrol, bahasa, atau fitur yang diperlukan) *dan* semua syarat wajib terpenuhi.
- **Beli** bila permintaan terbukti tetapi alat yang ada memuaskan atau membangun terlalu mahal waktunya.
- **Tunda** bila permintaan tidak terbukti; alihkan tenaga ke kurikulum dan ulangi uji setelah ada lebih banyak kelas.

**Kriteria selesai Fase 0:**
- Data kelompok A vs B terkumpul dan dianalisis; hasilnya ditulis di dokumen ini atau [08-keputusan-terbuka.md](08-keputusan-terbuka.md).
- Keputusan bangun / beli / tunda tercatat di [BACKLOG.md](../learning/BACKLOG.md) bagian G beserta alasannya.
- Bila "bangun": tabel spike (dokumen 3.5) terisi, anggaran bulanan ditetapkan, dan penanggung jawab operasi disebut namanya.

## Fase 1: Spike Teknis dan MVP, Trial B01 (8–10 minggu)

*Hanya dimulai bila gerbang Fase 0 memutuskan "bangun".*

**Minggu 1–2: spike dan prototipe.**
- Selesaikan tabel spike di dokumen 3.5 yang belum terisi: waktu siap VM (p50/p95), lab B01 penuh di VM 1 vCPU / 2 GB, latensi terminal dari Indonesia, batas egress.
- Prototipe tunggal: tombol → VM → terminal di browser (tanpa login).
- Ambil keputusan P1 di dokumen 8: backend sandbox, penyedia hosting.

**Cakupan MVP:**
- Registrasi, verifikasi email, login/logout, reset kata sandi (memakai pustaka/layanan identitas yang matang, bukan menulis kripto sendiri).
- Katalog dengan satu kelas percobaan (B01) dan panduan langkah di samping terminal.
- Sandbox driver untuk VM via API cloud, pool hangat kecil, reaper, rekonsiliasi.
- Admission control, antrean sederhana, kuota, rate limit, captcha.
- Terminal gateway (WebSocket ⇄ SSH), token sekali pakai.
- Jaringan sandbox terisolasi, egress proxy dengan allowlist, mirror image.
- Panel admin minimal: lihat/hentikan sesi, kill switch, ringkasan biaya.
- Observability dasar: metrik waktu siap, jumlah sesi, kegagalan, biaya; peringatan anggaran.
- Syarat penggunaan dan kebijakan privasi.

**Kriteria selesai:**
- Pengguna baru dapat daftar → verifikasi → mulai trial → menjalankan lab B01 sampai selesai tanpa bantuan.
- p95 waktu siap sesuai dokumen 1.4 pada pool hangat.
- Matikan orchestrator sengaja: semua VM tetap dibersihkan melewati TTL.
- Uji beban sederhana: 2× puncak yang diperkirakan; antrean berjalan, tidak ada VM yatim.
- Daftar periksa keamanan di dokumen 4.8 terpenuhi.
- Pilot terbatas (10–20 orang) dengan [PILOT_FEEDBACK_FORM.md](../learning/PILOT_FEEDBACK_FORM.md); hasilnya dibandingkan dengan baseline Fase 0 (penyelesaian lab, waktu sampai langkah pertama berhasil).

## Fase 2: Mesin Pelajaran (4–6 minggu)
- Definisi kelas sebagai kode (YAML), pengecekan langkah otomatis di VM.
- Progres tersimpan, lanjut dari langkah terakhir (VM baru, progres lama).
- Beberapa kelas (B02, B03 sebagai lab ringan), kuis dalam halaman, umpan balik terstruktur.
- Mulai-ulang lab, perpanjangan sesi, notifikasi sisa waktu.
- Analitik pembelajaran sederhana: di langkah mana orang berhenti.

**Kriteria selesai:** minimal 3 kelas berjalan dari definisi YAML; penulis dapat menambah kelas tanpa mengubah kode aplikasi.

## Fase 3: Skala dan Efisiensi Biaya (6–10 minggu)
- Backend microVM (atau jalan tengah) di balik sandbox driver yang sama.
- Pool dinamis berdasarkan laju kedatangan.
- Snapshot/image berlapis agar kelas berat (Kafka, cluster lokal) siap cepat.
- Penskalaan otomatis control plane bila angka menuntut; pemisahan layanan hanya bila perlu (I06).
- Dasbor biaya per kelas dan per sesi.

**Kriteria selesai:** biaya per sesi turun terukur dibanding fase 1; waktu siap p95 ≤ 10 detik; tidak ada regresi keamanan.

## Fase 4: Komersial dan Komunitas (opsional, terbuka)
- Pembayaran, kode voucher, langganan, sertifikat.
- Sesi lebih panjang, penyimpanan persisten opsional.
- Kelas langsung, forum, kohort.
- Beberapa wilayah.

Fase ini hanya dimulai bila ada bukti permintaan dan model biaya yang sehat.

## Risiko Utama

| Risiko | Dampak | Mitigasi |
|---|---|---|
| Membangun platform untuk masalah yang tidak nyata | Berbulan-bulan terbuang | Fase 0: uji dua kelompok dan daftar tunggu sebelum menulis kode |
| Hasil Fase 0 bias karena sampel kenalan | Keputusan salah | Rekrut sebagian peserta di luar lingkaran dekat; hitung hanya pendaftar non-kenalan untuk gerbang |
| Penyalahgunaan VM gratis | Tagihan, reputasi IP | Dokumen 4: isolasi, egress allowlist, kuota, kill switch |
| Biaya membengkak | Proyek berhenti | Anggaran bulanan tetap sebagai syarat gerbang; plafon, admission control, TTL, label biaya |
| Waktu siap VM terlalu lama | Pengguna kabur | Pool hangat, image emas, ukur sejak spike |
| Kompleksitas operasional melebihi kapasitas tim | Platform tidak stabil | Mulai sederhana, otomatisasi, pertimbangkan membeli (opsi F); syarat satu penanggung jawab operasi |
| Platform kosong karena kurikulum tipis | Nilai platform rendah | Syarat gerbang: minimal 3 kelas direncanakan; kurikulum jalan paralel |
| Perhatian tim terbagi antara kurikulum dan platform | Dua-duanya lambat | Fase 0 ringan dan berbatas waktu; "tunda" adalah hasil yang sah |
| Ketergantungan pada satu penyedia cloud | Kunci vendor, perubahan harga | Sandbox driver di balik satu antarmuka; kuota dan harga dibaca dari sumber resmi |
| Masalah hukum/privasi | Penutupan atau denda | Minimalkan data, kebijakan jelas, konsultasi ahli sebelum peluncuran publik |

## Ketergantungan pada Kurikulum
- Fase 0 membutuhkan **B01 yang sudah diuji** (BL-21) dan dapat berjalan di devcontainer. Pengujian di mesin bersih ini juga menjadi uji pertama lab.
- MVP (Fase 1) tetap hanya butuh B01, tetapi keputusan "bangun" mensyaratkan rencana minimal 3 kelas agar platform tidak melayani satu lab saja.
- Platform bisa menjalankan lab "berat" (Kafka, Elasticsearch) tanpa mengganggu mesin pembaca, menjawab BL-19 secara efektif, tetapi hanya bila Fase 0 membuktikan permintaan.
