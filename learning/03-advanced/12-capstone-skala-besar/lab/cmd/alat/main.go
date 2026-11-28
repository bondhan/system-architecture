// alat untuk capstone A12.
//   alat tiket <naif|kunci|skip|antrean>   2.000 pembeli berebut 100 kursi konser pada detik yang sama
//   alat ojek                                cari 5 pengemudi terdekat dari 10.000: brute force vs geohash
//   alat smoke                               uji asap
package main

import (
	"context"
	"fmt"
	"math"
	"math/rand"
	"os"
	"sort"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

var ctx = context.Background()

func gagal(s string) { fmt.Println("GAGAL:", s); os.Exit(1) }

// ---------------------------------------------------------------- tiket
const kursiTotal, pembeliTotal = 100, 2000

func pool(maks int32) *pgxpool.Pool {
	cfg, _ := pgxpool.ParseConfig(fmt.Sprintf("postgres://lab:%s@db:5432/toko", os.Getenv("POSTGRES_PASSWORD")))
	cfg.MaxConns = maks
	for i := 0; i < 50; i++ {
		p, err := pgxpool.NewWithConfig(ctx, cfg)
		if err == nil && p.Ping(ctx) == nil {
			return p
		}
		time.Sleep(200 * time.Millisecond)
	}
	gagal("Postgres tidak bisa dihubungi")
	return nil
}

func persentil(d []time.Duration, p float64) float64 {
	s := append([]time.Duration(nil), d...)
	sort.Slice(s, func(i, j int) bool { return s[i] < s[j] })
	i := int(math.Ceil(p/100*float64(len(s)))) - 1
	return float64(s[max(i, 0)].Microseconds()) / 1000
}

func tiket(strategi string) (berhasil, terisi int) {
	db := pool(50)
	defer db.Close()
	db.Exec(ctx, "TRUNCATE kursi")
	db.Exec(ctx, "INSERT INTO kursi SELECT i, NULL FROM generate_series(1, $1) i", kursiTotal)

	var habis atomic.Bool
	gerbang := make(chan struct{}, 20) // strategi antrean: hanya 20 pembeli sekaligus menyentuh database
	var kueri atomic.Int64

	beli := func(pembeli string) (bool, error) {
		switch strategi {
		case "naif": // baca kursi kosong, lalu tulis tanpa syarat: dua pembeli bisa mendapat kursi yang sama
			var id int
			kueri.Add(1)
			if err := db.QueryRow(ctx, "SELECT id FROM kursi WHERE pembeli IS NULL ORDER BY id LIMIT 1").Scan(&id); err != nil {
				return false, nil
			}
			kueri.Add(1)
			_, err := db.Exec(ctx, "UPDATE kursi SET pembeli = $1 WHERE id = $2", pembeli, id)
			return err == nil, err
		case "kunci": // kunci baris pertama yang kosong; semua pembeli mengantre di baris yang sama
			tx, err := db.Begin(ctx)
			if err != nil {
				return false, err
			}
			defer tx.Rollback(ctx)
			var id int
			kueri.Add(1)
			if err := tx.QueryRow(ctx, "SELECT id FROM kursi WHERE pembeli IS NULL ORDER BY id LIMIT 1 FOR UPDATE").Scan(&id); err != nil {
				return false, nil // tidak dapat baris: dianggap habis
			}
			kueri.Add(1)
			tx.Exec(ctx, "UPDATE kursi SET pembeli = $1 WHERE id = $2", pembeli, id)
			return true, tx.Commit(ctx)
		case "skip", "antrean": // satu pernyataan; baris yang sedang dikunci orang lain dilewati
			if strategi == "antrean" {
				if habis.Load() {
					return false, nil // tolak tanpa menyentuh database
				}
				gerbang <- struct{}{}
				defer func() { <-gerbang }()
				if habis.Load() {
					return false, nil
				}
			}
			var id int
			kueri.Add(1)
			err := db.QueryRow(ctx, `UPDATE kursi SET pembeli = $1 WHERE id = (
				SELECT id FROM kursi WHERE pembeli IS NULL ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED) RETURNING id`, pembeli).Scan(&id)
			if err == pgx.ErrNoRows {
				var sisa int
				kueri.Add(1)
				db.QueryRow(ctx, "SELECT count(*) FROM kursi WHERE pembeli IS NULL").Scan(&sisa)
				if sisa == 0 {
					habis.Store(true)
				}
				return false, nil
			}
			return err == nil, err
		}
		gagal("strategi tidak dikenal")
		return false, nil
	}

	var mu sync.Mutex
	var lat []time.Duration
	var wg sync.WaitGroup
	var nOK, nErr atomic.Int64
	mulai := make(chan struct{})
	for i := 0; i < pembeliTotal; i++ {
		wg.Add(1)
		go func(i int) {
			defer wg.Done()
			<-mulai // semua pembeli menekan tombol pada saat yang sama
			t := time.Now()
			ok, err := beli(fmt.Sprintf("p%04d", i))
			d := time.Since(t)
			if err != nil {
				nErr.Add(1)
			} else if ok {
				nOK.Add(1)
			}
			mu.Lock()
			lat = append(lat, d)
			mu.Unlock()
		}(i)
	}
	t0 := time.Now()
	close(mulai)
	wg.Wait()
	total := time.Since(t0)

	db.QueryRow(ctx, "SELECT count(*) FROM kursi WHERE pembeli IS NOT NULL").Scan(&terisi)
	berhasil = int(nOK.Load())
	fmt.Printf("strategi %-8s: %4d pembeli diberi tahu berhasil, %3d kursi terisi, %3d kursi masih kosong | dijual ganda %3d | galat %d\n",
		strategi, berhasil, terisi, kursiTotal-terisi, max(berhasil-terisi, 0), nErr.Load())
	fmt.Printf("                   semua selesai dalam %4d ms; latency p50 %6.1f ms, p99 %6.1f ms; kueri ke database %d\n",
		total.Milliseconds(), persentil(lat, 50), persentil(lat, 99), kueri.Load())
	return
}

// ---------------------------------------------------------------- ojek (geohash)
const b32 = "0123456789bcdefghjkmnpqrstuvwxyz"

func geohash(lat, lon float64, presisi int) string {
	la, lo := [2]float64{-90, 90}, [2]float64{-180, 180}
	var sb strings.Builder
	bit, ch, genap := 0, 0, true
	for sb.Len() < presisi {
		if genap {
			if m := (lo[0] + lo[1]) / 2; lon >= m {
				ch |= 1 << (4 - bit)
				lo[0] = m
			} else {
				lo[1] = m
			}
		} else {
			if m := (la[0] + la[1]) / 2; lat >= m {
				ch |= 1 << (4 - bit)
				la[0] = m
			} else {
				la[1] = m
			}
		}
		genap = !genap
		if bit++; bit == 5 {
			sb.WriteByte(b32[ch])
			bit, ch = 0, 0
		}
	}
	return sb.String()
}

// ukuran sel geohash dalam derajat untuk presisi tertentu
func ukuranSel(presisi int) (dLat, dLon float64) {
	bits := presisi * 5
	lonBits := (bits + 1) / 2
	latBits := bits / 2
	return 180 / math.Pow(2, float64(latBits)), 360 / math.Pow(2, float64(lonBits))
}

func tetangga(lat, lon float64, presisi int) []string {
	dLat, dLon := ukuranSel(presisi)
	lihat := map[string]bool{}
	var hasil []string
	for _, a := range []float64{-1, 0, 1} {
		for _, b := range []float64{-1, 0, 1} {
			g := geohash(lat+a*dLat, lon+b*dLon, presisi)
			if !lihat[g] {
				lihat[g] = true
				hasil = append(hasil, g)
			}
		}
	}
	return hasil
}

func jarak(lat1, lon1, lat2, lon2 float64) float64 { // haversine, km
	r := math.Pi / 180
	dla, dlo := (lat2-lat1)*r, (lon2-lon1)*r
	a := math.Sin(dla/2)*math.Sin(dla/2) + math.Cos(lat1*r)*math.Cos(lat2*r)*math.Sin(dlo/2)*math.Sin(dlo/2)
	return 6371 * 2 * math.Atan2(math.Sqrt(a), math.Sqrt(1-a))
}

type pengemudi struct {
	id       int
	lat, lon float64
}

func terdekat(kandidat []pengemudi, lat, lon float64, k int) []int {
	sort.Slice(kandidat, func(i, j int) bool {
		return jarak(lat, lon, kandidat[i].lat, kandidat[i].lon) < jarak(lat, lon, kandidat[j].lat, kandidat[j].lon)
	})
	var ids []int
	for i := 0; i < k && i < len(kandidat); i++ {
		ids = append(ids, kandidat[i].id)
	}
	return ids
}

func ojek() bool {
	r := rand.New(rand.NewSource(1))
	const n, presisi, k = 10000, 6, 5
	var semua []pengemudi
	indeks := map[string][]pengemudi{}
	for i := 0; i < n; i++ { // kotak kira-kira wilayah Jakarta
		p := pengemudi{i, -6.37 + r.Float64()*0.29, 106.68 + r.Float64()*0.30}
		semua = append(semua, p)
		g := geohash(p.lat, p.lon, presisi)
		indeks[g] = append(indeks[g], p)
	}
	dLat, dLon := ukuranSel(presisi)
	fmt.Printf("%d pengemudi di area ±32 × 33 km; sel geohash presisi %d ≈ %.2f × %.2f km; contoh Monas: %s\n",
		n, presisi, dLat*111, dLon*111*math.Cos(6.2*math.Pi/180), geohash(-6.1754, 106.8272, presisi))

	type hasil struct {
		nama     string
		periksa  int
		tepat    int
		waktu    time.Duration
		kosong   int
	}
	metode := []hasil{{nama: "brute force (semua pengemudi)"}, {nama: "geohash: sel sendiri saja"}, {nama: "geohash: sel + 8 tetangga"}}
	const q = 500
	for i := 0; i < q; i++ {
		lat, lon := -6.33+r.Float64()*0.21, 106.72+r.Float64()*0.22
		t := time.Now()
		benar := terdekat(append([]pengemudi(nil), semua...), lat, lon, k)
		metode[0].waktu += time.Since(t)
		metode[0].periksa += n
		metode[0].tepat++

		for m := 1; m <= 2; m++ {
			t := time.Now()
			var kandidat []pengemudi
			sel := []string{geohash(lat, lon, presisi)}
			if m == 2 {
				sel = tetangga(lat, lon, presisi)
			}
			for _, g := range sel {
				kandidat = append(kandidat, indeks[g]...)
			}
			got := terdekat(kandidat, lat, lon, k)
			metode[m].waktu += time.Since(t)
			metode[m].periksa += len(kandidat)
			if len(got) < k {
				metode[m].kosong++
			}
			if fmt.Sprint(got) == fmt.Sprint(benar) {
				metode[m].tepat++
			}
		}
	}
	fmt.Printf("  %-32s %-22s %-24s %s\n", "metode", "kandidat diperiksa", "hasil = brute force", "waktu per kueri")
	for _, m := range metode {
		ket := ""
		if m.kosong > 0 {
			ket = fmt.Sprintf(" (%d kueri dapat < %d pengemudi)", m.kosong, k)
		}
		fmt.Printf("  %-32s %8.0f rata-rata      %5.1f%%%-18s %8.1f µs\n", m.nama, float64(m.periksa)/q,
			float64(m.tepat)*100/q, ket, float64(m.waktu.Microseconds())/q)
	}
	return metode[2].tepat == q
}

func main() {
	if len(os.Args) < 2 {
		gagal("pakai: alat tiket <naif|kunci|skip|antrean> | alat ojek | alat smoke")
	}
	switch os.Args[1] {
	case "tiket":
		if len(os.Args) < 3 {
			gagal("pakai: alat tiket naif|kunci|skip|antrean")
		}
		tiket(os.Args[2])
	case "ojek":
		ojek()
	case "smoke":
		b, t := tiket("skip")
		if b != kursiTotal || t != kursiTotal {
			gagal("strategi skip tidak tepat menjual 100 kursi")
		}
		if !ojek() {
			fmt.Println("catatan: geohash + tetangga tidak selalu sama dengan brute force (lihat README)")
		}
		fmt.Println("smoke test LULUS")
	default:
		gagal("perintah tidak dikenal")
	}
}
