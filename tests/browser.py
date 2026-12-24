"""Exercise only the disposable Docker demo started in CI."""
import json
import subprocess
from playwright.sync_api import sync_playwright


def exercise(page, password):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(12000)
    page.goto("http://127.0.0.1:18763")

    def click(name):
        page.get_by_role("button", name=name, exact=True).first.click()

    click("English")
    page.reload()
    page.locator("[type=password]").fill(password)
    click("Sign in")
    page.locator("select option:checked").filter(has_text="DEMO-001").first.wait_for(state="attached")
    page.get_by_text("Pending review", exact=True).wait_for()
    for width in (320, 390, 1280, 390):
        page.set_viewport_size({"width": width, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth") == width
    note = page.locator("#manual-module textarea").first
    note.fill("模拟资料 · Review 123")
    click("中文")
    assert note.input_value() == "模拟资料 · Review 123"
    click("English")
    assert note.input_value() == "模拟资料 · Review 123"
    click("Review")
    draft = page.locator("#drafts-module")
    draft.get_by_role("button", name="Edit", exact=True).click()
    draft.get_by_role("button", name="Confirm", exact=True).click()
    page.get_by_text("No pending drafts").wait_for()
    page.on("dialog", lambda dialog: dialog.accept())
    with page.expect_download() as event:
        click("FHIR R4")
    file = event.value
    assert file.suggested_filename == "labs.fhir.json"
    data = json.loads(file.path().read_text(encoding="utf8"))
    assert len(data["entry"]) == 4
    assert "DEMO-001" not in str(data)
    assert not errors, errors
    return data


if __name__ == "__main__":
    from fhir.resources.bundle import Bundle
    logs = subprocess.check_output(["docker", "compose", "logs", "--no-color", "demo"], text=True)
    password = logs.split("Synthetic demo only | doctor | ")[-1].splitlines()[0].strip()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        Bundle.parse_obj(exercise(browser.new_page(locale="zh-CN"), password))
        browser.close()
