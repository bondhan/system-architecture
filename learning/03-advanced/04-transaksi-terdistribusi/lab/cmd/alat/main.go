// alat untuk lab transaksi terdistribusi.
//   alat jalankan          reset data, 20 pengguna memesan 10 kursi (kursi 1–10 diperebutkan 2 orang)
//   alat audit             periksa konsistensi uang, kursi, dan notifikasi
//   alat 2pc siapkan|cek|selesai   demo two-phase commit dengan PREPARE TRANSACTION
//   alat smoke             uji asap
package main

import (
	"context"
	"fmt"
	"io"
	"net/http"
	"os"
	"strings"
	"time"

	"github.com/jackc/pgx/v5"
)

var (
	ctx   = context.Background()
	klien = &http.Client{Timeout: 5 * time.Second}
)

const awal = 100000

func gagal(s string) { fmt.Println("GAGAL:", s); os.Exit(1) }

func sambung(nama string) *pgx.Conn {
	dsn := strings.Replace(os.Getenv("DSN"), "/postgres", "/"+nama, 1)
	c, err := pgx.Connect(ctx, dsn)
	if err != nil {
		gagal(err.Error())
	}
	return c
}

func tungguSiap(host string) {
	for i := 0; i < 150; i++ {
		if r, err := klien.Get("http://" + host + ":8080/ping"); err == nil {
			r.Body.Close()
			return
		}
		time.Sleep(100 * time.Millisecond)
	}
	gagal(host + " tidak menjawab")
}

func reset() {
	b := sambung("bayar")
	b.Exec(ctx, `TRUNCATE saldo, pembayaran`)
	for i := 1; i <= 20; i++ {
		b.Exec(ctx, `INSERT INTO saldo VALUES ($1,$2)`, fmt.Sprintf("u%02d", i), awal)
	}
	b.Close(ctx)
	k := sambung("kursi")
	k.Exec(ctx, `TRUNCATE kursi, outbox`)
	for i := 1; i <= 10; i++ {
		k.Exec(ctx, `INSERT INTO kursi VALUES ($1, NULL)`, i)
	}
	k.Close(ctx)
	p := sambung("pesanan")
	p.Exec(ctx, `TRUNCATE saga`)
	p.Close(ctx)
	n := sambung("notif")
	n.Exec(ctx, `TRUNCATE semua, unik`)
	n.Close(ctx)
}

func jalankan(jumlah int) {
	for _, h := range []string{"bayar", "kursi", "pesanan", "notifikasi"} {
		tungguSiap(h)
	}
	reset()
	hasil := map[string]int{}
	for i := 1; i <= jumlah; i++ {
		url := fmt.Sprintf("http://pesanan:8080/pesan?pesanan=p%02d&pengguna=u%02d&kursi=%d", i, i, (i-1)%10+1)
		resp, err := klien.Post(url, "", nil)
		if err != nil {
			hasil["koneksi putus (orkestrator mati)"]++
			fmt.Printf("  p%02d: koneksi putus, menunggu orkestrator hidup lagi\n", i)
			time.Sleep(500 * time.Millisecond)
			tungguSiap("pesanan")
			continue
		}
		b, _ := io.ReadAll(resp.Body)
		resp.Body.Close()
		hasil[strings.TrimSpace(string(b))]++
	}
	fmt.Println("jawaban yang diterima klien:")
	for k, v := range hasil {
		fmt.Printf("  %-40s %d\n", k, v)
	}
}

func audit() bool {
	time.Sleep(4 * time.Second) // beri waktu pemulihan saga dan relay outbox
	b := sambung("bayar")
	defer b.Close(ctx)
	k := sambung("kursi")
	defer k.Close(ctx)
	n := sambung("notif")
	defer n.Close(ctx)
	p := sambung("pesanan")
	defer p.Close(ctx)

	var totalSaldo, lunas, jumlahLunas int
	b.QueryRow(ctx, `SELECT coalesce(sum(saldo),0) FROM saldo`).Scan(&totalSaldo)
	b.QueryRow(ctx, `SELECT count(*), coalesce(sum(jumlah),0) FROM pembayaran WHERE status='lunas'`).Scan(&lunas, &jumlahLunas)
	pesananLunas := map[string]bool{}
	rows, _ := b.Query(ctx, `SELECT pesanan FROM pembayaran WHERE status='lunas'`)
	for rows.Next() {
		var s string
		rows.Scan(&s)
		pesananLunas[s] = true
	}
	rows.Close()

	pemilikKursi := map[string]bool{}
	rows, _ = k.Query(ctx, `SELECT pesanan FROM kursi WHERE pesanan IS NOT NULL`)
	for rows.Next() {
		var s string
		rows.Scan(&s)
		pemilikKursi[s] = true
	}
	rows.Close()

	tanpaKursi, tanpaBayar := 0, 0
	for s := range pesananLunas {
		if !pemilikKursi[s] {
			tanpaKursi++
		}
	}
	for s := range pemilikKursi {
		if !pesananLunas[s] {
			tanpaBayar++
		}
	}
	var semua, unik int
	n.QueryRow(ctx, `SELECT count(*) FROM semua`).Scan(&semua)
	n.QueryRow(ctx, `SELECT count(*) FROM unik`).Scan(&unik)

	fmt.Println("audit:")
	fmt.Printf("  kursi terisi: %d, pembayaran lunas: %d\n", len(pemilikKursi), lunas)
	fmt.Printf("  uang terpotong tanpa kursi: %d pesanan (Rp%d)\n", tanpaKursi, tanpaKursi*50000)
	fmt.Printf("  kursi tanpa pembayaran: %d\n", tanpaBayar)
	kekal := totalSaldo+jumlahLunas == 20*awal
	fmt.Printf("  saldo + pembayaran lunas = Rp%d (seharusnya Rp%d): %v\n", totalSaldo+jumlahLunas, 20*awal, kekal)
	fmt.Printf("  notifikasi: %d diterima, %d unik, untuk %d kursi terisi → hilang %d, duplikat %d\n",
		semua, unik, len(pemilikKursi), len(pemilikKursi)-unik, semua-unik)
	var st []string
	rows, _ = p.Query(ctx, `SELECT status, count(*) FROM saga GROUP BY status ORDER BY status`)
	for rows.Next() {
		var s string
		var c int
		rows.Scan(&s, &c)
		st = append(st, fmt.Sprintf("%s=%d", s, c))
	}
	rows.Close()
	if len(st) > 0 {
		fmt.Printf("  status saga: %s\n", strings.Join(st, ", "))
	}
	return tanpaKursi == 0 && tanpaBayar == 0 && kekal
}

