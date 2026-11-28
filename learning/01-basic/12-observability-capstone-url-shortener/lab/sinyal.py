"""Tampilkan empat golden signals dari Prometheus (tanpa membuka Grafana).

Contoh: python sinyal.py
"""
import json
import urllib.parse
import urllib.request

KUERI = {
    "traffic (rps)": 'sum(rate(http_requests_total{endpoint="alihkan"}[30s]))',
    "errors (% non-2xx/3xx)": '100 * (sum(rate(http_requests_total{endpoint="alihkan",status!~"2..|3.."}[30s])) or vector(0))'
                              ' / clamp_min(sum(rate(http_requests_total{endpoint="alihkan"}[30s])), 1e-9)',
    "latency p95 (ms)": '1000 * histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{endpoint="alihkan"}[30s])))',
    "saturation (request bersamaan)": "sum(http_in_flight_requests)",
    "cache hit ratio (%)": '100 * sum(rate(cache_lookups_total{hasil="hit"}[30s])) / clamp_min(sum(rate(cache_lookups_total[30s])), 1e-9)',
    "instance hidup (target up)": 'sum(up{job="pendek"})',
}
for nama, q in KUERI.items():
    url = "http://prometheus:9090/api/v1/query?" + urllib.parse.urlencode({"query": q})
    with urllib.request.urlopen(url, timeout=5) as r:
        hasil = json.loads(r.read())["data"]["result"]
    nilai = float(hasil[0]["value"][1]) if hasil else float("nan")
    print(f"{nama:32s} {nilai:10.1f}")
