# I12 — Orkestrasi Container & Kubernetes Dasar

> **Level:** Intermediate · **Estimasi:** ±6 jam · **Prasyarat:** [B03](../../01-basic/03-client-server-stateless-stateful/README.md), [B08](../../01-basic/08-load-balancer-reverse-proxy/README.md), [B12](../../01-basic/12-observability-capstone-url-shortener/README.md), [I06](../06-microservices-vs-modular-monolith/README.md)
> **Status:** 🔴 DRAF, **lab belum dijalankan di cluster Kubernetes sungguhan.** Di lingkungan penulis, memasang `kind` dan `kubectl` tidak diizinkan, sehingga yang sudah diuji hanya aplikasi dan probe-nya (di Docker biasa) serta sintaks berkas YAML. Semua "hasil" di bagian 7 adalah **ekspektasi arah** berdasarkan dokumentasi Kubernetes, bukan pengukuran. Uji di mesin bersih wajib sebelum pilot (BL-04, BL-21).

**Checklist progres** (centang saat selesai):
- [ ] Tebak dulu
- [ ] Baca teori
- [ ] Kerjakan lab
- [ ] Kuis cepat
- [ ] Latihan
- [ ] Whiteboard drill
- [ ] Flashcard diimpor

---

## 1. 🎯 Tujuan Belajar

Sampai bab ini, kita menjalankan service dengan Docker Compose di satu mesin: kita sendiri yang menentukan berapa instance, dan kalau satu mati, kita yang menghidupkannya. Di produksi dengan puluhan service dan banyak mesin, pekerjaan itu diserahkan ke **orchestrator**: kita menyatakan keadaan yang diinginkan ("3 replika toko versi v2 yang sehat"), dan sistem terus bekerja untuk mewujudkannya. Kubernetes adalah orchestrator yang paling banyak dipakai.

Setelah bab ini, kita bisa:
1. **Menjelaskan** gagasan *desired state* dan *reconciliation loop*.
2. **Menjelaskan** objek dasar Kubernetes: Pod, Deployment, Service, dan peran *liveness* serta *readiness probe*.
3. **Menjalankan** aplikasi di cluster lokal (kind), lalu mengamati pemulihan otomatis, scaling, dan rolling update.
4. **Menjelaskan** bagaimana readiness probe mencegah rolling update yang rusak merusak layanan.
5. **Menilai** kapan Kubernetes berlebihan untuk sebuah tim.

## 2. 🤔 Pemanasan: Tebak Dulu

Aplikasi toko Bu Sari berjalan di Kubernetes dengan 3 replika. Tim men-deploy versi baru yang ternyata rusak: ia tidak pernah siap melayani (koneksi database-nya salah).

Tulis jawabanmu sebelum lanjut:
1. Satu pod mati karena bug. Apa yang terjadi tanpa campur tangan siapa pun?
2. Saat versi rusak di-deploy dengan rolling update, apakah pengguna ikut merasakan error?
3. Apa beda pod yang gagal *liveness probe* dan pod yang gagal *readiness probe*?

<details><summary>Buka jawaban (setelah menebak!)</summary>

1. **Ia dihidupkan lagi.** Deployment menyatakan "harus ada 3 replika". Controller Kubernetes melihat hanya ada 2, lalu membuat pod baru. Inilah *reconciliation loop*.
2. **Tidak, kalau readiness probe dan strategi rolling update diatur dengan benar.** Pod versi baru tidak pernah lulus readiness, jadi tidak pernah menerima trafik, dan dengan `maxUnavailable: 0`, pod lama tidak dimatikan sebelum pod baru siap. Rollout macet, tetapi layanan tetap jalan dengan versi lama. Tanpa readiness probe, pod baru langsung menerima trafik dan pengguna melihat error.
3. Gagal **liveness**: container dianggap macet dan di-**restart**. Gagal **readiness**: pod dianggap belum siap dan **dikeluarkan dari Service** (tidak menerima trafik), tetapi tidak di-restart. Kita sudah melihat perbedaan ini di B12.

</details>

