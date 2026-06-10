# -*- coding: utf-8 -*-
"""End-to-end API smoke test for Nails Keta against a running local server."""
import json
import sys
import urllib.request
from datetime import date, timedelta

BASE = "http://localhost:8077"
FAILS = []
COOKIE = {"v": ""}


def call(method, path, body=None, expect=200, admin=False):
    req = urllib.request.Request(BASE + path, method=method)
    if admin and COOKIE["v"]:
        req.add_header("Cookie", COOKIE["v"])
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, data) as r:
            ck = r.headers.get("Set-Cookie")
            if ck:
                COOKIE["v"] = ck.split(";")[0]
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or "{}")


def check(name, cond, extra=""):
    mark = "OK " if cond else "FAIL"
    print(f"[{mark}] {name} {extra}")
    if not cond:
        FAILS.append(name)


today = date.today()
# next Tuesday at least 7 days out — guaranteed open weekday inside horizon
target = today + timedelta(days=7 + ((1 - (today.weekday() + 7) % 7) % 7))
while target.weekday() == 6:
    target += timedelta(days=1)
T = target.isoformat()

# 1. services
s, services = call("GET", "/api/services")
check("services list", s == 200 and len(services) == 11, f"({len(services)} services)")
SVC = {x["name"]: x for x in services}
gel_mani = SVC["Manikyr me xhel"]["id"]       # 60 min
pedi = SVC["Pedikyr klasik"]["id"]            # 60 min -> total 120

# 2. availability days
s, days = call("GET", f"/api/availability/days?from={T}&to={T}&duration=120")
check("days endpoint", s == 200 and days[0]["open"] and days[0]["has_slots"], str(days[:1]))

# 3. day slots — expect 540 (09:00) first, last fitting 120min before 1140 = 1020 (17:00)
s, day = call("GET", f"/api/availability/day?date={T}&duration=120")
check("day slots start 09:00", s == 200 and day["slots"][0] == 540, str(day["slots"][:3]))
check("day slots last fits close", day["slots"][-1] == 1020, str(day["slots"][-3:]))

# 4. Sunday closed
sunday = target + timedelta(days=(6 - target.weekday()) % 7 or 7)
s, sun = call("GET", f"/api/availability/day?date={sunday.isoformat()}&duration=60")
check("sunday closed", s == 200 and sun["slots"] == [])

# 5. honeypot booking silently dropped
s, r = call("POST", "/api/bookings", {
    "services": [gel_mani], "date": T, "start_min": 540,
    "name": "Bot Bot", "phone": "+355690000001", "website": "spam"})
s2, day2 = call("GET", f"/api/availability/day?date={T}&duration=120")
check("honeypot dropped", s == 200 and r.get("ok") and 540 in day2["slots"])

# 6. real booking 09:00, 120 min
s, bk = call("POST", "/api/bookings", {
    "services": [gel_mani, pedi], "date": T, "start_min": 540,
    "name": "Test Kliente", "phone": "+355 69 123 4567",
    "email": "kliente@example.com", "note": "test"})
check("booking created", s == 200 and bk.get("ok") and bk["total_duration"] == 120
      and bk["total_price"] == 3000, str(bk))

# 7. slot now blocked + overlaps removed (540..660 gone, 600 overlap too)
s, day3 = call("GET", f"/api/availability/day?date={T}&duration=120")
gone = all(x not in day3["slots"] for x in (540, 570, 600, 630))
check("booked window blocked", gone and 660 in day3["slots"], str(day3["slots"][:4]))

# 8. double-booking rejected
s, dup = call("POST", "/api/bookings", {
    "services": [gel_mani], "date": T, "start_min": 600,
    "name": "Tjetra", "phone": "+355691111111"})
check("conflict 409", s == 409, str(dup))

# 9. out-of-hours rejected
s, oo = call("POST", "/api/bookings", {
    "services": [gel_mani], "date": T, "start_min": 1110,
    "name": "Von", "phone": "+355692222222"})
check("out-of-hours 409", s == 409, str(oo))

# 10. contact form
s, c = call("POST", "/api/contact", {
    "name": "Vizitore", "email": "v@example.com", "message": "Pyetje per cmimet"})
check("contact stored", s == 200 and c.get("ok"))

