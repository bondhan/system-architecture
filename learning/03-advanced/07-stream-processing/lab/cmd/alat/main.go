// alat: pipeline stream kecil, Kafka → agregator Go.
//   alat kirim                 kirim 3.000 event penjualan (sebagian terlambat) ke topik "penjualan"
//   alat jendela               jendela 10 detik: waktu proses vs waktu event dengan watermark
//   alat agregasi <alo|eo> [N] total penjualan ke Postgres; N>0 = crash setelah N pesan
//   alat laporan               bandingkan total di Postgres dengan kebenaran
//   alat smoke                 uji asap
//
// Waktu di lab adalah "detik simulasi": setiap event membawa waktu_event (kapan transaksi
// terjadi) dan waktu_kirim (kapan masuk pipeline). 10% event tertunda 5–40 detik simulasi.
package main

import (
	"context"
	"encoding/json"
	"fmt"
	"math/rand"
	"os"
	"sort"
	"strconv"
	"sync"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/segmentio/kafka-go"
)

const (
	topik   = "penjualan"
	broker  = "kafka:9092"
	jumlahE = 3000
	lebar   = 10 // detik simulasi per jendela
)

var ctx = context.Background()

type Event struct {
	ID         int    `json:"id"`
	Toko       string `json:"toko"`
	Jumlah     int    `json:"jumlah"`
	WaktuEvent int    `json:"waktu_event"`
	WaktuKirim int    `json:"waktu_kirim"`
}

func gagal(s string) { fmt.Println("GAGAL:", s); os.Exit(1) }

// data yang sama setiap kali (seed tetap), agar kebenaran bisa dihitung ulang
func bangkitkan() []Event {
	r := rand.New(rand.NewSource(42))
	toko := []string{"jakarta", "bandung", "surabaya"}
	var es []Event
	for i := 0; i < jumlahE; i++ {
		we := i * 120 / jumlahE // 120 detik simulasi
		tunda := 0
		if r.Float64() < 0.10 {
			tunda = 5 + r.Intn(36)
		}
		es = append(es, Event{ID: i + 1, Toko: toko[r.Intn(3)], Jumlah: 1000 * (1 + r.Intn(100)), WaktuEvent: we, WaktuKirim: we + tunda})
	}
	sort.SliceStable(es, func(i, j int) bool { return es[i].WaktuKirim < es[j].WaktuKirim })
	return es
}

func buatTopik() {
	for i := 0; ; i++ {
		c, err := kafka.Dial("tcp", broker)
		if err == nil {
			err = c.CreateTopics(kafka.TopicConfig{Topic: topik, NumPartitions: 3, ReplicationFactor: 1})
			c.Close()
			if err == nil || err == kafka.TopicAlreadyExists {
				return
			}
		}
		if i > 60 {
			gagal("tidak bisa membuat topik: " + fmt.Sprint(err))
		}
		time.Sleep(time.Second)
	}
}

func kirim() {
	buatTopik()
	w := &kafka.Writer{Addr: kafka.TCP(broker), Topic: topik, Balancer: &kafka.Hash{}, BatchSize: 200, RequiredAcks: kafka.RequireAll}
	defer w.Close()
	es := bangkitkan()
	var msgs []kafka.Message
	for _, e := range es {
		b, _ := json.Marshal(e)
		msgs = append(msgs, kafka.Message{Key: []byte(e.Toko), Value: b})
	}
	for i := 0; i < len(msgs); i += 500 {
		j := min(i+500, len(msgs))
		if err := w.WriteMessages(ctx, msgs[i:j]...); err != nil {
			gagal(err.Error())
		}
	}
	terlambat := 0
	for _, e := range es {
		if e.WaktuKirim > e.WaktuEvent {
			terlambat++
		}
	}
	fmt.Printf("terkirim %d event ke %s (3 partisi, kunci = toko); %d (%.0f%%) terlambat 5–40 detik\n",
		len(es), topik, terlambat, float64(terlambat)*100/float64(len(es)))
}

// baca seluruh topik sekali (tanpa consumer group), dalam urutan kedatangan antar-partisi
func bacaSemua() []Event {
	var mu sync.Mutex
	var es []Event
	var wg sync.WaitGroup
	for p := 0; p < 3; p++ {
		wg.Add(1)
		go func(p int) {
			defer wg.Done()
			r := kafka.NewReader(kafka.ReaderConfig{Brokers: []string{broker}, Topic: topik, Partition: p, MaxWait: 200 * time.Millisecond})
			defer r.Close()
			for {
				c, cancel := context.WithTimeout(ctx, 2*time.Second)
				m, err := r.ReadMessage(c)
				cancel()
				if err != nil {
					return
				}
				var e Event
				json.Unmarshal(m.Value, &e)
				mu.Lock()
				es = append(es, e)
				mu.Unlock()
			}
		}(p)
	}
	wg.Wait()
	// urutkan menurut waktu masuk pipeline; antar-partisi urutannya tidak dijamin (seri diacak)
	r := rand.New(rand.NewSource(7))
	r.Shuffle(len(es), func(i, j int) { es[i], es[j] = es[j], es[i] })
	sort.SliceStable(es, func(i, j int) bool { return es[i].WaktuKirim < es[j].WaktuKirim })
	return es
}

