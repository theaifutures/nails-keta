# -*- coding: utf-8 -*-
"""SQLite layer for Nails Keta — schema, seed data, connection helpers.

Times are stored as local Europe/Tirane wall-clock: a booking is
(date "YYYY-MM-DD", start_min, end_min) with minutes from midnight.
Single-location business — no UTC conversion anywhere.
"""
import json
import os
import pathlib
import shutil
import sqlite3

ROOT = pathlib.Path(__file__).resolve().parents[1]
DB_PATH = pathlib.Path(os.environ.get("NK_DB", ROOT / "data" / "nails-keta.db"))
# uploaded/seed gallery images live next to the DB so a single persistent
# volume (the Docker `nkdata` volume on the VPS) keeps BOTH across redeploys
GALLERY_DIR = DB_PATH.parent / "gallery"
SEED_IMG_DIR = ROOT / "site" / "assets" / "img"

DEFAULT_WORKING_HOURS = {
    # weekday 0=Monday .. 6=Sunday; minutes from midnight; null = closed
    "0": {"open": 540, "close": 1140},
    "1": {"open": 540, "close": 1140},
    "2": {"open": 540, "close": 1140},
    "3": {"open": 540, "close": 1140},
    "4": {"open": 540, "close": 1140},
    "5": {"open": 540, "close": 1140},
    "6": None,
}

SEED_SERVICES = [
    # (name, category, duration_min, price_lek, description, sort_order)
    ("Manikyr klasik", "Manikyr", 45, 1000, "Formësim, kutikula dhe llak klasik.", 1),
    ("Manikyr me xhel", "Manikyr", 60, 1500, "Llak xhel që zgjat 3-4 javë.", 2),
    ("Forcim me xhel (overlay)", "Manikyr", 75, 2000, "Forcon thonjtë natyralë deri në 6 javë.", 3),
    ("Zgjatim thonjsh me xhel — set i plotë", "Manikyr", 120, 3500, "Zgjatim 100% i skulpturuar me xhel.", 4),
    ("Nail art / dizajn", "Manikyr", 15, 500, "Dizajn sipas dëshirës, zgjidheni bashkë me shërbimin.", 5),
    ("Riparim thoi", "Manikyr", 15, 300, "Riparim i një thoi të thyer, çmimi për thua.", 6),
    ("Pedikyr klasik", "Pedikyr", 60, 1500, "Formësim, kutikula dhe llak klasik.", 7),
    ("Pedikyr me xhel", "Pedikyr", 75, 2500, "Llak xhel që zgjat deri në 2 muaj.", 8),
    ("Dyllë — vetulla", "Dyllë", 15, 400, "Formësim i vetullave me dyllë.", 9),
    ("Dyllë — krahë", "Dyllë", 30, 800, "Heqje qimesh me dyllë për krahët.", 10),
    ("Dyllë — këmbë të plota", "Dyllë", 45, 1200, "Heqje qimesh me dyllë për këmbët e plota.", 11),
]

