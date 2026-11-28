// node: satu anggota klaster kecil yang memilih "leader" dengan cara naif.
// Setiap node mem-ping node lain lewat Toxiproxy. Peer dianggap hidup kalau
// ping terakhir yang berhasil terjadi kurang dari BATAS_MATI yang lalu.
// Leader = ID terkecil di antara node yang dianggap hidup (termasuk diri sendiri).
// MODE=naif   : cukup itu saja.
// MODE=kuorum : hanya boleh menjadi leader kalau node hidup >= mayoritas klaster.
package main

import (
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"os"
	"sort"
	"strings"
	"sync"
	"time"
)

var (
	id        = os.Getenv("NAMA")      // mis. "a"
	mode      = os.Getenv("MODE")      // "naif" atau "kuorum"
	peerSpec  = os.Getenv("PEER")      // "b=toxiproxy:20001,c=toxiproxy:20002"
	ukuran    = 0                      // jumlah anggota klaster termasuk diri sendiri
	klien     = &http.Client{Timeout: 300 * time.Millisecond}
	batasMati = 1 * time.Second

	mu        sync.Mutex
	terakhir  = map[string]time.Time{} // peer -> ping sukses terakhir
	tulisan   []string                 // data yang diterima saat menjadi leader
)

type peer struct{ nama, alamat string }

func daftarPeer() []peer {
	var ps []peer
	for _, bagian := range strings.Split(peerSpec, ",") {
		if bagian == "" {
			continue
		}
		kv := strings.SplitN(bagian, "=", 2)
		ps = append(ps, peer{kv[0], kv[1]})
	}
	return ps
}

func hidup() []string {
	mu.Lock()
	defer mu.Unlock()
	h := []string{id}
	for p, t := range terakhir {
		if time.Since(t) < batasMati {
			h = append(h, p)
		}
	}
	sort.Strings(h)
	return h
}

func menurutku() (leader string, akuLeader bool) {
	h := hidup()
	if mode == "kuorum" && len(h) < ukuran/2+1 {
		return "", false // tidak tahu siapa leader; menolak menulis
	}
	return h[0], h[0] == id
}

func pinger(p peer) {
	for {
		resp, err := klien.Get("http://" + p.alamat + "/ping")
		if err == nil {
			resp.Body.Close()
			if resp.StatusCode == 200 {
				mu.Lock()
				terakhir[p.nama] = time.Now()
				mu.Unlock()
			}
		}
		time.Sleep(200 * time.Millisecond)
	}
}

func main() {
	ps := daftarPeer()
	ukuran = len(ps) + 1
	for _, p := range ps {
		go pinger(p)
	}
	http.HandleFunc("/ping", func(w http.ResponseWriter, r *http.Request) { fmt.Fprint(w, "pong") })
	http.HandleFunc("/status", func(w http.ResponseWriter, r *http.Request) {
		l, aku := menurutku()
		mu.Lock()
		n := len(tulisan)
		mu.Unlock()
		json.NewEncoder(w).Encode(map[string]any{
			"node": id, "mode": mode, "hidup": hidup(), "leader": l, "aku_leader": aku, "jumlah_tulisan": n,
		})
	})
	http.HandleFunc("/tulis", func(w http.ResponseWriter, r *http.Request) {
		if _, aku := menurutku(); !aku {
			http.Error(w, "bukan leader", http.StatusServiceUnavailable)
			return
		}
		mu.Lock()
		tulisan = append(tulisan, r.URL.Query().Get("isi"))
		mu.Unlock()
		fmt.Fprint(w, "ok")
	})
	http.HandleFunc("/data", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		defer mu.Unlock()
		json.NewEncoder(w).Encode(tulisan)
	})
	http.HandleFunc("/reset", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		tulisan = nil
		mu.Unlock()
	})
	log.Printf("node %s mode %s, peer %v", id, mode, ps)
	log.Fatal(http.ListenAndServe(":8080", nil))
}
