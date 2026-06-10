# -*- coding: utf-8 -*-
"""Asset pipeline for the Nails Keta site clone.

The template source is a partial Wayback mirror of www.thebestnailsmiami.com plus
raw Wayback captures of its subpages. Assets live either in the local mirror's
hash directory or on the (still live) Webflow CDN. This script:

  inventory <files...>      scan HTML/CSS for template asset refs, write mapping.json
  fetch <mapping.json>      ensure every mapped asset exists under site/assets/
                            (copy from local mirror when present, else download)
  used <files...>           print mapped assets actually referenced by final pages

Mapping: original ref -> clean repo path like assets/img/white-classic-manicure.jpg
"""
import json
import pathlib
import re
import shutil
import sys
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
MIRROR = ROOT.parent / "www.thebestnailsmiami.com" / "www.thebestnailsmiami.com"
HASH_DIR = "6112de64c4c76133b95ebdfd"
CDN = "https://cdn.prod.website-files.com/" + HASH_DIR + "/"
SITE_ASSETS = ROOT / "site" / "assets"

ASSET_HOSTS = r"(?:cdn\.prod\.website-files\.com|uploads-ssl\.webflow\.com|assets\.website-files\.com|global-uploads\.webflow\.com)"
# absolute CDN refs and mirror-relative refs into the hash dir
REF_RE = re.compile(
    r"(?:https?://" + ASSET_HOSTS + r"/" + HASH_DIR + r"/|(?:\.\./)*" + HASH_DIR + r"/)"
    r"([^\s\"'()?,]+)"
)

SUBDIR_BY_EXT = {
    ".css": "css", ".js": "js", ".woff": "fonts", ".woff2": "fonts",
    ".mp4": "video", ".webm": "video",
}
HEX24 = re.compile(r"^[0-9a-f]{24}_")


def clean_name(raw: str) -> str:
    name = urllib.parse.unquote(raw.split("/")[-1])
    name = HEX24.sub("", name)
    name = name.replace(" ", "-").replace("%20", "-")
    return name


def target_for(raw_file: str) -> str:
    name = clean_name(raw_file)
    ext = pathlib.Path(name).suffix.lower()
    if name.startswith("css/"):
        ext = ".css"
    sub = SUBDIR_BY_EXT.get(ext, "img")
    # special-cases: bundled css/js keep stable friendly names
    if "webflow" in name and ext == ".css":
        name = "nails-keta.webflow.css"
    if name.startswith("js/webflow") or re.match(r"webflow\.[0-9a-f]+\.js", name):
        name = "webflow.js"
    return f"assets/{sub}/{name}"


def inventory(files: list[str], out: str) -> None:
    mapping: dict[str, str] = {}
    for f in files:
        text = pathlib.Path(f).read_text(encoding="utf-8", errors="replace")
        for m in REF_RE.finditer(text):
            full, raw_file = m.group(0), m.group(1)
            if raw_file.lower().endswith(".webm"):
                continue  # mp4-only; webm <source> tags get dropped
            mapping[full] = target_for(raw_file)
    pathlib.Path(out).write_text(json.dumps(mapping, indent=1, sort_keys=True), encoding="utf-8")
    print(f"{len(mapping)} refs -> {out}")


def find_in_mirror(raw_file: str) -> pathlib.Path | None:
    fname = urllib.parse.unquote(raw_file.split("/")[-1])
    for cand in (MIRROR / HASH_DIR / fname, MIRROR / HASH_DIR / "css" / fname,
                 MIRROR / HASH_DIR / "js" / fname):
        if cand.is_file():
            return cand
    return None


def fetch(mapping_path: str) -> None:
    mapping = json.loads(pathlib.Path(mapping_path).read_text(encoding="utf-8"))
    done, copied, downloaded, failed = set(), 0, 0, []
    for ref, target in sorted(mapping.items()):
        if target in done:
            continue
        done.add(target)
        dest = ROOT / "site" / pathlib.PurePosixPath(target)
        if dest.is_file():
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        raw_file = REF_RE.match(ref).group(1)
        src = find_in_mirror(raw_file)
        if src:
            shutil.copy2(src, dest)
            copied += 1
            continue
        url = CDN + urllib.parse.quote(urllib.parse.unquote(raw_file))
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                dest.write_bytes(r.read())
            downloaded += 1
        except Exception as e:  # noqa: BLE001 — report and continue
            failed.append((url, str(e)))
    print(f"copied {copied}, downloaded {downloaded}, failed {len(failed)}")
    for url, err in failed:
        print("FAILED", url, err)


def used(files: list[str]) -> None:
    refs = set()
    for f in files:
        text = pathlib.Path(f).read_text(encoding="utf-8", errors="replace")
        refs.update(re.findall(r"(?:\.\./)?assets/[a-z]+/[^\s\"'()?,]+", text))
    for r in sorted(refs):
        print(r)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "inventory":
        inventory(sys.argv[2:-1], sys.argv[-1])
    elif cmd == "fetch":
        fetch(sys.argv[2])
    elif cmd == "used":
        used(sys.argv[2:])
    else:
        sys.exit("unknown command")
