"""Exercise both the retained demonstration and a fresh offline ZIP in Chrome."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from zipfile import ZipFile
from io import BytesIO
from math import radians
from playwright.sync_api import expect, sync_playwright
from sweepforge.exports import build_bundle
from sweepforge.presets import examples
from sweepforge.server import Handler, StudioServer


def check(browser, path, width):
    page = browser.new_page(viewport={"width":width, "height":850}, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(path.resolve().as_uri())
    manifest = page.locator("#frozen").evaluate("el => JSON.parse(el.textContent)")
    before, after = manifest["witness"]["angleInterval"]
    jump = page.locator("#witness")
    jump.press("Enter")
    expect(jump).to_be_focused()
    assert before <= radians(float(page.locator("#phase").input_value())) <= after
    expect(page.locator("#inspection")).to_contain_text("gap ≈ -")
    detail = page.locator("#focus-obstacle")
    detail.press("Space")
    expect(detail).to_have_attribute("aria-pressed","true")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors, errors
    page.close()
    print("Read witness and focused obstacle", path.name, width)


def check_studio(browser, url, width):
    """Exercise the real check endpoint from two fixed requests."""
    low = examples()[1]
    low["request"]["budget"] = 1
    ground = examples()[1]
    ground["design"]["z"] = [22,72,66,85,30,0,0,0,0]
    ground["request"].update(components="all", linkRadiusMm=5, toolRadiusMm=0,
                              clearanceMm=0, dimensionToleranceMm=0, budget=8000,
                              obstacles=[dict(x=40,y=-4,radius=.5)])
    page = browser.new_page(viewport={"width":width, "height":850}, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.route("**/api/examples", lambda route: route.fulfill(json=[low, ground]))
    page.set_default_timeout(30000)
    page.goto(url)
    result = page.locator("#resultText")
    expect(result).to_contain_text("Raise Interval budget", timeout=30000)
    for budget in (1, 8):
        if budget == 8:
            page.locator("#budget").fill("8")
            expect(page.locator("#export")).to_be_disabled()
            page.locator("#check").press("Enter")
            expect(result).to_contain_text("Nominal overlap", timeout=30000)
        # Check the computed styles at both screen widths, including responsive overrides.
        ratios = page.locator("#resultCard").evaluate("""card => {
          const l = rgb => {
            const v=rgb.match(/[0-9.]+/g).map(Number).map(n=>n/255)
              .map(c=>c<=.04045?c/12.92:((c+.055)/1.055)**2.4);
            return v[0]*.2126+v[1]*.7152+v[2]*.0722;
          };
          const bg=l(getComputedStyle(card).backgroundColor);
          return [...card.querySelectorAll('#resultLabel,#resultText,.metrics div,#witness')]
            .filter(el=>!el.hidden).map(el=>(bg+.05)/(l(getComputedStyle(el).color)+.05));
        }""")
        assert min(ratios) >= 4.5, ratios
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#example").select_option("1")
    expect(result).to_contain_text("Bar AD", timeout=30000)
    page.locator("#witness").press("Enter")
    expect(page.locator("#witness")).to_be_focused()
    page.locator("#components").select_option("tool")
    expect(page.locator("#witness")).to_be_hidden()
    expect(page.locator("#shapeScope")).to_contain_text("excluded")
    page.locator("#check").press("Enter")
    expect(page.locator("#resultTitle")).to_contain_text("Clear across", timeout=30000)
    assert not errors, errors
    page.close()
    print("Verified Studio budget recovery, AD, point tool and result contrast",width)


def main():
    example = examples()[1]
    example["request"]["dimensionToleranceMm"] = .05
    with TemporaryDirectory() as folder, sync_playwright() as playwright:
        with ZipFile(BytesIO(build_bundle(example))) as bundle:
            html = Path(bundle.extract("offline.html", folder))
        browser = playwright.chromium.launch(channel="chrome")
        try:
            with StudioServer(("127.0.0.1",0),Handler) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    for width in (390, 1280):
                        for path in (Path("docs/index.html"), html):
                            check(browser, path, width)
                        check_studio(browser, f"http://127.0.0.1:{server.server_port}/",width)
                finally:
                    server.shutdown()
                    thread.join()
        finally:
            browser.close()


if __name__ == "__main__":
    main()
