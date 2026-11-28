// alat untuk lab multi-region.
//   alat latensi <asinkron|sinkron>   latency tulis/baca dari jkt dan sgp
//   alat bencana <asinkron|sinkron>   region jkt hilang saat tulisan berjalan → failover ke sgp; ukur RPO & RTO
//   alat smoke                        uji asap
// Jarak jkt–sgp disimulasikan: 40 ms setiap arah (RTT ±80 ms) di semua jalur lintas region.
package main

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"sort"
	"time"

	"github.com/jackc/pgx/v5"
)

var ctx = context.Background()

const api = "http://toxiproxy:8474"

func gagal(s string) { fmt.Println("GAGAL:", s); os.Exit(1) }

func dsn(host string, port int) string {
	return fmt.Sprintf("postgres://lab:%s@%s:%d/toko?connect_timeout=2", os.Getenv("POSTGRES_PASSWORD"), host, port)
}

var (
	jktLokal = dsn("toxiproxy", 6000) // aplikasi di region jkt → primary jkt
	sgpKeJkt = dsn("toxiproxy", 6001) // aplikasi di region sgp → primary jkt (lintas region)
	sgpLokal = dsn("db-sgp", 5432)    // aplikasi di region sgp → database sgp
)

func toxi(metode, jalur string, isi any) {
	b, _ := json.Marshal(isi)
	req, _ := http.NewRequest(metode, api+jalur, bytes.NewReader(b))
	req.Header.Set("Content-Type", "application/json")
	if r, err := http.DefaultClient.Do(req); err == nil {
		r.Body.Close()
	}
}

func pasangJarak() {
	for _, p := range []string{"app_sgp_jkt", "replikasi"} {
		for _, arah := range []string{"upstream", "downstream"} {
			toxi("POST", "/proxies/"+p+"/toxics", map[string]any{"name": "jarak_" + arah, "type": "latency", "stream": arah,
				"attributes": map[string]any{"latency": 40}})
		}
	}
}

func sambung(d string) *pgx.Conn {
	for i := 0; i < 60; i++ {
		c, err := pgx.Connect(ctx, d)
		if err == nil {
			return c
		}
		time.Sleep(500 * time.Millisecond)
	}
	gagal("tidak bisa tersambung: " + d)
	return nil
}

func setMode(mode string) {
	c := sambung(jktLokal)
	defer c.Close(ctx)
	nama := ""
	if mode == "sinkron" {
		nama = "sgp"
	}
	c.Exec(ctx, fmt.Sprintf("ALTER SYSTEM SET synchronous_standby_names = '%s'", nama))
	c.Exec(ctx, "SELECT pg_reload_conf()")
	time.Sleep(500 * time.Millisecond)
	var s string
	c.QueryRow(ctx, "SELECT coalesce((SELECT sync_state FROM pg_stat_replication WHERE application_name='sgp'),'tidak tersambung')").Scan(&s)
	fmt.Printf("mode replikasi: %s (status standby sgp: %s)\n", mode, s)
}

func tungguReplika() {
	c := sambung(jktLokal)
	defer c.Close(ctx)
	for i := 0; i < 120; i++ {
		var n int
		c.QueryRow(ctx, "SELECT count(*) FROM pg_stat_replication WHERE application_name='sgp' AND state='streaming'").Scan(&n)
		if n == 1 {
			return
		}
		time.Sleep(500 * time.Millisecond)
	}
	gagal("standby sgp tidak streaming")
}

func median(d []time.Duration) float64 {
	sort.Slice(d, func(i, j int) bool { return d[i] < d[j] })
	return float64(d[len(d)/2].Microseconds()) / 1000
}

func latensi(mode string) {
	tungguReplika()
	toxi("POST", "/reset", nil)
	pasangJarak()
	setMode(mode)
	ukur := func(label, d, sql string, baca bool) {
		c := sambung(d)
		defer c.Close(ctx)
		var ds []time.Duration
		for i := 0; i < 50; i++ {
			t := time.Now()
			if baca {
				var n int
				c.QueryRow(ctx, sql).Scan(&n)
			} else if _, err := c.Exec(ctx, sql, fmt.Sprintf("lat-%d", i)); err != nil {
				gagal(err.Error())
			}
			ds = append(ds, time.Since(t))
		}
		fmt.Printf("  %-46s median %6.1f ms\n", label, median(ds))
	}
	tulis := "INSERT INTO catatan (isi) VALUES ($1)"
	ukur("tulis dari jkt ke primary jkt", jktLokal, tulis, false)
	ukur("tulis dari sgp ke primary jkt (lintas region)", sgpKeJkt, tulis, false)
	ukur("baca dari sgp ke primary jkt (lintas region)", sgpKeJkt, "SELECT count(*) FROM catatan", true)
	ukur("baca dari sgp ke standby sgp (lokal)", sgpLokal, "SELECT count(*) FROM catatan", true)
}

