"""Hash ring (consistent hashing) dengan virtual node, untuk lab I03."""
import bisect
import hashlib


def h(teks):
    """Posisi di cincin: 0 .. 2^32-1. md5 dipakai karena stabil, bukan untuk keamanan."""
    return int.from_bytes(hashlib.md5(teks.encode()).digest()[:4], "big")


class Cincin:
    def __init__(self, node=(), vnode=100):
        self.vnode, self.posisi, self.pemilik = vnode, [], {}
        for n in node:
            self.tambah(n)

    def tambah(self, node):
        for i in range(self.vnode):
            p = h(f"{node}#{i}")
            bisect.insort(self.posisi, p)
            self.pemilik[p] = node

    def hapus(self, node):
        for i in range(self.vnode):
            p = h(f"{node}#{i}")
            self.posisi.remove(p)
            del self.pemilik[p]

    def node_untuk(self, kunci):
        """Jalan searah jarum jam dari posisi kunci sampai bertemu titik node pertama."""
        i = bisect.bisect(self.posisi, h(kunci)) % len(self.posisi)
        return self.pemilik[self.posisi[i]]


class ModN:
    def __init__(self, node=()):
        self.node = list(node)

    def tambah(self, node):
        self.node.append(node)

    def hapus(self, node):
        self.node.remove(node)

    def node_untuk(self, kunci):
        return self.node[h(kunci) % len(self.node)]
