"""Inverted index buatan tangan untuk 6 dokumen: inti dari semua mesin pencari.

Contoh: python indeks_mini.py
"""
import collections
import math

dok = {1: "sepatu lari hitam ringan", 2: "sepatu kulit hitam kantor", 3: "kaos lari putih",
       4: "sandal hitam santai", 5: "sepatu lari biru", 6: "tas kulit coklat kantor"}
indeks = collections.defaultdict(set)
for i, teks in dok.items():
    for kata in teks.split():
        indeks[kata].add(i)
print("inverted index (kata → dokumen):")
for kata in sorted(indeks):
    print(f"  {kata:8s} → {sorted(indeks[kata])}")
q = ["sepatu", "hitam"]
cocok = set.intersection(*(indeks[k] for k in q))
print(f"\ncari {q}: irisan {[sorted(indeks[k]) for k in q]} = {sorted(cocok)}")
# Skor sederhana ala TF-IDF: kata yang jarang muncul di koleksi lebih bernilai
idf = {k: math.log(len(dok) / len(indeks[k])) for k in indeks}
skor = {i: sum(idf[k] for k in q if k in dok[i].split()) for i in dok if any(k in dok[i].split() for k in q)}
print("skor (idf):", {i: round(s, 2) for i, s in sorted(skor.items(), key=lambda x: -x[1])})
