// node: replika penyimpanan kunci-nilai dengan tiga cara menentukan versi terbaru.
//   MODE=jam      : last-write-wins memakai jam dinding node (bisa melenceng, GESER_MS)
//   MODE=lamport  : last-write-wins memakai Lamport clock
//   MODE=vektor   : vector clock; tulisan bersamaan disimpan berdampingan (sibling)
// Setiap tulisan direplikasi ke peer secara asinkron.
package main

import (
	"bytes"
	"encoding/json"
	"log"
	"net/http"
	"os"
	"strconv"
	"strings"
	"sync"
	"time"
)

type Versi struct {
	Nilai   string         `json:"nilai"`
	Node    string         `json:"node"`
	Jam     int64          `json:"jam_ms"`  // jam dinding node penulis (sudah termasuk geseran)
	Lamport int64          `json:"lamport"`
	VC      map[string]int `json:"vc,omitempty"`
}

type Konteks struct {
	Lamport int64          `json:"lamport"`
	VC      map[string]int `json:"vc,omitempty"`
}

var (
	nama  = os.Getenv("NAMA")
	mode  = os.Getenv("MODE")
	peers = strings.Split(os.Getenv("PEER"), ",")
	geser int64

	mu      sync.Mutex
	lamport int64
	data    = map[string][]Versi{}
)

func sekarang() int64 { return time.Now().UnixMilli() + geser }

// lebihBaru: apakah a menggantikan b menurut aturan last-write-wins
func lebihBaru(a, b Versi) bool {
	if mode == "jam" {
		if a.Jam != b.Jam {
			return a.Jam > b.Jam
		}
	} else if a.Lamport != b.Lamport {
		return a.Lamport > b.Lamport
	}
	return a.Node > b.Node // pemecah seri yang deterministik
}

// turunan: apakah vector clock a "terjadi setelah atau sama dengan" b
func turunan(a, b map[string]int) bool {
	for k, v := range b {
		if a[k] < v {
			return false
		}
	}
	return true
}

func gabung(kunci string, v Versi) {
	ada := data[kunci]
	if mode != "vektor" {
		if len(ada) == 0 || lebihBaru(v, ada[0]) {
			data[kunci] = []Versi{v}
		}
		return
	}
	var sisa []Versi
	for _, s := range ada {
		if turunan(s.VC, v.VC) { // versi baru sudah usang atau sama
			return
		}
		if !turunan(v.VC, s.VC) { // bersamaan: simpan keduanya
			sisa = append(sisa, s)
		}
	}
	data[kunci] = append(sisa, v)
}

func replikasi(kunci string, v Versi) {
	b, _ := json.Marshal(map[string]any{"kunci": kunci, "versi": v})
	for _, p := range peers {
		go func(p string) {
			time.Sleep(50 * time.Millisecond) // replikasi asinkron
			if resp, err := http.Post("http://"+p+":8080/replika", "application/json", bytes.NewReader(b)); err == nil {
				resp.Body.Close()
			}
		}(p)
	}
}

func main() {
	geser, _ = strconv.ParseInt(os.Getenv("GESER_MS"), 10, 64)

	http.HandleFunc("/tulis", func(w http.ResponseWriter, r *http.Request) {
		var req struct {
			Kunci   string  `json:"kunci"`
			Nilai   string  `json:"nilai"`
			Konteks Konteks `json:"konteks"`
		}
		json.NewDecoder(r.Body).Decode(&req)
		mu.Lock()
		if req.Konteks.Lamport > lamport {
			lamport = req.Konteks.Lamport
		}
		lamport++
		vc := map[string]int{}
		for k, n := range req.Konteks.VC {
			vc[k] = n
		}
		// nomor urut tulisan node ini: lebih besar dari semua yang pernah ia buat
		terbesar := vc[nama]
		for _, s := range data[req.Kunci] {
			if s.VC[nama] > terbesar {
				terbesar = s.VC[nama]
			}
		}
		vc[nama] = terbesar + 1
		v := Versi{Nilai: req.Nilai, Node: nama, Jam: sekarang(), Lamport: lamport}
		if mode == "vektor" {
			v.VC = vc
		}
		gabung(req.Kunci, v)
		mu.Unlock()
		replikasi(req.Kunci, v)
		json.NewEncoder(w).Encode(v)
	})

	http.HandleFunc("/replika", func(w http.ResponseWriter, r *http.Request) {
		var req struct {
			Kunci string `json:"kunci"`
			Versi Versi  `json:"versi"`
		}
		json.NewDecoder(r.Body).Decode(&req)
		mu.Lock()
		if req.Versi.Lamport > lamport {
			lamport = req.Versi.Lamport
		}
		gabung(req.Kunci, req.Versi)
		mu.Unlock()
	})

	http.HandleFunc("/baca", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		defer mu.Unlock()
		vs := data[r.URL.Query().Get("kunci")]
		k := Konteks{VC: map[string]int{}}
		for _, v := range vs {
			if v.Lamport > k.Lamport {
				k.Lamport = v.Lamport
			}
			for n, c := range v.VC {
				if c > k.VC[n] {
					k.VC[n] = c
				}
			}
		}
		json.NewEncoder(w).Encode(map[string]any{"node": nama, "mode": mode, "versi": vs, "konteks": k})
	})

	http.HandleFunc("/reset", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		data = map[string][]Versi{}
		mu.Unlock()
	})
	http.HandleFunc("/ping", func(w http.ResponseWriter, r *http.Request) { w.Write([]byte("pong")) })

	log.Printf("node %s mode %s geser %d ms", nama, mode, geser)
	log.Fatal(http.ListenAndServe(":8080", nil))
}