func bencana(mode string) {
	tungguReplika()
	toxi("POST", "/reset", nil)
	pasangJarak()
	setMode(mode)
	c := sambung(jktLokal)
	c.Exec(ctx, "TRUNCATE catatan")
	fmt.Println("penulis di jkt mengirim tulisan bernomor terus-menerus; setelah 3 detik region jkt hilang")

	var dikonfirmasi []int
	n := 0
	mulai := time.Now()
	var tHilang time.Time
	hilang := false
	var gagalPertama time.Time
	nSebelum := 0
	var conn = c
	var tPulih time.Duration
	for {
		if !hilang && time.Since(mulai) > 3*time.Second {
			for _, p := range []string{"app_jkt", "app_sgp_jkt", "replikasi"} {
				toxi("POST", "/proxies/"+p, map[string]any{"enabled": false})
			}
			tHilang, hilang = time.Now(), true
			nSebelum = len(dikonfirmasi)
			fmt.Printf("  t=3.0 s  REGION JKT HILANG (%d tulisan sudah dikonfirmasi ke klien)\n", nSebelum)
		}
		n++
		cc, cancel := context.WithTimeout(ctx, 500*time.Millisecond)
		_, err := conn.Exec(cc, "INSERT INTO catatan (id, isi) VALUES ($1, 'x')", n)
		cancel()
		if err == nil {
			dikonfirmasi = append(dikonfirmasi, n)
			gagalPertama = time.Time{}
			if hilang && tPulih == 0 {
				tPulih = time.Since(tHilang)
				fmt.Printf("  t=%.1f s  tulisan pertama berhasil di sgp: RTO ±%d ms\n", time.Since(mulai).Seconds(), tPulih.Milliseconds())
			}
			if tPulih > 0 && time.Since(tHilang) > tPulih+2*time.Second {
				break
			}
			continue
		}
		if gagalPertama.IsZero() {
			gagalPertama = time.Now()
		}
		time.Sleep(100 * time.Millisecond)
		// detektor: gagal terus selama 2 detik → failover (menghindari failover karena gangguan sesaat)
		if hilang && tPulih == 0 && time.Since(gagalPertama) >= 2*time.Second {
			fmt.Printf("  t=%.1f s  tulisan gagal terus selama 2 detik → promosikan sgp menjadi primary\n", time.Since(mulai).Seconds())
			s := sambung(sgpLokal)
			if _, err := s.Exec(ctx, "SELECT pg_promote(wait => true)"); err != nil {
				gagal(err.Error())
			}
			s.Close(ctx)
			conn = sambung(sgpLokal)
		}
	}
	// RPO: tulisan yang dikonfirmasi sebelum bencana tetapi tidak ada di sgp
	s := sambung(sgpLokal)
	defer s.Close(ctx)
	ada := map[int]bool{}
	rows, _ := s.Query(ctx, "SELECT id FROM catatan")
	for rows.Next() {
		var id int
		rows.Scan(&id)
		ada[id] = true
	}
	rows.Close()
	hilangN, pertama, terakhir := 0, 0, 0
	for _, id := range dikonfirmasi {
		if id < n && !ada[id] {
			hilangN++
			if pertama == 0 {
				pertama = id
			}
			terakhir = id
		}
	}
	laju := float64(nSebelum) / 3.0 // laju tulis sebelum bencana
	fmt.Printf("  RPO: %d tulisan yang sudah dikonfirmasi ke klien tidak ada di sgp", hilangN)
	if hilangN > 0 {
		fmt.Printf(" (nomor %d–%d, ±%.0f ms data pada laju %.0f tulisan/detik)", pertama, terakhir, float64(hilangN)/laju*1000, laju)
	}
	fmt.Println()

	// jkt "kembali": apakah ia punya tulisan yang tidak ada di sgp?
	toxi("POST", "/proxies/app_jkt", map[string]any{"enabled": true})
	j := sambung(jktLokal)
	defer j.Close(ctx)
	var peran bool
	j.QueryRow(ctx, "SELECT pg_is_in_recovery()").Scan(&peran)
	cabang := 0
	rows, _ = j.Query(ctx, "SELECT id FROM catatan")
	for rows.Next() {
		var id int
		rows.Scan(&id)
		if !ada[id] {
			cabang++
		}
	}
	rows.Close()
	fmt.Printf("  jkt kembali terlihat: masih menganggap dirinya primary = %v; memegang %d tulisan yang tidak ada di sgp\n", !peran, cabang)
}

func main() {
	if len(os.Args) < 2 {
		gagal("pakai: alat latensi <asinkron|sinkron> | alat bencana <asinkron|sinkron> | alat smoke")
	}
	mode := "asinkron"
	if len(os.Args) > 2 {
		mode = os.Args[2]
	}
	switch os.Args[1] {
	case "latensi":
		latensi(mode)
	case "bencana":
		bencana(mode)
	case "smoke":
		tungguReplika()
		c := sambung(jktLokal)
		c.Exec(ctx, "INSERT INTO catatan (isi) VALUES ('uji-smoke')")
		c.Close(ctx)
		time.Sleep(500 * time.Millisecond)
		s := sambung(sgpLokal)
		var n int
		s.QueryRow(ctx, "SELECT count(*) FROM catatan WHERE isi='uji-smoke'").Scan(&n)
		s.Close(ctx)
		if n < 1 {
			gagal("tulisan tidak sampai ke sgp")
		}
		fmt.Println("tulisan di jkt terlihat di standby sgp")
		fmt.Println("smoke test LULUS")
	default:
		gagal("perintah tidak dikenal")
	}
}
