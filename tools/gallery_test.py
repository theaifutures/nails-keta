# -*- coding: utf-8 -*-
"""Test gallery upload / public visibility / media serve / delete / auth."""
import json
import pathlib
import urllib.error
import urllib.request

BASE = "http://localhost:8077"
CK = {"v": ""}


def login():
    req = urllib.request.Request(
        BASE + "/api/admin/login",
        data=json.dumps({"username": "admin", "password": "changeme"}).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        CK["v"] = r.headers.get("Set-Cookie").split(";")[0]


login()
# minimal valid 1x1 PNG
png = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108020000009077"
    "53de0000000c4944415408d76360000002000100ff03000000000049454e44ae426082")
boundary = "----nkboundary"
parts = [
    f"--{boundary}\r\n".encode(),
    'Content-Disposition: form-data; name="caption"\r\n\r\nProvë ngarkimi\r\n'.encode("utf-8"),
    f"--{boundary}\r\n".encode(),
    b'Content-Disposition: form-data; name="file"; filename="test.png"\r\n',
    b"Content-Type: image/png\r\n\r\n", png, b"\r\n",
    f"--{boundary}--\r\n".encode(),
]
body = b"".join(parts)

req = urllib.request.Request(BASE + "/api/admin/gallery", data=body, headers={
    "Content-Type": f"multipart/form-data; boundary={boundary}", "Cookie": CK["v"]})
with urllib.request.urlopen(req) as r:
    up = json.load(r)
print("upload:", up)

g = json.load(urllib.request.urlopen(BASE + "/api/gallery"))
print("public count after upload:", len(g), "(expect 17)")

with urllib.request.urlopen(BASE + up["url"]) as r:
    print("uploaded media serves:", r.status, len(r.read()), "B")

req = urllib.request.Request(BASE + "/api/admin/gallery/" + str(up["id"]), method="DELETE",
                             headers={"Cookie": CK["v"]})
with urllib.request.urlopen(req) as r:
    print("delete:", json.load(r))

g = json.load(urllib.request.urlopen(BASE + "/api/gallery"))
print("public count after delete:", len(g), "(expect 16)")
fn = up["url"].split("/")[-1]
print("file gone from disk:", not (pathlib.Path("data/gallery") / fn).exists())

try:
    req = urllib.request.Request(BASE + "/api/admin/gallery", data=body, headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}"})
    urllib.request.urlopen(req)
    print("unauth upload: ALLOWED (BAD)")
except urllib.error.HTTPError as e:
    print("unauth upload blocked:", e.code == 401)
