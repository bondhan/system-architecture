// svc: empat peran dalam satu binary (pilih dengan PERAN).
//   bayar      : potong saldo dan kembalikan dana; idempotent per ID pesanan
//   kursi      : pesan kursi; kirim event "kursi dipesan" (MODE_EVENT=langsung|outbox)
//   pesanan    : orkestrator pemesanan tiket (MODE=naif|saga)
//   notifikasi : penerima event; konsumen idempotent
// CRASH_*=N mematikan proses sekali pada kejadian ke-N (untuk eksperimen).
package main

import (
	"context"
	"fmt"
	"log"
	"net/http"
	"os"
	"strconv"
	"sync"
	"time"

	"github.com/jackc/pgx/v5/pgxpool"
)

const harga = 50000

var (
	ctx   = context.Background()
	db    *pgxpool.Pool
	klien = &http.Client{Timeout: 2 * time.Second}
	muCrash sync.Mutex
	hitungCrash = map[string]int{}
)

// crash sekali (penanda di /tmp bertahan saat container di-restart)
func mungkinCrash(nama string) {
	n, _ := strconv.Atoi(os.Getenv(nama))
	if n == 0 {
		return
	}
	penanda := "/tmp/sudah-" + nama
	if _, err := os.Stat(penanda); err == nil {
		return
	}
	muCrash.Lock()
	hitungCrash[nama]++
	c := hitungCrash[nama]
	muCrash.Unlock()
	if c == n {
		os.WriteFile(penanda, []byte("1"), 0o644)
		log.Printf("CRASH: %s pada kejadian ke-%d", nama, n)
		os.Exit(1)
	}
}

func q(r *http.Request, k string) string { return r.URL.Query().Get(k) }

// ---------- bayar ----------
func peranBayar() {
	http.HandleFunc("/debit", func(w http.ResponseWriter, r *http.Request) {
		tx, err := db.Begin(ctx)
		if err != nil {
			http.Error(w, err.Error(), 500)
			return
		}
		defer tx.Rollback(ctx)
		tag, err := tx.Exec(ctx, `INSERT INTO pembayaran VALUES ($1,$2,$3,'lunas') ON CONFLICT DO NOTHING`, q(r, "pesanan"), q(r, "pengguna"), harga)
		if err != nil {
			http.Error(w, err.Error(), 500)
			return
		}
		if tag.RowsAffected() == 1 { // baru: potong saldo; pengulangan tidak memotong lagi
			if _, err := tx.Exec(ctx, `UPDATE saldo SET saldo = saldo - $1 WHERE pengguna = $2`, harga, q(r, "pengguna")); err != nil {
				http.Error(w, "saldo tidak cukup", http.StatusPaymentRequired)
				return
			}
		}
		tx.Commit(ctx)
		fmt.Fprint(w, "lunas")
	})
	http.HandleFunc("/refund", func(w http.ResponseWriter, r *http.Request) {
		tx, _ := db.Begin(ctx)
		defer tx.Rollback(ctx)
		var pengguna string
		var jumlah int
		err := tx.QueryRow(ctx, `UPDATE pembayaran SET status='dikembalikan' WHERE pesanan=$1 AND status='lunas'
			RETURNING pengguna, jumlah`, q(r, "pesanan")).Scan(&pengguna, &jumlah)
		if err == nil {
			tx.Exec(ctx, `UPDATE saldo SET saldo = saldo + $1 WHERE pengguna = $2`, jumlah, pengguna)
		}
		tx.Commit(ctx) // tidak ada pembayaran / sudah dikembalikan: tetap sukses (idempotent)
		fmt.Fprint(w, "dikembalikan")
	})
}

// ---------- kursi ----------
func kirimEvent(pesanan string, kursi int) error {
	resp, err := klien.Post(fmt.Sprintf("http://notifikasi:8080/terima?pesanan=%s&kursi=%d", pesanan, kursi), "", nil)
	if err != nil {
		return err
	}
	resp.Body.Close()
	if resp.StatusCode != 200 {
		return fmt.Errorf("status %d", resp.StatusCode)
	}
	return nil
}

