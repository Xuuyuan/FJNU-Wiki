"""Run against a built site: python tests/search_browser.py site [--channel chrome]."""
import argparse
import functools
import http.server
import json
import re
import threading
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect

CASES = [
    ("校园网", "service/network/", "cn-use"),
    ("校园网怎么连", "service/network/", "cn-use"),
    ("六级加分", "study/exam/", "cet-comprehensive-bonus"),
    ("六级怎么加分", "study/exam/", "cet-comprehensive-bonus"),
    ("宿舍电费", "live/living/", "utility-payment"),
    ("转专业", "study/improve/", "change-major-requirements"),
    ("校园跑", "study/physical-fitness/", "campus-running"),
    ("乐跑", "study/physical-fitness/", "campus-running"),
    ("打印", "service/facilities/", "print-shop"),
    ("医保", "live/hospital/", "insurance"),
    ("四级报名", "study/exam/", "cet-registration-rules"),
    ("补考", "study/system/", "me-fee"),
    ("CET-4", "study/exam/", "cet-test"),
    ("WiFi", "service/network/", "eduroam-wifi"),
]


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("site", type=Path)
    parser.add_argument("--channel")
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    site = args.site.resolve()
    handler = functools.partial(QuietHandler, directory=str(site.parent))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/{site.name}/"
    reports = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(channel=args.channel, headless=True)
            for width in [1280, 390]:
                page = browser.new_page(viewport={"width": width, "height": 844})
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(base + "study/exam/")
                if width < 960:
                    page.locator('label.md-header__button[for="__search"]').click()
                field = page.locator("input.md-search__input")
                expect(field).to_be_enabled()
                for query, path, anchor in CASES:
                    field.fill(query)
                    field.press("ArrowRight")  # Material observes keyup.
                    links = page.locator(".md-search-result__link")
                    page.wait_for_timeout(500)
                    expect(links.first).to_have_attribute("href", re.compile(re.escape(path)))
                    expected = page.locator(f'.md-search-result__link[href*="{path}"][href$="#{anchor}"]')
                    expect(expected.first).to_be_attached()
                    # Wait for this query's highlights to finish rendering.
                    page.wait_for_timeout(300)
                    hrefs = links.evaluate_all("xs => xs.slice(0, 6).map(x => x.href)")
                    assert any(urlsplit(url).fragment == anchor for url in hrefs), (query, hrefs)
                    reports.append({"width": width, "query": query, "first": hrefs[0], "anchor": anchor})

                field.fill("zzzznonexistentfjnu")
                field.press("ArrowRight")
                expect(page.locator(".md-search-result__meta")).to_have_text("没有找到符合条件的结果")
                # Exercise Chinese composition completion and a section click.
                field.dispatch_event("compositionstart")
                field.fill("宿舍电费")
                field.dispatch_event("compositionend", {"data": "宿舍电费"})
                field.press("ArrowRight")
                target = page.locator('.md-search-result__link[href$="#utility-payment"]')
                expect(target.first).to_be_visible()
                if args.screenshots:
                    args.screenshots.mkdir(parents=True, exist_ok=True)
                    page.screenshot(path=str(args.screenshots / f"search-{width}.png"))
                target.first.click()
                page.wait_for_function("location.hash === '#utility-payment'")
                expect(page.locator("#utility-payment")).to_be_visible()
                assert not errors, errors
                page.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    print(json.dumps(reports, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
