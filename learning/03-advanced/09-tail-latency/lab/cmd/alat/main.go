// alat: generator beban dan pengukur latency.
//   alat fanout     satu request pengguna memanggil K backend paralel dan menunggu semuanya
//   alat hedging    kirim ke replika kedua kalau yang pertama belum menjawab setelah X ms
//   alat antrean    beban terbuka (Poisson) pada 50–95% kapasitas: latency vs utilisasi
//   alat shedding   beban 120% kapasitas: tanpa batas antrean vs batas antrean
//   alat smoke      uji asap
package main

import (
	"fmt"
	"io"
	"math"
	"math/rand"
	"net/http"
	"os"
	"sort"
	"sync"
	"time"
)

var klien = &http.Client{
	Timeout:   5 * time.Second,
	Transport: &http.Transport{MaxIdleConnsPerHost: 2000, MaxConnsPerHost: 0, IdleConnTimeout: 30 * time.Second},
}

func gagal(s string) { fmt.Println("GAGAL:", s); os.Exit(1) }

func panggil(url string) (time.Duration, bool) {
	t := time.Now()
	r, err := klien.Get(url)
	if err != nil {
		return time.Since(t), false
	}
	io.Copy(io.Discard, r.Body)
	r.Body.Close()
	return time.Since(t), r.StatusCode == 200
}

func persentil(d []time.Duration, p float64) float64 {
	if len(d) == 0 {
		return math.NaN()
	}
	s := append([]time.Duration(nil), d...)
	sort.Slice(s, func(i, j int) bool { return s[i] < s[j] })
	i := int(math.Ceil(p/100*float64(len(s)))) - 1
	return float64(s[max(i, 0)].Microseconds()) / 1000
}

func pemanasan() {
	for _, h := range []string{"b1", "b2"} {
		for i := 0; i < 100; i++ {
			if _, ok := panggil("http://" + h + ":8080/ping"); ok {
				break
			}
			time.Sleep(100 * time.Millisecond)
		}
	}
	var wg sync.WaitGroup
	for i := 0; i < 200; i++ { // buka koneksi agar handshake tidak ikut terukur
		wg.Add(1)
		go func() { defer wg.Done(); panggil("http://b1:8080/ping"); panggil("http://b2:8080/ping") }()
	}
	wg.Wait()
}

func fanout() {
	fmt.Println("backend: 5 ms biasanya, 1% request 200 ms. 400 request pengguna per K.")
	fmt.Printf("  %-4s %-9s %-9s %-9s %-26s %s\n", "K", "p50", "p95", "p99", "request pengguna ≥ 200 ms", "teori 1−0,99^K")
	for _, k := range []int{1, 5, 10, 50, 100} {
		var ds []time.Duration
		lambat := 0
		for i := 0; i < 400; i++ {
			t := time.Now()
			var wg sync.WaitGroup
			for j := 0; j < k; j++ {
				wg.Add(1)
				go func() { defer wg.Done(); panggil("http://b1:8080/kerja") }()
			}
			wg.Wait()
			d := time.Since(t)
			ds = append(ds, d)
			if d >= 200*time.Millisecond {
				lambat++
			}
		}
		fmt.Printf("  %-4d %6.1f ms %6.1f ms %6.1f ms %8.1f%%                  %5.1f%%\n", k, persentil(ds, 50), persentil(ds, 95), persentil(ds, 99),
			float64(lambat)*100/400, (1-math.Pow(0.99, float64(k)))*100)
	}
}

func hedging() {
	fmt.Println("satu panggilan ke backend; 2.000 request per mode.")
	fmt.Printf("  %-34s %-9s %-9s %-9s %s\n", "mode", "p50", "p99", "p99.9", "request tambahan")
	for _, tunda := range []int{-1, 50, 20, 10} {
		var ds []time.Duration
		ekstra := 0
		for i := 0; i < 2000; i++ {
			t := time.Now()
			hasil := make(chan struct{}, 2)
			go func() { panggil("http://b1:8080/kerja"); hasil <- struct{}{} }()
			if tunda < 0 {
				<-hasil
			} else {
				select {
				case <-hasil:
				case <-time.After(time.Duration(tunda) * time.Millisecond):
					ekstra++
					go func() { panggil("http://b2:8080/kerja"); hasil <- struct{}{} }()
					<-hasil // ambil yang pertama selesai
				}
			}
			ds = append(ds, time.Since(t))
		}
		label := "tanpa hedging"
		if tunda >= 0 {
			label = fmt.Sprintf("hedging setelah %d ms ke replika lain", tunda)
		}
		fmt.Printf("  %-34s %6.1f ms %6.1f ms %6.1f ms %5.1f%%\n", label, persentil(ds, 50), persentil(ds, 99), persentil(ds, 99.9), float64(ekstra)*100/2000)
	}
}