func peranKursi() {
	mode := os.Getenv("MODE_EVENT")
	http.HandleFunc("/pesan", func(w http.ResponseWriter, r *http.Request) {
		id, _ := strconv.Atoi(q(r, "kursi"))
		p := q(r, "pesanan")
		tx, _ := db.Begin(ctx)
		defer tx.Rollback(ctx)
		var pemilik *string
		if err := tx.QueryRow(ctx, `SELECT pesanan FROM kursi WHERE id=$1 FOR UPDATE`, id).Scan(&pemilik); err != nil {
			http.Error(w, "kursi tidak ada", 404)
			return
		}
		if pemilik != nil {
			if *pemilik == p {
				fmt.Fprint(w, "sudah dipesan pesanan ini") // pengulangan: idempotent
				return
			}
			http.Error(w, "kursi sudah dipesan orang lain", http.StatusConflict)
			return
		}
		tx.Exec(ctx, `UPDATE kursi SET pesanan=$1 WHERE id=$2`, p, id)
		if mode == "outbox" {
			tx.Exec(ctx, `INSERT INTO outbox (pesanan, kursi) VALUES ($1,$2)`, p, id) // satu transaksi
		}
		if err := tx.Commit(ctx); err != nil {
			http.Error(w, err.Error(), 500)
			return
		}
		if mode != "outbox" {
			mungkinCrash("CRASH_KIRIM") // langsung: mati setelah commit, sebelum event terkirim
			if err := kirimEvent(p, id); err != nil {
				log.Printf("event %s gagal dikirim: %v", p, err)
			}
		}
		fmt.Fprint(w, "dipesan")
	})
	if mode == "outbox" {
		go func() { // relay: membaca outbox dan mengirim event (at-least-once)
			for range time.Tick(200 * time.Millisecond) {
				rows, err := db.Query(ctx, `SELECT id, pesanan, kursi FROM outbox WHERE NOT terkirim ORDER BY id LIMIT 50`)
				if err != nil {
					continue
				}
				type ev struct {
					id      int64
					pesanan string
					kursi   int
				}
				var evs []ev
				for rows.Next() {
					var e ev
					rows.Scan(&e.id, &e.pesanan, &e.kursi)
					evs = append(evs, e)
				}
				rows.Close()
				for _, e := range evs {
					if kirimEvent(e.pesanan, e.kursi) != nil {
						break
					}
					mungkinCrash("CRASH_KIRIM") // outbox: mati setelah terkirim, sebelum ditandai
					db.Exec(ctx, `UPDATE outbox SET terkirim=true WHERE id=$1`, e.id)
				}
			}
		}()
	}
}

// ---------- notifikasi ----------
func peranNotifikasi() {
	http.HandleFunc("/terima", func(w http.ResponseWriter, r *http.Request) {
		db.Exec(ctx, `INSERT INTO semua (pesanan, kursi) VALUES ($1,$2)`, q(r, "pesanan"), q(r, "kursi"))
		db.Exec(ctx, `INSERT INTO unik VALUES ($1,$2) ON CONFLICT DO NOTHING`, q(r, "pesanan"), q(r, "kursi"))
		fmt.Fprint(w, "ok")
	})
}

// ---------- pesanan (orkestrator) ----------
func panggil(url string) (int, error) {
	resp, err := klien.Post(url, "", nil)
	if err != nil {
		return 0, err
	}
	resp.Body.Close()
	return resp.StatusCode, nil
}

func setStatus(p, s string) {
	db.Exec(ctx, `UPDATE saga SET status=$2, diubah=now() WHERE pesanan=$1`, p, s)
}

