// alat: mengatur Toxiproxy dan menjalankan skenario kegagalan.
//   alat siapkan            buat proxy antar-node (a_ke_b, ...)
//   alat status             tampilkan pandangan setiap node
//   alat skenario partisi   putuskan node a dari b dan c selama 5 detik
//   alat skenario lambat    buat jawaban a ke b lambat 1,5 detik (a tetap hidup)
//   alat pulihkan           hapus semua gangguan
//   alat smoke              uji asap
package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"sort"
	"strings"
	"time"
)

const api = "http://toxiproxy:8474"

var (
	nodes = []string{"a", "b", "c"}
	klien = &http.Client{Timeout: 500 * time.Millisecond}
	// proxy "x_ke_y" dipakai node x untuk menghubungi node y
	proxy = map[string]int{"a_ke_b": 20001, "a_ke_c": 20002, "b_ke_a": 20003, "b_ke_c": 20004, "c_ke_a": 20005, "c_ke_b": 20006}
)

type status struct {
	Node     string   `json:"node"`
	Mode     string   `json:"mode"`
	Hidup    []string `json:"hidup"`
	Leader   string   `json:"leader"`
	AkuLead  bool     `json:"aku_leader"`
	Tulisan  int      `json:"jumlah_tulisan"`
}

func kirim(metode, url string, isi any) error {
	var b []byte
	if isi != nil {
		b, _ = json.Marshal(isi)
	}
	req, _ := http.NewRequest(metode, url, bytes.NewReader(b))
	req.Header.Set("Content-Type", "application/json")
	resp, err := (&http.Client{Timeout: 3 * time.Second}).Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	if resp.StatusCode >= 300 {
		return fmt.Errorf("%s %s: %s", metode, url, resp.Status)
	}
	return nil
}

func siapkan() {
	for i := 0; ; i++ {
		if _, err := klien.Get(api + "/version"); err == nil {
			break
		}
		if i > 100 {
			gagal("Toxiproxy tidak menjawab")
		}
		time.Sleep(100 * time.Millisecond)
	}
	var daftar []map[string]any
	for nama, port := range proxy {
		tujuan := strings.Split(nama, "_ke_")[1]
		daftar = append(daftar, map[string]any{
			"name": nama, "listen": fmt.Sprintf("0.0.0.0:%d", port), "upstream": tujuan + ":8080", "enabled": true,
		})
	}
	if err := kirim("POST", api+"/populate", daftar); err != nil {
		gagal(err.Error())
	}
	pulihkan()
}

func pulihkan() {
	if err := kirim("POST", api+"/reset", nil); err != nil {
		gagal(err.Error())
	}
}

func ambil(n string) (status, bool) {
	var s status
	resp, err := klien.Get("http://" + n + ":8080/status")
	if err != nil {
		return s, false
	}
	defer resp.Body.Close()
	json.NewDecoder(resp.Body).Decode(&s)
	return s, true
}

func cetakStatus() {
	fmt.Printf("  %-4s %-14s %-7s %-6s %s\n", "node", "menurutnya hidup", "leader", "aku?", "tulisan")
	for _, n := range nodes {
		s, ok := ambil(n)
		if !ok {
			fmt.Printf("  %-4s (tidak menjawab)\n", n)
			continue
		}
		l := s.Leader
		if l == "" {
			l = "-"
		}
		fmt.Printf("  %-4s %-16s %-7s %-6v %d\n", n, strings.Join(s.Hidup, ","), l, s.AkuLead, s.Tulisan)
	}
}

func pengklaim() []string {
	var p []string
	for _, n := range nodes {
		if s, ok := ambil(n); ok && s.AkuLead {
			p = append(p, n)
		}
	}
	sort.Strings(p)
	return p
}

func tungguStabil() {
	for i := 0; i < 100; i++ {
		p := pengklaim()
		if len(p) == 1 && p[0] == "a" {
			sepakat := true
			for _, n := range nodes {
				if s, _ := ambil(n); s.Leader != "a" {
					sepakat = false
				}
			}
			if sepakat {
				return
			}
		}
		time.Sleep(100 * time.Millisecond)
	}
	gagal("klaster tidak stabil dengan leader a")
}