## 3. 📖 Teori

### 3.1 Masalahnya: Mandor yang Terus Berkeliling

Bayangkan proyek bangunan dengan papan bertuliskan "di lantai 3 harus ada 5 tukang yang bekerja". Mandor berkeliling terus: kalau ada tukang yang sakit, ia memanggil pengganti; kalau papan diubah menjadi 8 tukang, ia memanggil 3 tukang lagi; kalau ada tukang baru yang belum menguasai alat, ia belum diberi pekerjaan. Mandor tidak menunggu perintah satu per satu; ia membandingkan papan dengan kenyataan, lalu memperbaiki selisihnya.

> **Orkestrasi container** adalah mengelola banyak container di banyak mesin secara otomatis: menempatkan, memulihkan, memperbanyak, memperbarui, dan menghubungkan mereka. **Kubernetes** adalah sistem orkestrasi open source di mana kita menuliskan **keadaan yang diinginkan** dalam berkas YAML, dan *controller* terus bekerja menyamakan keadaan sebenarnya dengan keadaan yang diinginkan itu.

### 3.2 Konsep Inti

#### Desired State dan Reconciliation Loop

```mermaid
flowchart LR
    Y["YAML: replicas: 3, image: toko:v2"] --> API[(API server + etcd<br/>keadaan yang diinginkan)]
    API --> C{Controller}
    C -->|"amati: 2 pod hidup"| K[Keadaan sebenarnya]
    C -->|"bertindak: buat 1 pod"| K
    K -.->|terus diamati| C
```

Kita tidak memerintah "jalankan pod di mesin X". Kita menyatakan "harus ada 3", dan controller yang memutuskan caranya. Keadaan yang diinginkan disimpan di **etcd**, penyimpanan kunci-nilai yang memakai konsensus Raft (A03).

#### Objek Dasar

| Objek | Fungsi | Analogi |
|---|---|---|
| **Pod** | Unit terkecil: satu atau beberapa container yang berbagi jaringan dan penyimpanan; bisa mati dan diganti kapan saja | Satu tukang |
| **Deployment** | Menjaga jumlah replika pod dari satu versi dan mengatur pembaruan bertahap (*rolling update*) | Papan "5 tukang di lantai 3" |
| **Service** | Nama dan alamat stabil di depan pod-pod yang berganti; membagi trafik hanya ke pod yang *ready* (load balancer di dalam cluster, B08) | Meja resepsionis yang mengarahkan tamu ke tukang yang siap |
| **Node** | Mesin (fisik atau virtual) tempat pod berjalan | Lantai bangunan |
| **HorizontalPodAutoscaler** | Mengubah jumlah replika berdasarkan metrik (misalnya CPU) | Mandor yang menambah tukang saat pekerjaan menumpuk |

#### Probe: Liveness dan Readiness

| | Liveness | Readiness |
|---|---|---|
| Pertanyaan | Masih hidup? | Siap menerima trafik sekarang? |
| Gagal berarti | Container di-restart | Pod dikeluarkan dari Service sementara |
| Periksa | Hanya proses sendiri | Ketergantungan yang wajib untuk melayani (pemanasan, koneksi DB) |
| Kesalahan umum | Liveness ikut memeriksa database → semua pod di-restart saat database lambat (B08, B12) | Tidak ada readiness → pod yang belum siap langsung menerima trafik |

#### Rolling Update

Saat image di Deployment diganti, Kubernetes membuat pod baru dan mematikan pod lama bertahap. Dengan `maxSurge: 1` dan `maxUnavailable: 0` (lab ini), langkahnya: buat 1 pod baru → tunggu sampai **ready** → baru matikan 1 pod lama → ulangi. Kalau pod baru tidak pernah ready, rollout berhenti di langkah pertama dan pod lama tetap melayani. `kubectl rollout undo` mengembalikan ke versi sebelumnya.

#### Requests dan Limits

- **Requests**: berapa CPU/memori yang dijamin untuk pod; dipakai penjadwal untuk memilih node.
- **Limits**: batas atas. Melewati batas memori membuat container dimatikan (*OOMKilled*); melewati batas CPU membuatnya diperlambat (*throttled*).

