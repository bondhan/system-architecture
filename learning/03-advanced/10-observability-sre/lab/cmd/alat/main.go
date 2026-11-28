// alat: generator lalu lintas, analisis trace dari Jaeger, dan simulasi alert SLO.
//   alat jejak   stok dibuat lambat 300 ms untuk 10% request; cari penyebab ekor dari trace
//   alat slo     90 detik lalu lintas dengan gangguan; bandingkan alert naif vs burn rate
//   alat smoke   uji asap
package main

import (
	"encoding/json"
	"fmt"
	"io"
	"math"
	"net/http"
	"os"
	"sort"
	"sync"
	"time"
)

var klien = &http.Client{Timeout: 3 * time.Second}

func gagal(s string) { fmt.Println("GAGAL:", s); os.Exit(1) }

func chaos(q string) {
	if r, err := klien.Get("http://stok:8080/chaos?" + q); err == nil {
		b, _ := io.ReadAll(r.Body)
		r.Body.Close()
		fmt.Println("  " + string(b))
	}
}

func produk() (time.Duration, bool) {
	t := time.Now()
	r, err := klien.Get("http://gateway:8080/produk")
	if err != nil {
		return time.Since(t), false
	}
	io.Copy(io.Discard, r.Body)
	r.Body.Close()
	return time.Since(t), r.StatusCode == 200
}

func persentil(d []time.Duration, p float64) float64 {
	s := append([]time.Duration(nil), d...)
	sort.Slice(s, func(i, j int) bool { return s[i] < s[j] })
	i := int(math.Ceil(p/100*float64(len(s)))) - 1
	return float64(s[max(i, 0)].Microseconds()) / 1000
}

func tunggu() {
	for _, h := range []string{"gateway:8080/ping", "katalog:8080/ping", "stok:8080/ping", "jaeger:16686/"} {
		for i := 0; ; i++ {
			if r, err := klien.Get("http://" + h); err == nil {
				r.Body.Close()
				break
			}
			if i > 100 {
				gagal(h + " tidak menjawab")
			}
			time.Sleep(200 * time.Millisecond)
		}
	}
}

type jaegerResp struct {
	Data []struct {
		TraceID string `json:"traceID"`
		Spans   []struct {
			SpanID        string `json:"spanID"`
			OperationName string `json:"operationName"`
			Duration      int64  `json:"duration"` // mikrodetik
			ProcessID     string `json:"processID"`
			References    []struct {
				RefType string `json:"refType"`
				SpanID  string `json:"spanID"`
			} `json:"references"`
		} `json:"spans"`
		Processes map[string]struct {
			ServiceName string `json:"serviceName"`
		} `json:"processes"`
	} `json:"data"`
}

func jejak() {
	chaos("lambat_p=0.1&lambat_ms=300&galat_p=0")
	var mu sync.Mutex
	var ds []time.Duration
	var wg sync.WaitGroup
	antre := make(chan struct{}, 10)
	mulai := time.Now()
	for i := 0; i < 300; i++ {
		wg.Add(1)
		antre <- struct{}{}
		go func() {
			defer wg.Done()
			d, _ := produk()
			mu.Lock()
			ds = append(ds, d)
			mu.Unlock()
			<-antre
		}()
	}
	wg.Wait()
	fmt.Printf("300 request ke gateway: p50 %.1f ms, p90 %.1f ms, p99 %.1f ms\n", persentil(ds, 50), persentil(ds, 90), persentil(ds, 99))
	chaos("lambat_p=0&lambat_ms=0&galat_p=0")
	time.Sleep(6 * time.Second) // batch exporter mengirim span setiap ±5 detik

	url := fmt.Sprintf("http://jaeger:16686/api/traces?service=gateway&limit=1000&start=%d&minDuration=200ms", mulai.Add(-time.Second).UnixMicro())
	r, err := klien.Get(url)
	if err != nil {
		gagal(err.Error())
	}
	var j jaegerResp
	json.NewDecoder(r.Body).Decode(&j)
	r.Body.Close()
	fmt.Printf("trace gateway dengan durasi ≥ 200 ms di Jaeger: %d\n", len(j.Data))
	// untuk setiap trace lambat: span dengan "self time" terbesar (durasi dikurangi anak-anaknya)
	penyebab := map[string]int{}
	var waktuSendiri []float64
	for _, t := range j.Data {
		anak := map[string]int64{}
		for _, s := range t.Spans {
			for _, ref := range s.References {
				if ref.RefType == "CHILD_OF" {
					anak[ref.SpanID] += s.Duration
				}
			}
		}
		var terbesar int64
		nama := ""
		for _, s := range t.Spans {
			self := s.Duration - anak[s.SpanID]
			if self > terbesar {
				terbesar = self
				nama = t.Processes[s.ProcessID].ServiceName + " / " + s.OperationName
			}
		}
		penyebab[nama]++
		waktuSendiri = append(waktuSendiri, float64(terbesar)/1000)
	}
	type kv struct {
		k string
		v int
	}
	var urut []kv
	for k, v := range penyebab {
		urut = append(urut, kv{k, v})
	}
	sort.Slice(urut, func(i, j int) bool { return urut[i].v > urut[j].v })
	fmt.Println("span dengan waktu sendiri terbesar di setiap trace lambat:")
	for _, x := range urut {
		fmt.Printf("  %-40s %d trace\n", x.k, x.v)
	}
	if len(waktuSendiri) > 0 {
		sort.Float64s(waktuSendiri)
		fmt.Printf("  median waktu sendiri span itu: %.0f ms\n", waktuSendiri[len(waktuSendiri)/2])
	}
}

