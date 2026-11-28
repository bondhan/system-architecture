"""Tampilkan peran setiap server, jumlah baris, dan status replikasi.

Contoh: python cek.py
"""
from db import sambung

for host in ("primary", "replika"):
    try:
        with sambung(host) as c:
            standby = c.execute("SELECT pg_is_in_recovery()").fetchone()[0]
            n = c.execute("SELECT count(*), coalesce(max(id), 0) FROM catatan").fetchone()
            print(f"{host:8s}: {'STANDBY (hanya baca)' if standby else 'PRIMARY (baca-tulis)':22s} baris={n[0]} id_maks={n[1]}")
            if not standby:
                for r in c.execute("SELECT application_name, state, sync_state, "
                                   "coalesce(extract(milliseconds FROM replay_lag), 0) FROM pg_stat_replication"):
                    print(f"          replika tersambung: {r[0]} state={r[1]} mode={r[2]} replay_lag={r[3]:.0f}ms")
    except Exception as e:
        print(f"{host:8s}: TIDAK TERJANGKAU ({type(e).__name__})")
