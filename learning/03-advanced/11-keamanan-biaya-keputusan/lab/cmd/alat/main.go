// alat untuk lab A11.
//   alat sertifikat   buat CA internal, sertifikat server & klien, dan CA "penyusup"
//   alat mtls         uji koneksi ke service pembayaran dengan berbagai identitas
//   alat rls          multi-tenancy: bug kueri tanpa filter tenant, tanpa dan dengan Row-Level Security
//   alat biaya        perkiraan biaya bulanan tiga desain (harga CONTOH di harga-contoh.json)
//   alat smoke        uji asap
package main

import (
	"context"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	_ "embed"
	"encoding/json"
	"encoding/pem"
	"fmt"
	"io"
	"math/big"
	"net/http"
	"os"
	"strings"
	"time"

	"github.com/jackc/pgx/v5"
)

//go:embed harga-contoh.json
var hargaJSON []byte

var ctx = context.Background()

const dir = "/sertifikat"

func gagal(s string) { fmt.Println("GAGAL:", s); os.Exit(1) }

func simpan(nama string, tipe string, data []byte, mode os.FileMode) {
	f, err := os.OpenFile(dir+"/"+nama, os.O_CREATE|os.O_TRUNC|os.O_WRONLY, mode)
	if err != nil {
		gagal(err.Error())
	}
	pem.Encode(f, &pem.Block{Type: tipe, Bytes: data})
	f.Close()
}

type ca struct {
	cert *x509.Certificate
	key  *ecdsa.PrivateKey
}

func buatCA(nama string) ca {
	k, _ := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	t := &x509.Certificate{SerialNumber: big.NewInt(time.Now().UnixNano()), Subject: pkix.Name{CommonName: nama},
		NotBefore: time.Now().Add(-time.Hour), NotAfter: time.Now().Add(30 * 24 * time.Hour),
		IsCA: true, KeyUsage: x509.KeyUsageCertSign, BasicConstraintsValid: true}
	der, _ := x509.CreateCertificate(rand.Reader, t, t, &k.PublicKey, k)
	c, _ := x509.ParseCertificate(der)
	return ca{c, k}
}

func terbitkan(oleh ca, cn string, server bool) ([]byte, *ecdsa.PrivateKey) {
	k, _ := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	t := &x509.Certificate{SerialNumber: big.NewInt(time.Now().UnixNano()), Subject: pkix.Name{CommonName: cn},
		NotBefore: time.Now().Add(-time.Hour), NotAfter: time.Now().Add(24 * time.Hour), // umur pendek
		KeyUsage: x509.KeyUsageDigitalSignature, ExtKeyUsage: []x509.ExtKeyUsage{x509.ExtKeyUsageClientAuth}}
	if server {
		t.ExtKeyUsage = []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth}
		t.DNSNames = []string{cn}
	}
	der, err := x509.CreateCertificate(rand.Reader, t, oleh.cert, &k.PublicKey, oleh.key)
	if err != nil {
		gagal(err.Error())
	}
	return der, k
}

func simpanPasangan(nama string, der []byte, k *ecdsa.PrivateKey) {
	simpan(nama+".crt", "CERTIFICATE", der, 0o644)
	kb, _ := x509.MarshalECPrivateKey(k)
	simpan(nama+".key", "EC PRIVATE KEY", kb, 0o600)
}

func sertifikat() {
	asli := buatCA("CA internal toko")
	simpan("ca.crt", "CERTIFICATE", asli.cert.Raw, 0o644)
	for _, x := range []struct {
		cn     string
		server bool
	}{{"katalog", false}, {"pesanan", false}} {
		der, k := terbitkan(asli, x.cn, x.server)
		simpanPasangan(x.cn, der, k)
	}
	palsu := buatCA("CA penyusup")
	der, k := terbitkan(palsu, "pesanan", false) // nama sama, penerbit lain
	simpanPasangan("penyusup-pesanan", der, k)
	der, k = terbitkan(asli, "pembayaran", true) // ditulis terakhir: service menunggu file ini
	simpanPasangan("pembayaran", der, k)
	fmt.Println("sertifikat dibuat di /sertifikat: ca, pembayaran (server), katalog, pesanan, penyusup-pesanan (CA lain)")
}

func klienTLS(identitas string) *http.Client {
	caPEM, _ := os.ReadFile(dir + "/ca.crt")
	pool := x509.NewCertPool()
	pool.AppendCertsFromPEM(caPEM)
	cfg := &tls.Config{RootCAs: pool, MinVersion: tls.VersionTLS13}
	if identitas != "" {
		c, err := tls.LoadX509KeyPair(dir+"/"+identitas+".crt", dir+"/"+identitas+".key")
		if err != nil {
			gagal(err.Error())
		}
		// selalu kirim sertifikat ini, meskipun penerbitnya tidak ada di daftar CA yang diminta server
		cfg.GetClientCertificate = func(*tls.CertificateRequestInfo) (*tls.Certificate, error) { return &c, nil }
	}
	return &http.Client{Timeout: 3 * time.Second, Transport: &http.Transport{TLSClientConfig: cfg}}
}

