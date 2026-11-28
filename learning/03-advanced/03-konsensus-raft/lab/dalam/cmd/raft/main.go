// raft: implementasi Raft mini untuk belajar (pemilihan leader + replikasi log).
// Disederhanakan: tanpa penyimpanan ke disk, tanpa snapshot, tanpa perubahan anggota.
// RPC antar-node memakai HTTP+JSON. Endpoint /putus mensimulasikan partisi:
// node berhenti mengirim dan menolak semua RPC Raft, tetapi tetap menjawab klien.
package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"log"
	"math/rand"
	"net/http"
	"os"
	"strings"
	"sync"
	"time"
)

type Entri struct {
	Term int    `json:"term"`
	Data string `json:"data"`
}

type ArgsVote struct {
	Term, LastIndex, LastTerm int
	Kandidat                  string
}
type BalasVote struct {
	Term  int
	Setuju bool
}
type ArgsAppend struct {
	Term, PrevIndex, PrevTerm, LeaderCommit int
	Leader                                  string
	Entri                                   []Entri
}
type BalasAppend struct {
	Term   int
	Sukses bool
}

var (
	aku     = os.Getenv("NAMA")
	peers   = strings.Split(os.Getenv("PEER"), ",")
	klien   = &http.Client{Timeout: 200 * time.Millisecond}
	mu      sync.Mutex
	term    int
	pilihan string // votedFor
	logR    = []Entri{{}} // indeks 0 kosong; entri mulai dari 1
	commit  int
	peran   = "follower"
	leader  string
	terakhir = time.Now()
	batas    = acak()
	nextIdx  = map[string]int{}
	matchIdx = map[string]int{}
	putus    bool
	riwayat  []string // catatan kejadian penting
)

func acak() time.Duration { return time.Duration(300+rand.Intn(300)) * time.Millisecond }

func catat(f string, a ...any) {
	s := fmt.Sprintf("%s term %d: ", time.Now().Format("15:04:05.000"), term) + fmt.Sprintf(f, a...)
	riwayat = append(riwayat, s)
	log.Print(s)
}

func rpc(peer, jalur string, args, balas any) bool {
	mu.Lock()
	p := putus
	mu.Unlock()
	if p {
		return false
	}
	b, _ := json.Marshal(args)
	resp, err := klien.Post("http://"+peer+":8080"+jalur, "application/json", bytes.NewReader(b))
	if err != nil {
		return false
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return false
	}
	return json.NewDecoder(resp.Body).Decode(balas) == nil
}

// harus dipanggil dengan mu terkunci
func jadiFollower(t int) {
	if t > term {
		term, pilihan = t, ""
	}
	if peran != "follower" {
		catat("kembali menjadi follower")
	}
	peran = "follower"
}

func mulaiPemilihan() {
	term++
	peran, pilihan, leader = "kandidat", aku, ""
	terakhir, batas = time.Now(), acak()
	catat("timeout, mencalonkan diri")
	args := ArgsVote{Term: term, Kandidat: aku, LastIndex: len(logR) - 1, LastTerm: logR[len(logR)-1].Term}
	suara := 1
	for _, p := range peers {
		go func(p string) {
			var b BalasVote
			if !rpc(p, "/vote", args, &b) {
				return
			}
			mu.Lock()
			defer mu.Unlock()
			if b.Term > term {
				jadiFollower(b.Term)
				return
			}
			if peran != "kandidat" || term != args.Term || !b.Setuju {
				return
			}
			suara++
			if suara > (len(peers)+1)/2 {
				peran, leader = "leader", aku
				for _, q := range peers {
					nextIdx[q], matchIdx[q] = len(logR), 0
				}
				catat("menang dengan %d suara, menjadi leader", suara)
				go siarkan()
			}
		}(p)
	}
}

func siarkan() {
	for _, p := range peers {
		go replikasiKe(p)
	}
}

func replikasiKe(p string) {
	mu.Lock()
	if peran != "leader" {
		mu.Unlock()
		return
	}
	prev := nextIdx[p] - 1
	args := ArgsAppend{Term: term, Leader: aku, PrevIndex: prev, PrevTerm: logR[prev].Term,
		LeaderCommit: commit, Entri: append([]Entri(nil), logR[prev+1:]...)}
	mu.Unlock()
	var b BalasAppend
	if !rpc(p, "/append", args, &b) {
		return
	}
	mu.Lock()
	defer mu.Unlock()
	if b.Term > term {
		jadiFollower(b.Term)
		leader = ""
		return
	}
	if peran != "leader" || term != args.Term {
		return
	}
	if b.Sukses {
		matchIdx[p] = args.PrevIndex + len(args.Entri)
		nextIdx[p] = matchIdx[p] + 1
		majukanCommit()
	} else if nextIdx[p] > 1 {
		nextIdx[p]--
	}
}

