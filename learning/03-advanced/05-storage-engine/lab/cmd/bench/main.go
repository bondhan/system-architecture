// bench: membandingkan B+Tree (bbolt) dan LSM-Tree (Pebble) pada beban yang sama.
//   bench <engine> [jumlah]   engine: bbolt | pebble | pebble-kompaksi
// Mengukur: kecepatan tulis acak, tulis berurutan, baca acak, scan rentang,
// byte yang ditulis proses ke file (wchar) dibanding data logis, dan ukuran di disk.
package main

import (
	"bufio"
	"crypto/rand"
	"encoding/binary"
	"fmt"
	mrand "math/rand"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"

	"github.com/cockroachdb/pebble"
	bolt "go.etcd.io/bbolt"
)

const (
	ukuranNilai = 100
	perBatch    = 1000
)

func wchar() int64 {
	f, _ := os.Open("/proc/self/io")
	defer f.Close()
	s := bufio.NewScanner(f)
	for s.Scan() {
		if strings.HasPrefix(s.Text(), "wchar:") {
			n, _ := strconv.ParseInt(strings.TrimSpace(strings.TrimPrefix(s.Text(), "wchar:")), 10, 64)
			return n
		}
	}
	return 0
}

func ukuranDir(dir string) int64 {
	var t int64
	filepath.Walk(dir, func(_ string, i os.FileInfo, _ error) error {
		if i != nil && !i.IsDir() {
			t += i.Size()
		}
		return nil
	})
	return t
}

func kunci(i uint64) []byte {
	k := make([]byte, 16)
	binary.BigEndian.PutUint64(k[:8], i)
	return k
}

type engine interface {
	tulisBatch(ks, vs [][]byte)
	baca(k []byte) bool
	scan(dari []byte, n int) int
	tutup()
}

// ---- bbolt (B+Tree, satu file, copy-on-write) ----
type eBolt struct{ db *bolt.DB }

func (e eBolt) tulisBatch(ks, vs [][]byte) {
	e.db.Update(func(tx *bolt.Tx) error {
		b, _ := tx.CreateBucketIfNotExists([]byte("d"))
		for i := range ks {
			b.Put(ks[i], vs[i])
		}
		return nil
	})
}
func (e eBolt) baca(k []byte) bool {
	ada := false
	e.db.View(func(tx *bolt.Tx) error { ada = tx.Bucket([]byte("d")).Get(k) != nil; return nil })
	return ada
}
func (e eBolt) scan(dari []byte, n int) int {
	c := 0
	e.db.View(func(tx *bolt.Tx) error {
		cur := tx.Bucket([]byte("d")).Cursor()
		for k, _ := cur.Seek(dari); k != nil && c < n; k, _ = cur.Next() {
			c++
		}
		return nil
	})
	return c
}
func (e eBolt) tutup() { e.db.Close() }

// ---- Pebble (LSM-Tree, WAL + memtable + SSTable bertingkat) ----
type ePebble struct{ db *pebble.DB }

func (e ePebble) tulisBatch(ks, vs [][]byte) {
	b := e.db.NewBatch()
	for i := range ks {
		b.Set(ks[i], vs[i], nil)
	}
	b.Commit(pebble.Sync)
}
func (e ePebble) baca(k []byte) bool {
	_, c, err := e.db.Get(k)
	if err != nil {
		return false
	}
	c.Close()
	return true
}
func (e ePebble) scan(dari []byte, n int) int {
	it, _ := e.db.NewIter(&pebble.IterOptions{LowerBound: dari})
	defer it.Close()
	c := 0
	for it.First(); it.Valid() && c < n; it.Next() {
		c++
	}
	return c
}
func (e ePebble) tutup() { e.db.Close() }

