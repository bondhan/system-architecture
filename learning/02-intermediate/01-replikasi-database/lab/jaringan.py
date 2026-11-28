"""Putus atau sambung jalur replikasi (Toxiproxy di antara primary dan replika).

Contoh: python jaringan.py putus   |   python jaringan.py sambung
"""
import json
import sys
import urllib.request

aktif = sys.argv[1] == "sambung"
req = urllib.request.Request("http://toxiproxy:8474/proxies/replikasi", method="POST",
                             data=json.dumps({"enabled": aktif}).encode(), headers={"Content-Type": "application/json"})
urllib.request.urlopen(req, timeout=5).read()
print("jalur replikasi", "TERSAMBUNG" if aktif else "TERPUTUS")