# (source filename in site/assets/img, caption) — copied into GALLERY_DIR on first
# init so the gallery isn't empty; the admin then adds/removes freely
SEED_GALLERY = [
    ("art_of_nails.jpg", "Nail art"),
    ("artistic_manicure.jpg", "Manikyr artistik"),
    ("marble_nails.jpg", "Thonj mermer"),
    ("floral_manicure.jpg", "Manikyr me lule"),
    ("pink_ombre.jpg", "Ombre rozë"),
    ("nude_classic.jpg", "Nude klasik"),
    ("butterfly_nails.jpg", "Thonj me flutura"),
    ("wedding_nails.jpg", "Thonj nusërie"),
    ("classy_french.jpg", "French elegant"),
    ("pedicure_french.jpg", "Pedikyr french"),
    ("red_matte_nails.jpg", "Thonj të kuq mat"),
    ("neon_nails.jpg", "Thonj neon"),
    ("cat_eye_nails.jpg", "Thonj cat-eye"),
    ("golden_nails.jpg", "Thonj të artë"),
    ("white_classic_manicure.jpg", "Manikyr klasik"),
    ("pink_pedicure.jpg", "Pedikyr rozë"),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS services (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT NOT NULL,
    category     TEXT NOT NULL,
    duration_min INTEGER NOT NULL,
    price_lek    INTEGER NOT NULL,
    description  TEXT NOT NULL DEFAULT '',
    active       INTEGER NOT NULL DEFAULT 1,
    sort_order   INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS bookings (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at     TEXT NOT NULL DEFAULT (datetime('now')),
    date           TEXT NOT NULL,
    start_min      INTEGER NOT NULL,
    end_min        INTEGER NOT NULL,
    customer_name  TEXT NOT NULL,
    phone          TEXT NOT NULL DEFAULT '',
    email          TEXT NOT NULL DEFAULT '',
    note           TEXT NOT NULL DEFAULT '',
    status         TEXT NOT NULL DEFAULT 'new' CHECK(status IN ('new','confirmed','cancelled')),
    source         TEXT NOT NULL DEFAULT 'web' CHECK(source IN ('web','manual')),
    services_json  TEXT NOT NULL DEFAULT '[]',
    services_names TEXT NOT NULL DEFAULT '[]',
    total_price    INTEGER NOT NULL DEFAULT 0,
    total_duration INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_bookings_date ON bookings(date);
CREATE TABLE IF NOT EXISTS busy_blocks (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    date       TEXT NOT NULL,
    start_min  INTEGER NOT NULL,
    end_min    INTEGER NOT NULL,
    label      TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_blocks_date ON busy_blocks(date);
CREATE TABLE IF NOT EXISTS contact_messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    name       TEXT NOT NULL,
    email      TEXT NOT NULL,
    message    TEXT NOT NULL,
    read       INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS gallery_images (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    filename   TEXT NOT NULL,
    caption    TEXT NOT NULL DEFAULT '',
    sort_order INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        # migrate older DBs that predate the services_names snapshot column
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(bookings)")}
        if "services_names" not in cols:
            conn.execute("ALTER TABLE bookings ADD COLUMN services_names TEXT NOT NULL DEFAULT '[]'")
        if conn.execute("SELECT COUNT(*) FROM services").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO services (name, category, duration_min, price_lek, description, sort_order)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                SEED_SERVICES,
            )
        if conn.execute("SELECT 1 FROM settings WHERE key='working_hours'").fetchone() is None:
            conn.execute(
                "INSERT INTO settings (key, value) VALUES ('working_hours', ?)",
                (json.dumps(DEFAULT_WORKING_HOURS),),
            )
        _seed_gallery(conn)


def _seed_gallery(conn: sqlite3.Connection) -> None:
    """First-run only: copy the curated images into the persistent gallery dir
    and register them, so the public gallery isn't empty. Idempotent."""
    if conn.execute("SELECT COUNT(*) FROM gallery_images").fetchone()[0] != 0:
        return
    GALLERY_DIR.mkdir(parents=True, exist_ok=True)
    order = 0
    for src_name, caption in SEED_GALLERY:
        src = SEED_IMG_DIR / src_name
        if not src.is_file():
            continue
        dest = GALLERY_DIR / src_name
        if not dest.is_file():
            shutil.copy2(src, dest)
        order += 1
        conn.execute(
            "INSERT INTO gallery_images (filename, caption, sort_order) VALUES (?, ?, ?)",
            (src_name, caption, order),
        )


def get_working_hours(conn: sqlite3.Connection) -> dict:
    row = conn.execute("SELECT value FROM settings WHERE key='working_hours'").fetchone()
    return json.loads(row["value"]) if row else DEFAULT_WORKING_HOURS


def set_working_hours(conn: sqlite3.Connection, hours: dict) -> None:
    conn.execute(
        "INSERT INTO settings (key, value) VALUES ('working_hours', ?)"
        " ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (json.dumps(hours),),
    )