// beban terbuka: kedatangan Poisson; latency diukur dari jadwal kirim (menghindari coordinated omission)
func bebanTerbuka(url string, laju float64, durasi time.Duration) (ok []time.Duration, ditolak, total int) {
	var mu sync.Mutex
	var wg sync.WaitGroup
	mulai := time.Now()
	jadwal := mulai
	for jadwal.Sub(mulai) < durasi {
		jadwal = jadwal.Add(time.Duration(rand.ExpFloat64() / laju * float64(time.Second)))
		if d := time.Until(jadwal); d > 0 {
			time.Sleep(d)
		}
		total++
		wg.Add(1)
		go func(j time.Time) {
			defer wg.Done()
			_, sukses := panggil(url)
			d := time.Since(j)
			mu.Lock()
			if sukses {
				ok = append(ok, d)
			} else {
				ditolak++
			}
			mu.Unlock()
		}(jadwal)
	}
	wg.Wait()
	return
}

func antrean() {
	fmt.Println("satu worker, waktu layanan rata-rata 2 ms → kapasitas ±500 request/detik. 6 detik per tingkat.")
	fmt.Printf("  %-11s %-9s %-9s %-9s %-9s %s\n", "utilisasi", "laju/s", "p50", "p99", "maks", "teori M/M/1: rata-rata 2ms/(1−ρ), p99 ≈ 4,6× rata-rata")
	for _, rho := range []float64{0.5, 0.7, 0.8, 0.9, 0.95} {
		ok, _, _ := bebanTerbuka("http://b1:8080/antre", rho*500, 6*time.Second)
		fmt.Printf("  %-11s %-9.0f %6.1f ms %6.1f ms %6.1f ms  rata-rata %5.1f ms, p99 %6.1f ms\n", fmt.Sprintf("%.0f%%", rho*100), rho*500,
			persentil(ok, 50), persentil(ok, 99), persentil(ok, 100), 2/(1-rho), 2/(1-rho)*math.Log(100))
		time.Sleep(2 * time.Second) // biarkan antrean kosong
	}
}

func shedding() {
	fmt.Println("beban 600 request/detik (120% kapasitas) selama 6 detik; target layanan (SLO): selesai < 100 ms.")
	fmt.Printf("  %-26s %-9s %-9s %-10s %-10s %s\n", "mode", "diterima", "ditolak", "p50", "p99", "selesai < 100 ms (goodput)")
	for _, batas := range []int{0, 20} {
		ok, tolak, total := bebanTerbuka(fmt.Sprintf("http://b1:8080/antre?batas=%d", batas), 600, 6*time.Second)
		baik := 0
		for _, d := range ok {
			if d < 100*time.Millisecond {
				baik++
			}
		}
		label := "tanpa batas antrean"
		if batas > 0 {
			label = fmt.Sprintf("batas antrean %d", batas)
		}
		fmt.Printf("  %-26s %-9d %-9d %7.0f ms %7.0f ms %d dari %d (%.0f/detik)\n", label, len(ok), tolak, persentil(ok, 50), persentil(ok, 99), baik, total, float64(baik)/6)
		time.Sleep(15 * time.Second) // kosongkan antrean
	}
}

func main() {
	if len(os.Args) < 2 {
		gagal("pakai: alat fanout|hedging|antrean|shedding|smoke")
	}
	pemanasan()
	switch os.Args[1] {
	case "fanout":
		fanout()
	case "hedging":
		hedging()
	case "antrean":
		antrean()
	case "shedding":
		shedding()
	case "smoke":
		d, ok := panggil("http://b1:8080/kerja")
		_, ok2 := panggil("http://b2:8080/antre")
		if !ok || !ok2 {
			gagal("backend tidak menjawab")
		}
		fmt.Printf("b1 /kerja %.1f ms, b2 /antre ok\n", float64(d.Microseconds())/1000)
		fmt.Println("smoke test LULUS")
	default:
		gagal("perintah tidak dikenal")
	}
}