func coba(label string, k *http.Client, url string) string {
	r, err := k.Get(url)
	if err != nil {
		e := err.Error()
		if i := strings.LastIndex(e, ": "); i > 0 {
			e = e[i+2:]
		}
		hasil := "DITOLAK saat koneksi: " + e
		fmt.Printf("  %-44s %s\n", label, hasil)
		return "tolak"
	}
	b, _ := io.ReadAll(r.Body)
	r.Body.Close()
	fmt.Printf("  %-44s HTTP %d %s\n", label, r.StatusCode, strings.TrimSpace(string(b)))
	return fmt.Sprint(r.StatusCode)
}

func mtls() []string {
	for i := 0; ; i++ {
		if _, err := os.Stat(dir + "/pembayaran.crt"); err == nil {
			break
		}
		if i > 50 {
			gagal("belum ada sertifikat; jalankan 'alat sertifikat'")
		}
		time.Sleep(200 * time.Millisecond)
	}
	time.Sleep(2 * time.Second) // beri waktu service memuat sertifikat
	base := "https://pembayaran:8443"
	var h []string
	h = append(h, coba("HTTP biasa tanpa TLS", &http.Client{Timeout: 3 * time.Second}, "http://pembayaran:8443/bayar"))
	h = append(h, coba("TLS tanpa sertifikat klien", klienTLS(""), base+"/bayar"))
	h = append(h, coba("sertifikat 'pesanan' dari CA penyusup", klienTLS("penyusup-pesanan"), base+"/bayar"))
	h = append(h, coba("sertifikat sah 'katalog' → /bayar", klienTLS("katalog"), base+"/bayar"))
	h = append(h, coba("sertifikat sah 'katalog' → /status", klienTLS("katalog"), base+"/status"))
	h = append(h, coba("sertifikat sah 'pesanan' → /bayar", klienTLS("pesanan"), base+"/bayar"))
	return h
}

func sambung(user, pass string) *pgx.Conn {
	for i := 0; i < 50; i++ {
		c, err := pgx.Connect(ctx, fmt.Sprintf("postgres://%s:%s@db:5432/toko", user, pass))
		if err == nil {
			return c
		}
		time.Sleep(200 * time.Millisecond)
	}
	gagal("Postgres tidak bisa dihubungi")
	return nil
}

func rls() (bocorTanpa, bocorDengan int) {
	pemilik := sambung("lab", os.Getenv("POSTGRES_PASSWORD"))
	defer pemilik.Close(ctx)
	app := sambung("aplikasi", "aplikasi-lokal")
	defer app.Close(ctx)

	uji := func(label string) int {
		app.Exec(ctx, "SET app.tenant = 'toko-sari'")
		var isi string
		// BUG: aplikasi lupa "AND tenant = $2" (IDOR/BOLA, B04). Pesanan 3 milik toko-budi.
		err := app.QueryRow(ctx, "SELECT isi FROM pesanan WHERE id = $1", 3).Scan(&isi)
		var semua int
		app.QueryRow(ctx, "SELECT count(*) FROM pesanan").Scan(&semua)
		bocor := 0
		if err == nil {
			bocor = 1
			isi = fmt.Sprintf("BOCOR: %q milik toko-budi", isi)
		} else {
			isi = "tidak ditemukan"
		}
		fmt.Printf("  %-22s sebagai toko-sari minta pesanan 3: %-34s | SELECT count(*): %d baris\n", label, isi, semua)
		return bocor
	}
	fmt.Println("20 pesanan: 10 milik toko-sari, 10 milik toko-budi. Kueri aplikasi berisi bug: lupa filter tenant.")
	pemilik.Exec(ctx, "ALTER TABLE pesanan DISABLE ROW LEVEL SECURITY")
	bocorTanpa = uji("tanpa RLS")
	pemilik.Exec(ctx, "ALTER TABLE pesanan ENABLE ROW LEVEL SECURITY")
	bocorDengan = uji("dengan RLS")

	app.Exec(ctx, "RESET app.tenant")
	var n int
	app.QueryRow(ctx, "SELECT count(*) FROM pesanan").Scan(&n)
	fmt.Printf("  %-22s tenant tidak diatur → %d baris (gagal tertutup)\n", "dengan RLS", n)
	pemilik.QueryRow(ctx, "SELECT count(*) FROM pesanan").Scan(&n)
	var super bool
	pemilik.QueryRow(ctx, "SELECT rolsuper FROM pg_roles WHERE rolname = current_user").Scan(&super)
	fmt.Printf("  %-22s tersambung sebagai pemilik tabel (superuser=%v) → %d baris\n", "dengan RLS", super, n)
	pemilik.Exec(ctx, "ALTER TABLE pesanan FORCE ROW LEVEL SECURITY")
	pemilik.QueryRow(ctx, "SELECT count(*) FROM pesanan").Scan(&n)
	fmt.Printf("  %-22s pemilik superuser setelah FORCE ROW LEVEL SECURITY → %d baris (superuser selalu melewati RLS)\n", "dengan RLS + FORCE", n)
	pemilik.Exec(ctx, "ALTER TABLE pesanan NO FORCE ROW LEVEL SECURITY")
	return
}