func jendela() {
	es := bacaSemua()
	if len(es) == 0 {
		gagal("topik kosong; jalankan 'alat kirim' dulu")
	}
	benar := map[int]int{}
	for _, e := range es {
		benar[e.WaktuEvent/lebar] += e.Jumlah
	}
	nJendela := 120 / lebar

	selisih := func(hasil map[int]int) (int, int) {
		salah, total := 0, 0
		for w := 0; w < nJendela; w++ {
			d := hasil[w] - benar[w]
			if d < 0 {
				d = -d
			}
			salah += d
			total += benar[w]
		}
		return salah, total
	}

	// 1) waktu proses: event masuk jendela menurut kapan ia tiba
	proses := map[int]int{}
	pindah := 0
	for _, e := range es {
		proses[e.WaktuKirim/lebar] += e.Jumlah
		if e.WaktuKirim/lebar != e.WaktuEvent/lebar {
			pindah++
		}
	}
	s, t := selisih(proses)
	fmt.Printf("jendela %d detik, %d event, total Rp%d\n", lebar, len(es), t)
	fmt.Printf("  %-36s %5.1f%% selisih per jendela, %3d event di jendela yang salah, hasil tersedia +0 s\n", "waktu proses", float64(s)*100/float64(t), pindah)

	// 2) waktu event + watermark: jendela [a, a+10) ditutup saat watermark >= a+10
	for _, telat := range []int{0, 5, 15, 30, 45} {
		hasil := map[int]int{}
		tutup := map[int]bool{}
		dibuang := 0
		watermark := -1 << 30
		for _, e := range es {
			if wm := e.WaktuEvent - telat; wm > watermark { // watermark = waktu event terbesar yang sudah terlihat - toleransi
				watermark = wm
			}
			for w := 0; w < nJendela; w++ {
				if !tutup[w] && watermark >= (w+1)*lebar {
					tutup[w] = true
				}
			}
			w := e.WaktuEvent / lebar
			if tutup[w] {
				dibuang++
				continue
			}
			hasil[w] += e.Jumlah
		}
		s, t := selisih(hasil)
		fmt.Printf("  %-36s %5.1f%% selisih per jendela, %3d event dibuang, hasil tersedia +%d s\n",
			fmt.Sprintf("waktu event, toleransi %d s", telat), float64(s)*100/float64(t), dibuang, telat)
	}
}

func sambungDB() *pgx.Conn {
	for i := 0; i < 50; i++ {
		c, err := pgx.Connect(ctx, os.Getenv("DSN"))
		if err == nil {
			return c
		}
		time.Sleep(200 * time.Millisecond)
	}
	gagal("Postgres tidak bisa dihubungi")
	return nil
}

func siapkanDB(db *pgx.Conn) {
	db.Exec(ctx, `CREATE TABLE IF NOT EXISTS total (mode text, toko text, jumlah bigint, pesan bigint, PRIMARY KEY (mode, toko))`)
	db.Exec(ctx, `CREATE TABLE IF NOT EXISTS offset_partisi (partisi int PRIMARY KEY, berikut bigint)`)
}

// at-least-once: proses dulu, commit offset Kafka setiap 100 pesan (terpisah dari database)
func agregasiALO(batasCrash int) {
	db := sambungDB()
	defer db.Close(ctx)
	siapkanDB(db)
	r := kafka.NewReader(kafka.ReaderConfig{Brokers: []string{broker}, Topic: topik, GroupID: "agregator-alo", MaxWait: 200 * time.Millisecond})
	defer r.Close()
	n := 0
	var tertunda []kafka.Message
	tunggu := 30 * time.Second // pesan pertama: beri waktu bergabung ke consumer group
	for {
		c, cancel := context.WithTimeout(ctx, tunggu)
		m, err := r.FetchMessage(c)
		tunggu = 4 * time.Second
		cancel()
		if err != nil {
			break
		}
		var e Event
		json.Unmarshal(m.Value, &e)
		db.Exec(ctx, `INSERT INTO total VALUES ('alo',$1,$2,1) ON CONFLICT (mode,toko) DO UPDATE SET jumlah = total.jumlah + $2, pesan = total.pesan + 1`, e.Toko, e.Jumlah)
		n++
		tertunda = append(tertunda, m)
		if batasCrash > 0 && n == batasCrash {
			fmt.Printf("CRASH setelah memproses %d pesan (%d belum di-commit ke Kafka)\n", n, len(tertunda))
			os.Exit(1)
		}
		if len(tertunda) == 100 {
			r.CommitMessages(ctx, tertunda...)
			tertunda = nil
		}
	}
	if len(tertunda) > 0 {
		r.CommitMessages(ctx, tertunda...)
	}
	fmt.Printf("at-least-once: memproses %d pesan pada jalan ini\n", n)
}