type detik struct{ total, buruk int }

func slo() {
	const durasi, laju = 120, 20
	fmt.Printf("SLO: 99%% request sukses dan < 300 ms (error budget 1%%). %d detik, %d request/detik.\n", durasi, laju)
	fmt.Println("jadwal: t=0–30 s normal (agar jendela 30 s penuh); lonjakan galat 30% selama 1 detik di t=40 s dan t=105 s; galat 5% terus-menerus di t=60–90 s")
	data := make([]detik, durasi)
	var mu sync.Mutex
	mulai := time.Now()
	var wg sync.WaitGroup
	for s := 0; s < durasi; s++ {
		switch s {
		case 40, 105:
			chaos("galat_p=0.3")
		case 41, 106, 91:
			chaos("galat_p=0")
		case 60:
			chaos("galat_p=0.05")
		}
		for i := 0; i < laju; i++ {
			wg.Add(1)
			go func(s int) {
				defer wg.Done()
				d, ok := produk()
				mu.Lock()
				data[s].total++
				if !ok || d > 300*time.Millisecond {
					data[s].buruk++
				}
				mu.Unlock()
			}(s)
			time.Sleep(time.Second / laju)
		}
		if t := time.Until(mulai.Add(time.Duration(s+1) * time.Second)); t > 0 {
			time.Sleep(t)
		}
	}
	wg.Wait()
	chaos("galat_p=0")

	rasio := func(dari, sampai int) float64 { // [dari, sampai)
		t, b := 0, 0
		for i := max(dari, 0); i < sampai; i++ {
			t += data[i].total
			b += data[i].buruk
		}
		if t == 0 {
			return 0
		}
		return float64(b) / float64(t)
	}
	tot, bur := 0, 0
	for _, d := range data {
		tot += d.total
		bur += d.buruk
	}
	fmt.Printf("hasil: %d request, %d buruk (%.2f%%) → error budget terpakai %.0f%% dalam %d detik\n",
		tot, bur, float64(bur)*100/float64(tot), float64(bur)/float64(tot)/0.01*100, durasi)

	type alert struct {
		nama string
		cek  func(s int) bool
	}
	alerts := []alert{
		{"naif: galat 5 detik terakhir > 1%", func(s int) bool { return rasio(s-4, s+1) > 0.01 }},
		{"burn rate ≥ 2 di jendela 30 s DAN 5 s", func(s int) bool {
			return rasio(s-29, s+1)/0.01 >= 2 && rasio(s-4, s+1)/0.01 >= 2
		}},
	}
	for _, a := range alerts {
		var episode [][2]int
		aktif := false
		for s := 30; s < durasi; s++ { // evaluasi alert setelah jendela panjang penuh
			f := a.cek(s)
			if f && !aktif {
				episode = append(episode, [2]int{s, -1})
			}
			if !f && aktif {
				episode[len(episode)-1][1] = s
			}
			aktif = f
		}
		fmt.Printf("  %-40s %d kali menyala:", a.nama, len(episode))
		for _, e := range episode {
			if e[1] < 0 {
				fmt.Printf(" [t=%d s → akhir]", e[0])
			} else {
				fmt.Printf(" [t=%d–%d s]", e[0], e[1])
			}
		}
		fmt.Println()
	}
}

func main() {
	if len(os.Args) < 2 {
		gagal("pakai: alat jejak|slo|smoke")
	}
	tunggu()
	switch os.Args[1] {
	case "jejak":
		jejak()
	case "slo":
		slo()
	case "smoke":
		d, ok := produk()
		if !ok {
			gagal("gateway tidak menjawab 200")
		}
		fmt.Printf("gateway → katalog → stok: %.1f ms\n", float64(d.Microseconds())/1000)
		fmt.Println("smoke test LULUS")
	default:
		gagal("perintah tidak dikenal")
	}
}
