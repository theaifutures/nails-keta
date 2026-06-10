# -*- coding: utf-8 -*-
"""Browser-level UI test for Nails Keta: public pages, booking wizard, admin."""
import pathlib
import sys
from datetime import date, timedelta

from playwright.sync_api import sync_playwright

BASE = "http://localhost:8077"
SHOTS = pathlib.Path(__file__).resolve().parents[1] / ".shots"
SHOTS.mkdir(exist_ok=True)
FAILS = []


def check(name, cond, extra=""):
    print(f"[{'OK ' if cond else 'FAIL'}] {name} {extra}")
    if not cond:
        FAILS.append(name)


with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1366, "height": 900})

    # --- home: logos decode, fab present, no console errors
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE + "/", wait_until="networkidle")
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_timeout(2500)
    # only visible images count — lazy ones outside the viewport never load by design
    bad = page.evaluate("""Array.from(document.images)
        .filter(i => i.offsetParent !== null && i.complete && i.naturalWidth === 0)
        .map(i => i.src.split('/').pop())""")
    check("home images all decode", not bad, str(bad))
    page.evaluate("window.scrollTo(0, 0)")
    check("whatsapp fab", page.locator(".nk-wa-fab").count() == 1)
    fab_href = page.locator(".nk-wa-fab").get_attribute("href")
    check("fab href wa.me", fab_href.startswith("https://wa.me/355"), fab_href)
    page.screenshot(path=str(SHOTS / "pw-home.png"), full_page=True)

    # --- all pages load without js errors + no english leftovers visible
    for path in ("rreth-nesh.html", "sherbimet.html", "galeria.html", "kontakt.html"):
        page.goto(BASE + "/" + path, wait_until="networkidle")
        body = page.inner_text("body")
        check(f"{path} no Miami text", "Miami" not in body and "Aventura" not in body)
    page.screenshot(path=str(SHOTS / "pw-sherbimet.png"), full_page=True)

    # --- booking wizard end-to-end
    page.goto(BASE + "/rezervo.html", wait_until="networkidle")
    page.wait_for_selector(".nk-svc", timeout=8000)
    check("wizard services rendered", page.locator(".nk-svc").count() == 11,
          f"({page.locator('.nk-svc').count()})")
    # select gel manicure + classic pedicure
    page.locator(".nk-svc", has_text="Manikyr me xhel").first.click()
    page.locator(".nk-svc", has_text="Pedikyr klasik").first.click()
    check("total shows", page.locator("#nk-total").is_visible()
          and "2" in page.locator("#nk-total-dur").inner_text())
    # pick a free day ~2 weeks out
    target = date.today() + timedelta(days=14)
    while target.weekday() == 6:
        target += timedelta(days=1)
    # navigate month if needed
    if target.month != date.today().month:
        page.click("#nk-next")
    page.wait_for_timeout(800)
    day_cells = page.locator(".nk-day:not(.off):not(.closed):not(.full)")
    check("free days exist", day_cells.count() > 0, f"({day_cells.count()})")
    # click cell with target day number
    day_cells.filter(has_text=str(target.day)).first.click()
    page.wait_for_selector(".nk-slot", timeout=8000)
    slots_before = page.locator(".nk-slot").count()
    check("slots listed", slots_before > 0, f"({slots_before})")
    chosen = page.locator(".nk-slot").nth(2)
    chosen_label = chosen.inner_text()
    chosen.click()
    check("form visible", page.locator("#nk-step-form").is_visible())
    page.fill("#nk-name", "Playwright Kliente")
    page.fill("#nk-phone", "+355 69 555 0000")
    page.fill("#nk-note", "test nga browseri")
    page.screenshot(path=str(SHOTS / "pw-wizard.png"), full_page=True)
    page.click("#nk-submit")
    page.wait_for_selector("#nk-success", state="visible", timeout=8000)
    sumtext = page.locator("#nk-summary").inner_text()
    check("success summary", "Manikyr me xhel" in sumtext and chosen_label in sumtext, sumtext.replace("\n", " | "))
    wa = page.locator("#nk-wa-confirm").get_attribute("href")
    check("success WA link", wa.startswith("https://wa.me/355"))
    page.screenshot(path=str(SHOTS / "pw-success.png"), full_page=True)

    # --- admin
    page.goto(BASE + "/admin", wait_until="networkidle")
    page.wait_for_selector("#view-login", state="visible")
    page.fill("#login-user", "admin")
    page.fill("#login-pass", "changeme")
    page.click("#login-form button")
    page.wait_for_selector("#view-app", state="visible", timeout=8000)
    check("admin login works", True)
    page.wait_for_timeout(1200)
    # calendar should show the booking made above if in current week — go to its week
    weeks_ahead = (target - date.today()).days // 7 + 1
    for _ in range(3):
        if page.locator(".cal-ev", has_text="Playwright").count():
            break
        page.click("#cal-next")
        page.wait_for_timeout(700)
    check("booking visible on calendar", page.locator(".cal-ev", has_text="Playwright").count() >= 1)
    page.screenshot(path=str(SHOTS / "pw-admin-cal.png"), full_page=True)
    # open booking, confirm it
    page.locator(".cal-ev", has_text="Playwright").first.click()
    page.wait_for_selector("#panel", state="visible")
    if page.locator("#panel button", has_text="Konfirmo").count():
        page.locator("#panel button", has_text="Konfirmo").click()
        page.wait_for_timeout(800)
        check("confirm via panel", page.locator(".cal-ev.confirmed", has_text="Playwright").count() >= 1)
    # bookings tab shows it
    page.click("#tabs button[data-tab='bookings']")
    page.wait_for_timeout(800)
    check("bookings tab lists it", page.locator(".card", has_text="Playwright").count() >= 1)
    # services tab renders 11 rows
    page.click("#tabs button[data-tab='services']")
    page.wait_for_timeout(800)
    check("services tab rows", page.locator("#svc-list .svc-row").count() == 12)  # header + 11
    # hours tab renders 7 rows
    page.click("#tabs button[data-tab='hours']")
    page.wait_for_timeout(800)
    check("hours tab rows", page.locator(".hours-row").count() == 7)
    page.screenshot(path=str(SHOTS / "pw-admin-services.png"), full_page=True)

    check("no page JS errors", not errors, str(errors[:3]))
    browser.close()

print()
if FAILS:
    print("FAILED:", ", ".join(FAILS))
    sys.exit(1)
print("ALL UI CHECKS PASSED")