func main() {
	nama := os.Args[1]
	jumlah := 200000
	if len(os.Args) > 2 {
		jumlah, _ = strconv.Atoi(os.Args[2])
	}
	dir := "/data/" + nama
	os.RemoveAll(dir)
	os.MkdirAll(dir, 0o755)

	var e engine
	var pdb *pebble.DB
	switch nama {
	case "bbolt":
		db, err := bolt.Open(dir+"/data.db", 0o600, nil)
		if err != nil {
			panic(err)
		}
		e = eBolt{db}
	case "pebble", "pebble-kompaksi":
		db, err := pebble.Open(dir, &pebble.Options{})
		if err != nil {
			panic(err)
		}
		pdb = db
		e = ePebble{db}
	default:
		fmt.Println("engine tidak dikenal")
		os.Exit(1)
	}

	sumber := make([]byte, ukuranNilai*4096) // nilai acak (tidak bisa dikompresi), berbeda per kunci
	rand.Read(sumber)
	nilaiKe := func(j int) []byte { o := (j * 7919 % 4000) * ukuranNilai; return sumber[o : o+ukuranNilai] }
	urutan := mrand.New(mrand.NewSource(1)).Perm(jumlah)
	logis := int64(jumlah * (16 + ukuranNilai))

	ukur := func(label string, urut func(i int) uint64) float64 {
		w0, t0 := wchar(), time.Now()
		for i := 0; i < jumlah; i += perBatch {
			var ks, vs [][]byte
			for j := i; j < i+perBatch && j < jumlah; j++ {
				ks = append(ks, kunci(urut(j)))
				vs = append(vs, nilaiKe(j))
			}
			e.tulisBatch(ks, vs)
		}
		d := time.Since(t0)
		if pdb != nil {
			pdb.Flush() // pastikan memtable ditulis ke SSTable agar byte terhitung adil
		}
		w := wchar() - w0
		fmt.Printf("  %-26s %8.0f kunci/detik, ditulis ke file %6.1f MB (%.1f× data logis)\n",
			label, float64(jumlah)/d.Seconds(), float64(w)/1e6, float64(w)/float64(logis))
		return float64(w) / float64(logis)
	}

	fmt.Printf("engine %s, %d kunci × %d byte (data logis %.1f MB), batch %d, fsync tiap batch\n",
		nama, jumlah, 16+ukuranNilai, float64(logis)/1e6, perBatch)
	ukur("tulis acak (kunci baru)", func(i int) uint64 { return uint64(urutan[i]) })
	ukur("timpa acak (kunci lama)", func(i int) uint64 { return uint64(urutan[(i*7)%jumlah]) })
	ukur("tulis berurutan (baru)", func(i int) uint64 { return uint64(jumlah + i) })

	if nama == "pebble-kompaksi" {
		t0 := time.Now()
		pdb.Compact([]byte{0}, []byte{0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff}, false)
		fmt.Printf("  kompaksi penuh: %d ms\n", time.Since(t0).Milliseconds())
	}
	if pdb != nil {
		m := pdb.Metrics()
		fmt.Printf("  struktur LSM: %d SSTable di L0..L6 (", m.Total().NumFiles)
		for l := 0; l < 7; l++ {
			fmt.Printf("L%d=%d ", l, m.Levels[l].NumFiles)
		}
		fmt.Printf(") berukuran %.1f MB\n", float64(m.Total().Size)/1e6)
	}

	acak := mrand.New(mrand.NewSource(2))
	t0 := time.Now()
	ketemu := 0
	n := 50000
	for i := 0; i < n; i++ {
		if e.baca(kunci(uint64(acak.Intn(jumlah * 2)))) {
			ketemu++
		}
	}
	fmt.Printf("  %-26s %8.0f baca/detik (%d ditemukan)\n", "baca acak", float64(n)/time.Since(t0).Seconds(), ketemu)
	t0 = time.Now()
	total := 0
	for i := 0; i < 200; i++ {
		total += e.scan(kunci(uint64(acak.Intn(jumlah))), 1000)
	}
	fmt.Printf("  %-26s %8.0f baris/detik\n", "scan rentang (1000 baris)", float64(total)/time.Since(t0).Seconds())
	e.tutup()
	fmt.Printf("  ukuran di disk: %.1f MB untuk %.1f MB data hidup (%d kunci)\n", float64(ukuranDir(dir))/1e6, float64(2*jumlah*(16+ukuranNilai))/1e6, 2*jumlah)
}
