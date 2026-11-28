// alat untuk KV store gaya Dynamo (5 node, N=3).
//   alat kuorum     bandingkan konfigurasi R/W: berapa persen baca mendapat nilai lama
//   alat gagal      dua node mati: ketersediaan kuorum ketat vs sloppy quorum + hinted handoff
//   alat konflik    dua klien menulis kunci yang sama tanpa saling tahu
//   alat perbaikan  🔬 node tertinggal: berapa kunci diperbaiki oleh read repair
//   alat smoke      uji asap
package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"net/http"
	"net/url"
	"os"
	"sort"
	"strings"
	"time"
)

var (
	nodes = []string{"n1", "n2", "n3", "n4", "n5"}
	klien = &http.Client{Timeout: 3 * time.Second}
)

type Hasil struct {
	OK      bool           `json:"ok"`
	Nilai   []string       `json:"nilai"`
	Konteks map[string]int `json:"konteks"`
	Ack     []string       `json:"ack"`
	VC      map[string]int `json:"vc"` // vector clock versi yang baru ditulis
}

func gagal(s string) { fmt.Println("GAGAL:", s); os.Exit(1) }

func panggil(node, jalur string, isi any) (Hasil, time.Duration) {
	var h Hasil
	b, _ := json.Marshal(isi)
	t := time.Now()
	r, err := klien.Post("http://"+node+":8080"+jalur, "application/json", bytes.NewReader(b))
	d := time.Since(t)
	if err != nil {
		return h, d
	}
	defer r.Body.Close()
	json.NewDecoder(r.Body).Decode(&h)
	return h, d
}

func put(node, kunci, nilai string, w int, konteks map[string]int, ekstra string) (Hasil, time.Duration) {
	return panggil(node, fmt.Sprintf("/put?kunci=%s&nilai=%s&w=%d%s", url.QueryEscape(kunci), url.QueryEscape(nilai), w, ekstra), konteks)
}
func get(node, kunci string, r int, ekstra string) (Hasil, time.Duration) {
	return panggil(node, fmt.Sprintf("/get?kunci=%s&r=%d%s", kunci, r, ekstra), nil)
}

func semuaNode(jalur string) {
	for _, n := range nodes {
		if r, err := klien.Get("http://" + n + ":8080" + jalur); err == nil {
			r.Body.Close()
		}
	}
}
func setMati(n string, nyala bool) {
	v := "0"
	if nyala {
		v = "1"
	}
	if r, err := klien.Get("http://" + n + ":8080/mati?nyala=" + v); err == nil {
		r.Body.Close()
	}
}

func replika(kunci string) []string {
	var p []string
	r, err := klien.Get("http://n1:8080/replika?kunci=" + kunci)
	if err == nil {
		json.NewDecoder(r.Body).Decode(&p)
		r.Body.Close()
	}
	return p
}

// berapa replika sebenarnya (daftar preferensi) yang menyimpan nilai ini
func jumlahReplikaPunya(kunci, nilai string) int {
	c := 0
	for _, n := range replika(kunci) {
		var vs []struct {
			Nilai string `json:"nilai"`
		}
		b, _ := json.Marshal(map[string]string{"kunci": kunci})
		r, err := klien.Post("http://"+n+":8080/internal/baca", "application/json", bytes.NewReader(b))
		if err != nil {
			continue
		}
		json.NewDecoder(r.Body).Decode(&vs)
		r.Body.Close()
		for _, v := range vs {
			if v.Nilai == nilai {
				c++
			}
		}
	}
	return c
}

func median(d []time.Duration) float64 {
	sort.Slice(d, func(i, j int) bool { return d[i] < d[j] })
	return float64(d[len(d)/2].Microseconds()) / 1000
}

func kuorum() {
	semuaNode("/reset")
	fmt.Println("N=3, setiap replika menunda penyimpanan acak 0–JITTER_MS. 200 kunci per konfigurasi.")
	fmt.Printf("  %-4s %-4s %-7s %-15s %-14s %s\n", "R", "W", "R+W>N", "baca nilai lama", "median tulis", "median baca")
	for _, c := range [][2]int{{1, 1}, {1, 2}, {2, 1}, {2, 2}, {1, 3}, {3, 1}} {
		R, W := c[0], c[1]
		basi := 0
		var dt, db []time.Duration
		for i := 0; i < 200; i++ {
			k := fmt.Sprintf("k-%d-%d-%d", R, W, i)
			koor := nodes[i%5]
			h, _ := put(koor, k, "v1", 3, nil, "")
			time.Sleep(5 * time.Millisecond)
			h, d1 := put(nodes[(i+1)%5], k, "v2", W, h.VC, "") // koordinator berbeda, membawa konteks v1
			_ = h
			g, d2 := get(nodes[(i+2)%5], k, R, "")
			dt, db = append(dt, d1), append(db, d2)
			if strings.Join(g.Nilai, ",") != "v2" {
				basi++
			}
		}
		fmt.Printf("  %-4d %-4d %-7v %5.1f%% (%3d)     %6.1f ms      %6.1f ms\n", R, W, R+W > 3, float64(basi)/2, basi, median(dt), median(db))
	}
}