// exactly-once efektif: total dan offset berikutnya disimpan dalam SATU transaksi Postgres
func agregasiEO(batasCrash int) {
	db := sambungDB()
	defer db.Close(ctx)
	siapkanDB(db)
	var mu sync.Mutex
	n := 0
	var wg sync.WaitGroup
	for p := 0; p < 3; p++ {
		wg.Add(1)
		go func(p int) {
			defer wg.Done()
			c := sambungDB()
			defer c.Close(ctx)
			var mulai int64
			c.QueryRow(ctx, `SELECT coalesce((SELECT berikut FROM offset_partisi WHERE partisi=$1), 0)`, p).Scan(&mulai)
			r := kafka.NewReader(kafka.ReaderConfig{Brokers: []string{broker}, Topic: topik, Partition: p, MaxWait: 200 * time.Millisecond})
			defer r.Close()
			r.SetOffset(mulai)
			for {
				cc, cancel := context.WithTimeout(ctx, 4*time.Second)
				m, err := r.ReadMessage(cc)
				cancel()
				if err != nil {
					return
				}
				var e Event
				json.Unmarshal(m.Value, &e)
				tx, _ := c.Begin(ctx)
				tx.Exec(ctx, `INSERT INTO total VALUES ('eo',$1,$2,1) ON CONFLICT (mode,toko) DO UPDATE SET jumlah = total.jumlah + $2, pesan = total.pesan + 1`, e.Toko, e.Jumlah)
				tx.Exec(ctx, `INSERT INTO offset_partisi VALUES ($1,$2) ON CONFLICT (partisi) DO UPDATE SET berikut = $2`, p, m.Offset+1)
				mu.Lock()
				n++
				crash := batasCrash > 0 && n == batasCrash
				mu.Unlock()
				if crash {
					fmt.Printf("CRASH setelah memproses %d pesan (transaksi terakhir belum di-commit)\n", n)
					os.Exit(1)
				}
				if err := tx.Commit(ctx); err != nil {
					gagal(err.Error())
				}
			}
		}(p)
	}
	wg.Wait()
	fmt.Printf("exactly-once efektif: memproses %d pesan pada jalan ini\n", n)
}

func laporan() bool {
	db := sambungDB()
	defer db.Close(ctx)
	siapkanDB(db)
	benar, n := 0, 0
	for _, e := range bangkitkan() {
		benar += e.Jumlah
		n++
	}
	fmt.Printf("kebenaran: %d pesan, total Rp%d\n", n, benar)
	ok := true
	for _, mode := range []string{"alo", "eo"} {
		var j, p int64
		db.QueryRow(ctx, `SELECT coalesce(sum(jumlah),0), coalesce(sum(pesan),0) FROM total WHERE mode=$1`, mode).Scan(&j, &p)
		if p == 0 {
			continue
		}
		fmt.Printf("  %-3s: %d pesan dihitung, total Rp%d, selisih Rp%d (%d pesan dihitung dua kali)\n", mode, p, j, j-int64(benar), p-int64(n))
		ok = ok && j == int64(benar)
	}
	return ok
}

func main() {
	if len(os.Args) < 2 {
		gagal("pakai: alat kirim|jendela|agregasi <alo|eo> [N]|laporan|smoke")
	}
	switch os.Args[1] {
	case "kirim":
		kirim()
	case "jendela":
		jendela()
	case "agregasi":
		if len(os.Args) < 3 {
			gagal("pakai: alat agregasi alo|eo [crash_setelah]")
		}
		n := 0
		if len(os.Args) > 3 {
			n, _ = strconv.Atoi(os.Args[3])
		}
		if os.Args[2] == "alo" {
			agregasiALO(n)
		} else {
			agregasiEO(n)
		}
	case "laporan":
		laporan()
	case "smoke":
		kirim()
		agregasiEO(0)
		if !laporan() {
			gagal("total tidak sama dengan kebenaran")
		}
		fmt.Println("smoke test LULUS")
	default:
		gagal("perintah tidak dikenal")
	}
}