### 3.3 Variasi dan Tradeoff: Kapan Kubernetes Berlebihan

| Pilihan | Keunggulan | Kelemahan | Cocok untuk |
|---|---|---|---|
| **Satu server + systemd/Docker Compose** | Sangat sederhana, murah | Pemulihan dan scaling manual; satu titik gagal | Aplikasi kecil, tim 1–3 orang |
| **Platform terkelola (PaaS, serverless container)** | Hampir tanpa operasi; scaling otomatis | Kendali terbatas; bisa mahal di skala besar; terikat penyedia | Tim kecil yang ingin fokus ke produk |
| **Kubernetes terkelola** (EKS, GKE, AKS) | Standar industri, ekosistem besar, kendali penuh, portabel | Kurva belajar curam; banyak konsep; biaya operasional dan biaya cluster minimum | Banyak service, beberapa tim, kebutuhan kendali |
| **Kubernetes kelola sendiri** | Kendali total | Operasi control plane, etcd, upgrade, keamanan sepenuhnya tanggung jawab sendiri | Organisasi dengan tim platform khusus |

Pertanyaan sebelum memilih Kubernetes: berapa banyak service? Berapa sering deploy? Siapa yang akan merawat cluster saat tengah malam? Untuk satu atau dua service dengan tim kecil, platform terkelola atau satu server dengan Compose sering lebih masuk akal.

### 3.4 Angka yang Perlu Diingat

*Nilai bawaan atau konfigurasi lab; periksa dokumentasi Kubernetes versimu.*

| Besaran | Nilai |
|---|---|
| Waktu sampai pod pengganti dibuat setelah pod mati | biasanya beberapa detik (bergantung penarikan image dan waktu siap aplikasi) |
| Readiness di lab | dicek setiap 2 detik, gagal 2 kali → dikeluarkan dari Service |
| Liveness di lab | dicek setiap 5 detik, gagal 3 kali → restart |
| Jeda restart berulang (*CrashLoopBackOff*) | naik bertahap sampai ±5 menit |
| RAM untuk cluster kind 2 node | ±1,5–2 GB |

> 🔎 **Naik Level (opsional): HPA.** HorizontalPodAutoscaler butuh **metrics-server** untuk membaca pemakaian CPU pod. Pasang metrics-server di kind (perlu argumen `--kubelet-insecure-tls` di lingkungan lokal; ini hanya untuk lab), terapkan `k8s/hpa.yaml`, lalu beri beban CPU dengan memanggil `/bakar?ms=200` berulang dari pod lain. Amati `kubectl get hpa -w`. Berapa lama sampai replika bertambah, dan berapa lama sampai berkurang lagi setelah beban berhenti? Mengapa penurunan sengaja dibuat lebih lambat daripada kenaikan?

## 4. 🏭 Contoh Penerapan Nyata