func duaPC(langkah string) {
	b, k := sambung("bayar"), sambung("kursi")
	defer b.Close(ctx)
	defer k.Close(ctx)
	switch langkah {
	case "siapkan":
		reset()
		// fase 1 (prepare): kedua database berjanji bisa commit, lalu koordinator "mati"
		for _, x := range []struct {
			c   *pgx.Conn
			sql string
			id  string
		}{
			{b, `UPDATE saldo SET saldo = saldo - 50000 WHERE pengguna='u01'`, "tiket-u01-bayar"},
			{k, `UPDATE kursi SET pesanan='2pc-u01' WHERE id=1`, "tiket-u01-kursi"},
		} {
			x.c.Exec(ctx, "BEGIN")
			if _, err := x.c.Exec(ctx, x.sql); err != nil {
				gagal(err.Error())
			}
			if _, err := x.c.Exec(ctx, "PREPARE TRANSACTION '"+x.id+"'"); err != nil {
				gagal(err.Error())
			}
		}
		fmt.Println("fase 1 selesai: kedua database PREPARED. Koordinator mati sebelum fase 2 (COMMIT).")
	case "cek":
		rows, _ := b.Query(ctx, `SELECT gid, database, prepared::text FROM pg_prepared_xacts ORDER BY gid`)
		fmt.Println("transaksi yang menggantung (pg_prepared_xacts):")
		for rows.Next() {
			var g, d, t string
			rows.Scan(&g, &d, &t)
			fmt.Printf("  %s di database %s, sejak %s\n", g, d, t[:19])
		}
		rows.Close()
		c := sambung("bayar")
		defer c.Close(ctx)
		c.Exec(ctx, "SET lock_timeout = '2s'")
		mulai := time.Now()
		_, err := c.Exec(ctx, `UPDATE saldo SET saldo = saldo + 1000 WHERE pengguna='u01'`)
		fmt.Printf("transaksi lain mengubah saldo u01: menunggu %d ms, hasil: %v\n", time.Since(mulai).Milliseconds(), err)
		_, err = c.Exec(ctx, `UPDATE saldo SET saldo = saldo + 1000 WHERE pengguna='u02'`)
		fmt.Printf("transaksi lain mengubah saldo u02 (baris lain): hasil error=%v\n", err)
	case "selesai":
		for _, x := range []struct {
			c  *pgx.Conn
			id string
		}{{b, "tiket-u01-bayar"}, {k, "tiket-u01-kursi"}} {
			if _, err := x.c.Exec(ctx, "COMMIT PREPARED '"+x.id+"'"); err != nil {
				fmt.Println("  ", x.id, err)
			}
		}
		var s int
		var p *string
		b.QueryRow(ctx, `SELECT saldo FROM saldo WHERE pengguna='u01'`).Scan(&s)
		k.QueryRow(ctx, `SELECT pesanan FROM kursi WHERE id=1`).Scan(&p)
		fmt.Printf("fase 2 (koordinator pulih): COMMIT PREPARED. saldo u01 = %d, kursi 1 = %v\n", s, *p)
	}
}

func main() {
	if len(os.Args) < 2 {
		gagal("pakai: alat jalankan|audit|2pc <siapkan|cek|selesai>|smoke")
	}
	switch os.Args[1] {
	case "jalankan":
		jalankan(20)
	case "audit":
		audit()
	case "2pc":
		if len(os.Args) < 3 {
			gagal("pakai: alat 2pc siapkan|cek|selesai")
		}
		duaPC(os.Args[2])
	case "smoke":
		jalankan(2)
		if !audit() {
			gagal("data tidak konsisten")
		}
		fmt.Println("smoke test LULUS")
	default:
		gagal("perintah tidak dikenal")
	}
}
