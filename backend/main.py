# -*- coding: utf-8 -*-
"""Nails Keta — site + booking API + owner admin, one FastAPI app.

Run locally:  uvicorn main:app --port 8000   (from backend/)
IMPORTANT: single worker only — booking conflict checks rely on SQLite
serialization within one process (BEGIN IMMEDIATE around check+insert).
"""
import json
import logging
import os
import pathlib
import re
import secrets
from datetime import date, timedelta

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("nails-keta")

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _load_dotenv(path: pathlib.Path) -> None:
    """Tiny .env loader (no extra dependency). Existing env vars win."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(ROOT / ".env")

# imports below read env at import time — keep them after _load_dotenv
import auth  # noqa: E402
import availability as av  # noqa: E402
import db  # noqa: E402
import emailer  # noqa: E402
from fastapi import (BackgroundTasks, FastAPI, File, Form, HTTPException,  # noqa: E402
                     Request, Response, UploadFile)
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

app = FastAPI(title="Nails Keta", docs_url=None, redoc_url=None, openapi_url=None)

SITE_DIR = ROOT / "site"
ADMIN_DIR = pathlib.Path(__file__).resolve().parent / "admin_static"

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PHONE_RE = re.compile(r"^[+\d][\d\s\-()/.]{5,29}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@app.on_event("startup")
def startup() -> None:
    db.init_db()
    log.info("database ready at %s", db.DB_PATH)


def parse_date(s: str) -> date:
    if not DATE_RE.match(s or ""):
        raise HTTPException(status_code=422, detail="Datë e pavlefshme")
    try:
        return date.fromisoformat(s)
    except ValueError:
        raise HTTPException(status_code=422, detail="Datë e pavlefshme")


def _names_for(row, svc: dict) -> list[str]:
    """Service names for a booking: prefer the snapshot stored at booking time
    (so a since-deleted service still shows its name), else resolve live."""
    try:
        snap = json.loads(row["services_names"] or "[]")
    except (KeyError, TypeError, ValueError):
        snap = []
    if snap:
        return snap
    return [svc.get(i, "?") for i in json.loads(row["services_json"] or "[]")]


def busy_intervals(conn, day: str, exclude_booking: int | None = None) -> list[tuple[int, int]]:
    rows = conn.execute(
        "SELECT start_min, end_min FROM bookings WHERE date=? AND status != 'cancelled'"
        + (" AND id != ?" if exclude_booking else ""),
        (day, exclude_booking) if exclude_booking else (day,),
    ).fetchall()
    rows += conn.execute(
        "SELECT start_min, end_min FROM busy_blocks WHERE date=?", (day,)
    ).fetchall()
    return [(r["start_min"], r["end_min"]) for r in rows]


# ---------------------------------------------------------------- public API

@app.get("/health")
def health() -> JSONResponse:
    try:
        with db.connect() as conn:
            conn.execute("SELECT 1")
        return JSONResponse({"status": "ok", "db": True})
    except Exception:  # noqa: BLE001
        return JSONResponse({"status": "degraded", "db": False}, status_code=503)


@app.get("/api/services")
def list_services() -> list[dict]:
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT id, name, category, duration_min, price_lek, description"
            " FROM services WHERE active=1 ORDER BY sort_order, id"
        ).fetchall()
    return [dict(r) for r in rows]


@app.get("/api/gallery")
def list_gallery() -> list[dict]:
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT id, filename, caption FROM gallery_images ORDER BY sort_order, id"
        ).fetchall()
    return [{"id": r["id"], "url": "/gallery-media/" + r["filename"], "caption": r["caption"]}
            for r in rows]


ALLOWED_IMG_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_IMG_BYTES = 8 * 1024 * 1024


@app.get("/api/admin/gallery")
def admin_list_gallery(request: Request) -> list[dict]:
    auth.require_admin(request)
    return list_gallery()


@app.post("/api/admin/gallery")
async def admin_upload_gallery(request: Request, file: UploadFile = File(...),
                               caption: str = Form("")) -> dict:
    auth.require_admin(request)
    ext = pathlib.Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_IMG_EXT:
        raise HTTPException(status_code=422, detail="Lloji i figurës nuk pranohet (jpg, png, webp, gif)")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=422, detail="Skedar bosh")
    if len(data) > MAX_IMG_BYTES:
        raise HTTPException(status_code=413, detail="Figura është shumë e madhe (max 8 MB)")
    db.GALLERY_DIR.mkdir(parents=True, exist_ok=True)
    fname = "g_" + secrets.token_hex(8) + ext
    (db.GALLERY_DIR / fname).write_bytes(data)
    with db.connect() as conn:
        nxt = conn.execute("SELECT COALESCE(MAX(sort_order), 0) + 1 FROM gallery_images").fetchone()[0]
        cur = conn.execute(
            "INSERT INTO gallery_images (filename, caption, sort_order) VALUES (?, ?, ?)",
            (fname, caption.strip()[:200], nxt),
        )
    return {"ok": True, "id": cur.lastrowid, "url": "/gallery-media/" + fname}


@app.delete("/api/admin/gallery/{image_id}")
def admin_delete_gallery(image_id: int, request: Request) -> dict:
    auth.require_admin(request)
    with db.connect() as conn:
        row = conn.execute("SELECT filename FROM gallery_images WHERE id=?", (image_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Figura nuk u gjet")
        conn.execute("DELETE FROM gallery_images WHERE id=?", (image_id,))
    f = db.GALLERY_DIR / row["filename"]
    if f.is_file():
        f.unlink()
    return {"ok": True}


@app.get("/api/availability/days")
def availability_days(request: Request) -> list[dict]:
    q = request.query_params
    d_from = parse_date(q.get("from", ""))
    d_to = parse_date(q.get("to", ""))
    duration = max(av.SLOT_STEP, min(int(q.get("duration", "30")), 12 * 60))
    if (d_to - d_from).days > 62 or d_to < d_from:
        raise HTTPException(status_code=422, detail="Interval i pavlefshëm")
    today = av.today_local()
    horizon = today + timedelta(days=av.HORIZON_DAYS)
    out = []
    with db.connect() as conn:
        wh = db.get_working_hours(conn)
        # one query per range, grouped per day
        busy_by_day: dict[str, list[tuple[int, int]]] = {}
        for table in ("bookings", "busy_blocks"):
            cond = " AND status != 'cancelled'" if table == "bookings" else ""
            rows = conn.execute(
                f"SELECT date, start_min, end_min FROM {table}"  # noqa: S608 — table name is a literal
                f" WHERE date >= ? AND date <= ?{cond}",
                (d_from.isoformat(), d_to.isoformat()),
            ).fetchall()
            for r in rows:
                busy_by_day.setdefault(r["date"], []).append((r["start_min"], r["end_min"]))
    now = av.now_local()
    d = d_from
    while d <= d_to:
        key = d.isoformat()
        is_open = av.hours_for(wh, d) is not None and today <= d <= horizon
        slots = av.slots_for_day(d, duration, wh, busy_by_day.get(key, []), now) if is_open else []
        out.append({"date": key, "open": is_open, "has_slots": bool(slots)})
        d += timedelta(days=1)
    return out


@app.get("/api/availability/day")
def availability_day(request: Request) -> dict:
    q = request.query_params
    day = parse_date(q.get("date", ""))
    duration = max(av.SLOT_STEP, min(int(q.get("duration", "30")), 12 * 60))
    with db.connect() as conn:
        wh = db.get_working_hours(conn)
        busy = busy_intervals(conn, day.isoformat())
    slots = av.slots_for_day(day, duration, wh, busy)
    return {"date": day.isoformat(), "duration": duration,
            "slots": slots, "labels": [av.fmt_min(s) for s in slots]}


class BookingIn(BaseModel):
    services: list[int] = Field(min_length=1, max_length=20)
    date: str
    start_min: int = Field(ge=0, le=24 * 60)
    name: str = Field(min_length=2, max_length=200)
    phone: str = Field(min_length=6, max_length=30)
    email: str = Field(default="", max_length=200)
    note: str = Field(default="", max_length=2000)
    website: str = ""  # honeypot — humans never fill this


@app.post("/api/bookings")
def create_booking(data: BookingIn, background: BackgroundTasks) -> dict:
    if data.website:
        log.info("honeypot tripped — dropping booking")
        return {"ok": True}
    if not PHONE_RE.match(data.phone):
        raise HTTPException(status_code=422, detail="Numër telefoni i pavlefshëm")
    if data.email and not EMAIL_RE.match(data.email):
        raise HTTPException(status_code=422, detail="Email i pavlefshëm")
    day = parse_date(data.date)
    today = av.today_local()
    if not (today <= day <= today + timedelta(days=av.HORIZON_DAYS)):
        raise HTTPException(status_code=422, detail="Data është jashtë periudhës së rezervimit")
    if data.start_min % av.SLOT_STEP != 0:
        raise HTTPException(status_code=422, detail="Orar i pavlefshëm")

    with db.connect() as conn:
        ids = data.services
        rows = conn.execute(
            f"SELECT id, name, duration_min, price_lek FROM services"
            f" WHERE active=1 AND id IN ({','.join('?' * len(ids))})", ids
        ).fetchall()
        if len(rows) != len(set(ids)):
            raise HTTPException(status_code=422, detail="Shërbim i panjohur")
        by_id = {r["id"]: r for r in rows}
        # actual total time — the start grid (30 min) already leaves a buffer,
        # so we must NOT pad the duration (a 45-min service must book 45 min)
        duration = sum(by_id[i]["duration_min"] for i in ids)
        price = sum(by_id[i]["price_lek"] for i in ids)
        names = [by_id[i]["name"] for i in ids]
        wh = db.get_working_hours(conn)

        end_min = data.start_min + duration
        hours = av.hours_for(wh, day)
        if hours is None or data.start_min < hours[0] or end_min > hours[1]:
            raise HTTPException(status_code=409, detail="Jashtë orarit të punës")
        now = av.now_local()
        if day == today and data.start_min < now.hour * 60 + now.minute + av.LEAD_MIN:
            raise HTTPException(status_code=409, detail="Ky orar sapo kaloi — zgjidhni një orar tjetër")

        # check + insert atomically; single worker + IMMEDIATE lock = no double booking
        conn.execute("BEGIN IMMEDIATE")
        try:
            for b0, b1 in busy_intervals(conn, day.isoformat()):
                if av.overlaps(data.start_min, end_min, b0, b1):
                    conn.execute("ROLLBACK")
                    raise HTTPException(status_code=409, detail="Orari u zu")
            cur = conn.execute(
                "INSERT INTO bookings (date, start_min, end_min, customer_name, phone, email,"
                " note, status, source, services_json, services_names, total_price, total_duration)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, 'new', 'web', ?, ?, ?, ?)",
                (day.isoformat(), data.start_min, end_min, data.name.strip(), data.phone.strip(),
                 data.email.strip(), data.note.strip(), json.dumps(ids), json.dumps(names),
                 price, duration),
            )
            booking_id = cur.lastrowid
            conn.execute("COMMIT")
        except HTTPException:
            raise
        except Exception:
            conn.execute("ROLLBACK")
            raise

    info = {
        "customer_name": data.name.strip(), "phone": data.phone.strip(),
        "email": data.email.strip(), "note": data.note.strip(),
        "date": day.isoformat(), "start_hhmm": av.fmt_min(data.start_min),
        "end_hhmm": av.fmt_min(end_min), "total_price": price,
    }
    background.add_task(emailer.notify_owner_booking, info, names)
    background.add_task(emailer.confirm_client_booking, info, names)
    return {"ok": True, "id": booking_id, "end_min": end_min,
            "total_price": price, "total_duration": duration}


class ContactIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=3, max_length=200)
    message: str = Field(min_length=1, max_length=5000)
    website: str = ""  # honeypot


@app.post("/api/contact")
def contact(data: ContactIn, background: BackgroundTasks) -> dict:
    if data.website:
        log.info("honeypot tripped — dropping contact message")
        return {"ok": True}
    if not EMAIL_RE.match(data.email):
        raise HTTPException(status_code=422, detail="Email i pavlefshëm")
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO contact_messages (name, email, message) VALUES (?, ?, ?)",
            (data.name.strip(), data.email.strip(), data.message.strip()),
        )
    background.add_task(emailer.notify_owner_message, data.name.strip(),
                        data.email.strip(), data.message.strip())
    return {"ok": True}


# ----------------------------------------------------------------- admin API

class LoginIn(BaseModel):
    username: str = Field(max_length=200)
    password: str = Field(max_length=200)


@app.post("/api/admin/login")
def admin_login(data: LoginIn, request: Request, response: Response) -> dict:
    if not auth.check_login(request, data.username, data.password):
        raise HTTPException(status_code=401, detail="Kredenciale të gabuara")
    auth.set_session(response)
    return {"ok": True}


@app.post("/api/admin/logout")
def admin_logout(response: Response) -> dict:
    auth.clear_session(response)
    return {"ok": True}


@app.get("/api/admin/me")
def admin_me(request: Request) -> dict:
    return {"authed": auth.is_authed(request)}


@app.get("/api/admin/agenda")
def admin_agenda(request: Request) -> dict:
    auth.require_admin(request)
    q = request.query_params
    d_from = parse_date(q.get("from", ""))
    d_to = parse_date(q.get("to", ""))
    with db.connect() as conn:
        bookings = conn.execute(
            "SELECT * FROM bookings WHERE date >= ? AND date <= ? ORDER BY date, start_min",
            (d_from.isoformat(), d_to.isoformat()),
        ).fetchall()
        blocks = conn.execute(
            "SELECT * FROM busy_blocks WHERE date >= ? AND date <= ? ORDER BY date, start_min",
            (d_from.isoformat(), d_to.isoformat()),
        ).fetchall()
        svc = {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM services")}
    out_b = []
    for r in bookings:
        d = dict(r)
        d["service_names"] = _names_for(r, svc)
        out_b.append(d)
    return {"bookings": out_b, "blocks": [dict(r) for r in blocks]}


@app.get("/api/admin/bookings")
def admin_bookings(request: Request) -> list[dict]:
    auth.require_admin(request)
    status = request.query_params.get("status", "")
    sql = "SELECT * FROM bookings"
    args: tuple = ()
    if status in ("new", "confirmed", "cancelled"):
        sql += " WHERE status=?"
        args = (status,)
    sql += " ORDER BY created_at DESC LIMIT 500"
    with db.connect() as conn:
        rows = conn.execute(sql, args).fetchall()
        svc = {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM services")}
    out = []
    for r in rows:
        d = dict(r)
        d["service_names"] = _names_for(r, svc)
        out.append(d)
    return out


class BookingPatch(BaseModel):
    status: str = Field(pattern="^(new|confirmed|cancelled)$")


@app.patch("/api/admin/bookings/{booking_id}")
def admin_patch_booking(booking_id: int, data: BookingPatch, request: Request) -> dict:
    auth.require_admin(request)
    with db.connect() as conn:
        cur = conn.execute("UPDATE bookings SET status=? WHERE id=?", (data.status, booking_id))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Rezervimi nuk u gjet")
    return {"ok": True}


class ManualBookingIn(BaseModel):
    services: list[int] = Field(default_factory=list, max_length=20)
    duration_min: int | None = Field(default=None, ge=15, le=12 * 60)
    date: str
    start_min: int = Field(ge=0, le=24 * 60)
    name: str = Field(min_length=1, max_length=200)
    phone: str = Field(default="", max_length=30)
    note: str = Field(default="", max_length=2000)


@app.post("/api/admin/bookings")
def admin_create_booking(data: ManualBookingIn, request: Request) -> dict:
    auth.require_admin(request)
    day = parse_date(data.date)
    with db.connect() as conn:
        price = 0
        duration = data.duration_min or 0
        ids: list[int] = []
        names: list[str] = []
        if data.services:
            ids = data.services
            rows = conn.execute(
                f"SELECT id, name, duration_min, price_lek FROM services"
                f" WHERE id IN ({','.join('?' * len(ids))})", ids
            ).fetchall()
            if len(rows) != len(set(ids)):
                raise HTTPException(status_code=422, detail="Shërbim i panjohur")
            by_id = {r["id"]: r for r in rows}
            price = sum(by_id[i]["price_lek"] for i in ids)
            names = [by_id[i]["name"] for i in ids]
            if not duration:
                duration = sum(by_id[i]["duration_min"] for i in ids)
        if not duration:
            raise HTTPException(status_code=422, detail="Zgjidhni shërbime ose kohëzgjatje")
        end_min = data.start_min + duration
        conn.execute("BEGIN IMMEDIATE")
        try:
            for b0, b1 in busy_intervals(conn, day.isoformat()):
                if av.overlaps(data.start_min, end_min, b0, b1):
                    conn.execute("ROLLBACK")
                    raise HTTPException(status_code=409, detail="Orari u zu nga një rezervim tjetër")
            cur = conn.execute(
                "INSERT INTO bookings (date, start_min, end_min, customer_name, phone, email,"
                " note, status, source, services_json, services_names, total_price, total_duration)"
                " VALUES (?, ?, ?, ?, ?, '', ?, 'confirmed', 'manual', ?, ?, ?, ?)",
                (day.isoformat(), data.start_min, end_min, data.name.strip(),
                 data.phone.strip(), data.note.strip(), json.dumps(ids), json.dumps(names),
                 price, duration),
            )
            booking_id = cur.lastrowid
            conn.execute("COMMIT")
        except HTTPException:
            raise
        except Exception:
            conn.execute("ROLLBACK")
            raise
    return {"ok": True, "id": booking_id}


class BlockIn(BaseModel):
    date: str
    start_min: int = Field(ge=0, le=24 * 60)
    end_min: int = Field(ge=0, le=24 * 60)
    label: str = Field(default="", max_length=200)


@app.post("/api/admin/blocks")
def admin_create_block(data: BlockIn, request: Request) -> dict:
    auth.require_admin(request)
    day = parse_date(data.date)
    if data.end_min <= data.start_min:
        raise HTTPException(status_code=422, detail="Intervali i pavlefshëm")
    with db.connect() as conn:
        cur = conn.execute(
            "INSERT INTO busy_blocks (date, start_min, end_min, label) VALUES (?, ?, ?, ?)",
            (day.isoformat(), data.start_min, data.end_min, data.label.strip()),
        )
    return {"ok": True, "id": cur.lastrowid}


@app.delete("/api/admin/blocks/{block_id}")
def admin_delete_block(block_id: int, request: Request) -> dict:
    auth.require_admin(request)
    with db.connect() as conn:
        cur = conn.execute("DELETE FROM busy_blocks WHERE id=?", (block_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Bllokimi nuk u gjet")
    return {"ok": True}


@app.get("/api/admin/services")
def admin_services(request: Request) -> list[dict]:
    auth.require_admin(request)
    with db.connect() as conn:
        rows = conn.execute("SELECT * FROM services ORDER BY sort_order, id").fetchall()
    return [dict(r) for r in rows]


class ServicePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    category: str | None = Field(default=None, min_length=1, max_length=100)
    duration_min: int | None = Field(default=None, ge=5, le=12 * 60)
    price_lek: int | None = Field(default=None, ge=0, le=1_000_000)
    description: str | None = Field(default=None, max_length=1000)
    active: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=10_000)


@app.patch("/api/admin/services/{service_id}")
def admin_patch_service(service_id: int, data: ServicePatch, request: Request) -> dict:
    auth.require_admin(request)
    fields = {k: v for k, v in data.model_dump().items() if v is not None}
    if not fields:
        return {"ok": True}
    sets = ", ".join(f"{k}=?" for k in fields)  # keys come from the pydantic model, not the client
    with db.connect() as conn:
        cur = conn.execute(f"UPDATE services SET {sets} WHERE id=?",  # noqa: S608
                           (*fields.values(), service_id))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Shërbimi nuk u gjet")
    return {"ok": True}


@app.delete("/api/admin/services/{service_id}")
def admin_delete_service(service_id: int, request: Request) -> dict:
    auth.require_admin(request)
    # safe to hard-delete: existing bookings keep their own price/duration and a
    # snapshot of the service names, so history stays intact.
    with db.connect() as conn:
        cur = conn.execute("DELETE FROM services WHERE id=?", (service_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Shërbimi nuk u gjet")
    return {"ok": True}


class ServiceIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    category: str = Field(min_length=1, max_length=100)
    duration_min: int = Field(ge=5, le=12 * 60)
    price_lek: int = Field(ge=0, le=1_000_000)
    description: str = Field(default="", max_length=1000)


@app.post("/api/admin/services")
def admin_create_service(data: ServiceIn, request: Request) -> dict:
    auth.require_admin(request)
    with db.connect() as conn:
        nxt = conn.execute("SELECT COALESCE(MAX(sort_order), 0) + 1 FROM services").fetchone()[0]
        cur = conn.execute(
            "INSERT INTO services (name, category, duration_min, price_lek, description, sort_order)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (data.name.strip(), data.category.strip(), data.duration_min,
             data.price_lek, data.description.strip(), nxt),
        )
    return {"ok": True, "id": cur.lastrowid}


@app.get("/api/admin/hours")
def admin_get_hours(request: Request) -> dict:
    auth.require_admin(request)
    with db.connect() as conn:
        return db.get_working_hours(conn)


class HoursIn(BaseModel):
    hours: dict


@app.put("/api/admin/hours")
def admin_put_hours(data: HoursIn, request: Request) -> dict:
    auth.require_admin(request)
    clean: dict = {}
    for k in map(str, range(7)):
        entry = data.hours.get(k)
        if not entry:
            clean[k] = None
            continue
        try:
            o, c = int(entry["open"]), int(entry["close"])
        except (KeyError, TypeError, ValueError):
            raise HTTPException(status_code=422, detail="Orare të pavlefshme")
        if not (0 <= o < c <= 24 * 60):
            raise HTTPException(status_code=422, detail="Orare të pavlefshme")
        clean[k] = {"open": o, "close": c}
    with db.connect() as conn:
        db.set_working_hours(conn, clean)
    return {"ok": True}


@app.get("/api/admin/messages")
def admin_messages(request: Request) -> list[dict]:
    auth.require_admin(request)
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT * FROM contact_messages ORDER BY created_at DESC LIMIT 500"
        ).fetchall()
    return [dict(r) for r in rows]


class MessagePatch(BaseModel):
    read: bool


@app.patch("/api/admin/messages/{message_id}")
def admin_patch_message(message_id: int, data: MessagePatch, request: Request) -> dict:
    auth.require_admin(request)
    with db.connect() as conn:
        cur = conn.execute("UPDATE contact_messages SET read=? WHERE id=?",
                           (1 if data.read else 0, message_id))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Mesazhi nuk u gjet")
    return {"ok": True}


# -------------------------------------------------------------- static files

@app.get("/admin")
def admin_index() -> FileResponse:
    return FileResponse(ADMIN_DIR / "index.html")


db.GALLERY_DIR.mkdir(parents=True, exist_ok=True)  # must exist before StaticFiles mounts it
app.mount("/admin-assets", StaticFiles(directory=ADMIN_DIR), name="admin-assets")
app.mount("/gallery-media", StaticFiles(directory=db.GALLERY_DIR), name="gallery-media")
app.mount("/", StaticFiles(directory=SITE_DIR, html=True), name="site")