func gagalUji() {
	duaMati := 0
	for i := 0; i < 100; i++ {
		c := 0
		for _, n := range replika(fmt.Sprintf("g-%d", i)) {
			if n == "n4" || n == "n5" {
				c++
			}
		}
		if c == 2 {
			duaMati++
		}
	}
	fmt.Printf("n4 dan n5 mati. 100 kunci (%d di antaranya punya dua replika di n4+n5), R=2 W=2, koordinator n1–n3.\n", duaMati)
	for _, mode := range []string{"", "&sloppy=1"} {
		semuaNode("/reset")
		setMati("n4", true)
		setMati("n5", true)
		label := "kuorum ketat"
		if mode != "" {
			label = "sloppy quorum + hinted handoff"
		}
		tOK, bOK := 0, 0
		for i := 0; i < 100; i++ {
			k := fmt.Sprintf("g-%d", i)
			if h, _ := put(nodes[i%3], k, "v", 2, nil, mode); h.OK {
				tOK++
			}
			if g, _ := get(nodes[(i+1)%3], k, 2, ""); g.OK && len(g.Nilai) == 1 {
				bOK++
			}
		}
		fmt.Printf("  %-32s tulis berhasil %3d/100, baca berhasil %3d/100\n", label, tOK, bOK)
	}
	setMati("n4", false)
	setMati("n5", false)
	time.Sleep(2 * time.Second)
	lengkap := 0
	for i := 0; i < 100; i++ {
		if jumlahReplikaPunya(fmt.Sprintf("g-%d", i), "v") == 3 {
			lengkap++
		}
	}
	fmt.Printf("  n4, n5 hidup lagi; 2 detik kemudian kunci sloppy dengan 3 replika lengkap: %d/100 (hint terkirim)\n", lengkap)
}

func konflik() {
	semuaNode("/reset")
	h, _ := put("n1", "keranjang", "buku", 3, nil, "")
	c := h.VC
	done := make(chan bool)
	go func() { put("n2", "keranjang", "buku+pena", 2, c, ""); done <- true }()
	go func() { put("n4", "keranjang", "buku+kopi", 2, c, ""); done <- true }()
	<-done
	<-done
	time.Sleep(100 * time.Millisecond)
	g, _ := get("n3", "keranjang", 3, "")
	fmt.Printf("dua klien menambah barang berbeda dari versi yang sama → baca R=3: %v\n", g.Nilai)
	put("n3", "keranjang", "buku+kopi+pena", 2, g.Konteks, "")
	time.Sleep(100 * time.Millisecond)
	g, _ = get("n5", "keranjang", 3, "")
	fmt.Printf("klien menggabung dan menulis dengan konteks gabungan → baca R=3: %v\n", g.Nilai)
}

func perbaikan() {
	for _, rr := range []string{"", "&rr=1"} {
		semuaNode("/reset")
		setMati("n2", true)
		var kunci []string
		for i := 0; i < 200; i++ {
			k := fmt.Sprintf("p-%d", i)
			for _, n := range replika(k) {
				if n == "n2" {
					kunci = append(kunci, k)
				}
			}
		}
		for _, k := range kunci {
			put("n1", k, "v", 2, nil, "")
		}
		setMati("n2", false)
		sebelum := 0
		for _, k := range kunci {
			if jumlahReplikaPunya(k, "v") == 3 {
				sebelum++
			}
		}
		for _, k := range kunci {
			get("n3", k, 2, rr)
		}
		time.Sleep(time.Second)
		sesudah := 0
		for _, k := range kunci {
			if jumlahReplikaPunya(k, "v") == 3 {
				sesudah++
			}
		}
		label := "tanpa read repair"
		if rr != "" {
			label = "dengan read repair"
		}
		fmt.Printf("  %-20s %d kunci milik n2 (ditulis saat n2 mati): lengkap 3 replika sebelum baca %d, sesudah satu kali baca %d\n",
			label, len(kunci), sebelum, sesudah)
	}
}

func main() {
	if len(os.Args) < 2 {
		gagal("pakai: alat kuorum|gagal|konflik|perbaikan|smoke")
	}
	switch os.Args[1] {
	case "kuorum":
		kuorum()
	case "gagal":
		gagalUji()
	case "konflik":
		konflik()
	case "perbaikan":
		perbaikan()
	case "smoke":
		semuaNode("/reset")
		h, _ := put("n1", "uji", "ok", 2, nil, "")
		g, _ := get("n4", "uji", 2, "")
		if !h.OK || strings.Join(g.Nilai, ",") != "ok" {
			gagal(fmt.Sprintf("put=%v get=%v", h, g))
		}
		fmt.Println("tulis di n1, baca di n4 dengan R=2 W=2: ok; replika:", replika("uji"))
		fmt.Println("smoke test LULUS")
	default:
		gagal("perintah tidak dikenal")
	}
}
