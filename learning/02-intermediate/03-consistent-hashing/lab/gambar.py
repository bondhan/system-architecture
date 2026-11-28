"""Gambar cincin dan sebaran kunci ke berkas SVG (hasil/cincin-<vnode>.svg).

Contoh: python gambar.py --vnode 3   lalu buka lab/hasil/cincin-3.svg di browser
"""
import argparse
import collections
import math

from cincin import Cincin, h

WARNA = {"redis1": "#2a78d6", "redis2": "#e0832b", "redis3": "#2e9e5b", "redis4": "#8a5cd0"}

ap = argparse.ArgumentParser()
ap.add_argument("--vnode", type=int, default=3)
ap.add_argument("--node", type=int, default=3)
a = ap.parse_args()
node = list(WARNA)[: a.node]
c = Cincin(node, a.vnode)
hitung = collections.Counter(c.node_untuk(f"produk:{i}") for i in range(20_000))
R, CX, CY = 150, 200, 190
el = [f'<circle cx="{CX}" cy="{CY}" r="{R}" fill="none" stroke="#999" stroke-width="2"/>']
for i in range(300):  # titik kecil: contoh kunci, berwarna sesuai node pemiliknya
    k = f"produk:{i}"
    t = 2 * math.pi * h(k) / 2 ** 32
    el.append(f'<circle cx="{CX + (R - 12) * math.sin(t):.1f}" cy="{CY - (R - 12) * math.cos(t):.1f}" r="2.5" '
              f'fill="{WARNA[c.node_untuk(k)]}" opacity="0.6"/>')
for p in c.posisi:  # titik besar: posisi virtual node
    t = 2 * math.pi * p / 2 ** 32
    el.append(f'<circle cx="{CX + R * math.sin(t):.1f}" cy="{CY - R * math.cos(t):.1f}" r="7" fill="{WARNA[c.pemilik[p]]}" '
              f'stroke="white" stroke-width="1.5"/>')
for j, n in enumerate(node):
    lebar = 220 * hitung[n] / 20_000
    y = 30 + j * 32
    el.append(f'<text x="400" y="{y + 14}" font-size="13" font-family="sans-serif">{n}</text>'
              f'<rect x="460" y="{y}" width="{lebar:.0f}" height="20" fill="{WARNA[n]}"/>'
              f'<text x="{466 + lebar:.0f}" y="{y + 14}" font-size="12" font-family="sans-serif">{100 * hitung[n] / 20_000:.1f}%</text>')
judul = f"{a.node} node × {a.vnode} virtual node: titik besar = posisi node, titik kecil = kunci"
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="760" height="380" style="background:white">'
       f'<text x="20" y="372" font-size="13" font-family="sans-serif">{judul}</text>{"".join(el)}</svg>')
open(f"/hasil/cincin-{a.vnode}.svg", "w").write(svg)
print(f"ditulis: lab/hasil/cincin-{a.vnode}.svg  sebaran: " + ", ".join(f"{n} {100 * hitung[n] / 20000:.1f}%" for n in node))
