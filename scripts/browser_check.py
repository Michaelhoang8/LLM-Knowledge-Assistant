"""Opens the built site, uses it like a person would, on a computer and on a phone.

  python scripts/browser_check.py http://localhost:8000/
  FILM=docs/media/handbook-desk.webp python scripts/browser_check.py http://localhost:8000/
"""

import io
import os
import sys

from playwright.sync_api import sync_playwright

base = sys.argv[1].rstrip("/") + "/"


def look(page, width):
    wrong = []
    page.on("pageerror", lambda e: wrong.append(str(e)))
    page.goto(base)
    page.fill("#q", "How many hours of advanced sick leave can I request?")
    page.click("text=Send it")
    page.wait_for_selector("text=240 hours of advanced sick leave")
    assert page.locator(".page").count() == 5
    page.fill("#q", "How do I bake sourdough bread?")
    page.click("text=Send it")
    page.wait_for_selector("text=The handbook doesn’t say")
    assert page.evaluate("document.documentElement.scrollWidth") <= width
    page.goto(base + "tide.html")
    page.locator("#months").focus()
    for _ in range(3):
        page.keyboard.press("PageUp")
    assert "month" in page.inner_text("#when") or "yr" in page.inner_text("#when")
    page.fill("#mine", "Lunch costs $9 on Fridays.")
    assert page.inner_text("#rows mark") == "$9"
    page.click("#tabs >> text=A price")
    assert page.locator("#lines li").count() >= 5
    assert page.evaluate("document.documentElement.scrollWidth") <= width
    assert not wrong, wrong


def film(browser, path):
    from PIL import Image
    frames, page = [], browser.new_page(viewport={"width": 1080, "height": 700})

    def shoot(n, wait=70):
        for _ in range(n):
            frames.append(Image.open(io.BytesIO(page.screenshot(type="jpeg", quality=92))).convert("RGB").resize((900, 583)))
            page.wait_for_timeout(wait)
    page.goto(base)
    page.wait_for_timeout(700)
    for part in ["How many hours", " of advanced", " sick leave", " can I request?"]:
        page.type("#q", part)
        shoot(2)
    page.evaluate("scrollTo({top: 330})")
    shoot(3)
    page.click("text=Send it")
    shoot(16, 40)
    page.evaluate("document.querySelector('.results').scrollIntoView({behavior: 'smooth'})")
    shoot(12)
    page.goto(base + "tide.html")
    page.evaluate("scrollTo({top: 170})")
    shoot(34)
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=[110] * (len(frames) - 1) + [1800], loop=0, quality=62, method=5)
    print(path, os.path.getsize(path) // 1024, "KB", len(frames), "frames")


with sync_playwright() as p:
    browser = p.chromium.launch()
    for width, height in ((1280, 900), (390, 844)):
        look(browser.new_page(viewport={"width": width, "height": height}), width)
        print(f"{width} wide: fine")
    if os.environ.get("FILM"):
        film(browser, os.environ["FILM"])
    browser.close()
