# Nails Keta — Implementation Plan (2026-06-10)

Executes the design in `2026-06-10-nails-keta-design.md`. Each step has a verify check.

## 1. Scaffold + assets
- Create `nails-keta/` tree; git init; commit spec.
- Copy local mirror assets → `site/assets/`; scan the 5 reference HTML files + the
  Webflow CSS for every referenced asset; download missing ones from
  `cdn.prod.website-files.com`; rewrite hash-dir + CDN URLs → `assets/`.
- **Verify:** no `cdn.prod.website-files.com`, `square.site`, or hash-dir references left
  in site HTML/CSS; all `assets/...` paths resolve to files on disk.

## 2. Albanian site (5 pages rebranded + rezervo)
- index → Kreu; about → rreth-nesh; services → sherbimet; gallery → galeria (curated);
  contact → kontakt. All copy Albanian, Nails Keta brand, Tirana address + map, lekë.
- New `rezervo.html` booking wizard (template aesthetic): services multi-select →
  day grid (60-day horizon, availability colored) → slot pick → contact form → success.
- WhatsApp: `assets/config.js`, floating button, CTAs.
- **Verify:** open each page over the local server; grep for leftover English/Miami strings.

## 3. Backend
- `db.py` (schema + seed), `availability.py` (pure slot math), `auth.py`,
  `emailer.py`, `main.py` (static mount + public API + admin API).
- **Verify:** unit-style smoke via curl: services list, day availability, booking create,
  overlap rejected, busy block hides slots, contact message stored.

## 4. Admin dashboard
- `admin_static/` login + app (tabs: Kalendari, Rezervimet, Mesazhet, Shërbimet, Oraret).
- **Verify:** login session works; week calendar renders bookings + blocks; manual block
  and manual booking create; confirm/cancel updates list + frees slot on cancel.

## 5. Email + compose
- SMTP background notifications; Dockerfile + docker-compose + nginx conf.
- **Verify:** with SMTP unset, booking still succeeds and logs "skipping notification";
  `docker compose config` parses.

## 6. End-to-end + repo
- Full flow locally: rezervo → slot disappears → admin sees booking → cancel → slot back.
- Create public repo `theaifutures/nails-keta` via API; push; confirm on GitHub.
