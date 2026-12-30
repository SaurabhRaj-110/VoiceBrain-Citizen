"""Production build against local pilot. Fake audio device and cloud transport, real worklet."""

import os
import secrets

from playwright.sync_api import expect, sync_playwright


def run():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.getenv("CHROMIUM"),
            headless=os.getenv("VERIFY_DOWNLOAD") != "1",
            args=[
                "--use-fake-device-for-media-stream",
                "--use-fake-ui-for-media-stream",
            ],
        )
        p = browser.new_page(
            viewport={"width": 390, "height": 844}, reduced_motion="reduce"
        )
        p.set_default_timeout(7500)
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))

        def click(label):
            p.get_by_role("button", name=label, exact=True).click()

        def open_page():
            p.goto("http://127.0.0.1:8000/", wait_until="networkidle")

        p.add_init_script(
            """window.turns=[];window.addEventListener('voicebrain:turn',e=>window.turns.push(e.detail))"""
        )
        open_page()
        for width in (360, 768, 1440, 390):
            p.set_viewport_size({"width": width, "height": 844})
            assert p.evaluate("document.body.scrollWidth") <= width
        click("Read a document")
        p.get_by_label("Document", exact=True).set_input_files(
            {
                "name": "notice.txt",
                "mimeType": "text/plain",
                "buffer": b"Photos <script>alert()</script>",
            }
        )
        expect(p.locator("dialog .preview")).to_contain_text("<script>")
        click("Close")
        p.get_by_role("button", name="Registration fee").press("Enter")
        expect(p.locator(".thread")).to_contain_text("₹100")
        assert p.evaluate("window.turns[0].metrics.turn_ms") >= 0
        p.locator(".source").first.click()
        expect(p.locator("dialog")).to_contain_text("Registration fee Rs. 100")
        click("Close")
        click("Start checklist")
        click("Yes")
        click("No")
        click("Yes")
        click("Case file")
        click("Confirm & create case file")
        link = p.get_by_text("Download case file")
        expect(link).to_be_visible()
        if os.getenv("VERIFY_DOWNLOAD") == "1":
            from pathlib import Path
            from tempfile import TemporaryDirectory
            from zipfile import ZipFile

            with TemporaryDirectory() as folder:
                with p.expect_download() as event:
                    p.get_by_role("link", name="Save Word document (.docx)").click()
                assert event.value.suggested_filename == "voicebrain-case.docx"
                path = Path(folder) / "case.docx"
                event.value.save_as(path)
                with ZipFile(path) as word:
                    body = word.read("word/document.xml")
                    assert (
                        b"MISSING" in body
                        and b"Address proof" in body
                        and b"gplp.up.gov.in" in body
                    )
                print("Headed Chromium saved and reopened DOCX")
        doc = p.request.get(link.evaluate("el=>el.href"))
        assert doc.ok and "gplp.up.gov.in" in doc.text() and "MISSING" in doc.text()
        p.reload(wait_until="networkidle")
        expect(p.locator(".final")).to_be_visible()
        click("Chat")
        p.add_init_script(
            """window.SpeechRecognition=class {start(){this.onerror()} abort(){}}"""
        )
        p.reload(wait_until="networkidle")
        click("Chat")
        click("Tap to speak")
        click("Allow for this case")
        expect(p.get_by_role("alert")).to_contain_text("Voice unavailable")
        p.get_by_label("Your message").fill("typed alternative")
        expect(p.get_by_role("button", name="Send", exact=True)).to_be_enabled()

        def config(route):
            response = route.fetch()
            route.fulfill(
                response=response,
                json={**response.json(), "stt": "gemini", "tts": "elevenlabs"},
            )

        p.route("**/api/config", config)
        p.add_init_script("""window.framesSent=0;if(!sessionStorage.getItem("scribe"))
        window.WebSocket=class {
          readyState=1;bufferedAmount=0;
          constructor(){setTimeout(()=>this.onopen(),20)}
          send(x){
            if(typeof x==='string'){
              if(!JSON.parse(x).rate) this.onmessage({data:new ArrayBuffer(24000)})
            }else if(x.byteLength){window.framesSent++}
            else this.onmessage({data:JSON.stringify({text:'edit me',unclear:false})})
          }
          close(){this.readyState=3}
        }""")
        p.reload(wait_until="networkidle")
        click("Chat")
        click("Repeat")
        click("Interrupt and speak")
        p.wait_for_function("window.framesSent >= 2")
        expect(p.locator(".partial")).to_contain_text("after you stop")
        click("Stop listening")
        expect(p.get_by_label("Your message")).to_have_value("edit me")
        p.get_by_label("Your message").fill("changed")
        expect(p.get_by_label("Your message")).to_have_value("changed")
        p.unroute("**/api/config")

        def live(route):
            response = route.fetch()
            route.fulfill(response=response, json={**response.json(), "stt": "scribe"})

        p.route("**/api/config", live)
        p.evaluate("sessionStorage.setItem('scribe','yes')")
        p.add_init_script("""window.WebSocket=class {
          readyState=1;bufferedAmount=0;
          constructor(){setTimeout(()=>this.onopen(),5)}
          send(x){if(typeof x!=='string'&&x.byteLength)this.onmessage({data:JSON.stringify({partial:true,text:"live draft"})})}
          close(){this.readyState=3}
        }""")
        p.reload(wait_until="networkidle")
        click("Chat")
        click("Tap to speak")
        expect(p.locator(".partial")).to_contain_text("live draft")
        expect(p.get_by_role("button", name="Send", exact=True)).to_be_disabled()
        p.keyboard.press("Escape")
        expect(p.locator(".partial")).to_have_count(0)
        click("Menu")
        click("Sign in")
        click("Create account")
        name = "test-" + secrets.token_hex(5)
        password = secrets.token_urlsafe(20)

        def credentials():
            p.locator("[name=username]").fill(name)
            p.locator("[name=password]").fill(password)

        credentials()
        click("Create account")
        p.locator(".example").click()
        expect(p.locator(".thread")).to_contain_text("photocopy")
        click("Settings")
        click("Sign out")
        expect(p.locator(".hero")).to_be_visible()
        click("Menu")
        click("Sign in")
        credentials()
        click("Sign in")
        expect(p.locator("dialog")).to_have_count(0)
        click("Menu")
        expect(p.locator("dialog .entry")).to_have_count(1)
        p.locator("dialog .entry button").first.click()
        expect(p.locator(".thread")).to_contain_text("photocopy")
        assert not errors, errors
        browser.close()
        print("Pilot browser journey passed")


if __name__ == "__main__":
    run()