**Borg di Google (2015).** Sebelum Kubernetes, Google menjalankan beban kerjanya di sistem manajemen cluster internal bernama Borg, yang menjalankan ratusan ribu *job* dari ribuan aplikasi berbeda di klaster berisi sampai puluhan ribu mesin. Makalah Borg menjelaskan bahwa pemakaian mesin yang tinggi dicapai dengan kontrol penerimaan, pengemasan tugas yang efisien (*bin packing*), *over-commitment*, dan berbagi mesin dengan isolasi performa per proses: gagasan yang muncul kembali sebagai requests, limits, dan penjadwal di Kubernetes.
Sumber: Abhishek Verma dkk., ["Large-scale cluster management at Google with Borg"](https://research.google/pubs/pub43438/), EuroSys 2015.

**Dari Borg dan Omega ke Kubernetes (2016).** Para pembuat ketiga sistem itu menuliskan pelajaran dari satu dasawarsa mengelola container. Berbeda dari Borg dan Omega yang hanya dipakai di dalam Google, Kubernetes dibuat open source. Seperti Omega, Kubernetes dibangun di sekitar satu penyimpanan keadaan bersama yang diamati komponen-komponennya untuk melihat perubahan, dasar dari pola *reconciliation loop* di bab ini.
Sumber: Brendan Burns, Brian Grant, David Oppenheimer, Eric Brewer, John Wilkes, ["Borg, Omega, and Kubernetes"](https://queue.acm.org/detail.cfm?id=2898444), ACM Queue, 2016.

☁️ **Di cloud:** Kubernetes terkelola: Amazon EKS, Google GKE, Azure AKS. Pilihan yang lebih sederhana untuk container tanpa mengelola cluster: AWS App Runner/ECS Fargate, Google Cloud Run, Azure Container Apps. Lihat [CLOUD_MAPPING.md](../../CLOUD_MAPPING.md).

## 5. 💡 Tips & Trik

- **Selalu pasang readiness probe**, dan buat endpoint-nya jujur tentang kesiapan (pemanasan selesai, dependensi wajib terjangkau).
- **Liveness probe hanya memeriksa proses sendiri**, bukan database atau service lain.
- **Pakai `maxUnavailable: 0` dan `maxSurge: 1`** untuk rolling update yang aman bagi layanan kecil.
- **Tetapkan requests dan limits** untuk setiap container. Tanpa requests, penjadwal tidak tahu kebutuhan pod; tanpa limits memori, satu pod bisa menghabiskan memori node.
- **Pakai tag image yang tetap** (misalnya `toko:v2` atau hash), bukan `latest`, agar rollback jelas.
- **Simpan state di luar pod** (database, object storage, I10). Pod bisa mati dan diganti kapan saja; ini prinsip B03 yang ditegakkan sistem.
- **Mulai dari Kubernetes terkelola** kalau memang butuh Kubernetes; jangan mengelola control plane sendiri tanpa tim platform.
- 🔐 **Kotak Keamanan:** jangan jalankan container sebagai root bila tidak perlu (`securityContext: runAsNonRoot`), jangan simpan rahasia di YAML biasa atau image (pakai Secret dengan enkripsi, atau penyimpan rahasia eksternal, A11), batasi siapa yang boleh `kubectl` ke cluster produksi (RBAC), dan batasi lalu lintas antar-pod dengan NetworkPolicy. Lab ini menyederhanakan semua itu dan hanya untuk mesin lokal.

## 6. ⚠️ Kesalahan Umum & Mitos

| Mitos / Kesalahan | Kenyataan |
|---|---|
| "Kubernetes membuat aplikasi otomatis andal" | Ia memulihkan pod yang mati, tetapi aplikasi tetap harus stateless, punya probe yang benar, dan menangani dependensi yang gagal (I08) |
| "Liveness probe sebaiknya memeriksa semua dependensi" | Database yang lambat akan membuat semua pod di-restart bersamaan |
| "Tanpa readiness probe juga tidak apa-apa" | Pod yang belum siap langsung menerima trafik; rolling update yang rusak langsung merusak layanan |
| "Semua tim butuh Kubernetes" | Untuk sedikit service dan tim kecil, biaya belajarnya sering lebih besar dari manfaatnya |
| "Pod bisa menyimpan data penting di disknya" | Pod bisa dipindah atau dihapus kapan saja; data harus di luar (database, object storage, volume persisten) |
| "Autoscaling menyelesaikan lonjakan" | Pod baru butuh waktu untuk siap, dan bottleneck bersama (database) tidak ikut diperbanyak (B09) |

## 7. 🛠️ Hands-on (kind + kubectl + Docker)

> ⚠️ **Lab ini belum diuji di cluster sungguhan** (lihat status di atas). Langkah dan ekspektasi di bawah mengikuti dokumentasi Kubernetes dan kind. Kalau kamu menemukan langkah yang tidak berjalan, catat di [BACKLOG.md](../../BACKLOG.md).

**Skenario:** aplikasi toko dengan liveness dan readiness probe dijalankan sebagai Deployment 3 replika di cluster kind (1 control plane + 1 worker), di belakang Service. Pod pengamat memanggil Service 20 kali per detik dan mencetak versi serta pod yang menjawab. Kita mematikan pod, menambah replika, melakukan rolling update yang berhasil, lalu rolling update yang rusak.
**Prasyarat:** Docker Desktop (alokasikan paling tidak 4 GB RAM), **kind** v0.25 atau lebih baru, dan **kubectl** yang cocok dengan versi Kubernetes kind. Ikuti panduan instalasi resmi: [kind Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/) dan [Install kubectl](https://kubernetes.io/docs/tasks/tools/). Lab memakai sekitar 2 GB RAM.
**Struktur:** [lab/](lab/) berisi `app.py` (aplikasi dengan `/healthz`, `/readyz`, `/crash`, `/bakar`), `beban.py` (pengamat), `Dockerfile`, `kind.yaml`, dan folder `k8s/` (`deployment.yaml`, `service.yaml`, `beban.yaml`, `hpa.yaml` opsional).

> 🔐 Service diterbitkan hanya ke `127.0.0.1:8080` lewat pemetaan port kind.

### Langkah 1: Buat cluster dan jalankan aplikasi
Dari folder `lab/`:
```bash
kind create cluster --name toko --config kind.yaml
docker build -t toko:v1 .
kind load docker-image toko:v1 --name toko
kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml
kubectl rollout status deployment/toko
kubectl get pods -o wide
curl http://127.0.0.1:8080/
```
Lalu jalankan pengamat di terminal terpisah:
```bash
kubectl apply -f k8s/beban.yaml
kubectl logs -f beban
```

### Langkah 2: Prediksi (tulis dulu!)
Untuk setiap percobaan di Langkah 3 dan 4, tebak apa yang muncul di log pengamat: kolom `gagal`, `versi`, dan jumlah `pod`.

### Langkah 3: Amati
```bash
# a. pod mati: pilih satu nama pod, lalu matikan prosesnya dari dalam
kubectl get pods -l app=toko
kubectl exec <nama-pod> -- python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/crash')"
kubectl get pods -l app=toko -w           # perhatikan kolom RESTARTS

# b. hapus pod sekaligus
kubectl delete pod <nama-pod>
kubectl get pods -l app=toko -w           # pod baru dengan nama baru muncul

# c. tambah replika
kubectl scale deployment/toko --replicas=5
kubectl get pods -l app=toko
```

**Ekspektasi arah** (belum diverifikasi): (a) kolom RESTARTS pod itu naik menjadi 1 dan pod kembali Running; selama container restart, ia keluar dari Service sehingga pengamat tidak melihat error atau hanya sangat sedikit. (b) Deployment membuat pod pengganti dengan nama baru. (c) Pengamat mulai melihat 5 pod berbeda menjawab.

### Langkah 4: 🔥 Rusakkan Sistemnya (rolling update)
1. **Update yang berhasil.** Bangun versi v2 dan perbarui Deployment:
   ```bash
   docker build -t toko:v2 . && kind load docker-image toko:v2 --name toko
   kubectl set image deployment/toko toko=toko:v2
   kubectl set env deployment/toko VERSI=v2
   kubectl rollout status deployment/toko
   ```
   Perhatikan log pengamat: kapan `versi` berubah dari `{'v1': …}` menjadi campuran, lalu `{'v2': …}`? Apakah ada `gagal`?
2. **Update yang rusak.** Jadikan versi baru tidak pernah siap:
   ```bash
   kubectl set env deployment/toko VERSI=v3 RUSAK=ya
   kubectl get pods -l app=toko -w
   kubectl rollout status deployment/toko --timeout=60s
   ```
   Apakah pengamat melihat `v3`? Apakah ada `gagal`? Lalu batalkan:
   ```bash
   kubectl rollout undo deployment/toko
   ```
3. **Tanpa readiness probe.** Hapus bagian `readinessProbe` dari `k8s/deployment.yaml`, `kubectl apply` ulang, lalu ulangi langkah 2. Apa yang dilihat pengamat sekarang?

**Ekspektasi arah** (belum diverifikasi): (1) versi berpindah bertahap tanpa `gagal`, karena pod lama baru dimatikan setelah pod baru ready. (2) Satu pod `v3` dibuat tetapi tidak pernah `READY 1/1`; rollout macet sampai batas waktu; pengamat tetap hanya melihat versi sebelumnya dan tanpa `gagal`. (3) Tanpa readiness probe, pod `v3` langsung dianggap siap dan menerima trafik; karena aplikasi lab tetap menjawab `/` walaupun "rusak", pengamat akan melihat `v3` menjawab. Pada aplikasi sungguhan yang gagal tersambung ke database, di sinilah pengguna mulai melihat error.

### Langkah 5: Refleksi
- Mengapa readiness probe, bukan liveness probe, yang melindungi rolling update?
- Apa yang terjadi kalau `/readyz` memeriksa database dan database mati selama 2 menit? Bandingkan dengan pertanyaan yang sama di B12.
- Untuk toko Bu Sari dengan 2 service dan tim 3 orang, apakah kamu memilih Kubernetes? Apa alternatifnya?

### Langkah 6: Bersihkan
```bash
kubectl delete -f k8s/ --ignore-not-found
kind delete cluster --name toko
```

**Tantangan ekstra:** kerjakan Naik Level HPA, lalu jalankan versi I06 (service pesanan dan stok) di cluster ini sebagai dua Deployment dan dua Service, dengan PostgreSQL sebagai StatefulSet atau tetap di luar cluster. Apa saja yang perlu ditambahkan (Secret untuk kata sandi, konfigurasi, volume)?

## 8. 🧠 Cara Mengingat

- **Analogi:** mandor proyek dan papan target. Papan berkata "3 tukang" (Deployment); mandor terus membandingkan papan dengan kenyataan (controller); tukang baru baru diberi pekerjaan setelah siap (readiness); tukang yang pingsan dibangunkan atau diganti (liveness, penggantian pod); meja resepsionis hanya mengarahkan tamu ke tukang yang siap (Service).
- **Mnemonik:** **P-D-S** → **P**od (tukang), **D**eployment (papan target), **S**ervice (resepsionis). "Pak Dino Siap."
- **Gambar mental:** diagram reconciliation loop di 3.2, ditambah langkah rolling update: +1 baru, tunggu ready, −1 lama.
- **Flashcard:**

| Pertanyaan | Jawaban |
|---|---|
| Apa itu desired state? | Keadaan yang diinginkan, ditulis di YAML; controller menyamakan kenyataan dengannya |
| Fungsi Deployment? | Menjaga jumlah replika pod dan mengatur rolling update |
| Fungsi Service? | Alamat stabil di depan pod; membagi trafik ke pod yang ready |
| Gagal liveness vs readiness? | Restart container vs dikeluarkan dari Service |
| Arti `maxUnavailable: 0, maxSurge: 1`? | Tambah satu pod baru, tunggu ready, baru matikan satu lama |
| Apa yang terjadi saat pod baru tidak pernah ready? | Rollout macet; pod lama tetap melayani |
| Beda requests dan limits? | Jaminan untuk penjadwalan vs batas atas pemakaian |
| Di mana Kubernetes menyimpan keadaan cluster? | etcd |

## 9. ✅ Key Takeaways

1. Kubernetes bekerja dengan desired state: kita menyatakan apa yang diinginkan, controller terus menyamakan kenyataan.
2. Pod bisa mati dan diganti kapan saja; aplikasi harus stateless dan menyimpan data di luar pod.
3. Readiness probe menentukan siapa yang menerima trafik; liveness probe menentukan siapa yang di-restart.
4. Rolling update dengan readiness probe yang jujur dan `maxUnavailable: 0` membuat versi rusak macet tanpa merusak layanan.
5. Requests dan limits membuat penjadwalan dan isolasi sumber daya bisa diprediksi.
6. Kubernetes membawa kurva belajar dan biaya operasional; untuk tim kecil, alternatif yang lebih sederhana sering lebih tepat.

## 10. 📝 Latihan

### Kuis Cepat (5 soal)
1. Deployment menyatakan 3 replika. Satu node mati bersama 1 pod. Apa yang terjadi?
   a) Tidak ada · b) Controller membuat pod pengganti di node lain · c) Deployment dihapus · d) Semua pod di-restart
