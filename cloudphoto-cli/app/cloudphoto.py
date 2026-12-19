#!/usr/bin/env python3
import os
import sys
import argparse
import boto3
from botocore.config import Config
from uuid6 import uuid7

ENDPOINT = "https://storage.yandexcloud.net"
REGION = "ru-central1"

def env(name):
    v = os.environ.get(name)
    if not v:
        sys.stderr.write(f"Missing env {name}\n")
        sys.exit(1)
    return v

META = env("META_BUCKET")
PHOTOS = env("PHOTOS_BUCKET")

s3 = boto3.client(
    "s3",
    endpoint_url=ENDPOINT,
    region_name=REGION,
    aws_access_key_id=env("AWS_ACCESS_KEY_ID"),
    aws_secret_access_key=env("AWS_SECRET_ACCESS_KEY"),
    config=Config(s3={"addressing_style": "path"}),
)

def list_all(bucket, prefix):
    token = None
    while True:
        kw = {"Bucket": bucket, "Prefix": prefix}
        if token:
            kw["ContinuationToken"] = token
        r = s3.list_objects_v2(**kw)
        for o in r.get("Contents", []):
            yield o["Key"]
        if not r.get("IsTruncated"):
            break
        token = r.get("NextContinuationToken")

def exists(bucket, key):
    try:
        s3.head_object(Bucket=bucket, Key=key)
        return True
    except Exception:
        return False

def add_album(name):
    aid = str(uuid7())
    s3.put_object(Bucket=META, Key=f"albums/{aid}", Body=name.encode())

def list_albums():
    for key in list_all(META, "albums/"):
        aid = key.split("/", 1)[1]
        body = s3.get_object(Bucket=META, Key=key)["Body"].read().decode()
        print(f"{aid}\t{body}")

def add_photo(aid, name, path):
    if not exists(META, f"albums/{aid}"):
        sys.stderr.write("Album not found\n"); sys.exit(1)
    if not os.path.isfile(path):
        sys.stderr.write("File not found\n"); sys.exit(1)
    pid = str(uuid7())
    with open(path, "rb") as f:
        s3.put_object(Bucket=PHOTOS, Key=f"photos/{pid}", Body=f)
    s3.put_object(Bucket=META, Key=f"photos/{aid}/{pid}", Body=name.encode())

def list_photos(aid):
    if not exists(META, f"albums/{aid}"):
        sys.stderr.write("Album not found\n"); sys.exit(1)
    for key in list_all(META, f"photos/{aid}/"):
        pid = key.split("/", 2)[2]
        name = s3.get_object(Bucket=META, Key=key)["Body"].read().decode()
        print(f"{pid}\t{name}\thttps://{PHOTOS}/photos/{pid}")

def delete_photo(aid, pid):
    if not exists(META, f"albums/{aid}"):
        sys.stderr.write("Album not found\n"); sys.exit(1)
    if not exists(META, f"photos/{aid}/{pid}"):
        sys.stderr.write("Photo not found\n"); sys.exit(1)
    s3.delete_object(Bucket=META, Key=f"photos/{aid}/{pid}")
    s3.delete_object(Bucket=PHOTOS, Key=f"photos/{pid}")

def delete_album(aid):
    if not exists(META, f"albums/{aid}"):
        sys.stderr.write("Album not found\n"); sys.exit(1)
    for key in list(list_all(META, f"photos/{aid}/")):
        pid = key.split("/", 2)[2]
        s3.delete_object(Bucket=PHOTOS, Key=f"photos/{pid}")
        s3.delete_object(Bucket=META, Key=key)
    s3.delete_object(Bucket=META, Key=f"albums/{aid}")

def main():
    p = argparse.ArgumentParser(prog="cloudphoto", add_help=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--add-album", nargs=1)
    g.add_argument("--list-albums", action="store_true")
    g.add_argument("--add-photo", nargs=3)
    g.add_argument("--list-photos", nargs=1)
    g.add_argument("--delete-photo", nargs=2)
    g.add_argument("--delete-album", nargs=1)
    a = p.parse_args()

    if a.add_album: add_album(a.add_album[0])
    elif a.list_albums: list_albums()
    elif a.add_photo: add_photo(*a.add_photo)
    elif a.list_photos: list_photos(a.list_photos[0])
    elif a.delete_photo: delete_photo(*a.delete_photo)
    elif a.delete_album: delete_album(a.delete_album[0])

if __name__ == "__main__":
    main()
