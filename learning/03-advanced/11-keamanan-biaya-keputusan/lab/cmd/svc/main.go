// svc: service "pembayaran" yang hanya menerima koneksi mTLS (zero trust antar-service).
//   - klien wajib menunjukkan sertifikat yang ditandatangani CA internal
//   - identitas pemanggil diambil dari CommonName sertifikat
//   - otorisasi: hanya service "pesanan" yang boleh memanggil /bayar
package main

import (
	"crypto/tls"
	"crypto/x509"
	"fmt"
	"log"
	"net/http"
	"os"
	"time"
)

func main() {
	dir := "/sertifikat"
	for i := 0; ; i++ { // tunggu sertifikat dibuat oleh "alat sertifikat"
		if _, err := os.Stat(dir + "/pembayaran.crt"); err == nil {
			break
		}
		if i%30 == 0 {
			log.Print("menunggu sertifikat di /sertifikat ...")
		}
		time.Sleep(time.Second)
	}
	caPEM, _ := os.ReadFile(dir + "/ca.crt")
	pool := x509.NewCertPool()
	pool.AppendCertsFromPEM(caPEM)

	izin := map[string]map[string]bool{ // jalur → service yang boleh memanggil
		"/bayar":  {"pesanan": true},
		"/status": {"pesanan": true, "katalog": true},
	}
	mux := http.NewServeMux()
	for jalur := range izin {
		jalur := jalur
		mux.HandleFunc(jalur, func(w http.ResponseWriter, r *http.Request) {
			pemanggil := r.TLS.PeerCertificates[0].Subject.CommonName
			if !izin[jalur][pemanggil] {
				http.Error(w, fmt.Sprintf("%s tidak boleh memanggil %s", pemanggil, jalur), http.StatusForbidden)
				return
			}
			fmt.Fprintf(w, "ok: %s memanggil %s", pemanggil, jalur)
		})
	}
	srv := &http.Server{
		Addr:    ":8443",
		Handler: mux,
		TLSConfig: &tls.Config{
			ClientAuth: tls.RequireAndVerifyClientCert, // tanpa sertifikat klien yang sah: koneksi ditolak
			ClientCAs:  pool,
			MinVersion: tls.VersionTLS13,
		},
		ErrorLog: log.New(os.Stderr, "tls: ", 0),
	}
	log.Print("pembayaran siap di :8443 (mTLS)")
	log.Fatal(srv.ListenAndServeTLS(dir+"/pembayaran.crt", dir+"/pembayaran.key"))
}