2. `/readyz` gagal pada satu pod. Akibatnya?
   a) Pod di-restart · b) Pod dikeluarkan dari Service sampai siap lagi · c) Pod dihapus · d) Seluruh Deployment berhenti
3. Liveness probe memeriksa koneksi database. Database lambat 1 menit. Risikonya?
   a) Tidak ada · b) Semua pod di-restart bersamaan dan pemulihan makin lambat · c) Database jadi cepat · d) Pod dikeluarkan dari Service
4. Rolling update dengan `maxUnavailable: 0`, versi baru tidak pernah ready. Apa yang dilihat pengguna?
   a) Error · b) Versi lama tetap melayani · c) Halaman kosong · d) Versi baru
5. Mengapa memakai tag image tetap, bukan `latest`?
   a) Lebih cepat · b) Agar jelas versi mana yang berjalan dan rollback bisa diandalkan · c) Wajib oleh Kubernetes · d) Lebih aman dari serangan

### Latihan Berjenjang
| Tingkat | Soal |
|---|---|
| ⭐ Konsep | Gambar alur rolling update dari 3 pod v1 ke 3 pod v2 dengan `maxSurge: 1, maxUnavailable: 0`, langkah demi langkah, termasuk kapan setiap pod mulai dan berhenti menerima trafik |
| ⭐⭐ Coding / Lab | Ubah `app.py` agar menangani sinyal SIGTERM dengan *graceful shutdown*: berhenti menerima koneksi baru, selesaikan request yang berjalan, lalu keluar. Tambahkan `terminationGracePeriodSeconds` dan hook `preStop` di Deployment. Uji dengan rolling update sambil mengamati kolom `gagal` |
| ⭐⭐⭐ Desain | Rancang deployment untuk 5 service toko di Kubernetes terkelola: probe untuk setiap service, requests/limits, autoscaling, cara menyimpan rahasia, dan apa yang tetap di luar cluster (database, Redis, object storage). Sertakan alasan untuk setiap keputusan |