// langkah saga mulai dari status yang tersimpan; aman diulang karena setiap langkah idempotent
func lanjutkanSaga(p, pengguna string, kursi int, status string) (string, error) {
	if status == "mulai" {
		kode, err := panggil(fmt.Sprintf("http://bayar:8080/debit?pesanan=%s&pengguna=%s", p, pengguna))
		if err != nil {
			return status, err
		}
		if kode != 200 {
			setStatus(p, "gagal_bayar")
			return "gagal_bayar", nil
		}
		mungkinCrash("CRASH_SETELAH_BAYAR")
		setStatus(p, "dibayar")
		status = "dibayar"
	}
	if status == "dibayar" {
		kode, err := panggil(fmt.Sprintf("http://kursi:8080/pesan?pesanan=%s&kursi=%d", p, kursi))
		if err != nil {
			return status, err
		}
		if kode == 200 {
			setStatus(p, "selesai")
			return "selesai", nil
		}
		setStatus(p, "kompensasi")
		status = "kompensasi"
	}
	if status == "kompensasi" {
		if _, err := panggil("http://bayar:8080/refund?pesanan=" + p); err != nil {
			return status, err
		}
		setStatus(p, "dibatalkan")
		return "dibatalkan", nil
	}
	return status, nil
}

func peranPesanan() {
	mode := os.Getenv("MODE")
	http.HandleFunc("/pesan", func(w http.ResponseWriter, r *http.Request) {
		p, pengguna := q(r, "pesanan"), q(r, "pengguna")
		kursi, _ := strconv.Atoi(q(r, "kursi"))
		if mode == "saga" {
			db.Exec(ctx, `INSERT INTO saga (pesanan, pengguna, kursi, status) VALUES ($1,$2,$3,'mulai') ON CONFLICT DO NOTHING`, p, pengguna, kursi)
			s, err := lanjutkanSaga(p, pengguna, kursi, "mulai")
			if err != nil {
				http.Error(w, "tertunda: "+err.Error(), http.StatusAccepted)
				return
			}
			fmt.Fprint(w, s)
			return
		}
		// naif: dua panggilan berurutan tanpa catatan dan tanpa kompensasi
		kode, err := panggil(fmt.Sprintf("http://bayar:8080/debit?pesanan=%s&pengguna=%s", p, pengguna))
		if err != nil || kode != 200 {
			http.Error(w, "gagal bayar", 402)
			return
		}
		mungkinCrash("CRASH_SETELAH_BAYAR")
		kode, err = panggil(fmt.Sprintf("http://kursi:8080/pesan?pesanan=%s&kursi=%d", p, kursi))
		if err != nil || kode != 200 {
			http.Error(w, "kursi gagal (uang sudah terpotong)", 409)
			return
		}
		fmt.Fprint(w, "selesai")
	})
	if mode == "saga" {
		go func() { // pemulihan: lanjutkan saga yang terhenti (mis. setelah crash)
			for range time.Tick(time.Second) {
				rows, err := db.Query(ctx, `SELECT pesanan, pengguna, kursi, status FROM saga
					WHERE status IN ('mulai','dibayar','kompensasi') AND diubah < now() - interval '2 seconds'`)
				if err != nil {
					continue
				}
				type s struct {
					p, u, st string
					k        int
				}
				var daftar []s
				for rows.Next() {
					var x s
					rows.Scan(&x.p, &x.u, &x.k, &x.st)
					daftar = append(daftar, x)
				}
				rows.Close()
				for _, x := range daftar {
					akhir, err := lanjutkanSaga(x.p, x.u, x.k, x.st)
					log.Printf("pemulihan %s: %s → %s (err=%v)", x.p, x.st, akhir, err)
				}
			}
		}()
	}
}

func main() {
	peran := os.Getenv("PERAN")
	var err error
	for i := 0; i < 50; i++ {
		db, err = pgxpool.New(ctx, os.Getenv("DSN"))
		if err == nil && db.Ping(ctx) == nil {
			break
		}
		time.Sleep(200 * time.Millisecond)
	}
	if err != nil {
		log.Fatal(err)
	}
	switch peran {
	case "bayar":
		peranBayar()
	case "kursi":
		peranKursi()
	case "pesanan":
		peranPesanan()
	case "notifikasi":
		peranNotifikasi()
	default:
		log.Fatal("PERAN tidak dikenal")
	}
	http.HandleFunc("/ping", func(w http.ResponseWriter, r *http.Request) { fmt.Fprint(w, "pong") })
	log.Printf("%s siap (MODE=%s MODE_EVENT=%s)", peran, os.Getenv("MODE"), os.Getenv("MODE_EVENT"))
	log.Fatal(http.ListenAndServe(":8080", nil))
}
