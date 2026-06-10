import pathlib
from playwright.sync_api import sync_playwright
BASE="http://localhost:8077"; SHOTS=pathlib.Path("c:/Users/andue/Downloads/somewhere_there's_skills/nails-keta/.shots")
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={"width":1440,"height":900})
    pg.goto(BASE+"/",wait_until="networkidle"); pg.wait_for_timeout(1500)
    pg.screenshot(path=str(SHOTS/"final-home.png"))
    pg.goto(BASE+"/rezervo.html",wait_until="networkidle"); pg.wait_for_selector(".nk-svc")
    pg.locator(".nk-svc",has_text="Manikyr me xhel").first.click()
    pg.wait_for_timeout(900); pg.screenshot(path=str(SHOTS/"final-rezervo.png"))
    pg.goto(BASE+"/sherbimet.html",wait_until="networkidle"); pg.wait_for_timeout(800)
    pg.screenshot(path=str(SHOTS/"final-sherbimet.png"),full_page=False)
    b.close()
print("done")
