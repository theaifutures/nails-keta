# Removing Nails Keta completely

Nails Keta is a **fully self-contained** stack. Everything it owns is namespaced
under the `nails-keta` Docker project and the `/opt/nails-keta-project` folder.
Removing it touches **nothing** in AI Leads, AI Futures, or Business Leads.

## What it owns (and nothing else)
- Folder: `/opt/nails-keta-project`
- Containers: `nails-keta-web-1`, `nails-keta-nginx-1`
- Network: `nails-keta_default`
- Volume (all data — bookings, services, gallery images): `nails-keta_nkdata`
- Built image: `nails-keta-web`
- Published port: `8090`

It shares the **host machine** with the other stacks (same VPS) but no Docker
network, volume, container, or database. The only external dependency is the
SMTP account in its own `.env` (see "Email" below).

## Total teardown (run on the VPS, `ssh root@207.180.233.11`)
```bash
cd /opt/nails-keta-project
docker compose down -v          # stop + remove containers, network, AND the data volume
docker image rm nails-keta-web  # remove the built image (ignore error if already gone)
cd /opt && rm -rf nails-keta-project
ufw delete allow 8090/tcp       # close the port (optional)
```
After this, `docker ps`, `docker volume ls`, and `ls /opt` show no trace of Nails
Keta, and AI Leads / AI Futures are untouched and still running.

Verify nothing of the others was affected:
```bash
docker ps --format '{{.Names}}' | grep -E 'ai-leads|ai-futures'   # still listed
```

## Also remove (optional)
- Local repo: delete the `nails-keta/` folder on your machine.
- GitHub: delete the public repo `theaifutures/nails-keta`.

## Email
The live `.env` relays owner-notification email through the shared AI Leads Gmail
(`hello@ai-leads.net`). To make Nails Keta 100% standalone, replace `SMTP_USER` /
`SMTP_PASSWORD` / `NOTIFY_EMAILS` in `/opt/nails-keta-project/.env` with a
dedicated Nails Keta inbox, or blank `SMTP_PASSWORD` to disable email entirely
(the app keeps working; the owner just relies on the admin dashboard for new
bookings). Then `docker compose up -d` to apply.
