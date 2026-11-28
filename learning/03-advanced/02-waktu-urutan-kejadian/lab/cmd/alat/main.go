// alat: menjalankan skenario urutan kejadian terhadap tiga replika.
//   alat kausal      tulis v1 di b, baca di a, lalu tulis v2 di a (v2 jelas lebih baru)
//   alat bersamaan   dua klien menulis kunci yang sama di a dan c pada saat bersamaan
//   alat smoke       uji asap
package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"sort"
	"strings"
	"sync"
	"time"
)

type Versi struct {
	Nilai   string         `json:"nilai"`
	Node    string         `json:"node"`
	Jam     int64          `json:"jam_ms"`
	Lamport int64          `json:"lamport"`
	VC      map[string]int `json:"vc,omitempty"`
}
type Konteks struct {
	Lamport int64          `json:"lamport"`
	VC      map[string]int `json:"vc,omitempty"`
}
type Bacaan struct {
	Node    string  `json:"node"`
	Mode    string  `json:"mode"`
	Versi   []Versi `json:"versi"`
	Konteks Konteks `json:"konteks"`
}

var nodes = []string{"a", "b", "c"}

func gagal(s string) { fmt.Println("GAGAL:", s); os.Exit(1) }

func tulis(node, kunci, nilai string, k Konteks) Versi {
	b, _ := json.Marshal(map[string]any{"kunci": kunci, "nilai": nilai, "konteks": k})
	resp, err := http.Post("http://"+node+":8080/tulis", "application/json", bytes.NewReader(b))
	if err != nil {
		gagal(err.Error())
	}
	defer resp.Body.Close()
	var v Versi
	json.NewDecoder(resp.Body).Decode(&v)
	return v
}

func baca(node, kunci string) Bacaan {
	resp, err := http.Get("http://" + node + ":8080/baca?kunci=" + kunci)
	if err != nil {
		gagal(err.Error())
	}
	defer resp.Body.Close()
	var b Bacaan
	json.NewDecoder(resp.Body).Decode(&b)
	return b
}

func tunggu() {
	for _, n := range nodes {
		for i := 0; ; i++ {
			if r, err := http.Get("http://" + n + ":8080/ping"); err == nil {
				r.Body.Close()
				break
			}
			if i > 100 {
				gagal("node " + n + " tidak menjawab")
			}
			time.Sleep(100 * time.Millisecond)
		}
		if r, err := http.Get("http://" + n + ":8080/reset"); err == nil {
			r.Body.Close()
		}
	}
}

func uraian(v Versi) string {
	s := fmt.Sprintf("%q dari %s (jam %d, lamport %d", v.Nilai, v.Node, v.Jam%100000, v.Lamport)
	if v.VC != nil {
		var ks []string
		for k := range v.VC {
			ks = append(ks, k)
		}
		sort.Strings(ks)
		var p []string
		for _, k := range ks {
			p = append(p, fmt.Sprintf("%s:%d", k, v.VC[k]))
		}
		s += ", vc {" + strings.Join(p, " ") + "}"
	}
	return s + ")"
}

func akhir(kunci string) []string {
	time.Sleep(300 * time.Millisecond) // beri waktu replikasi
	var hasil []string
	for _, n := range nodes {
		b := baca(n, kunci)
		var nilai []string
		for _, v := range b.Versi {
			nilai = append(nilai, v.Nilai)
		}
		sort.Strings(nilai)
		hasil = append(hasil, strings.Join(nilai, "+"))
		fmt.Printf("  %s menyimpan: %v\n", n, nilai)
	}
	return hasil
}

func kausal() []string {
	tunggu()
	m := baca("a", "x").Mode
	fmt.Printf("mode %s, skenario kausal\n", m)
	v1 := tulis("b", "keranjang", "v1", Konteks{})
	fmt.Println("  1) klien menulis di b:", uraian(v1))
	time.Sleep(300 * time.Millisecond)
	r := baca("a", "keranjang")
	v2 := tulis("a", "keranjang", "v2", r.Konteks)
	fmt.Println("  2) klien membaca v1 dari a, lalu menulis di a:", uraian(v2))
	fmt.Println("  v2 ditulis ±300 ms SETELAH v1 dan berdasarkan v1. Hasil akhir:")
	h := akhir("keranjang")
	if h[0] == "v1" {
		fmt.Println("  → v2 HILANG: jam a tertinggal, jadi v2 dianggap lebih lama dari v1")
	} else if h[0] == "v2" {
		fmt.Println("  → v2 menang, sesuai urutan sebenarnya")
	}
	return h
}

func bersamaan() {
	tunggu()
	m := baca("a", "x").Mode
	fmt.Printf("mode %s, skenario bersamaan\n", m)
	var wg sync.WaitGroup
	for node, nilai := range map[string]string{"a": "merah", "c": "biru"} {
		wg.Add(1)
		go func(node, nilai string) {
			defer wg.Done()
			v := tulis(node, "warna", nilai, Konteks{})
			fmt.Printf("  klien menulis di %s: %s\n", node, uraian(v))
		}(node, nilai)
	}
	wg.Wait()
	fmt.Println("  dua tulisan tanpa saling tahu. Hasil akhir:")
	h := akhir("warna")
	if strings.Contains(h[0], "+") {
		fmt.Println("  → konflik terdeteksi: dua versi disimpan, aplikasi atau pengguna harus memilih/menggabung")
	} else {
		fmt.Println("  → satu versi dipilih diam-diam; versi lain hilang tanpa jejak")
	}
}

func main() {
	if len(os.Args) < 2 {
		gagal("pakai: alat kausal|bersamaan|smoke")
	}
	switch os.Args[1] {
	case "kausal":
		kausal()
	case "bersamaan":
		bersamaan()
	case "smoke":
		h := kausal()
		if h[0] != h[1] || h[1] != h[2] {
			gagal("replika tidak konvergen")
		}
		fmt.Println("tiga replika konvergen")
		fmt.Println("smoke test LULUS")
	default:
		gagal("perintah tidak dikenal")
	}
}
