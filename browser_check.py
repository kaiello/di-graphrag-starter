"""Optional Chromium checks against the published app with synthetic r2 active."""
from playwright.sync_api import expect, sync_playwright


def delayed_response(page, endpoint):
    # Hold one real parsed response at the point where app.js awaits it.
    page.evaluate("""path => {
        const original = window.fetch;
        let held;
        window.held = new Promise(resolve => {held = resolve});
        window.fetch = async (...args) => {
            const res = await original(...args);
            if (args[0] === path && res.ok) {
                window.fetch = original;
                const data = await res.json();
                res.json = async () => {
                    await new Promise(resolve => {window.resume = resolve; held()});
                    return data;
                };
            }
            return res;
        };
    }""", "/v1/" + endpoint)
    page.get_by_role("button", name="sensor offset", exact=True).click()
    page.evaluate("""() => Promise.race([window.held, new Promise((_, reject) =>
        setTimeout(() => reject(new Error("Response was never held")), 5000))])""")
    page.locator("#text").fill("")
    page.evaluate("""async () => {
        window.resume();
        await new Promise(requestAnimationFrame);
    }""")
    expect(page.locator("#results")).to_have_text("Enter a search term.")
    expect(page.locator("#verified")).to_be_empty()
    expect(page.locator(".passage, blockquote, #detail code, #detail a")).to_have_count(0)


def check(browser, width, height):
    page = browser.new_page(viewport={"width": width, "height": height})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8765/")
    expect(page.locator("#verified")).to_contain_text("Verified")
    expect(page.locator(".passage")).to_have_count(2)
    page.locator("#route").select_option("graph")
    field = page.locator("#text")
    field.fill("indicator drift")
    page.get_by_role("button", name="Search", exact=True).click()
    expect(page.locator("blockquote")).to_have_text("indicator drift: see sensor offset.")
    with page.expect_response("**/v1/evidence") as response:
        page.get_by_role("button", name="Definition").click()
    reopened = response.value.json()
    assert reopened["source"] == "fixtures/input/mica-r2.pdf#page=3"
    assert reopened["printed_label"] == "A-2" and reopened["physical_page"] == 3
    expect(page.locator("blockquote")).to_have_text(reopened["quote"])
    expect(page.locator("dd").nth(1)).to_have_text("3")
    expect(page.locator("dd").nth(2)).to_have_text("A-2")
    page.locator("summary").click()
    expect(page.locator("code").first).to_have_text(reopened["evidence_id"])
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    field.fill("unmatched")
    field.press("Enter")
    expect(page.locator("#count")).to_have_text("0 results")
    expect(page.locator("blockquote")).to_have_count(0)
    field.fill("  ")
    field.press("Enter")
    assert not field.evaluate("e => e.validity.valid")
    for endpoint in ("search", "evidence"):
        delayed_response(page, endpoint)
    page.get_by_role("button", name="field check", exact=True).click()
    expect(page.locator("blockquote")).to_contain_text("Field check")
    for status, expected in ((404, "Citation unavailable"), (503, "Verification failed")):
        page.route("**/v1/evidence", lambda r: r.fulfill(status=status, body="{}"), times=1)
        with page.expect_response("**/v1/evidence") as failed:
            page.get_by_role("button", name="sensor offset", exact=True).click()
        assert failed.value.status == status
        expect(page.locator("#detail")).to_contain_text(expected)
        expect(page.locator("blockquote")).to_have_count(0)
        expect(page.locator("#verified")).to_be_empty()
        # Restore a real verified quote before injecting the next failure.
        page.get_by_role("button", name="field check", exact=True).click()
        expect(page.locator("blockquote")).to_contain_text("Field check")

    def changed_line(route):
        actual = route.fetch()
        route.fulfill(response=actual, json={**actual.json(), "line": 99})

    page.route("**/v1/evidence", changed_line, times=1)
    page.get_by_role("button", name="sensor offset", exact=True).click()
    expect(page.locator("#detail")).to_contain_text("Citation unavailable")
    expect(page.locator("blockquote")).to_have_count(0)
    assert not errors, errors
    page.close()
    print(f"PASS {width}x{height} real r2 graph and reopen, empty, delayed responses, simulated 404/503 and locator change")


if __name__ == "__main__":
    with sync_playwright() as client:
        chromium = client.chromium.launch()
        print("Chromium", chromium.version)
        for size in ((1366, 900), (390, 844)):
            check(chromium, *size)
        chromium.close()
