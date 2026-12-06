#!/usr/bin/env python3
"""Screenshots of the built site: desktop and phone, light and dark.

Needs the Python package playwright with its Chromium. Blocks and reports
every request that is not a local file, so a third-party request fails the run.

  scripts/build-site.py /tmp/site --imprint-name "Example Name"
  scripts/preview-site.py /tmp/site /tmp/shots
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

site, shots = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
shots.mkdir(parents=True, exist_ok=True)
sizes = {"desktop": (1440, 900), "phone": (390, 844)}
pages = [p for p in ("index.html", "imprint.html") if (site / p).exists()]
foreign = []

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for page_name in pages:
        for size, (w, h) in sizes.items():
            for scheme in ("light", "dark"):
                ctx = browser.new_context(viewport={"width": w, "height": h},
                                          color_scheme=scheme, device_scale_factor=1)
                page = ctx.new_page()
                page.on("request", lambda r: None if r.url.startswith(("file:", "data:"))
                        else foreign.append(r.url))
                page.on("console", lambda m: print("console:", m.text) if m.type == "error" else None)
                page.goto((site / page_name).as_uri())
                page.wait_for_timeout(2600)
                overflow = page.evaluate(
                    "document.documentElement.scrollWidth - document.documentElement.clientWidth")
                stem = page_name.removesuffix(".html")
                target = shots / f"{stem}-{size}-{scheme}.png"
                page.screenshot(path=str(target), full_page=True)
                if stem == "index":
                    page.screenshot(path=str(shots / f"{stem}-{size}-{scheme}-top.png"))
                print(f"{target}  horizontal overflow: {overflow}px")
                ctx.close()
    browser.close()

if foreign:
    print("requests that are not local files:", *foreign, sep="\n  ")
    sys.exit(1)
print("no request left the local files")
