# Nails Keta

Website + booking system for **Nails Keta**, a nail salon in central Tirana, Albania.
Albanian-language site (cloned from a Webflow beauty template), with a custom-built
availability/booking engine and an owner-only admin dashboard — no third-party
booking service, no Google login, no external dependencies beyond SMTP.

## What's inside

```
site/        static public site (sq): index, rreth-nesh, sherbimet, galeria, kontakt, rezervo
backend/     FastAPI app: serves the site, the booking API and /admin
  admin_static/   owner dashboard (vanilla JS, Albanian UI)
nginx/       reverse proxy config for deployment
docs/specs/  design spec + implementation plan
tools/       asset pipeline used to build the template clone
```

## Features

- **Online booking** (`/rezervo.html`): pick services (durations & prices included),
  see only genuinely free days/times (30-min slots), book instantly. Double-booking
  is impossible — conflict checks run in a SQLite transaction.
- **Owner admin** (`/admin`): week calendar of bookings + busy blocks, one-click
  confirm/cancel, manual bookings for WhatsApp clients, busy-block creation,
  contact-message inbox, service price/duration editor, working-hours editor.
- **WhatsApp everywhere**: floating button + CTAs deep-link to the salon's WhatsApp
  (number configured in `site/assets/js/config.js`).
- **Email notifications**: owner gets an email per new booking/contact message;
  clients get a confirmation if they leave an email. Configured via `.env`, optional.

## Easiest way to run (Windows)

Double-click **`START NAILS KETA.bat`**. It installs dependencies the first time,
starts the server, and opens both the site and the admin in your browser:

- Site:  http://localhost:8000
- Admin: http://localhost:8000/admin  (`admin` / `changeme`)

Close the black server window to stop it.

> The booking calendar and the admin dashboard only work while this server is
> running — opening the `.html` files directly (double-clicking them) shows the
> design but cannot load availability or the admin, because those need the backend.

## Run locally (manual)

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --port 8000
# site:  http://localhost:8000
# admin: http://localhost:8000/admin   (admin / changeme by default)
```

**Important:** run with a single uvicorn worker (the default). Booking conflict
checks rely on single-process SQLite serialization.

## Turn on email notifications

Copy `.env.example` to `.env` and fill `SMTP_*`. To use the shared AI Leads
Gmail relay, set `SMTP_HOST=smtp.gmail.com`, `SMTP_USER=hello@ai-leads.net`,
paste that account's app password into `SMTP_PASSWORD`, and put the owner's
inbox in `NOTIFY_EMAILS`. Until a password is set, the app runs normally and
just skips sending. `.env` is gitignored — never commit it (this repo is public).

## Run with Docker

```bash
cp .env.example .env   # set ADMIN_PASSWORD + SESSION_SECRET at minimum
docker compose up -d --build
# http://localhost:8080
```

## Configuration

- `.env` — admin credentials, session secret, SMTP (see `.env.example`).
- `site/assets/js/config.js` — WhatsApp number, phone, email, address shown on the site.
- Working hours/services/prices — edit in the admin, stored in SQLite (`data/`).

## Data persistence

All data — services, prices, working hours, bookings, contact messages, and
gallery images — lives in **one SQLite database** (`data/nails-keta.db`) plus the
uploaded gallery files in `data/gallery/`. Nothing is hard-coded: the Services
and Gallery pages render from the database, so admin edits show immediately and a
customer booking never removes a service.

- **Locally**, the database is a file under `data/` that survives restarts. It is
  only ever reset if that file is manually deleted.
- **On the VPS**, `data/` is a Docker **named volume** (`nkdata`). Container
  restarts, rebuilds, and redeploys (`git pull` + `docker compose up -d --build`)
  do **not** touch the volume, so all bookings/services/images persist. The DB is
  only lost if you explicitly remove the volume (`docker volume rm`).
- First run seeds 11 services + a starter gallery; after that the admin owns the data.

## Timezone

Everything is local Europe/Tirane wall-clock time. Times are stored as
`(date, minutes-from-midnight)` — no UTC anywhere, by design (single-location business).