func skenario(jenis string) {
	pulihkan()
	for _, n := range nodes {
		klien.Get("http://" + n + ":8080/reset")
	}
	tungguStabil()
	s, _ := ambil("a")
	fmt.Printf("mode %s, skenario %s. Awal: semua node sepakat leader = a\n", s.Mode, jenis)

	switch jenis {
	case "partisi":
		for nama := range proxy {
			if strings.Contains(nama, "a") {
				kirim("POST", api+"/proxies/"+nama, map[string]any{"enabled": false})
			}
		}
		fmt.Println("gangguan: a terputus dari b dan c (a tetap hidup dan tetap bisa dihubungi klien)")
	case "lambat":
		kirim("POST", api+"/proxies/b_ke_a/toxics", map[string]any{
			"name": "lambat", "type": "latency", "stream": "downstream", "attributes": map[string]any{"latency": 1500},
		})
		fmt.Println("gangguan: jawaban a untuk b tertunda 1,5 detik (a tetap hidup; c melihat a normal)")
	default:
		gagal("skenario tidak dikenal: " + jenis)
	}

	mulai := time.Now()
	var duaLeader time.Duration
	var pertamaDua time.Duration = -1
	diterima := map[string]int{}
	ditolak := 0
	i := 0
	langkah := 50 * time.Millisecond
	for time.Since(mulai) < 5*time.Second {
		// klien di kedua sisi partisi menulis ke node yang mengaku leader
		p := pengklaim()
		if len(p) > 1 {
			duaLeader += langkah
			if pertamaDua < 0 {
				pertamaDua = time.Since(mulai)
			}
		}
		for _, n := range nodes {
			i++
			resp, err := klien.Get(fmt.Sprintf("http://%s:8080/tulis?isi=%s-%d", n, n, i))
			if err == nil {
				if resp.StatusCode == 200 {
					diterima[n]++
				} else {
					ditolak++
				}
				resp.Body.Close()
			}
		}
		time.Sleep(langkah)
	}
	fmt.Println("keadaan setelah 5 detik gangguan:")
	cetakStatus()
	fmt.Printf("tulisan diterima per node: a=%d b=%d c=%d, ditolak=%d\n", diterima["a"], diterima["b"], diterima["c"], ditolak)
	if pertamaDua >= 0 {
		fmt.Printf("lebih dari satu leader: ±%d ms dari 5000 ms (mulai pada ±%d ms)\n", duaLeader.Milliseconds(), pertamaDua.Milliseconds())
	} else {
		fmt.Println("lebih dari satu leader: tidak pernah teramati")
	}
	pulihkan()
	time.Sleep(1500 * time.Millisecond)
	p := pengklaim()
	fmt.Printf("setelah pulih: leader = %v. ", p)
	if len(p) == 1 {
		hilang := 0
		for _, n := range nodes {
			if n != p[0] {
				hilang += diterima[n]
			}
		}
		fmt.Printf("Tulisan yang diterima node selain %s: %d (bercabang dari data leader; harus digabung atau dibuang)\n", p[0], hilang)
	} else {
		fmt.Println()
	}
}

func gagal(pesan string) {
	fmt.Println("GAGAL:", pesan)
	os.Exit(1)
}

func main() {
	if len(os.Args) < 2 {
		gagal("pakai: alat siapkan|status|skenario <partisi|lambat>|pulihkan|smoke")
	}
	switch os.Args[1] {
	case "siapkan":
		siapkan()
		fmt.Println("proxy siap")
	case "status":
		cetakStatus()
	case "pulihkan":
		pulihkan()
		fmt.Println("gangguan dihapus")
	case "skenario":
		if len(os.Args) < 3 {
			gagal("pakai: alat skenario partisi|lambat")
		}
		skenario(os.Args[2])
	case "smoke":
		siapkan()
		tungguStabil()
		fmt.Println("tiga node sepakat leader = a")
		fmt.Println("smoke test LULUS")
	default:
		gagal("perintah tidak dikenal")
	}
}
