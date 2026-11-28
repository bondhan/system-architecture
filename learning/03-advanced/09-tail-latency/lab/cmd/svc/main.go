// svc: backend untuk eksperimen tail latency.
//   /kerja   : 5 ms biasanya, 1% request 200 ms (GC pause, disk lambat, tetangga berisik)
//   /antre   : satu worker dengan antrean; waktu layanan acak eksponensial rata-rata 2 ms
//              ?batas=N menolak (503) kalau antrean sudah berisi N request (load shedding)
package main

import (
	"fmt"
	"log"
	"math/rand"
	"net/http"
	"os"
	"strconv"
	"sync/atomic"
	"time"
)

type tugas struct{ selesai chan struct{} }

var (
	antrean   = make(chan tugas, 100000)
	panjang   atomic.Int64
	pLambat   = 0.01
)

func main() {
	if v, err := strconv.ParseFloat(os.Getenv("P_LAMBAT"), 64); err == nil {
		pLambat = v
	}
	go func() { // satu worker: melayani antrean satu per satu
		for t := range antrean {
			// busy-wait agar waktu layanan tepat (time.Sleep menambah ±0,1–1 ms per panggilan)
			sampai := time.Now().Add(time.Duration(rand.ExpFloat64() * float64(2*time.Millisecond)))
			for time.Now().Before(sampai) {
			}
			panjang.Add(-1)
			close(t.selesai)
		}
	}()
	http.HandleFunc("/kerja", func(w http.ResponseWriter, r *http.Request) {
		d := 5 * time.Millisecond
		if rand.Float64() < pLambat {
			d = 200 * time.Millisecond
		}
		time.Sleep(d)
		fmt.Fprint(w, "ok")
	})
	http.HandleFunc("/antre", func(w http.ResponseWriter, r *http.Request) {
		batas, _ := strconv.Atoi(r.URL.Query().Get("batas"))
		if batas > 0 && panjang.Load() >= int64(batas) {
			http.Error(w, "sibuk", http.StatusServiceUnavailable)
			return
		}
		panjang.Add(1)
		t := tugas{make(chan struct{})}
		antrean <- t
		<-t.selesai
		fmt.Fprint(w, "ok")
	})
	http.HandleFunc("/ping", func(w http.ResponseWriter, r *http.Request) { fmt.Fprint(w, "pong") })
	log.Printf("svc %s siap, P_LAMBAT=%.3f", os.Getenv("NAMA"), pLambat)
	srv := &http.Server{Addr: ":8080"}
	log.Fatal(srv.ListenAndServe())
}
