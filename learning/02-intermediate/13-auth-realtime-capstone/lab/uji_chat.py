"""Ani tersambung ke chat1, Budi ke chat2. Ani mengirim 20 pesan. Berapa yang diterima Budi?

Contoh: python uji_chat.py
"""
import asyncio
import json
import statistics
import time

from alat_chat import login, sambung


async def utama():
    ta, tb = login("ani", "sandi-ani"), login("budi", "sandi-budi")
    async with sambung("chat1", ta) as ani, sambung("chat2", tb) as budi:
        await asyncio.sleep(0.3)
        diterima, lat = 0, []

        async def terima():
            nonlocal diterima
            try:
                while True:
                    m = json.loads(await asyncio.wait_for(budi.recv(), 1.0))
                    if m["dari"] == "ani":
                        diterima += 1
                        lat.append((time.time() - m["t"]) * 1000)
            except asyncio.TimeoutError:
                pass

        tugas = asyncio.create_task(terima())  # Budi membaca SEMENTARA Ani mengirim
        for i in range(20):
            await ani.send(f"pesan {i}")
            await asyncio.sleep(0.02)
        await tugas
    ms = f", latency median {statistics.median(lat):.1f} ms" if lat else ""
    print(f"Ani (chat1) mengirim 20 pesan → Budi (chat2) menerima {diterima}{ms}")


asyncio.run(utama())
