"""Робить знімки веб-версії UpTrack у розмірі телефона.

Використання: python scripts/screenshot.py URL ТЕКА
"""

import sys
import time

from playwright.sync_api import sync_playwright

url, out = sys.argv[1], sys.argv[2]

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 412, "height": 915}, device_scale_factor=1.5)
    for _ in range(60):
        try:
            page.goto(url, wait_until="load", timeout=5000)
            break
        except Exception:
            time.sleep(2)
    time.sleep(8)
    page.screenshot(path=f"{out}/1-start.jpg", type="jpeg", quality=80)
    # Перевірка запускається автоматично (UPTRACK_AUTOCHECK=1); чекаємо на результат
    time.sleep(110)
    page.screenshot(path=f"{out}/2-results.jpg", type="jpeg", quality=80)
    # Вкладки нижньої панелі: Версії, Зміни, Джерела, Налаштування (4 рівні частини)
    for n, (x, name) in enumerate([(154, "history"), (257, "sources"), (360, "settings")], 3):
        page.mouse.click(x, 880)
        time.sleep(3)
        page.screenshot(path=f"{out}/{n}-{name}.jpg", type="jpeg", quality=80)
    browser.close()