func biaya() {
	var h map[string]any
	json.Unmarshal(hargaJSON, &h)
	p := func(k string) float64 { return h[k].(float64) }
	jam := p("jam_per_bulan")
	fmt.Println(h["_peringatan"])
	type baris struct {
		nama  string
		nilai float64
	}
	// beban dasar: 1 juta pesanan/bulan, ±300 request API per pesanan (jelajah, cari, keranjang)
	hitung := func(skala float64) map[string][]baris {
		req := 300e6 * skala
		egressGB := 2000 * skala
		storGB := 500 * skala
		d := map[string][]baris{}
		d["A. Monolith modular, 2 VM + DB terkelola"] = []baris{
			{"VM aplikasi 4 vCPU", 2 * skala * p("vm_4vcpu_per_jam") * jam},
			{"DB terkelola 4 vCPU, primary + standby", 2 * p("db_terkelola_4vcpu_per_jam") * jam * max(1, skala/4)},
			{"load balancer", p("load_balancer_per_jam") * jam},
			{"object storage", storGB * p("object_storage_per_gb_bulan")},
			{"egress", egressGB * p("egress_per_gb")},
		}
		node := 6 * skala
		d["B. 8 microservices di Kubernetes + Kafka"] = []baris{
			{"control plane", p("k8s_control_plane_per_jam") * jam},
			{"node 4 vCPU", node * p("vm_4vcpu_per_jam") * jam},
			{"3 DB terkelola 2 vCPU + standby", 6 * p("db_terkelola_2vcpu_per_jam") * jam * max(1, skala/4)},
			{"Kafka terkelola 3 broker", 3 * p("kafka_terkelola_per_broker_per_jam") * jam * max(1, skala/4)},
			{"load balancer", p("load_balancer_per_jam") * jam},
			{"observability per node", node * p("observability_per_bulan_per_node")},
			{"object storage", storGB * p("object_storage_per_gb_bulan")},
			{"egress", egressGB * p("egress_per_gb")},
		}
		d["C. Serverless (fungsi + API gateway + NoSQL)"] = []baris{
			{"API gateway", req / 1e6 * p("api_gateway_per_juta")},
			{"fungsi: panggilan", req / 1e6 * p("fungsi_per_juta_panggilan")},
			{"fungsi: 512 MB × 100 ms", req * 0.5 * 0.1 * p("fungsi_per_gb_detik")},
			{"NoSQL: 3 tulis/pesanan + 20% request menulis", (3e6*skala + 0.2*req) / 1e6 * p("nosql_per_juta_tulis")},
			{"NoSQL: baca (80% request)", 0.8 * req / 1e6 * p("nosql_per_juta_baca")},
			{"NoSQL: penyimpanan 100 GB", 100 * skala * p("nosql_per_gb_bulan")},
			{"object storage", storGB * p("object_storage_per_gb_bulan")},
			{"egress", egressGB * p("egress_per_gb")},
		}
		return d
	}
	urutan := []string{"A. Monolith modular, 2 VM + DB terkelola", "B. 8 microservices di Kubernetes + Kafka", "C. Serverless (fungsi + API gateway + NoSQL)"}
	satu, sepuluh := hitung(1), hitung(10)
	jumlah := func(b []baris) float64 {
		t := 0.0
		for _, x := range b {
			t += x.nilai
		}
		return t
	}
	fmt.Println("\nbeban dasar: 1 juta pesanan/bulan, 300 juta request API/bulan, egress 2 TB")
	for _, n := range urutan {
		fmt.Printf("\n%s\n", n)
		for _, x := range satu[n] {
			fmt.Printf("    %-46s $%9.0f\n", x.nama, x.nilai)
		}
		t1, t10 := jumlah(satu[n]), jumlah(sepuluh[n])
		fmt.Printf("  total 1×: $%.0f/bulan ($%.2f per 1.000 pesanan) | 10×: $%.0f/bulan ($%.2f per 1.000 pesanan)\n",
			t1, t1/1000, t10, t10/10000)
	}
}

func main() {
	if len(os.Args) < 2 {
		gagal("pakai: alat sertifikat|mtls|rls|biaya|smoke")
	}
	switch os.Args[1] {
	case "sertifikat":
		sertifikat()
	case "mtls":
		mtls()
	case "rls":
		rls()
	case "biaya":
		biaya()
	case "smoke":
		sertifikat()
		h := mtls()
		_, b := rls()
		if h[0] != "tolak" && h[0] != "400" || h[1] != "tolak" || h[2] != "tolak" || h[3] != "403" || h[5] != "200" || b != 0 {
			gagal(fmt.Sprintf("hasil tidak sesuai: %v, bocor dengan RLS=%d", h, b))
		}
		fmt.Println("smoke test LULUS")
	default:
		gagal("perintah tidak dikenal")
	}
}
