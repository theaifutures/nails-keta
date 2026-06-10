# -*- coding: utf-8 -*-
import pathlib, sys
from playwright.sync_api import sync_playwright
BASE = "http://localhost:8077"
SHOTS = pathlib.Path(__file__).resolve().parents[1] / ".shots"
FAILS = []
def check(n, c, e=""):
    print(f"[{'OK ' if c else 'FAIL'}] {n} {e}")
    if not c: FAILS.append(n)
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1366, "height": 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    for path in ["", "rreth-nesh.html", "sherbimet.html", "galeria.html", "kontakt.html", "rezervo.html"]:
        pg.goto(BASE + "/" + path, wait_until="networkidle")
        nav = pg.locator(".nk-nav")
        check(f"/{path or 'index'} nav present & at top", nav.count() == 1 and nav.bounding_box()["y"] == 0)
        check(f"/{path or 'index'} nav has 6 links+cta", pg.locator(".nk-nav-links a").count() == 6)
        brand = pg.locator(".nk-nav-brand")
        check(f"/{path or 'index'} brand->index", brand.get_attribute("href") == "index.html")
    # active state on sherbimet
    pg.goto(BASE + "/sherbimet.html", wait_until="networkidle")
    active = pg.locator(".nk-nav-links a.active")
    check("active link = Shërbimet", active.count() == 1 and active.first.inner_text() == "Shërbimet")
    # clicking brand from a subpage returns home
    pg.goto(BASE + "/kontakt.html", wait_until="networkidle")
    pg.locator(".nk-nav-brand").click()
    pg.wait_for_load_state("networkidle")
    check("brand click returns home", pg.url.rstrip("/").endswith("8077") or pg.url.endswith("index.html"), pg.url)
    # nav is sticky after scroll
    pg.goto(BASE + "/", wait_until="networkidle")
    pg.evaluate("window.scrollTo(0, 1400)")
    pg.wait_for_timeout(400)
    check("nav sticky after scroll", pg.locator(".nk-nav").bounding_box()["y"] == 0)
    pg.evaluate("window.scrollTo(0,0)")
    pg.screenshot(path=str(SHOTS / "nav-home.png"))
    # mobile hamburger
    mob = b.new_page(viewport={"width": 390, "height": 800})
    mob.goto(BASE + "/", wait_until="networkidle")
    check("mobile toggle visible", mob.locator(".nk-nav-toggle").is_visible())
    check("mobile links hidden initially", mob.locator(".nk-nav-links").bounding_box()["height"] < 5)
    mob.locator(".nk-nav-toggle").click()
    mob.wait_for_timeout(500)
    check("mobile links open on tap", mob.locator(".nk-nav-links").bounding_box()["height"] > 50)
    mob.screenshot(path=str(SHOTS / "nav-mobile.png"))
    # rezervo hero shortened -> wizard near top
    pg.goto(BASE + "/rezervo.html", wait_until="networkidle")
    pg.wait_for_selector(".nk-svc", timeout=8000)
    wiz_y = pg.locator("#nk-step-services").bounding_box()["y"]
    check("rezervo wizard visible high on page", wiz_y < 900, f"(y={wiz_y:.0f})")
    check("no JS errors", not errs, str(errs[:2]))
    b.close()
print()
print("FAILED: " + ", ".join(FAILS) if FAILS else "ALL NAV CHECKS PASSED")
sys.exit(1 if FAILS else 0)
