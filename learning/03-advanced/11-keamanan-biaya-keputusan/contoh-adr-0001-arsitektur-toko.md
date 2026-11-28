# ADR 0001: Monolith modular dengan PostgreSQL terkelola untuk toko online

**Status:** Diterima (contoh latihan untuk bab A11)
**Tanggal:** 28-11-2026
**Pengambil keputusan:** tim toko Bu Sari (3 developer, 1 orang operasional paruh waktu)

## Konteks

- Toko melayani ±1 juta pesanan per bulan dan ±300 juta request API per bulan, dengan puncak 5× rata-rata saat promo (B10).
- Tim kecil: 3 developer, tanpa tim platform khusus. Tidak ada yang berpengalaman mengoperasikan Kafka atau Kubernetes di produksi.
- Kebutuhan konsistensi: pembayaran, stok, dan pesanan harus konsisten (A04); katalog dan rekomendasi boleh basi beberapa menit.
- SLO checkout 99,9% per 30 hari (A10). RPO pembayaran ±0 untuk kegagalan zona, RTO 15 menit untuk kegagalan region (A08).
- Tiga desain dibandingkan dengan `alat biaya` (harga contoh, bukan harga resmi):

| Desain | Biaya 1× | Biaya 10× | Catatan |
|---|---|---|---|
| A. Monolith modular, 2 VM + PostgreSQL terkelola | ±$1.042 | ±$5.875 | Satu basis kode, satu database, transaksi lokal |
| B. 8 microservices di Kubernetes + Kafka | ±$2.453 | ±$13.692 | Butuh saga, outbox, tracing, operasi Kafka |
| C. Serverless + NoSQL | ±$966 | ±$9.658 | Biaya tumbuh linear dengan request; transaksi lintas entitas sulit |

## Keputusan

Kami memakai **monolith modular** (I06) di dua VM di belakang load balancer, dengan **PostgreSQL terkelola** (primary + standby sinkron di zona lain) dan backup lintas region. Modul (katalog, keranjang, pesanan, pembayaran) dipisahkan di kode dengan batas yang jelas dan tabel milik masing-masing modul, sehingga bisa dipecah menjadi service kalau kebutuhan berubah. Multi-tenancy toko mitra memakai kolom `tenant` dengan Row-Level Security PostgreSQL (lab A11).

## Konsekuensi

**Positif:**
- Pembayaran, stok, dan pesanan berada dalam satu transaksi database; tidak perlu saga atau 2PC (A04).
- Biaya terendah kedua pada beban sekarang dan terendah pada 10× menurut model contoh.
- Satu deploy, satu set log dan metrik; tim kecil bisa mengoperasikannya.

**Negatif dan risiko:**
- Satu database primary menjadi batas skala tulis. Pemicu peninjauan ulang: utilisasi CPU database puncak > 60% atau p99 tulis > 50 ms selama dua minggu.
- Deploy satu modul mendeploy semuanya; pakai feature flag dan deploy bertahap.
- Failover region manual (warm standby): RTO 15 menit bergantung pada runbook yang dilatih tiap kuartal.
- Biaya serverless (C) lebih rendah sedikit pada beban sekarang; kami menerima selisih ±$76/bulan demi transaksi lokal dan pengalaman tim.

**Yang perlu dilakukan:**
- Runbook failover region dan game day per kuartal (A08).
- Alert burn rate untuk checkout (A10).
- Tinjau ulang ADR ini saat pemicu di atas tercapai, atau saat tim lebih dari 10 developer.