**Whiteboard Drill (10 menit):** tanpa melihat catatan, gambar cluster dengan 2 node, satu Deployment 3 replika, dan satu Service. Tunjukkan apa yang terjadi saat satu pod gagal liveness, saat satu pod gagal readiness, dan saat satu node mati.

**Debat A vs B:** *Pilihan A:* Kubernetes terkelola. *Pilihan B:* platform container serverless (misalnya Cloud Run atau sejenisnya). Untuk toko dengan 3 service, trafik 50 rps, dan tim 4 engineer tanpa pengalaman Kubernetes, mana yang kamu pilih? Tulis 3 alasan, lalu bandingkan dengan analisis.

<details><summary>Kunci jawaban & rubrik penilaian diri</summary>

**Kuis:** 1-b · 2-b · 3-b · 4-b · 5-b.

**Latihan ⭐ (kerangka):** awal: v1-a, v1-b, v1-c melayani. (1) Buat v2-a; belum ready, tidak menerima trafik. (2) v2-a ready → masuk Service; matikan v1-a. (3) Buat v2-b; setelah ready, matikan v1-b. (4) Buat v2-c; setelah ready, matikan v1-c. Selama proses, jumlah pod ready tidak pernah di bawah 3.

**Debat A vs B (analisis ringkas):** untuk 3 service, 50 rps, dan tim tanpa pengalaman Kubernetes, B biasanya lebih tepat: deploy container, autoscaling, dan TLS ditangani platform, sehingga tim fokus ke produk. A memberi kendali dan portabilitas, tetapi menuntut belajar banyak konsep dan merawat cluster. A mulai layak saat jumlah service dan tim bertambah, kebutuhan jaringan atau penjadwalan menjadi khusus, atau biaya platform serverless di skala besar melampaui biaya mengelola cluster.

