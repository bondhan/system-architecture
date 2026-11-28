// kv: penyimpanan kunci-nilai gaya Dynamo. Setiap node bisa menjadi koordinator.
// - Consistent hashing dengan 16 virtual node per node; setiap kunci punya N=3 replika.
// - Kuorum per request: w (tulis) dan r (baca).
// - Versi memakai vector clock; tulisan bersamaan disimpan sebagai sibling (A02).
// - sloppy=1: kalau replika mati, tulis ke node sehat berikutnya dengan "hint" (hinted handoff).
// - rr=1: read repair, kirim versi gabungan ke replika yang tertinggal setelah baca.
// - /mati?nyala=1 membuat node menolak semua request (mensimulasikan node mati).
package main

import (
	"bytes"
	"crypto/md5"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"log"
	"math/rand"
	"net/http"
	"os"
	"sort"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

const N = 3

type Versi struct {
	Nilai string         `json:"nilai"`
	VC    map[string]int `json:"vc"`
}

type titik struct {
	h    uint64
	node string
}

var (
	aku    = os.Getenv("NAMA")
	semua  = strings.Split(os.Getenv("NODES"), ",")
	jitter, _ = strconv.Atoi(os.Getenv("JITTER_MS")) // tunda acak saat replika menyimpan
	cincin []titik
	klien  = &http.Client{Timeout: 800 * time.Millisecond}
	jam    atomic.Int64

	mu    sync.Mutex
	data  = map[string][]Versi{}
	hint  = map[string]map[string][]Versi{} // node tujuan -> kunci -> versi
	mati  atomic.Bool
)

func hashOf(s string) uint64 {
	h := md5.Sum([]byte(s))
	return binary.BigEndian.Uint64(h[:8])
}

func bangunCincin() {
	for _, n := range semua {
		for i := 0; i < 16; i++ {
			cincin = append(cincin, titik{hashOf(fmt.Sprintf("%s#%d", n, i)), n})
		}
	}
	sort.Slice(cincin, func(i, j int) bool { return cincin[i].h < cincin[j].h })
}

// urutan node searah jarum jam dari posisi kunci (semua node, tanpa duplikat)
func urutanNode(kunci string) []string {
	h := hashOf(kunci)
	i := sort.Search(len(cincin), func(i int) bool { return cincin[i].h >= h })
	var hasil []string
	lihat := map[string]bool{}
	for j := 0; len(hasil) < len(semua); j++ {
		n := cincin[(i+j)%len(cincin)].node
		if !lihat[n] {
			lihat[n] = true
			hasil = append(hasil, n)
		}
	}
	return hasil
}

func turunan(a, b map[string]int) bool { // a >= b
	for k, v := range b {
		if a[k] < v {
			return false
		}
	}
	return true
}

func gabung(ada []Versi, v Versi) []Versi {
	var sisa []Versi
	for _, s := range ada {
		if turunan(s.VC, v.VC) {
			return ada // sudah punya yang sama atau lebih baru
		}
		if !turunan(v.VC, s.VC) {
			sisa = append(sisa, s)
		}
	}
	return append(sisa, v)
}

func simpanLokal(kunci string, vs []Versi) {
	if jitter > 0 {
		time.Sleep(time.Duration(rand.Intn(jitter)) * time.Millisecond)
	}
	mu.Lock()
	for _, v := range vs {
		data[kunci] = gabung(data[kunci], v)
	}
	mu.Unlock()
}

func kirim(node, jalur string, isi any) (*http.Response, error) {
	b, _ := json.Marshal(isi)
	r, err := klien.Post("http://"+node+":8080"+jalur, "application/json", bytes.NewReader(b))
	if err != nil {
		return nil, err
	}
	if r.StatusCode != 200 {
		r.Body.Close()
		return nil, fmt.Errorf("status %d", r.StatusCode)
	}
	return r, nil
}

type reqSimpan struct {
	Kunci string  `json:"kunci"`
	Versi []Versi `json:"versi"`
	Untuk string  `json:"untuk,omitempty"` // hint: replika sebenarnya
}

func tulisKe(node string, r reqSimpan) bool {
	if node == aku && r.Untuk == "" {
		if mati.Load() {
			return false
		}
		simpanLokal(r.Kunci, r.Versi)
		return true
	}
	resp, err := kirim(node, "/internal/simpan", r)
	if err != nil {
		return false
	}
	resp.Body.Close()
	return true
}

func bacaDari(node, kunci string) ([]Versi, bool) {
	if node == aku {
		if mati.Load() {
			return nil, false
		}
		mu.Lock()
		defer mu.Unlock()
		return append([]Versi(nil), data[kunci]...), true
	}
	resp, err := kirim(node, "/internal/baca", map[string]string{"kunci": kunci})
	if err != nil {
		return nil, false
	}
	defer resp.Body.Close()
	var vs []Versi
	json.NewDecoder(resp.Body).Decode(&vs)
	return vs, true
}

func angka(r *http.Request, k string, bawaan int) int {
	if n, err := strconv.Atoi(r.URL.Query().Get(k)); err == nil {
		return n
	}
	return bawaan
}

func put(w http.ResponseWriter, r *http.Request) {
	q := r.URL.Query()
	kunci, wq, sloppy := q.Get("kunci"), angka(r, "w", 2), q.Get("sloppy") == "1"
	var konteks map[string]int
	json.NewDecoder(r.Body).Decode(&konteks)
	vc := map[string]int{}
	for k, v := range konteks {
		vc[k] = v
	}
	vc[aku] = int(jam.Add(1)) // penghitung milik koordinator ini; selalu naik
	v := Versi{Nilai: q.Get("nilai"), VC: vc}

	urut := urutanNode(kunci)
	pref, cadangan := urut[:N], urut[N:]
	ack := make(chan string, len(urut))
	var muC sync.Mutex
	for _, p := range pref {
		go func(p string) {
			if tulisKe(p, reqSimpan{Kunci: kunci, Versi: []Versi{v}}) {
				ack <- p
				return
			}
			if !sloppy {
				ack <- ""
				return
			}
			for { // cari node sehat berikutnya di luar daftar preferensi
				muC.Lock()
				if len(cadangan) == 0 {
					muC.Unlock()
					ack <- ""
					return
				}
				c := cadangan[0]
				cadangan = cadangan[1:]
				muC.Unlock()
				if tulisKe(c, reqSimpan{Kunci: kunci, Versi: []Versi{v}, Untuk: p}) {
					ack <- c + "(hint untuk " + p + ")"
					return
				}
			}
		}(p)
	}
	var oke []string
	for i := 0; i < N; i++ {
		if a := <-ack; a != "" {
			oke = append(oke, a)
		}
		if len(oke) >= wq {
			json.NewEncoder(w).Encode(map[string]any{"ok": true, "ack": oke, "vc": vc})
			return
		}
	}
	w.WriteHeader(http.StatusServiceUnavailable)
	json.NewEncoder(w).Encode(map[string]any{"ok": false, "ack": oke})
}

func get(w http.ResponseWriter, r *http.Request) {
	q := r.URL.Query()
	kunci, rq, rr := q.Get("kunci"), angka(r, "r", 2), q.Get("rr") == "1"
	pref := urutanNode(kunci)[:N]
	type jawab struct {
		node string
		vs   []Versi
		ok   bool
	}
	ch := make(chan jawab, N)
	for _, p := range pref {
		go func(p string) { vs, ok := bacaDari(p, kunci); ch <- jawab{p, vs, ok} }(p)
	}
	var terkumpul []jawab
	berhasil := 0
	var hasil []Versi
	selesai := false
	for i := 0; i < N; i++ {
		j := <-ch
		terkumpul = append(terkumpul, j)
		if j.ok && !selesai {
			berhasil++
			for _, v := range j.vs {
				hasil = gabung(hasil, v)
			}
			if berhasil >= rq {
				selesai = true
				break
			}
		}
	}
	if !selesai {
		w.WriteHeader(http.StatusServiceUnavailable)
		json.NewEncoder(w).Encode(map[string]any{"ok": false, "jawaban": berhasil})
		return
	}
	konteks := map[string]int{}
	var nilai []string
	for _, v := range hasil {
		nilai = append(nilai, v.Nilai)
		for k, c := range v.VC {
			if c > konteks[k] {
				konteks[k] = c
			}
		}
	}
	sort.Strings(nilai)
	json.NewEncoder(w).Encode(map[string]any{"ok": true, "nilai": nilai, "konteks": konteks})
	if rr { // read repair: tunggu jawaban sisa, kirim versi gabungan ke yang tertinggal
		go func() {
			for len(terkumpul) < N {
				terkumpul = append(terkumpul, <-ch)
			}
			gab := hasil
			for _, j := range terkumpul {
				for _, v := range j.vs {
					gab = gabung(gab, v)
				}
			}
			for _, j := range terkumpul {
				if !j.ok {
					continue
				}
				cek := j.vs
				for _, v := range gab {
					cek = gabung(cek, v)
				}
				if len(cek) != len(j.vs) || fmt.Sprint(cek) != fmt.Sprint(j.vs) {
					tulisKe(j.node, reqSimpan{Kunci: kunci, Versi: gab})
				}
			}
		}()
	}
}

func kirimHint() {
	for range time.Tick(500 * time.Millisecond) {
		if mati.Load() {
			continue
		}
		mu.Lock()
		salin := map[string]map[string][]Versi{}
		for n, m := range hint {
			salin[n] = m
		}
		mu.Unlock()
		for n, m := range salin {
			for k, vs := range m {
				if tulisKe(n, reqSimpan{Kunci: k, Versi: vs}) {
					mu.Lock()
					delete(hint[n], k)
					mu.Unlock()
				}
			}
		}
	}
}

func main() {
	jam.Store(time.Now().UnixMilli()) // agar restart tidak memakai ulang nomor lama
	bangunCincin()
	tolak := func(h http.HandlerFunc) http.HandlerFunc {
		return func(w http.ResponseWriter, r *http.Request) {
			if mati.Load() {
				http.Error(w, "node mati", http.StatusServiceUnavailable)
				return
			}
			h(w, r)
		}
	}
	http.HandleFunc("/put", tolak(put))
	http.HandleFunc("/get", tolak(get))
	http.HandleFunc("/internal/simpan", tolak(func(w http.ResponseWriter, r *http.Request) {
		var q reqSimpan
		json.NewDecoder(r.Body).Decode(&q)
		if q.Untuk != "" {
			mu.Lock()
			if hint[q.Untuk] == nil {
				hint[q.Untuk] = map[string][]Versi{}
			}
			for _, v := range q.Versi {
				hint[q.Untuk][q.Kunci] = gabung(hint[q.Untuk][q.Kunci], v)
			}
			mu.Unlock()
			return
		}
		simpanLokal(q.Kunci, q.Versi)
	}))
	http.HandleFunc("/internal/baca", tolak(func(w http.ResponseWriter, r *http.Request) {
		var q map[string]string
		json.NewDecoder(r.Body).Decode(&q)
		mu.Lock()
		defer mu.Unlock()
		json.NewEncoder(w).Encode(data[q["kunci"]])
	}))
	http.HandleFunc("/replika", func(w http.ResponseWriter, r *http.Request) { // untuk alat: daftar preferensi
		json.NewEncoder(w).Encode(urutanNode(r.URL.Query().Get("kunci"))[:N])
	})
	http.HandleFunc("/mati", func(w http.ResponseWriter, r *http.Request) {
		mati.Store(r.URL.Query().Get("nyala") == "1")
	})
	http.HandleFunc("/info", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		defer mu.Unlock()
		nh := 0
		for _, m := range hint {
			nh += len(m)
		}
		json.NewEncoder(w).Encode(map[string]any{"node": aku, "kunci": len(data), "hint": nh, "mati": mati.Load()})
	})
	http.HandleFunc("/reset", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		data, hint = map[string][]Versi{}, map[string]map[string][]Versi{}
		mu.Unlock()
		mati.Store(false)
	})
	go kirimHint()
	log.Printf("node %s, anggota %v, jitter %d ms", aku, semua, jitter)
	log.Fatal(http.ListenAndServe(":8080", nil))
}
