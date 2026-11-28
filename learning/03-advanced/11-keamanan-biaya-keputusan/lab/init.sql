-- Multi-tenancy: satu tabel untuk semua tenant. Aplikasi tersambung sebagai peran "aplikasi"
-- (bukan pemilik tabel), sehingga Row-Level Security berlaku untuknya.
CREATE TABLE pesanan (id int PRIMARY KEY, tenant text NOT NULL, isi text NOT NULL);
INSERT INTO pesanan SELECT i, CASE WHEN i % 2 = 0 THEN 'toko-sari' ELSE 'toko-budi' END, 'pesanan ' || i
FROM generate_series(1, 20) AS i;

CREATE ROLE aplikasi LOGIN PASSWORD 'aplikasi-lokal';
GRANT SELECT ON pesanan TO aplikasi;

-- Kebijakan RLS: baris hanya terlihat kalau tenant = pengaturan sesi app.tenant.
CREATE POLICY isolasi_tenant ON pesanan
  USING (tenant = current_setting('app.tenant', true));
-- RLS belum diaktifkan; alat menyalakan dan mematikannya untuk perbandingan.
