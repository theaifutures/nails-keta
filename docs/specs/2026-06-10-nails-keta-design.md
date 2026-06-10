# Nails Keta — Design Spec (2026-06-10)

## What this is

A complete website + booking system for **Nails Keta**, a nail salon in central Tirana, Albania.
Built by cloning the Webflow template behind www.thebestnailsmiami.com (downloaded mirror +
Wayback raw captures for the subpages the free downloader skipped) and rebranding it fully in
Albanian, plus a custom-built availability/booking system with an owner-only admin dashboard.

Modeled on the `ai-futures-website` project pattern: static site + small FastAPI backend +
Docker compose for later VPS deployment. Local-first; domain comes later; public GitHub repo.

## Source material facts

- The downloaded mirror (`www.thebestnailsmiami.com/`) is a Wayback-downloader **free demo** —
  only `index.html` + partial assets. The live domain's subpages are now **hijacked by gambling
  spam** (WUKONG288) — never pull HTML from the live domain.
- The original subpages were recovered from Wayback raw captures
  (`web.archive.org/web/20241001000000id_/...`) into `www.thebestnailsmiami.com/_live_reference/`.
- All original assets are still served by the legit Webflow CDN
  (`cdn.prod.website-files.com/6112de64c4c76133b95ebdfd/...`) — missing ones are downloaded
  from there at build time.

## Architecture

```
nails-keta/
  site/                      # static public site (Albanian, cloned template)
    index.html               # Kreu (home)
    rreth-nesh.html          # About
    sherbimet.html           # Services & prices
    galeria.html             # Gallery (curated ~16 images)
    kontakt.html             # Contact (form → backend + map + WhatsApp)
    rezervo.html             # Booking wizard (new page, template aesthetic)
    assets/                  # css/js/img/fonts (hash dir renamed, URLs rewritten)
      config.js              # WHATSAPP_NUMBER + salon display constants
  backend/
    main.py                  # FastAPI app: serves site/, /api/*, /admin
    db.py                    # sqlite3 helpers + schema init + seed services
    availability.py          # slot computation (pure functions)
    auth.py                  # owner session auth (HMAC cookie, stdlib only)
    emailer.py               # SMTP notifications (background task)
    admin_static/            # admin dashboard (vanilla HTML/JS/CSS)
    requirements.txt         # fastapi + uvicorn only
    Dockerfile
  nginx/                     # prod-only reverse proxy (deploy later)
  docker-compose.yml
  .env.example  .gitignore  README.md
  docs/specs/                # this spec + plan
```

- **Local run:** `uvicorn main:app` — FastAPI mounts `site/` at `/`, admin at `/admin`,
  API at `/api`. One process, no Docker needed.
- **DB: SQLite** (WAL). A salon books a few dozen appointments/day; SQLite is correct.
  **Must run with exactly 1 worker** — overlap checks rely on single-process serialization
  (`BEGIN IMMEDIATE` transaction around check+insert).
- **Timezone:** everything is local Europe/Tirane wall-clock. Times stored as
  `date TEXT (YYYY-MM-DD)` + `start_min/end_min INTEGER` (minutes from midnight). No UTC
  conversion anywhere — single-location business.

## Data model

```sql
services(id, name, category, duration_min, price_lek, description, active, sort_order)
bookings(id, created_at, date, start_min, end_min, customer_name, phone, email, note,
         status TEXT CHECK(new|confirmed|cancelled), source TEXT CHECK(web|manual),
         services_json, total_price, total_duration)
busy_blocks(id, date, start_min, end_min, label, created_at)
contact_messages(id, created_at, name, email, message, read)
settings(key, value)        -- working_hours JSON keyed by weekday 0=Mon..6=Sun
```

Seed services (demo prices, LEK — owner edits in admin):

| Kategoria | Shërbimi | Kohëzgjatja | Çmimi |
|---|---|---|---|
| Manikyr | Manikyr klasik | 45 min | 1 000 L |
| Manikyr | Manikyr me xhel | 60 min | 1 500 L |
| Manikyr | Forcim me xhel (overlay) | 75 min | 2 000 L |
| Manikyr | Zgjatim thonjsh me xhel — set i plotë | 120 min | 3 500 L |
| Manikyr | Nail art / dizajn | 15 min | 500 L |
| Manikyr | Riparim thoi | 15 min | 300 L |
| Pedikyr | Pedikyr klasik | 60 min | 1 500 L |
| Pedikyr | Pedikyr me xhel | 75 min | 2 500 L |
| Dyllë | Heqje qimesh me dyllë — vetulla | 15 min | 400 L |
| Dyllë | Heqje qimesh me dyllë — krahë | 30 min | 800 L |
| Dyllë | Heqje qimesh me dyllë — këmbë të plota | 45 min | 1 200 L |

