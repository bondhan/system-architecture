// minilsm: LSM-Tree mini untuk belajar (Jalur Dalam). Hanya pustaka standar.
// WAL → memtable → flush ke SSTable terurut → baca dari yang terbaru → kompaksi.
// Setiap SSTable punya bloom filter agar kunci yang tidak ada bisa dilewati tanpa membaca file.
package main

import (
	"bufio"
	"fmt"
	"hash/fnv"
	"math/rand"
	"os"
	"path/filepath"
	"sort"
	"strings"
)

const hapus = "\x00HAPUS" // tombstone

type sstable struct {
	path     string
	min, max string
	bloom    []uint64
}

type LSM struct {
	dir        string
	mem        map[string]string
	batasMem   int
	wal        *os.File
	ssts       []*sstable // lama → baru
	nomor      int
	pakaiBloom bool
	byteTulis  int64 // total byte yang ditulis ke disk (WAL + SSTable + kompaksi)
	fileDibaca int   // jumlah SSTable yang benar-benar dibaca saat Get
}

const bitBloom = 10 * 1024 // ±10 bit per kunci untuk SSTable berisi 1.000 kunci (umum di LSM nyata)

func hash(k string, i int) uint32 {
	h := fnv.New32a()
	h.Write([]byte{byte(i)})
	h.Write([]byte(k))
	return h.Sum32() % bitBloom
}

func buka(dir string, batas int) *LSM {
	os.MkdirAll(dir, 0o755)
	l := &LSM{dir: dir, mem: map[string]string{}, batasMem: batas, pakaiBloom: true}
	// pemulihan: putar ulang WAL ke memtable
	if f, err := os.Open(filepath.Join(dir, "wal.log")); err == nil {
		s := bufio.NewScanner(f)
		for s.Scan() {
			kv := strings.SplitN(s.Text(), "\t", 2)
			if len(kv) == 2 {
				l.mem[kv[0]] = kv[1]
			}
		}
		f.Close()
	}
	l.wal, _ = os.OpenFile(filepath.Join(dir, "wal.log"), os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0o644)
	return l
}

func (l *LSM) Put(k, v string) {
	baris := k + "\t" + v + "\n"
	l.wal.WriteString(baris) // 1) tulis ke log dulu (bertahan saat crash)
	l.byteTulis += int64(len(baris))
	l.mem[k] = v // 2) lalu ke memtable di memori
	if len(l.mem) >= l.batasMem {
		l.flush()
	}
}

func (l *LSM) Delete(k string) { l.Put(k, hapus) }

func (l *LSM) tulisSST(data map[string]string, buangTombstone bool) *sstable {
	keys := make([]string, 0, len(data))
	for k, v := range data {
		if buangTombstone && v == hapus {
			continue
		}
		keys = append(keys, k)
	}
	sort.Strings(keys)
	l.nomor++
	t := &sstable{path: filepath.Join(l.dir, fmt.Sprintf("sst-%04d.txt", l.nomor)), bloom: make([]uint64, bitBloom/64+1)}
	f, _ := os.Create(t.path)
	w := bufio.NewWriter(f)
	for _, k := range keys {
		n, _ := w.WriteString(k + "\t" + data[k] + "\n")
		l.byteTulis += int64(n)
		for i := 0; i < 3; i++ {
			b := hash(k, i)
			t.bloom[b/64] |= 1 << (b % 64)
		}
	}
	w.Flush()
	f.Sync()
	f.Close()
	if len(keys) > 0 {
		t.min, t.max = keys[0], keys[len(keys)-1]
	}
	return t
}

func (l *LSM) flush() {
	if len(l.mem) == 0 {
		return
	}
	l.ssts = append(l.ssts, l.tulisSST(l.mem, false))
	l.mem = map[string]string{}
	l.wal.Close()
	os.Truncate(filepath.Join(l.dir, "wal.log"), 0) // data sudah aman di SSTable
	l.wal, _ = os.OpenFile(filepath.Join(l.dir, "wal.log"), os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0o644)
}

func (t *sstable) mungkinAda(k string) bool {
	for i := 0; i < 3; i++ {
		b := hash(k, i)
		if t.bloom[b/64]&(1<<(b%64)) == 0 {
			return false
		}
	}
	return true
}

