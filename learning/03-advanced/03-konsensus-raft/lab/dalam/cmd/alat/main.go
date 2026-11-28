// alat untuk Raft mini.
//   alat status     tampilkan term, peran, commit, dan log setiap node
//   alat skenario   tulis, isolasi leader, tulis lagi, pulihkan, bandingkan log
//   alat smoke      uji asap
package main

import (
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"os"
	"strings"
	"time"
)

var (
	nodes = []string{"n1", "n2", "n3"}
	klien = &http.Client{Timeout: 3 * time.Second}
)

type Status struct {
	Node   string   `json:"node"`
	Term   int      `json:"term"`
	Peran  string   `json:"peran"`
	Leader string   `json:"leader"`
	Commit int      `json:"commit"`
	Log    []string `json:"log"`
	Putus  bool     `json:"putus"`
}

func gagal(s string) { fmt.Println("GAGAL:", s); os.Exit(1) }

func status(n string) (Status, bool) {
	var s Status
	r, err := klien.Get("http://" + n + ":8080/status")
	if err != nil {
		return s, false
	}
	defer r.Body.Close()
	json.NewDecoder(r.Body).Decode(&s)
	return s, true
}

func cetak() {
	fmt.Printf("  %-3s %-5s %-9s %-7s %-7s %s\n", "node", "term", "peran", "leader", "commit", "log")
	for _, n := range nodes {
		if s, ok := status(n); ok {
			p := ""
			if s.Putus {
				p = " (terputus)"
			}
			fmt.Printf("  %-4s %-5d %-9s %-7s %-7d %v%s\n", n, s.Term, s.Peran, s.Leader, s.Commit, s.Log, p)
		}
	}
}

// leader yang diakui mayoritas node yang tidak terputus
func cariLeader(kecuali string, tunggu time.Duration) (string, time.Duration) {
	mulai := time.Now()
	for time.Since(mulai) < tunggu {
		hitung := map[string]int{}
		for _, n := range nodes {
			if n == kecuali {
				continue
			}
			if s, ok := status(n); ok && s.Leader != "" && s.Leader != kecuali {
				hitung[s.Leader]++
			}
		}
		for l, c := range hitung {
			if s, _ := status(l); c >= 2 && s.Peran == "leader" {
				return l, time.Since(mulai)
			}
		}
		time.Sleep(20 * time.Millisecond)
	}
	return "", time.Since(mulai)
}

func tulis(n, data string) (bool, string) {
	r, err := klien.Get("http://" + n + ":8080/tulis?data=" + data)
	if err != nil {
		return false, err.Error()
	}
	defer r.Body.Close()
	b, _ := io.ReadAll(r.Body)
	return r.StatusCode == 200, strings.TrimSpace(string(b))
}

func setPutus(n string, nyala bool) {
	v := "0"
	if nyala {
		v = "1"
	}
	r, err := klien.Get("http://" + n + ":8080/putus?nyala=" + v)
	if err == nil {
		r.Body.Close()
	}
}

func logSama() bool {
	var acuan string
	for i, n := range nodes {
		s, _ := status(n)
		x := fmt.Sprint(s.Log, s.Commit)
		if i == 0 {
			acuan = x
		} else if x != acuan {
			return false
		}
	}
	return true
}

func skenario() bool {
	l1, d := cariLeader("", 10*time.Second)
	if l1 == "" {
		gagal("tidak ada leader")
	}
	fmt.Printf("1) leader awal: %s (ditemukan dalam %d ms)\n", l1, d.Milliseconds())
	for i := 1; i <= 3; i++ {
		if ok, pesan := tulis(l1, fmt.Sprintf("a%d", i)); !ok {
			gagal(pesan)
		}
	}
	fmt.Println("   menulis a1..a3 ke leader: semua ter-commit")
	time.Sleep(300 * time.Millisecond)
	cetak()

	fmt.Printf("2) %s diputus dari dua node lain\n", l1)
	setPutus(l1, true)
	l2, dPilih := cariLeader(l1, 10*time.Second)
	if l2 == "" {
		gagal("tidak ada leader baru")
	}
	fmt.Printf("   leader baru di sisi mayoritas: %s (±%d ms setelah partisi)\n", l2, dPilih.Milliseconds())
	fmt.Printf("   klien di sisi %s tetap menulis x1, x2 ke %s, yang masih menganggap dirinya leader:\n", l1, l1)
	for _, d := range []string{"x1", "x2"} {
		ok, pesan := tulis(l1, d)
		fmt.Printf("   tulis %s ke %s: ok=%v (%s)\n", d, l1, ok, pesan)
	}
	for i := 1; i <= 2; i++ {
		ok, pesan := tulis(l2, fmt.Sprintf("b%d", i))
		fmt.Printf("   tulis b%d ke %s: ok=%v (%s)\n", i, l2, ok, pesan)
	}
	cetak()

	fmt.Printf("3) partisi dipulihkan\n")
	setPutus(l1, false)
	time.Sleep(1500 * time.Millisecond)
	l3, _ := cariLeader("", 10*time.Second)
	cetak()
	sama := logSama()
	fmt.Printf("   leader akhir: %s; log ketiga node identik: %v\n", l3, sama)
	r, _ := klien.Get("http://" + l1 + ":8080/riwayat")
	var riw []string
	json.NewDecoder(r.Body).Decode(&riw)
	r.Body.Close()
	fmt.Printf("   catatan %s:\n", l1)
	for _, s := range riw {
		if strings.Contains(s, "membuang") || strings.Contains(s, "follower") || strings.Contains(s, "mengikuti") {
			fmt.Println("    ", s)
		}
	}
	return sama
}

func main() {
	if len(os.Args) < 2 {
		gagal("pakai: alat status|skenario|smoke")
	}
	switch os.Args[1] {
	case "status":
		cetak()
	case "skenario":
		skenario()
	case "smoke":
		l, _ := cariLeader("", 10*time.Second)
		if l == "" {
			gagal("tidak ada leader")
		}
		if ok, pesan := tulis(l, "uji"); !ok {
			gagal(pesan)
		}
		fmt.Println("leader", l, "meng-commit satu entri")
		fmt.Println("smoke test LULUS")
	default:
		gagal("perintah tidak dikenal")
	}
}