Default working hours: Mon–Sat 09:00–19:00, Sunday closed. Editable in admin.

## Availability & booking rules

- Slot granularity **30 min**. Total appointment duration = sum of selected services'
  durations, rounded **up** to the next 30-min multiple.
- A start time T on date D is bookable iff `[T, T+duration)` fits inside working hours
  and overlaps **no** non-cancelled booking and no busy block.
- Horizon: today .. today+60 days. Lead time: start must be ≥ 60 min from now (same-day ok).
- Web bookings are created `status='new'` and **block the slot immediately** (no
  double-booking window). Owner confirms or cancels in admin; cancel frees the slot.
- Race safety: overlap check + insert inside one `BEGIN IMMEDIATE` SQLite transaction,
  single uvicorn worker.

## Public API

```
GET  /api/services                         → active services grouped by category
GET  /api/availability/days?from&to&duration   → per-day {date, open, has_slots}
GET  /api/availability/day?date&duration       → bookable start times (minutes + "HH:MM")
POST /api/bookings        {services:[ids], date, start_min, name, phone, email?, note?}
POST /api/contact         {name, email, message}        (honeypot field on both POSTs)
GET  /health
```

## Admin (owner-only, no third-party auth)

- `/admin` login (Albanian UI) → `ADMIN_USERNAME`/`ADMIN_PASSWORD` from `.env`,
  constant-time compare, in-memory login rate limit. Session = HMAC-signed expiring
  token (stdlib `hmac` + `secrets`, `SESSION_SECRET` from .env) in an httpOnly cookie.
- Tabs (vanilla JS single-page):
  - **Kalendari** — week grid 08:00–21:00; bookings (colored by status) + busy blocks;
    click empty slot → add busy block or manual booking (for WhatsApp clients);
    click booking → details + confirm/cancel.
  - **Rezervimet** — newest-first list, status filter, confirm/cancel actions.
  - **Mesazhet** — contact-form messages, mark-read.
  - **Shërbimet** — edit name/duration/price/active per service, add new.
  - **Oraret** — per-weekday open/close/closed editor.
- Admin API under `/api/admin/*`, all guarded by the session cookie:
  CRUD bookings (incl. manual), CRUD busy blocks, list/patch services, get/put
  working hours, list/patch messages, day/week agenda queries.

## WhatsApp

- `site/assets/config.js` holds `WHATSAPP_NUMBER` (placeholder `355690000000` until the
  real one exists) — every "Na shkruani në WhatsApp" CTA + a floating WhatsApp button on
  all pages builds `https://wa.me/<num>?text=<prefilled Albanian greeting>`.
- Booking success screen offers a WhatsApp link with the booking summary prefilled.

## Email notifications

- ai-futures pattern: stdlib `smtplib`, env-driven (`SMTP_HOST/PORT/USER/PASSWORD`,
  `NOTIFY_EMAILS`), sent as FastAPI background task; failure never loses the booking.
- New web booking → owner email (Albanian) with date/time/services/contact.
  New contact message → owner email. Client gets a confirmation only if they left an email.

## Rebranding rules (template → Nails Keta)

- All copy in **Albanian**. Brand: **Nails Keta**. Address: Rruga Myslym Shyri, Tiranë
  (center; Google Maps embed of central Tirana). Phone/WhatsApp placeholder. Prices in lekë.
- Every `square.site` booking link → `rezervo.html`. Webflow badge, Wayback demo footer,
  Miami photos with English text baked in (logo PNGs) → replaced; new text-logo for
  Nails Keta in template style (Roxborough CF woff is local).
- Asset hash dir `6112de64c4c76133b95ebdfd/` → `assets/`, URLs rewritten in HTML+CSS;
  missing assets pulled from the Webflow CDN; `webm` sources dropped (mp4s are local);
  gallery curated to ~16 images to keep the public repo light.

## Repo / deployment

- New **public** GitHub repo `theaifutures/nails-keta` (created via API, token-embedded
  remote — same auth pattern as the other repos). `.env` gitignored; `.env.example`
  committed; SQLite db file gitignored. **No secrets in the repo — it is public.**
- Deploy later: isolated docker-compose (backend + nginx) on a VPS, ai-futures style.
  Out of scope for this iteration; compose + Dockerfile are included and tested to build.

## Out of scope (v1)

- Client accounts / client-side cancellation (they call or WhatsApp the owner).
- SMS notifications, payments/deposits, multi-staff calendars, recurring blocks.
- Multi-language toggle (Albanian only for now).
