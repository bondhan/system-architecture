"""Koneksi ke object storage kompatibel S3 (SeaweedFS di lab ini) memakai boto3, pustaka S3 resmi AWS.

Kode yang sama bekerja untuk Amazon S3, MinIO, atau penyedia lain yang kompatibel S3: cukup ganti endpoint dan kunci.
"""
import os

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

BUCKET = "produk"
klien = boto3.client("s3", endpoint_url="http://objek:8333", region_name="us-east-1",
                     aws_access_key_id=os.environ.get("S3_USER", "labadmin"),
                     aws_secret_access_key=os.environ.get("S3_PASS", "labadmin123"),
                     config=Config(signature_version="s3v4", s3={"addressing_style": "path"}))


def siapkan():
    try:
        klien.head_bucket(Bucket=BUCKET)
    except ClientError:
        klien.create_bucket(Bucket=BUCKET)  # bucket privat: tidak bisa dibaca tanpa tanda tangan


def baca(nama):
    return klien.get_object(Bucket=BUCKET, Key=nama)["Body"].read()


def url_unggah(nama, detik=300):
    return klien.generate_presigned_url("put_object", Params={"Bucket": BUCKET, "Key": nama}, ExpiresIn=detik)


def url_lihat(nama, detik=10):
    return klien.generate_presigned_url("get_object", Params={"Bucket": BUCKET, "Key": nama}, ExpiresIn=detik)
