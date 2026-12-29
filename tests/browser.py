"""Run against an isolated, locally running demo server. Mock Web Speech only."""

import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def run():
    captures = Path("var/screens")
    captures.mkdir(exist_ok=True, parents=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            downloads_path=str(captures.resolve()),
            executable_path=os.getenv("CHROMIUM"),
        )
        page = browser.new_page(
            accept_downloads=True,
            viewport={"width": 1280, "height": 900},
            reduced_motion="reduce",
        )
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.add_init_script("""window.SpeechRecognition=class {
          start(){let line='Mujhe reading room pass chahiye';
            const emit=done=>this.onresult({results:[{isFinal:done,0:{transcript:done?line:'Mujhe reading room',confidence:.96}}]});
            emit(false);this.timer=setTimeout(()=>{emit(true);this.onend()},1300)}
          abort(){clearTimeout(this.timer)}
        }""")
        page.goto("http://127.0.0.1:8000/", wait_until="networkidle")
        page.set_default_timeout(6000)

        def snap(n):
            page.screenshot(path=captures / f"{n:02}.png", animations="disabled")

        def click(name):
            page.get_by_role("button", name=name, exact=True).click()

        def answer(label):
            page.locator(".thread").get_by_role(
                "button", name=label, exact=True
            ).click()

        def send(text):
            page.get_by_label("Your message").fill(text)
            click("Send")

        snap(0)
        page.locator(".hero .mic").click()
        click("Allow for this case")
        expect(page.get_by_label("Your message")).to_have_value("Mujhe reading room")
        snap(1)
        expect(page.get_by_label("Your message")).to_have_value(
            "Mujhe reading room pass chahiye"
        )
        snap(2)
        click("Toggle speech")
        click("Send")
        expect(page.locator(".thread")).to_contain_text("take books home")
        snap(3)
        page.locator(".thread .source").first.click()
        expect(page.locator("dialog")).to_contain_text("Pathway")
        snap(4)
        click("Close")
        answer("Yes")
        expect(page.locator(".thread")).to_contain_text("have a reader card")
        send("I might have a reader card")
        expect(page.locator(".thread")).to_contain_text("won’t assume")
        snap(5)
        answer("No")
        expect(page.locator(".thread")).to_contain_text("replacement")
        snap(6)
        answer("Yes")
        expect(page.locator(".thread")).to_contain_text("Review your answers")
        send("Can you submit my application?")
        expect(page.locator(".thread")).to_contain_text("cannot decide")
        snap(7)
        click("Case file")
        page.locator(".review").scroll_into_view_if_needed()
        snap(8)
        click("Confirm & create case file")
        expect(page.locator(".final")).to_contain_text("replacement")
        page.locator("footer").scroll_into_view_if_needed()
        snap(9)
        with page.expect_download() as event:
            page.get_by_text("Download case file").click()
        assert event.value.suggested_filename == "voicebrain-case.md"
        result = page.request.get(event.value.url)
        assert result.ok and "MISSING" in result.text()
        print("Browser disk save", event.value.failure() or "completed")
        page.reload(wait_until="networkidle")
        expect(page.locator(".final")).to_be_visible()
        page.locator(".items article").first.get_by_role(
            "button", name="No", exact=True
        ).click()
        expect(page.locator(".final")).to_have_count(0)
        expect(page.locator(".items")).not_to_contain_text("Loan slip")
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.body.scrollWidth") <= 390
        page.on("dialog", lambda d: d.accept())
        click("Settings")
        click("Delete case")
        expect(page.locator(".hero")).to_be_visible()
        page.get_by_label("Language").select_option("hi")
        page.locator(".example").click()
        expect(page.locator(".thread")).to_contain_text("किताबें")
        assert not errors, errors
        click("सेटिंग")
        click("फ़ाइल हटाएँ")
        browser.close()
        print("Browser journey passed")


if __name__ == "__main__":
    run()
