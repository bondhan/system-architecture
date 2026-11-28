# Glosarium

> Istilah teknis tetap dalam bahasa Inggris, dijelaskan dalam bahasa Indonesia (BL-03). Tumbuh seiring bab. Urut abjad.

| Istilah | Penjelasan | Bab |
|---|---|---|
| availability | Seberapa besar bagian waktu sistem bisa melayani; mis. "tersedia 99,9%". | B01 |
| bottleneck | Bagian sistem dengan kapasitas paling kecil terhadap beban; menentukan batas seluruh sistem. | B01 |
| consistency | Seberapa akurat/sama data yang dilihat pengguna berbeda. | B01 |
| cookie | Data kecil (±4 KB) yang disimpan browser dan dikirim ulang di setiap request ke domain yang sama. | B03 |
| DNS (Domain Name System) | Sistem yang menerjemahkan nama domain (mis. `toko.id`) menjadi alamat IP. Jawabannya di-cache selama TTL. | B02 |
| durability | Jaminan data yang sudah disimpan tidak hilang. | B01 |
| handshake (jabat tangan) | Pertukaran pesan awal untuk membuka koneksi atau menyepakati enkripsi sebelum data dikirim. | B02 |
| HTTP/2, HTTP/3 | Versi HTTP yang menjalankan banyak request di satu koneksi (HTTP/2) dan berjalan di atas QUIC/UDP dengan jabat tangan gabungan (HTTP/3). | B02 |
| keep-alive | Membiarkan koneksi tetap terbuka agar request berikutnya tidak perlu jabat tangan ulang. | B02 |
| latency | Waktu dari request dikirim sampai jawaban diterima. | B01 |
| p50 / p95 / p99 | Persentil latency: 95% request lebih cepat dari p95. Lebih jujur daripada rata-rata. | B01 |
| requirement fungsional | *Apa* yang dilakukan sistem (fitur). | B01 |
| requirement non-fungsional | *Seberapa baik* sistem melakukannya (latency, availability, dsb.). | B01 |
| RTT (round trip time) | Waktu pesan pergi dari klien ke server dan kembali. Dibatasi jarak dan kecepatan cahaya. | B02 |
| scalability | Kemampuan sistem menangani beban lebih besar dengan menambah sumber daya. | B01 |
| session ID (ID sesi) | Penanda acak di cookie yang merujuk ke data sesi pengguna. Siapa pun yang memegangnya bisa menyamar sebagai pengguna itu. | B03 |
| state | Data yang harus diingat di antara dua request (login, isi keranjang, langkah formulir). | B03 |
| stateful / stateless | Server stateful menyimpan state di dirinya sendiri; server stateless tidak, sehingga request boleh dilayani instance mana pun. | B03 |
| sticky session (session affinity) | Load balancer selalu mengirim pengguna yang sama ke server yang sama. | B03 |
| TCP | Protokol transport yang andal: data tiba berurutan, yang hilang dikirim ulang. Butuh jabat tangan 1 RTT. | B02 |
| throughput | Jumlah pekerjaan yang diselesaikan per satuan waktu, mis. request per detik (rps). | B01 |
| TLS | Protokol enkripsi di balik HTTPS. Jabat tangan TLS 1.2 butuh 2 RTT, TLS 1.3 butuh 1 RTT. | B02 |
| TTFB (time to first byte) | Waktu sejak request dikirim sampai byte pertama jawaban diterima. | B02 |
| TTL (time to live) | Batas waktu sebuah data boleh disimpan di cache sebelum harus diambil ulang. | B02 |
| waktu layanan (service time, S) | Lama satu worker mengerjakan satu request. Kapasitas ≈ 1 / S. | B01 |
| worker | Satu jalur kerja yang memproses request (thread, proses, atau kasir dalam analogi). | B01 |
