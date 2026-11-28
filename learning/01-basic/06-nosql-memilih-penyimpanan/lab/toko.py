"""Koneksi ke tiga penyimpanan untuk lab B06."""
import os

import psycopg
import pymongo
import redis


def pg():
    return psycopg.connect(host="postgres", user="lab", dbname="toko", autocommit=True,
                           password=os.environ.get("POSTGRES_PASSWORD", "lab"))


def mongo():
    return pymongo.MongoClient("mongodb://mongo:27017", serverSelectionTimeoutMS=5000)["toko"]


def rds():
    return redis.Redis(host="redis", decode_responses=True)
