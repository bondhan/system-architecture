"""Pasang jeda RTT 150 ms antara edge dan origin (meniru origin di benua lain). Contoh: python jarak.py 150"""
import json
import sys
import urllib.request

API = "http://toxiproxy:8474/proxies/origin_jauh/toxics"
rtt = int(sys.argv[1]) if len(sys.argv) > 1 else 150
for arah in ("upstream", "downstream"):
    try:
        urllib.request.urlopen(urllib.request.Request(f"{API}/jeda_{arah}", method="DELETE"), timeout=5)
    except Exception:
        pass
    urllib.request.urlopen(urllib.request.Request(API, method="POST", headers={"Content-Type": "application/json"},
        data=json.dumps({"name": f"jeda_{arah}", "type": "latency", "stream": arah,
                         "attributes": {"latency": rtt // 2}}).encode()), timeout=5)
print(f"jeda RTT {rtt} ms antara edge dan origin")
