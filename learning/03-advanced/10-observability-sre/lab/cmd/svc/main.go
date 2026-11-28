// svc: tiga service kecil dengan OpenTelemetry tracing (dikirim ke Jaeger lewat OTLP/HTTP).
//   gateway  /produk  → katalog /info → stok /cek
//   stok     /chaos?lambat_p=0.1&lambat_ms=300&galat_p=0.05   menyuntikkan gangguan saat berjalan
package main

import (
	"context"
	"fmt"
	"io"
	"log"
	"math"
	"math/rand"
	"net/http"
	"os"
	"strconv"
	"sync"
	"time"

	"go.opentelemetry.io/contrib/instrumentation/net/http/otelhttp"
	"go.opentelemetry.io/otel"
	"go.opentelemetry.io/otel/attribute"
	"go.opentelemetry.io/otel/codes"
	"go.opentelemetry.io/otel/exporters/otlp/otlptrace/otlptracehttp"
	"go.opentelemetry.io/otel/propagation"
	"go.opentelemetry.io/otel/sdk/resource"
	sdktrace "go.opentelemetry.io/otel/sdk/trace"
	semconv "go.opentelemetry.io/otel/semconv/v1.26.0"
)

var (
	peran  = os.Getenv("PERAN")
	tracer = otel.Tracer("lab-a10")
	klien  = &http.Client{Timeout: 2 * time.Second, Transport: otelhttp.NewTransport(http.DefaultTransport)}

	muChaos  sync.Mutex
	lambatP  float64
	lambatMs int
	galatP   float64
)

func pasangTracing(ctx context.Context) func() {
	exp, err := otlptracehttp.New(ctx, otlptracehttp.WithEndpoint("jaeger:4318"), otlptracehttp.WithInsecure())
	if err != nil {
		log.Fatal(err)
	}
	tp := sdktrace.NewTracerProvider(
		sdktrace.WithBatcher(exp),
		sdktrace.WithResource(resource.NewWithAttributes(semconv.SchemaURL, semconv.ServiceName(peran))),
	)
	otel.SetTracerProvider(tp)
	otel.SetTextMapPropagator(propagation.TraceContext{}) // header traceparent (W3C)
	return func() { tp.Shutdown(context.Background()) }
}

func kerja(ctx context.Context, nama string, d time.Duration) {
	_, span := tracer.Start(ctx, nama)
	time.Sleep(d)
	span.End()
}

func panggil(ctx context.Context, url string) error {
	req, _ := http.NewRequestWithContext(ctx, "GET", url, nil)
	r, err := klien.Do(req)
	if err != nil {
		return err
	}
	io.Copy(io.Discard, r.Body)
	r.Body.Close()
	if r.StatusCode != 200 {
		return fmt.Errorf("%s: status %d", url, r.StatusCode)
	}
	return nil
}

func main() {
	tutup := pasangTracing(context.Background())
	defer tutup()
	mux := http.NewServeMux()
	switch peran {
	case "gateway":
		mux.HandleFunc("/produk", func(w http.ResponseWriter, r *http.Request) {
			ctx := r.Context()
			kerja(ctx, "auth-sesi", time.Millisecond)
			if err := panggil(ctx, "http://katalog:8080/info"); err != nil {
				http.Error(w, err.Error(), 502)
				return
			}
			fmt.Fprint(w, "ok")
		})
	case "katalog":
		mux.HandleFunc("/info", func(w http.ResponseWriter, r *http.Request) {
			ctx := r.Context()
			kerja(ctx, "baca-cache-produk", time.Duration(2+rand.Intn(3))*time.Millisecond)
			if err := panggil(ctx, "http://stok:8080/cek"); err != nil {
				http.Error(w, err.Error(), 502)
				return
			}
			kerja(ctx, "susun-respons", time.Millisecond)
			fmt.Fprint(w, "ok")
		})
	case "stok":
		mux.HandleFunc("/cek", func(w http.ResponseWriter, r *http.Request) {
			ctx, span := tracer.Start(r.Context(), "kueri-stok")
			defer span.End()
			muChaos.Lock()
			lp, lm, gp := lambatP, lambatMs, galatP
			muChaos.Unlock()
			d := 2 * time.Millisecond
			if rand.Float64() < lp {
				d = time.Duration(lm) * time.Millisecond
				span.SetAttributes(attribute.Bool("chaos.lambat", true))
			}
			kerja(ctx, "kunci-baris-stok", d)
			if rand.Float64() < gp {
				span.SetStatus(codes.Error, "chaos: galat buatan")
				http.Error(w, "galat buatan", 500)
				return
			}
			fmt.Fprint(w, "ok")
		})
		mux.HandleFunc("/chaos", func(w http.ResponseWriter, r *http.Request) {
			q := r.URL.Query()
			f := func(k string) float64 { v, _ := strconv.ParseFloat(q.Get(k), 64); return math.Max(0, v) }
			muChaos.Lock()
			lambatP, lambatMs, galatP = f("lambat_p"), int(f("lambat_ms")), f("galat_p")
			muChaos.Unlock()
			fmt.Fprintf(w, "chaos: lambat_p=%.2f lambat_ms=%d galat_p=%.2f", lambatP, lambatMs, galatP)
		})
	}
	mux.HandleFunc("/ping", func(w http.ResponseWriter, r *http.Request) { fmt.Fprint(w, "pong") })
	log.Printf("%s siap", peran)
	log.Fatal(http.ListenAndServe(":8080", otelhttp.NewHandler(mux, peran,
		otelhttp.WithFilter(func(r *http.Request) bool { return r.URL.Path != "/ping" && r.URL.Path != "/chaos" }))))
}
