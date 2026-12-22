"""End-to-end browser check: send and receive for real, plus layout at seven widths.

    python scripts/e2e_check.py [screenshot-folder]

Uses a throwaway database and the installed Microsoft Edge.
"""

import os
import sys
import tempfile
import threading
from pathlib import Path
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright
from waitress import create_server

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app  # noqa: E402

WIDTHS = (320, 375, 430, 768, 1024, 1440, 1920)
PASSWORD = "e2e-test-pass-1"  # throwaway database only
SECRET_NAME = "salary-slip-" + "x" * 60 + ".pdf"
CONTENT = os.urandom(300_000)


def main(shots: Path) -> int:
    shots.mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp())
    base = "http://127.0.0.1:5055"
    database = f"vaultx_e2e_{uuid4().hex[:8]}"
    app = create_app({"MONGO_DB": database, "OUTBOX_FILE": temp / "outbox.log",
                      "APP_BASE_URL": base, "SMTP_HOST": ""})
    server = create_server(app, host="127.0.0.1", port=5055, threads=8)
    threading.Thread(target=server.run, daemon=True).start()
    problems: list[str] = []
    requested: list[str] = []
    expected_errors = {"410"}

    def watch(page):
        def console(message):
            if message.type in ("error", "warning") and not any(c in message.text for c in expected_errors):
                problems.append(f"console: {message.text} ({page.url})")

        page.on("console", console)
        page.on("pageerror", lambda e: problems.append(f"page error: {e}"))
        page.on("request", lambda r: requested.append(r.url + str(r.headers) + (r.post_data or "")[:2000]
                if "blob" not in r.url else r.url))
        page.on("response", lambda r: r.status >= 400 and r.status != 410
                and problems.append(f"HTTP {r.status} {r.url}"))

    def check_layout(page, name):
        for width in WIDTHS:
            page.set_viewport_size({"width": width, "height": 900})
            page.wait_for_timeout(200)
            overflow = page.evaluate("document.documentElement.scrollWidth - innerWidth")
            if overflow > 0:
                problems.append(f"{name} @ {width}px overflows by {overflow}px")
            page.screenshot(path=shots / f"{name}-{width}.png", full_page=True)
        page.set_viewport_size({"width": 1440, "height": 900})

    def create_link(page, passphrase="", downloads="5"):
        page.locator("#file").set_input_files(
            {"name": SECRET_NAME, "mimeType": "application/pdf", "buffer": CONTENT})
        page.locator("#passphrase").fill(passphrase)
        page.locator("#max_downloads").select_option(downloads)
        previous = page.locator("#link").input_value()
        page.get_by_role("button", name="Encrypt and create link").click()
        expect(page.locator("#link")).not_to_have_value(previous, timeout=20000)
        return page.locator("#link").input_value()

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge")
            sender = browser.new_page(viewport={"width": 1440, "height": 900})
            watch(sender)
            sender.goto(base)
            check_layout(sender, "landing")
            sender.get_by_role("button", name="Show what the recipient sees").click()
            expect(sender.get_by_text("Annual tax return")).to_be_visible()

            sender.goto(f"{base}/signup")
            sender.get_by_label("Full name").fill("Test Person")
            sender.get_by_label("Email address").fill("tester@vaultx.test")
            sender.get_by_label("Username").fill("tester")
            sender.locator("#password").fill(PASSWORD)
            sender.locator("#confirm_password").fill(PASSWORD)
            sender.get_by_role("button", name="Create account").click()
            sender.get_by_label("Email or username").fill("tester")
            sender.locator("#password").fill(PASSWORD)
            sender.get_by_role("button", name="Log in").click()
            expect(sender.get_by_role("heading", name="Send a file")).to_be_visible()

            link = create_link(sender)
            key = link.split("#")[1]
            expect(sender.locator(".link-row").first).to_contain_text(SECRET_NAME)

            # A separate browser with no account receives the file.
            visitor = browser.new_context(accept_downloads=True).new_page()
            watch(visitor)
            visitor.goto(link)
            expect(visitor.get_by_role("heading", name=SECRET_NAME)).to_be_visible()
            expect(sender.locator("#live")).to_contain_text("was just opened", timeout=10000)
            with visitor.expect_download() as info:
                visitor.get_by_role("button", name="Download file").click()
            if Path(info.value.path()).read_bytes() != CONTENT:
                problems.append("received bytes differ from what was sent")
            expect(sender.locator("#live")).to_contain_text("was just downloaded", timeout=10000)
            expect(sender.locator(".link-row").first).to_contain_text("1 of 5 downloads")
            check_layout(sender, "dashboard")
            check_layout(visitor, "receive")

            # Passphrase: wrong one opens nothing and costs no download.
            locked = create_link(sender, passphrase="open sesame", downloads="1")
            visitor.goto(locked)
            expect(visitor.get_by_text("A locked file for you")).to_be_visible()
            visitor.locator("#passphrase").fill("wrong words")
            visitor.get_by_role("button", name="Unlock").click()
            expect(visitor.get_by_text("Wrong passphrase")).to_be_visible(timeout=20000)
            visitor.locator("#passphrase").fill("open sesame")
            visitor.get_by_role("button", name="Unlock").click()
            expect(visitor.get_by_role("heading", name=SECRET_NAME)).to_be_visible(timeout=20000)
            with visitor.expect_download() as info:
                visitor.get_by_role("button", name="Download file").click()
            if Path(info.value.path()).read_bytes() != CONTENT:
                problems.append("passphrase file differs")
            visitor.reload()
            expect(visitor.get_by_text("reached its download limit")).to_be_visible()

            # Cancelling updates the recipient's open page by itself.
            third = create_link(sender)
            visitor.goto(third)
            expect(visitor.get_by_role("button", name="Download file")).to_be_visible()
            row = sender.locator(".link-row").first
            row.get_by_role("button", name="Cancel link").click()
            row.get_by_role("button", name="Cancel link").click()  # confirm
            expect(visitor.get_by_text("The sender cancelled this link.")).to_be_visible(timeout=10000)
            expect(row).to_contain_text("Cancelled")
            row.get_by_role("button", name="Remove").click()
            expect(sender.locator(".link-row")).to_have_count(2)

            visitor.goto(link.split("#")[0])
            expect(visitor.get_by_role("heading", name="Incomplete link")).to_be_visible()

            sender.goto(f"{base}/settings")
            check_layout(sender, "settings")
            sender.set_viewport_size({"width": 375, "height": 800})
            sender.get_by_role("button", name="Menu").click()
            sender.get_by_role("button", name="Log out").click()
            expect(sender.get_by_text("You are logged out.")).to_be_visible()
            browser.close()

        # The promise that matters: neither the key nor the file name ever reached the server.
        if any(key in r or SECRET_NAME in r for r in requested):
            problems.append("the key or file name was sent to the server")
        stored = str(list(app.extensions["mongo"][database].shares.find()))
        if key in stored or SECRET_NAME in stored:
            problems.append("the key or file name is in the database")
    finally:
        app.extensions["mongo"].drop_database(database)
        server.close()

    print("\n".join(problems) or "All journeys passed; no overflow, console or HTTP errors.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "instance/screenshots")))
