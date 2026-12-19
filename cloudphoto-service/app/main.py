import os, boto3, httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from botocore.config import Config
from uuid6 import uuid7

ENDPOINT = "https://storage.yandexcloud.net"
REGION = "ru-central1"

META = os.environ["META_BUCKET"]
PHOTOS = os.environ["PHOTOS_BUCKET"]
PUBLIC_BASE = os.environ.get("PUBLIC_BASE", "https://photos.pr09.itiscl.ru")

s3 = boto3.client(
    "s3",
    endpoint_url=ENDPOINT,
    region_name=REGION,
    aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
    aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
    config=Config(s3={"addressing_style": "path"}),
)

app = FastAPI()

def err(status, code, message):
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})

def list_all(bucket, prefix):
    token = None
    while True:
        kw = {"Bucket": bucket, "Prefix": prefix}
        if token: kw["ContinuationToken"] = token
        r = s3.list_objects_v2(**kw)
        for o in r.get("Contents", []):
            yield o["Key"]
        if not r.get("IsTruncated"): break
        token = r.get("NextContinuationToken")

def exists(bucket, key):
    try:
        s3.head_object(Bucket=bucket, Key=key); return True
    except Exception:
        return False

class AlbumIn(BaseModel):
    name: str

class PhotoIn(BaseModel):
    photo: str
    url: str

@app.post("/albums", status_code=201)
def create_album(body: AlbumIn):
    aid = str(uuid7())
    s3.put_object(Bucket=META, Key=f"albums/{aid}", Body=body.name.encode())
    return {"id": aid, "name": body.name}

@app.get("/albums")
def get_albums():
    items = []
    for key in list_all(META, "albums/"):
        aid = key.split("/", 1)[1]
        name = s3.get_object(Bucket=META, Key=key)["Body"].read().decode()
        items.append({"id": aid, "name": name})
    items.sort(key=lambda x: x["name"])
    return {"albums": items}

@app.post("/albums/{aid}/photos", status_code=201)
def add_photo(aid: str, body: PhotoIn):
    if not exists(META, f"albums/{aid}"):
        return err(404, "NOT_FOUND", "Альбом не найден")
    try:
        with httpx.Client(timeout=20.0) as c:
            r = c.get(body.url)
    except Exception:
        return err(502, "BAD_GATEWAY", "Не удалось скачать изображение")
    if r.status_code != 200:
        return err(502, "BAD_GATEWAY", "Не удалось скачать изображение")
    ctype = r.headers.get("content-type", "").split(";")[0].strip().lower()
    if ctype != "image/jpeg":
        return err(415, "UNSUPPORTED_MEDIA_TYPE", "Ожидается image/jpeg")
    pid = str(uuid7())
    s3.put_object(Bucket=PHOTOS, Key=f"photos/{pid}", Body=r.content, ContentType="image/jpeg")
    s3.put_object(Bucket=META, Key=f"photos/{aid}/{pid}", Body=body.photo.encode())
    link = f"{PUBLIC_BASE}/photos/{pid}"
    return {"id": pid, "name": body.photo, "link": link}

@app.get("/albums/{aid}/photos")
def list_photos(aid: str):
    if not exists(META, f"albums/{aid}"):
        return err(404, "NOT_FOUND", "Альбом не найден")
    album_name = s3.get_object(Bucket=META, Key=f"albums/{aid}")["Body"].read().decode()
    photos = []
    for key in list_all(META, f"photos/{aid}/"):
        pid = key.split("/", 2)[2]
        name = s3.get_object(Bucket=META, Key=key)["Body"].read().decode()
        photos.append({"id": pid, "name": name, "link": f"{PUBLIC_BASE}/photos/{pid}"})
    photos.sort(key=lambda x: x["name"])
    return {"id": aid, "name": album_name, "photos": photos}

@app.delete("/albums/{aid}/photos/{pid}", status_code=204)
def delete_photo(aid: str, pid: str):
    if not exists(META, f"albums/{aid}"):
        return err(404, "NOT_FOUND", "Альбом не найден")
    if not exists(META, f"photos/{aid}/{pid}"):
        return err(404, "NOT_FOUND", "Фотография не найдена")
    s3.delete_object(Bucket=META, Key=f"photos/{aid}/{pid}")
    s3.delete_object(Bucket=PHOTOS, Key=f"photos/{pid}")
    return JSONResponse(status_code=204, content=None)

@app.delete("/albums/{aid}", status_code=204)
def delete_album(aid: str):
    if not exists(META, f"albums/{aid}"):
        return err(404, "NOT_FOUND", "Альбом не найден")
    for key in list(list_all(META, f"photos/{aid}/")):
        pid = key.split("/", 2)[2]
        s3.delete_object(Bucket=PHOTOS, Key=f"photos/{pid}")
        s3.delete_object(Bucket=META, Key=key)
    s3.delete_object(Bucket=META, Key=f"albums/{aid}")
    return JSONResponse(status_code=204, content=None)

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", "8080"))
    uvicorn.run(app, host="0.0.0.0", port=port)