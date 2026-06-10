# -*- coding: utf-8 -*-
import pathlib, sys, urllib.request, json
from playwright.sync_api import sync_playwright
BASE="http://localhost:8077"; SHOTS=pathlib.Path("c:/Users/andue/Downloads/somewhere_there's_skills/nails-keta/.shots")
SEED_IMG="c:/Users/andue/Downloads/somewhere_there's_skills/nails-keta/site/assets/img/marble_nails.jpg"
FAILS=[]
def check(n,c,e=""):
    print(f"[{'OK ' if c else 'FAIL'}] {n} {e}");
    if not c: FAILS.append(n)
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={"width":1366,"height":900})
    errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))

    # --- Services page dynamic ---
    pg.goto(BASE+"/sherbimet.html", wait_until="networkidle")
    pg.wait_for_selector(".nk-svc-cat", timeout=8000)
    cats=[c.inner_text() for c in pg.locator(".nk-svc-cat .heading-41").all()]
    check("services categories", set(["Manikyr","Pedikyr","Dyllë"]).issubset(set(cats)), str(cats))
    body=pg.inner_text("#nk-services-list").replace(" "," ").replace(" "," ")
    check("classic manicure shown w/ price+duration", "Manikyr klasik" in body and "1 000 L" in body and "45 min" in body)
    pg.screenshot(path=str(SHOTS/"dyn-sherbimet.png"), full_page=True)

    # --- Services reflect admin changes (add via API -> appears) ---
    CK={"v":""}
    def api(method,path,body=None):
        req=urllib.request.Request(BASE+path, method=method)
        if CK["v"]: req.add_header("Cookie",CK["v"])
        data=None
        if body is not None: data=json.dumps(body).encode(); req.add_header("Content-Type","application/json")
        with urllib.request.urlopen(req,data) as r:
            ck=r.headers.get("Set-Cookie")
            if ck: CK["v"]=ck.split(";")[0]
            return json.loads(r.read())
    api("POST","/api/admin/login",{"username":"admin","password":"changeme"})
    sv=api("POST","/api/admin/services",{"name":"Parafine duarsh","category":"Ekstra","duration_min":20,"price_lek":700})
    pg.goto(BASE+"/sherbimet.html", wait_until="networkidle"); pg.wait_for_selector(".nk-svc-cat")
    check("new service appears on Services page", "Parafine duarsh" in pg.inner_text("#nk-services-list"))
    api("DELETE","/api/admin/services/"+str(sv["id"]))
    pg.goto(BASE+"/sherbimet.html", wait_until="networkidle"); pg.wait_for_selector(".nk-svc-cat")
    check("deleted service gone from Services page", "Parafine duarsh" not in pg.inner_text("#nk-services-list"))

    # --- Gallery page dynamic + lightbox ---
    pg.goto(BASE+"/galeria.html", wait_until="networkidle")
    pg.wait_for_selector(".gallery-thumbnail", timeout=8000)
    n=pg.locator(".gallery-thumbnail").count()
    check("gallery thumbnails rendered", n==16, f"({n})")
    pg.locator(".gallery-lightbox").first.click(); pg.wait_for_timeout(400)
    check("lightbox opens", pg.locator(".nk-lightbox.open").count()==1)
    pg.screenshot(path=str(SHOTS/"dyn-galeria-lightbox.png"))
    pg.locator(".nk-lb-close").click(); pg.wait_for_timeout(200)
    check("lightbox closes", pg.locator(".nk-lightbox.open").count()==0)

    # --- Rezervo header black + no overlap ---
    pg.goto(BASE+"/rezervo.html", wait_until="networkidle"); pg.wait_for_selector(".nk-svc")
    h=pg.locator(".nk-book-hero .heading-25")
    color=h.evaluate("e=>getComputedStyle(e).color")
    check("rezervo header is black", color in ("rgb(26, 26, 26)","rgb(0, 0, 0)"), color)
    hero_bottom=pg.locator(".nk-book-hero").bounding_box(); step1=pg.locator("#nk-step-services").bounding_box()
    check("no overlap (wizard below header)", step1["y"] >= hero_bottom["y"]+hero_bottom["height"]-2, f"hero_b={hero_bottom['y']+hero_bottom['height']:.0f} step1={step1['y']:.0f}")
    pg.screenshot(path=str(SHOTS/"dyn-rezervo.png"), full_page=False)

    # --- Admin gallery tab: upload + delete ---
    pg.goto(BASE+"/admin", wait_until="networkidle")
    pg.fill("#login-user","admin"); pg.fill("#login-pass","changeme"); pg.click("#login-form button")
    pg.wait_for_selector("#view-app",state="visible"); pg.wait_for_timeout(600)
    pg.click("#tabs button[data-tab='gallery']"); pg.wait_for_timeout(800)
    before=pg.locator("#gal-grid .gal-cell").count()
    check("admin gallery shows seeded images", before==16, f"({before})")
    pg.set_input_files("#gal-file", SEED_IMG)
    pg.fill("#gal-caption","Provë admin")
    pg.click("#gal-upload"); pg.wait_for_timeout(2500)
    after=pg.locator("#gal-grid .gal-cell").count()
    check("admin upload adds a cell", after==before+1, f"({before}->{after})")
    pg.screenshot(path=str(SHOTS/"dyn-admin-gallery.png"))
    # delete the one we added (last cell)
    pg.once("dialog", lambda d: d.accept())
    pg.locator("#gal-grid .gal-cell").last.locator("button").click()
    pg.wait_for_timeout(1500)
    check("admin delete removes cell", pg.locator("#gal-grid .gal-cell").count()==before)

    check("no JS errors", not errs, str(errs[:3]))
    b.close()
print()
print("FAILED: "+", ".join(FAILS) if FAILS else "ALL DYNAMIC CHECKS PASSED")
sys.exit(1 if FAILS else 0)
