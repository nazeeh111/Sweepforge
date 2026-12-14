"""Exercise both the retained demonstration and a fresh offline ZIP in Chrome."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from io import BytesIO
from math import radians
from playwright.sync_api import expect, sync_playwright
from sweepforge.exports import build_bundle
from sweepforge.presets import examples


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


def main():
    example = examples()[1]
    example["request"]["dimensionToleranceMm"] = .05
    with TemporaryDirectory() as folder, sync_playwright() as playwright:
        with ZipFile(BytesIO(build_bundle(example))) as bundle:
            html = Path(bundle.extract("offline.html", folder))
        browser = playwright.chromium.launch(channel="chrome")
        try:
            for width in (390, 1280):
                for path in (Path("docs/index.html"), html):
                    check(browser, path, width)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