**Rubrik penilaian diri (0–2 per baris):**
| Aspek | Nilai |
|---|---|
| Membedakan liveness dan readiness dengan benar | |
| Menjelaskan rolling update yang aman | |
| Menyebut state di luar pod, requests/limits | |
| Menilai biaya Kubernetes terhadap kebutuhan | |

</details>

## 11. 🎤 Pertanyaan Wawancara

| # | Pertanyaan | Kerangka jawaban | Red flag |
|---|---|---|---|
| 1 | Jelaskan Pod, Deployment, dan Service | Unit terkecil; penjaga replika dan rolling update; alamat stabil ke pod ready | Menyamakan pod dengan container atau VM |
| 2 | Beda liveness dan readiness probe? | Restart vs dikeluarkan dari Service; apa yang diperiksa masing-masing | Liveness memeriksa database |
| 3 | Bagaimana deploy tanpa downtime di Kubernetes? | Rolling update, readiness, maxUnavailable 0, graceful shutdown, rollback | "Kubernetes otomatis tanpa downtime" |
| 4 | Kapan Kubernetes tidak tepat? | Sedikit service, tim kecil, tanpa tim platform; alternatif terkelola | "Selalu tepat" |
| 5 | Apa yang terjadi saat node mati? | Pod di node itu diganti di node lain oleh controller; data lokal hilang; pentingnya state di luar | Tidak tahu |