func (l *LSM) Get(k string) (string, bool) {
	if v, ok := l.mem[k]; ok {
		return v, v != hapus
	}
	for i := len(l.ssts) - 1; i >= 0; i-- { // terbaru dulu
		t := l.ssts[i]
		if k < t.min || k > t.max {
			continue
		}
		if l.pakaiBloom && !t.mungkinAda(k) {
			continue
		}
		l.fileDibaca++
		f, _ := os.Open(t.path)
		s := bufio.NewScanner(f)
		for s.Scan() { // (SSTable nyata memakai index blok; di sini dibaca berurutan)
			kv := strings.SplitN(s.Text(), "\t", 2)
			if kv[0] == k {
				f.Close()
				return kv[1], kv[1] != hapus
			}
			if kv[0] > k {
				break
			}
		}
		f.Close()
	}
	return "", false
}

// kompaksi: gabungkan semua SSTable, simpan versi terbaru, buang tombstone
func (l *LSM) Compact() {
	gabung := map[string]string{}
	for _, t := range l.ssts { // lama → baru: yang baru menimpa
		f, _ := os.Open(t.path)
		s := bufio.NewScanner(f)
		for s.Scan() {
			kv := strings.SplitN(s.Text(), "\t", 2)
			gabung[kv[0]] = kv[1]
		}
		f.Close()
	}
	baru := l.tulisSST(gabung, true)
	for _, t := range l.ssts {
		os.Remove(t.path)
	}
	l.ssts = []*sstable{baru}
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

func k(i int) string { return fmt.Sprintf("produk:%06d", i) }

func ukurBaca(l *LSM, label string, kunciAda bool) {
	l.fileDibaca = 0
	r := rand.New(rand.NewSource(3))
	n := 2000
	for i := 0; i < n; i++ {
		if kunciAda {
			l.Get(k(r.Intn(20000)))
		} else {
			l.Get(fmt.Sprintf("produk:%06dx", r.Intn(20000))) // tidak ada, tetapi di dalam rentang
		}
	}
	fmt.Printf("  %-46s %.2f SSTable dibaca per Get\n", label, float64(l.fileDibaca)/float64(n))
}

func main() {
	dir := "/data/minilsm"
	os.RemoveAll(dir)
	l := buka(dir, 1000)
	logis := int64(0)
	nilai := strings.Repeat("x", 100)
	// 20.000 produk, lalu 20.000 pembaruan acak, lalu 5.000 penghapusan
	r := rand.New(rand.NewSource(1))
	for i := 0; i < 20000; i++ {
		l.Put(k(i), nilai)
		logis += int64(len(k(i)) + len(nilai))
	}
	for i := 0; i < 20000; i++ {
		x := k(r.Intn(20000))
		l.Put(x, nilai)
		logis += int64(len(x) + len(nilai))
	}
	for i := 0; i < 5000; i++ {
		x := k(r.Intn(20000))
		l.Delete(x)
		logis += int64(len(x))
	}
	l.flush()
	fmt.Printf("setelah 45.000 operasi (%.1f MB logis): %d SSTable, %.1f MB di disk\n",
		float64(logis)/1e6, len(l.ssts), float64(ukuranDir(dir))/1e6)
	ukurBaca(l, "baca kunci yang ada", true)
	ukurBaca(l, "baca kunci yang tidak ada, dengan bloom filter", false)
	l.pakaiBloom = false
	ukurBaca(l, "baca kunci yang tidak ada, TANPA bloom filter", false)
	l.pakaiBloom = true

	sebelum := l.byteTulis
	l.Compact()
	fmt.Printf("kompaksi: menulis %.1f MB, sekarang %d SSTable, %.1f MB di disk\n",
		float64(l.byteTulis-sebelum)/1e6, len(l.ssts), float64(ukuranDir(dir))/1e6)
	ukurBaca(l, "baca kunci yang ada setelah kompaksi", true)
	fmt.Printf("write amplification total (WAL + flush + kompaksi): %.1f MB ditulis untuk %.1f MB logis = %.1f×\n",
		float64(l.byteTulis)/1e6, float64(logis)/1e6, float64(l.byteTulis)/float64(logis))

	// crash: tulis 300 kunci tanpa flush, buang memtable, buka ulang
	for i := 0; i < 300; i++ {
		l.Put(fmt.Sprintf("baru:%04d", i), "v")
	}
	l.wal.Sync()
	l2 := buka(dir, 1000) // memtable lama "hilang" bersama proses
	l2.ssts = l.ssts
	pulih := 0
	for i := 0; i < 300; i++ {
		if _, ok := l2.Get(fmt.Sprintf("baru:%04d", i)); ok {
			pulih++
		}
	}
	fmt.Printf("crash sebelum flush: %d dari 300 kunci pulih dari WAL\n", pulih)
	if pulih == 300 && len(l.ssts) == 1 {
		fmt.Println("smoke test LULUS")
	}
}