// harus dipanggil dengan mu terkunci
func majukanCommit() {
	for n := len(logR) - 1; n > commit; n-- {
		if logR[n].Term != term {
			break // Raft hanya meng-commit entri dari term sendiri dengan menghitung replika
		}
		jumlah := 1
		for _, p := range peers {
			if matchIdx[p] >= n {
				jumlah++
			}
		}
		if jumlah > (len(peers)+1)/2 {
			commit = n
			return
		}
	}
}

func detak() {
	for range time.Tick(10 * time.Millisecond) {
		mu.Lock()
		if peran == "leader" {
			if time.Since(terakhir) >= 100*time.Millisecond {
				terakhir = time.Now()
				mu.Unlock()
				siarkan()
				continue
			}
		} else if time.Since(terakhir) > batas {
			mulaiPemilihan()
		}
		mu.Unlock()
	}
}

func tolakKalauPutus(w http.ResponseWriter) bool {
	if putus {
		http.Error(w, "terputus", http.StatusServiceUnavailable)
		return true
	}
	return false
}

func main() {
	http.HandleFunc("/vote", func(w http.ResponseWriter, r *http.Request) {
		var a ArgsVote
		json.NewDecoder(r.Body).Decode(&a)
		mu.Lock()
		defer mu.Unlock()
		if tolakKalauPutus(w) {
			return
		}
		if a.Term > term {
			jadiFollower(a.Term)
			leader = ""
		}
		lastT, lastI := logR[len(logR)-1].Term, len(logR)-1
		mutakhir := a.LastTerm > lastT || (a.LastTerm == lastT && a.LastIndex >= lastI)
		setuju := a.Term == term && (pilihan == "" || pilihan == a.Kandidat) && mutakhir
		if setuju {
			pilihan, terakhir = a.Kandidat, time.Now()
		}
		json.NewEncoder(w).Encode(BalasVote{Term: term, Setuju: setuju})
	})

	http.HandleFunc("/append", func(w http.ResponseWriter, r *http.Request) {
		var a ArgsAppend
		json.NewDecoder(r.Body).Decode(&a)
		mu.Lock()
		defer mu.Unlock()
		if tolakKalauPutus(w) {
			return
		}
		if a.Term < term {
			json.NewEncoder(w).Encode(BalasAppend{Term: term})
			return
		}
		jadiFollower(a.Term)
		if leader != a.Leader {
			leader = a.Leader
			catat("mengikuti leader %s", leader)
		}
		terakhir = time.Now()
		if a.PrevIndex >= len(logR) || logR[a.PrevIndex].Term != a.PrevTerm {
			json.NewEncoder(w).Encode(BalasAppend{Term: term})
			return
		}
		for i, e := range a.Entri {
			idx := a.PrevIndex + 1 + i
			if idx < len(logR) {
				if logR[idx].Term == e.Term {
					continue
				}
				catat("membuang %d entri yang tidak ter-commit mulai indeks %d", len(logR)-idx, idx)
				logR = logR[:idx]
			}
			logR = append(logR, e)
		}
		if a.LeaderCommit > commit {
			commit = min(a.LeaderCommit, a.PrevIndex+len(a.Entri))
		}
		json.NewEncoder(w).Encode(BalasAppend{Term: term, Sukses: true})
	})

	// klien: tulis ke leader; menunggu sampai ter-commit (mayoritas) atau 1,5 detik
	http.HandleFunc("/tulis", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		if peran != "leader" {
			l := leader
			mu.Unlock()
			http.Error(w, "bukan leader; leader="+l, http.StatusMisdirectedRequest)
			return
		}
		logR = append(logR, Entri{Term: term, Data: r.URL.Query().Get("data")})
		idx, t := len(logR)-1, term
		mu.Unlock()
		go siarkan()
		batasWaktu := time.Now().Add(1500 * time.Millisecond)
		for time.Now().Before(batasWaktu) {
			mu.Lock()
			ok := commit >= idx && len(logR) > idx && logR[idx].Term == t
			mu.Unlock()
			if ok {
				fmt.Fprintf(w, "commit indeks %d", idx)
				return
			}
			time.Sleep(5 * time.Millisecond)
		}
		http.Error(w, "belum ter-commit (tidak ada mayoritas)", http.StatusGatewayTimeout)
	})

	http.HandleFunc("/status", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		defer mu.Unlock()
		var data []string
		for _, e := range logR[1:] {
			data = append(data, e.Data)
		}
		json.NewEncoder(w).Encode(map[string]any{"node": aku, "term": term, "peran": peran, "leader": leader,
			"commit": commit, "log": data, "putus": putus})
	})
	http.HandleFunc("/riwayat", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		defer mu.Unlock()
		json.NewEncoder(w).Encode(riwayat)
	})
	http.HandleFunc("/putus", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		putus = r.URL.Query().Get("nyala") == "1"
		catat("partisi: putus=%v", putus)
		mu.Unlock()
	})

	log.Printf("node %s, peer %v", aku, peers)
	go detak()
	log.Fatal(http.ListenAndServe(":8080", nil))
}
