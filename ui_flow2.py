from playwright.sync_api import sync_playwright

URL = "http://localhost:8502/"

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 400, "height": 850})
    pg.goto(URL)
    pg.wait_for_timeout(8000)
    pg.get_by_placeholder("Tanyakan apa saja").fill("ULANG_UJI")
    pg.keyboard.press("Enter")
    pg.wait_for_timeout(40000)
    pg.screenshot(path="/home/user/tests/v3_done.png", full_page=True)
    b.close()
    print("ok")
