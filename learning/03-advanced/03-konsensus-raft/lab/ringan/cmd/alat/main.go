// alat untuk klaster etcd tiga node, memakai gateway HTTP/JSON etcd (tanpa pustaka luar).
//   alat status            anggota, leader, dan raft term
//   alat leader            cetak nama service leader (untuk dipakai di skrip)
//   alat tulis <detik>     menulis terus setiap 20 ms dan mencatat jeda terlama
//   alat smoke             uji asap
package main

import (
	"bytes"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"strconv"
	"time"
)

var (
	nodes = []string{"etcd1", "etcd2", "etcd3"}
	klien = &http.Client{Timeout: 500 * time.Millisecond}
)

func gagal(s string) { fmt.Println("GAGAL:", s); os.Exit(1) }

func post(node, jalur string, isi any, hasil any) error {
	b, _ := json.Marshal(isi)
	r, err := klien.Post("http://"+node+":2379"+jalur, "application/json", bytes.NewReader(b))
	if err != nil {
		return err
	}
	defer r.Body.Close()
	if r.StatusCode != 200 {
		return fmt.Errorf("%s", r.Status)
	}
	if hasil != nil {
		return json.NewDecoder(r.Body).Decode(hasil)
	}
	return nil
}

type statusEtcd struct {
	Header struct {
		MemberID string `json:"member_id"`
	} `json:"header"`
	Leader   string `json:"leader"`
	RaftTerm string `json:"raftTerm"`
}

// peta ID anggota -> nama service
func anggota() map[string]string {
	for _, n := range nodes {
		var h struct {
			Members []struct {
				ID   string `json:"ID"`
				Name string `json:"name"`
			} `json:"members"`
		}
		if post(n, "/v3/cluster/member/list", map[string]any{}, &h) == nil {
			m := map[string]string{}
			for _, x := range h.Members {
				m[x.ID] = x.Name
			}
			return m
		}
	}
	return nil
}

func leader() (string, string) {
	m := anggota()
	for _, n := range nodes {
		var s statusEtcd
		if post(n, "/v3/maintenance/status", map[string]any{}, &s) == nil && s.Leader != "" {
			return m[s.Leader], s.RaftTerm
		}
	}
	return "", ""
}

func put(node, k, v string) error {
	e := base64.StdEncoding.EncodeToString
	return post(node, "/v3/kv/put", map[string]string{"key": e([]byte(k)), "value": e([]byte(v))}, nil)
}

func tulis(detik int) {
	mulai := time.Now()
	sukses, gagalN, i, target := 0, 0, 0, 0
	terakhirOK := time.Now()
	var jedaMaks time.Duration
	var jedaMulai time.Time
	for time.Since(mulai) < time.Duration(detik)*time.Second {
		i++
		err := put(nodes[target], "kunci", strconv.Itoa(i))
		if err != nil {
			gagalN++
			target = (target + 1) % len(nodes) // coba node lain
		} else {
			sukses++
			if j := time.Since(terakhirOK); j > jedaMaks {
				jedaMaks, jedaMulai = j, terakhirOK
			}
			terakhirOK = time.Now()
		}
		time.Sleep(20 * time.Millisecond)
	}
	fmt.Printf("tulisan berhasil: %d, gagal: %d\n", sukses, gagalN)
	fmt.Printf("jeda terlama tanpa tulisan berhasil: %d ms (mulai detik ke-%.1f)\n",
		jedaMaks.Milliseconds(), jedaMulai.Sub(mulai).Seconds())
	l, t := leader()
	fmt.Printf("leader sekarang: %s (raft term %s)\n", l, t)
}

func main() {
	if len(os.Args) < 2 {
		gagal("pakai: alat status|leader|tulis <detik>|smoke")
	}
	switch os.Args[1] {
	case "leader":
		l, _ := leader()
		if l == "" {
			gagal("tidak ada leader")
		}
		fmt.Println(l)
	case "status":
		m := anggota()
		l, t := leader()
		fmt.Printf("anggota: %d, leader: %s, raft term: %s\n", len(m), l, t)
		for _, n := range nodes {
			var s statusEtcd
			if post(n, "/v3/maintenance/status", map[string]any{}, &s) == nil {
				fmt.Printf("  %s: hidup, melihat leader %s\n", n, m[s.Leader])
			} else {
				fmt.Printf("  %s: tidak menjawab\n", n)
			}
		}
	case "tulis":
		d := 15
		if len(os.Args) > 2 {
			d, _ = strconv.Atoi(os.Args[2])
		}
		tulis(d)
	case "smoke":
		if err := put("etcd1", "uji", "ok"); err != nil {
			gagal(err.Error())
		}
		l, t := leader()
		if l == "" {
			gagal("tidak ada leader")
		}
		fmt.Printf("tulis berhasil; leader %s, raft term %s\n", l, t)
		fmt.Println("smoke test LULUS")
	default:
		gagal("perintah tidak dikenal")
	}
}
