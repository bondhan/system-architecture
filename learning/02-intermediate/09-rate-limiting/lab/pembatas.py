"""Empat pembatas laju (rate limiter) untuk lab I09. Semua: maks. BATAS request per JENDELA detik per klien.

memori  : penghitung jendela tetap di memori proses (tiap instance menghitung sendiri)
fixed   : jendela tetap di Redis (INCR + EXPIRE, atomik lewat Lua)
naif    : jendela tetap di Redis, tetapi GET lalu SET terpisah (TIDAK atomik: rentan race condition)
sliding : jendela geser (catatan waktu setiap request di sorted set Redis, Lua)
token   : token bucket di Redis (Lua): isi ulang BATAS/JENDELA token per detik, kapasitas = BATAS
"""
import threading
import time

LUA_FIXED = """
local n = redis.call('INCR', KEYS[1])
if n == 1 then redis.call('PEXPIRE', KEYS[1], ARGV[1]) end
return n
"""
LUA_SLIDING = """
local sekarang, jendela, batas = tonumber(ARGV[1]), tonumber(ARGV[2]), tonumber(ARGV[3])
redis.call('ZREMRANGEBYSCORE', KEYS[1], 0, sekarang - jendela)
if redis.call('ZCARD', KEYS[1]) < batas then
  redis.call('ZADD', KEYS[1], sekarang, ARGV[4])
  redis.call('PEXPIRE', KEYS[1], jendela)
  return 1
end
return 0
"""
LUA_TOKEN = """
local kapasitas, laju, sekarang = tonumber(ARGV[1]), tonumber(ARGV[2]), tonumber(ARGV[3])
local isi = redis.call('HMGET', KEYS[1], 'token', 'waktu')
local token, waktu = tonumber(isi[1]) or kapasitas, tonumber(isi[2]) or sekarang
token = math.min(kapasitas, token + (sekarang - waktu) * laju / 1000)
local boleh = 0
if token >= 1 then token = token - 1; boleh = 1 end
redis.call('HSET', KEYS[1], 'token', token, 'waktu', sekarang)
redis.call('PEXPIRE', KEYS[1], 60000)
return boleh
"""


class Pembatas:
    def __init__(self, algo, r, batas, jendela_detik):
        self.algo, self.r, self.batas, self.jendela_ms = algo, r, batas, int(jendela_detik * 1000)
        self.lokal, self.kunci = {}, threading.Lock()
        if r:
            self.fixed, self.sliding, self.token = (r.register_script(LUA_FIXED), r.register_script(LUA_SLIDING),
                                                    r.register_script(LUA_TOKEN))
        self.urut = 0

    def boleh(self, klien):
        ms = int(time.time() * 1000)
        jendela = ms // self.jendela_ms
        if self.algo == "memori":
            with self.kunci:
                k = (klien, jendela)
                self.lokal[k] = self.lokal.get(k, 0) + 1
                return self.lokal[k] <= self.batas
        if self.algo == "fixed":
            return self.fixed(keys=[f"rl:f:{klien}:{jendela}"], args=[self.jendela_ms]) <= self.batas
        if self.algo == "naif":
            k = f"rl:n:{klien}:{jendela}"
            n = int(self.r.get(k) or 0)          # 1. baca
            time.sleep(0.002)                     # (jeda kecil: pekerjaan lain di antara baca dan tulis)
            if n >= self.batas:
                return False
            self.r.set(k, n + 1, px=self.jendela_ms)  # 2. tulis: request lain bisa menyelip di antara 1 dan 2
            return True
        if self.algo == "sliding":
            with self.kunci:
                self.urut += 1
                uid = f"{ms}-{self.urut}-{threading.get_ident()}"
            return self.sliding(keys=[f"rl:s:{klien}"], args=[ms, self.jendela_ms, self.batas, uid]) == 1
        if self.algo == "token":
            return self.token(keys=[f"rl:t:{klien}"], args=[self.batas, self.batas * 1000 / self.jendela_ms, ms]) == 1
        raise ValueError(self.algo)