**Pertanyaan lanjutan ("bagaimana kalau…"):** satu pod terus CrashLoopBackOff? Cluster kehabisan kapasitas node? etcd tidak sehat?

## 12. 🔗 Lanjut Belajar

Di bab berikutnya (**I13: Autentikasi/Otorisasi + Real-time + Capstone**), kita menutup Level 2 dengan login, komunikasi real-time, dan capstone chat/notifikasi. Konsep dari bab ini akan kembali di A03 (etcd dan Raft di balik control plane), A08 (cluster di beberapa region), A10 (observability dan chaos di cluster), dan A11 (keamanan: RBAC, Secret, zero trust).

- Bacaan primer: dokumentasi Kubernetes tentang [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) dan [liveness, readiness, and startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).
- 🔍 **Bandingkan sumber** (BL-40). Baca setelah kamu menulis pemahamanmu sendiri:
  → *system-design-primer* (donnemartin): tidak membahas Kubernetes secara khusus
  → *system-design* (karanpratapsingh): bab "Virtual Machines (VMs) and Containers"
  → *system-design-101* (ByteByteGo): panduan tentang Kubernetes, Docker, dan deployment
  Topik ini tidak ada sebagai bab di sumber-sumber utama, sehingga kurikulum menambahkannya (BL-08). Bab ini menekankan readiness probe dan rolling update karena di situlah kebanyakan gangguan deploy terjadi. Isi tautan belum diverifikasi penuh (BL-42).
- Pertanyaan terbuka? Catat di [BACKLOG.md](../../BACKLOG.md) dengan ID `BL-xx`.

---

## ✔️ Daftar Periksa Penulis (hapus sebelum terbit)
- [x] Analogi dari kehidupan sehari-hari (mandor proyek). (BL-25)
- [x] Istilah Inggris dijelaskan saat pertama muncul. (BL-03)
- [x] Contoh nyata punya sumber primer + tahun (Borg 2015, ACM Queue 2016). (BL-06)
- [x] Kotak "Bandingkan sumber" terisi. (BL-40)
- [x] Kotak Keamanan: root, Secret, RBAC, NetworkPolicy. (BL-09)
- [x] Bab Kubernetes sesuai keputusan BL-08; cluster lokal ringan (kind, 2 node).
- [x] Aplikasi dan probe diuji di Docker; sintaks YAML diperiksa.
- [ ] **Lab dijalankan di cluster kind sungguhan, termasuk rolling update dan HPA. BELUM.** (BL-04, BL-19)
- [ ] Pilot dengan pembaca. (BL-21)