# 11. admin auth — wrong then right
s, _ = call("POST", "/api/admin/login", {"username": "admin", "password": "wrong"})
check("bad login 401", s == 401)
s, _ = call("POST", "/api/admin/login", {"username": "admin", "password": "changeme"})
check("login ok", s == 200 and COOKIE["v"].startswith("nk_admin="))
s, me = call("GET", "/api/admin/me", admin=True)
check("session valid", s == 200 and me["authed"])

# 12. unauthorized admin call blocked
saved = COOKIE["v"]; COOKIE["v"] = ""
s, _ = call("GET", "/api/admin/bookings", admin=True)
check("admin gated 401", s == 401)
COOKIE["v"] = saved

# 13. agenda shows booking
s, ag = call("GET", f"/api/admin/agenda?from={T}&to={T}", admin=True)
check("agenda has booking", s == 200 and len(ag["bookings"]) == 1
      and ag["bookings"][0]["service_names"] == ["Manikyr me xhel", "Pedikyr klasik"])
bid = ag["bookings"][0]["id"]

# 14. busy block hides slots
s, bl = call("POST", "/api/admin/blocks",
             {"date": T, "start_min": 660, "end_min": 780, "label": "Pushim"}, admin=True)
check("block created", s == 200 and bl.get("ok"))
s, day4 = call("GET", f"/api/availability/day?date={T}&duration=60")
check("block hides slots", 660 not in day4["slots"] and 720 not in day4["slots"]
      and 780 in day4["slots"], str(day4["slots"][:6]))

# 15. manual booking conflicts with block
s, mb = call("POST", "/api/admin/bookings", {
    "services": [gel_mani], "date": T, "start_min": 690, "name": "WhatsApp Kliente"}, admin=True)
check("manual booking conflict 409", s == 409)
s, mb = call("POST", "/api/admin/bookings", {
    "services": [gel_mani], "date": T, "start_min": 840, "name": "WhatsApp Kliente",
    "phone": "+355693333333"}, admin=True)
check("manual booking ok", s == 200 and mb.get("ok"))

# 16. cancel original booking frees the slot
s, _ = call("PATCH", f"/api/admin/bookings/{bid}", {"status": "cancelled"}, admin=True)
s, day5 = call("GET", f"/api/availability/day?date={T}&duration=60")
check("cancel frees slot", 540 in day5["slots"], str(day5["slots"][:3]))

# 17. messages list + mark read
s, msgs = call("GET", "/api/admin/messages", admin=True)
check("messages listed", s == 200 and len(msgs) >= 1 and msgs[0]["read"] == 0)
s, _ = call("PATCH", f"/api/admin/messages/{msgs[0]['id']}", {"read": True}, admin=True)
s, msgs2 = call("GET", "/api/admin/messages", admin=True)
check("message marked read", msgs2[0]["read"] == 1)

# 18. service price edit reflects publicly
s, _ = call("PATCH", f"/api/admin/services/{gel_mani}", {"price_lek": 1800}, admin=True)
s, pub = call("GET", "/api/services")
price = [x["price_lek"] for x in pub if x["id"] == gel_mani][0]
check("price edit visible", price == 1800)
call("PATCH", f"/api/admin/services/{gel_mani}", {"price_lek": 1500}, admin=True)

# 19. hours edit: close Wednesdays, check availability, revert
s, hours = call("GET", "/api/admin/hours", admin=True)
orig = json.loads(json.dumps(hours))
hours["2"] = None
s, _ = call("PUT", "/api/admin/hours", {"hours": hours}, admin=True)
wed = target + timedelta(days=(2 - target.weekday()) % 7 or 7)
s, wd = call("GET", f"/api/availability/day?date={wed.isoformat()}&duration=60")
check("closed weekday has no slots", wd["slots"] == [])
call("PUT", "/api/admin/hours", {"hours": orig}, admin=True)

# 20. static pages served
import urllib.error
for page in ("", "rezervo.html", "sherbimet.html", "galeria.html", "kontakt.html",
             "rreth-nesh.html", "admin", "assets/css/nails-keta.webflow.css"):
    try:
        with urllib.request.urlopen(BASE + "/" + page) as r:
            ok = r.status == 200
    except urllib.error.HTTPError:
        ok = False
    check(f"GET /{page or 'index'}", ok)

print()
if FAILS:
    print("FAILED:", ", ".join(FAILS))
    sys.exit(1)
print("ALL CHECKS PASSED")
