"""Pengaturan antrean bersama untuk lab B11.

email      : antrean utama (durable), pesan gagal permanen dialihkan ke email.mati
email.dlq  : dead-letter queue, tempat pesan yang menyerah setelah MAKS_PERCOBAAN
"""
import os
import time

import pika

MAKS_PERCOBAAN = int(os.environ.get("MAKS_PERCOBAAN", "3"))


def sambung():
    kred = pika.PlainCredentials(os.environ.get("RABBIT_USER", "lab"), os.environ.get("RABBIT_PASS", "lab"))
    for _ in range(30):
        try:
            return pika.BlockingConnection(pika.ConnectionParameters("rabbitmq", credentials=kred, heartbeat=30))
        except pika.exceptions.AMQPConnectionError:
            time.sleep(1)
    raise RuntimeError("RabbitMQ tidak terjangkau")


def siapkan(ch):
    ch.exchange_declare("email.mati", exchange_type="fanout", durable=True)
    ch.queue_declare("email.dlq", durable=True)
    ch.queue_bind("email.dlq", "email.mati")
    ch.queue_declare("email", durable=True, arguments={"x-dead-letter-exchange": "email.mati"})
