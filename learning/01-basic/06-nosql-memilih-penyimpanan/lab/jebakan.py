"""Jebakan skema fleksibel: salah ketik nama field.

Contoh: python jebakan.py
Menyimpan profil dengan field 'emial' (salah ketik dari 'email') ke dua tempat.
"""
from pymongo.errors import WriteError

import psycopg
from toko import mongo, pg

m, p = mongo(), pg()
p.execute("DROP TABLE IF EXISTS akun; CREATE TABLE akun (id int PRIMARY KEY, email text NOT NULL)")
m.drop_collection("akun")

try:
    p.execute("INSERT INTO akun (id, emial) VALUES (1, 'ani@contoh.id')")
    print("PostgreSQL: diterima")
except psycopg.errors.UndefinedColumn as e:
    print(f"PostgreSQL: DITOLAK -> {str(e).splitlines()[0]}")

m["akun"].insert_one({"_id": 1, "emial": "ani@contoh.id"})
print("MongoDB   : diterima tanpa protes")
print(f"MongoDB   : akun yang punya field email = {m['akun'].count_documents({'email': {'$exists': True}})}"
      " (data 'hilang' bagi kode yang mencari 'email')")

m.drop_collection("akun")
m.create_collection("akun", validator={"$jsonSchema": {"bsonType": "object", "required": ["email"],
                                                       "properties": {"email": {"bsonType": "string"}}}})
try:
    m["akun"].insert_one({"_id": 1, "emial": "ani@contoh.id"})
    print("MongoDB + validator: diterima")
except WriteError:
    print("MongoDB + validator: DITOLAK (field 'email' wajib)")
