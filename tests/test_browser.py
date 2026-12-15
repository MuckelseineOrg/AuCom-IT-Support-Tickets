"""Browser tests for flows a request test cannot see: parallel edits in the
ticket dialog, the image preview of the report form, the pop-up for new
cases and conditional fields in the onboarding form.

Optional: they run only where Playwright and a browser are installed and
are skipped otherwise (CI included). Locally:

    pip install playwright && python -m playwright install chromium
    python -m pytest tests/test_browser.py

PLAYWRIGHT_CHANNEL=msedge uses the installed Edge instead.
"""
import json
import os
import threading
import time
import urllib.request

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

from werkzeug.serving import make_server  # noqa: E402

import core  # noqa: E402

# Taken at import: the conftest guard against real webhooks patches urlopen
# per test, but these calls only reach the local test server.
_urlopen = urllib.request.urlopen

PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")


@pytest.fixture(scope="module")
def base_url():
    """The app on a free local port, in this process and on its test DB."""
    server = make_server("127.0.0.1", 0, core.app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        try:
            b = p.chromium.launch(channel=os.environ.get("PLAYWRIGHT_CHANNEL") or None)
        except Exception as exc:  # no browser installed
            pytest.skip(f"Kein Browser für Playwright: {exc}")
        yield b
        b.close()


@pytest.fixture()
def page(browser):
    page = browser.new_page()
    yield page
    page.close()


def _api(base_url, method, path, body=None):
    req = urllib.request.Request(
        base_url + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json"})
    with _urlopen(req) as r:
        return json.loads(r.read() or b"null")


def _ticket(base_url, ticket_id, bucket="offen"):
    for day in _api(base_url, "GET", "/api/tickets?bucket=" + bucket).values():
        for t in day:
            if t["id"] == ticket_id:
                return t
    return None


def _until(condition, timeout=5.0):
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "Bedingung nicht erreicht"
        time.sleep(0.1)


def test_dialog_ueberschreibt_keine_parallelen_aenderungen(base_url, page):
    t = _api(base_url, "POST", "/api/tickets", {"message": "Parallel", "error": "Parallel"})
    page.goto(base_url + "/dashboard")
    page.wait_for_function(f"!!findTicket('{t['id']}')")
    page.evaluate(f"openTicketModal('{t['id']}')")
    page.wait_for_selector("#sec-deadline input")
    # Someone else saves solution and steps while the dialog is open.
    _api(base_url, "PATCH", f"/api/tickets/{t['id']}", {
        "loesung": "Lösung von A",
        "schritte": [{"id": "a1", "text": "Schritt von A", "done": False}]})
    page.fill("#sec-deadline input", "2027-01-15")
    page.dispatch_event("#sec-deadline input", "change")
    _until(lambda: _ticket(base_url, t["id"]).get("deadline") == "2027-01-15")
    page.evaluate("closeModal()")
    page.wait_for_timeout(500)

    after = _ticket(base_url, t["id"])
    assert after["loesung"] == "Lösung von A"
    assert [s["text"] for s in after["schritte"]] == ["Schritt von A"]


def _meldeformular(base_url, page):
    page.add_init_script("localStorage.setItem('ticketHinweis:lokal',"
                         " new Date().toISOString().slice(0, 7))")
    page.goto(base_url + "/mitarbeiter")
    page.evaluate("closeDialog('hinweisDialog')")


def test_meldeformular_vorschau_entspricht_dem_versand(base_url, page):
    _meldeformular(base_url, page)
    files = [{"name": f"b{i}.png", "mimeType": "image/png", "buffer": PNG} for i in range(6)]
    page.set_input_files("#bilder", files)
    assert page.locator("#message .att-thumb").count() == page.evaluate("editorContent().files.length") == 5
    assert page.is_visible("#errorBox")

    page.evaluate("editor.textContent = ''")
    big = {"name": "gross.png", "mimeType": "image/png", "buffer": PNG + b"0" * (5 * 1024 * 1024)}
    page.set_input_files("#bilder", [files[0], big, files[1]])
    assert page.locator("#message .att-thumb").count() == page.evaluate("editorContent().files.length") == 2


def test_meldeformular_bild_an_der_textstelle(base_url, page):
    _meldeformular(base_url, page)
    page.click("#message")
    page.keyboard.type("Outlook startet nicht")
    page.keyboard.press("Enter")
    page.wait_for_timeout(100)  # selectionchange runs async
    page.set_input_files("#bilder", [{"name": "a.png", "mimeType": "image/png", "buffer": PNG}])
    page.keyboard.type("Danach diese Meldung")
    page.click("#message .att-thumb button")  # removed again ...
    page.click("#message")
    page.keyboard.press("End")
    page.wait_for_timeout(100)
    page.set_input_files("#bilder", [{"name": "b.png", "mimeType": "image/png", "buffer": PNG}])
    assert page.evaluate("editorContent().text") == "Outlook startet nicht\nDanach diese Meldung[Bild 1]"

    page.select_option("#typ", "Fehler")
    page.click("#submitBtn")
    page.wait_for_selector("#successView:not(.hidden)")
    t = max((x for day in _api(base_url, "GET", "/api/tickets").values() for x in day),
            key=lambda x: x["nr"])
    # multipart sends line breaks as CRLF, as with the former textarea
    assert t["nachricht"].replace("\r\n", "\n") == "Outlook startet nicht\nDanach diese Meldung[Bild 1]"
    assert len(t["bilder"]) == 1 and t["fehler"] == "Outlook startet nicht"


def test_nachricht_zeigt_bilder_an_ihrer_stelle(base_url, page):
    page.goto(base_url + "/mitarbeiter")
    html = page.evaluate("messageWithImages('a [Bild 1] <b> [Bild 3]', ['x1'], '/api/bilder/')")
    assert html.count("<img") == 1 and 'src="/api/bilder/x1"' in html
    assert "[Bild 3]" in html and "&lt;b&gt;" in html
    assert page.evaluate("unplacedImages('[Bild 2] und [Bild 2]', ['a', 'b', 'c'])") == ["a", "c"]
    assert page.evaluate("unplacedImages('', ['a'])") == ["a"]


def test_meldeformular_hinweis_beim_tippen_neben_dem_feld(base_url, page):
    _meldeformular(base_url, page)
    hint = page.locator("#feldHinweis")
    page.click("#fehler")
    assert not hint.is_visible()  # empty: the grey text is in the field
    page.keyboard.type("Outlook")
    assert hint.is_visible() and hint.inner_text() == "z.B. Drucker offline"
    field, box = page.locator("#fehler").bounding_box(), hint.bounding_box()
    assert box["x"] >= field["x"] + field["width"] and abs(box["y"] - field["y"]) < 2
    page.keyboard.press("Control+A")
    page.keyboard.press("Backspace")
    assert not hint.is_visible()

    page.click("#message")
    page.keyboard.type("Drucker")
    assert hint.is_visible() and hint.inner_text().startswith("Was ist passiert?")
    page.click("h1")  # field left
    assert not hint.is_visible()

    page.set_viewport_size({"width": 500, "height": 800})  # no room on the right
    page.click("#geraet")
    page.keyboard.type("PC-1")
    field, box = page.locator("#geraet").bounding_box(), hint.bounding_box()
    assert box["y"] + box["height"] <= field["y"]


def test_anhang_oeffnet_als_popup(base_url, page):
    _meldeformular(base_url, page)
    # An existing image, and a missing file whose thumbnail falls back to the PDF icon.
    page.evaluate("document.body.insertAdjacentHTML('beforeend',"
                  " attThumbs(['Logo_Primary_Light.png', 'fehlt.png'], '/static/img/'))")
    page.wait_for_function("document.querySelectorAll('.att-thumbs img')[1].src.endsWith('pdf.svg')")
    page.locator(".att-thumbs img").nth(0).click()
    assert page.is_visible("#attViewer img[src='/static/img/Logo_Primary_Light.png']")
    assert len(page.context.pages) == 1
    page.keyboard.press("Escape")
    assert not page.is_visible("#attViewer")

    page.locator(".att-thumbs img").nth(1).click()
    assert page.is_visible("#attViewer iframe[src='/static/img/fehlt.png']")
    page.mouse.click(5, 5)  # beside the attachment
    assert not page.is_visible("#attViewer")


def test_popup_und_zaehler_melden_neuen_fall_ohne_neuladen(base_url, page):
    page.goto(base_url + "/offboarding")
    page.wait_for_function("/^\\d+$/.test(document.getElementById('count-offboarding').textContent)")
    before = int(page.inner_text("#count-offboarding"))
    _api(base_url, "POST", "/api/offboarding", {"name": "Popup Test", "austrittsdatum": "2027-01-01"})
    page.wait_for_function("document.getElementById('count-offboarding').textContent"
                           f" === '{before + 1}'", timeout=15000)
    page.wait_for_selector("#tn-overlay[open]", timeout=15000)
    assert "Popup Test" in page.inner_text("#tn-overlay")


def _seen(page, kind):
    page.wait_for_function(f"localStorage.getItem('tn_seen_{kind}') !== null")


def test_popup_auf_startseite_und_dashboard(base_url, page):
    # The dashboard has taken the stock of every kind once.
    page.goto(base_url + "/dashboard")
    for kind in ("ticket", "onboarding", "offboarding"):
        _seen(page, kind)
    _api(base_url, "POST", "/api/tickets", {"message": "x", "fehler": "Neues Ticket"})
    _api(base_url, "POST", "/api/onboarding", {"antworten": {
        "vorname": "Nur", "nachname": "Onboarding", "geburtsdatum": "1990-01-01",
        "startdatum": "2027-02-01", "job_titel": "Engineer", "abteilung": "Marketing",
        "vorgesetzter": "Chef", "epicor_ref": "x", "notebook": ["Normales office Notebook"],
        "zubehoer": ["Maus"], "headset": "Nein", "arbeitsplatz": "Bestehend",
        "m365_lizenz": "Exchange Online (Nur Mailing)"}})
    # Not on "Nicht lösbar" and "Erledigte Aufgaben".
    for path in ("/archiv", "/aufgaben"):
        page.goto(base_url + path)
        page.wait_for_timeout(6000)
        assert not page.locator("#tn-overlay[open]").count()
    # The start page announces tickets and onboardings alike.
    page.goto(base_url + "/")
    page.wait_for_selector("#tn-overlay[open]", timeout=12000)
    text = page.inner_text("#tn-overlay")
    assert "Neues Ticket" in text and "Nur Onboarding" in text
    # The dashboard announces an offboarding, and not again what the start
    # page already showed.
    _api(base_url, "POST", "/api/offboarding", {"name": "Nur Offboarding", "austrittsdatum": "2027-01-01"})
    page.goto(base_url + "/dashboard")
    page.wait_for_selector("#tn-overlay[open]", timeout=12000)
    text = page.inner_text("#tn-overlay")
    assert "Nur Offboarding" in text and "Neues Ticket" not in text


def test_onboarding_bedingte_felder(base_url, page):
    sel = lambda fid: f'.form-group[data-fid="{fid}"]'  # noqa: E731
    form = _api(base_url, "GET", "/api/onboarding/form")
    form.append({"id": "zub_was", "label": "Welches Zubehör?", "typ": "text", "pflicht": True,
                 "optionen": [], "bedingung": {"feld": "zubehoer", "wert": "Sonstiges"}})
    form.append({"id": "akku", "label": "Ersatzakku?", "typ": "text", "pflicht": False,
                 "optionen": [], "bedingung": {"feld": "headset_typ", "wert": "In Ear - Kabellos"}})
    _api(base_url, "PUT", "/api/onboarding/form", {"felder": form})

    page.goto(base_url + "/onboarding/neu")
    assert not page.is_visible(sel("headset_typ"))
    page.check(sel("headset") + ' input[value="Ja"]')
    assert page.is_visible(sel("headset_typ"))
    # behind a multi-select
    assert not page.is_visible(sel("zub_was"))
    page.check(sel("zubehoer") + ' input[value="Maus"]')
    page.check(sel("zubehoer") + ' input[value="Sonstiges"]')
    assert page.is_visible(sel("zub_was"))
    # a chain disappears with its hidden trigger
    page.check(sel("headset_typ") + ' input[value="In Ear - Kabellos"]')
    assert page.is_visible(sel("akku"))
    page.check(sel("headset") + ' input[value="Nein"]')
    assert not page.is_visible(sel("akku"))

def test_onboarding_checkliste_abarbeiten(base_url, page):
    answers = {"vorname": "Lea", "nachname": "Klick", "geburtsdatum": "1990-01-01",
               "startdatum": "2027-02-01", "job_titel": "Engineer", "abteilung": "Marketing",
               "vorgesetzter": "Chef", "epicor_ref": "x", "notebook": ["Normales office Notebook"],
               "zubehoer": ["Maus"], "headset": "Nein", "arbeitsplatz": "Bestehend",
               "m365_lizenz": "Exchange Online (Nur Mailing)"}
    nid = _api(base_url, "POST", "/api/onboarding", {"antworten": answers})["id"]
    page.goto(base_url + "/onboarding")
    page.wait_for_selector(".row")
    assert page.locator(".row select").count() == 1  # assignee only, no status dropdown
    page.click(".row")
    page.wait_for_selector("#erl-0-0")
    assert "Lea" in page.inner_text("#modalBody")  # form answers stay visible
    page.check("#erl-0-0")
    page.fill("#notiz-0", "Konto angelegt")
    page.click(".savebar .btn")
    page.wait_for_selector(".row .status-badge")
    _until(lambda: _onboarding(base_url, nid)["tasks"][0]["schritte"][0] is True)
    o = _onboarding(base_url, nid)
    assert o["tasks"][0]["notiz"] == "Konto angelegt"
    assert o["status"] == "Neu"  # one step is not a finished task yet

    page.click(".row")
    page.wait_for_selector("#erl-0")
    page.check("#erl-0")  # ticks all steps of the task
    page.click(".savebar .btn")
    _until(lambda: _onboarding(base_url, nid)["status"] == "In Bearbeitung")
    page.wait_for_function("document.querySelector('.row .status-badge').textContent === 'In Bearbeitung'")


def _onboarding(base_url, nid):
    return next(o for o in _api(base_url, "GET", "/api/onboarding") if o["id"] == nid)

def test_popup_bleibt_bei_grossem_unveraendertem_bestand_still(base_url, page):
    # B02: more than 5,000 cases; repeated polls of the same stock must not
    # announce any of them again.
    stock = {"ticket": [{"id": f"t{i}", "datum": "2026-12-01T08:00:00+00:00", "bearbeiter": "",
                         "typ": "Fehler", "fehler": f"F{i}", "nutzer": "x", "nachricht": ""}
                        for i in range(5001)],
             "onboarding": [], "offboarding": []}
    page.route("**/api/vorgaenge/kurz", lambda r: r.fulfill(
        status=200, content_type="application/json", body=json.dumps(stock)))
    page.goto(base_url + "/dashboard")
    _seen(page, "ticket")
    page.wait_for_timeout(11000)  # two more polls
    assert not page.locator("#tn-overlay[open]").count()

    stock["ticket"].append({"id": "neu", "datum": "2026-12-02T08:00:00+00:00", "bearbeiter": "",
                            "typ": "Fehler", "fehler": "Ganz neu", "nutzer": "x", "nachricht": ""})
    page.wait_for_selector("#tn-overlay[open]", timeout=12000)
    text = page.inner_text("#tn-overlay")
    assert "Ganz neu" in text and "F0" not in text


# ---- Dashboard after design C: detail area docked next to the list ----

def _dashboard(base_url, page, width=1440, query=""):
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(base_url + "/dashboard" + query)
    page.wait_for_selector("#ticketsContainer .ticket")


def _row(ticket_id):
    return f'#ticketsContainer .ticket[data-id="{ticket_id}"]'


def _open_id(page):
    return page.evaluate("modalState && modalState.id")


def test_detailbereich_dockt_an_wechselt_und_schliesst(base_url, page):
    a = _api(base_url, "POST", "/api/tickets", {"message": "A", "fehler": "Drucker A",
                                                 "ansprechpartner": "Ole Brandt"})
    b = _api(base_url, "POST", "/api/tickets", {"message": "B", "fehler": "Monitor B"})
    _dashboard(base_url, page)
    assert page.locator(".col-head").is_visible()  # table while nothing is open

    page.click(_row(a["id"]) + " .ticket-subject")
    assert page.is_visible("#mainContent.split #ticketModal.docked")
    assert page.evaluate("!document.querySelector('#ticketModal').matches(':modal')")
    assert page.get_attribute(_row(a["id"]), "aria-current") == "true"
    head = page.inner_text("#modalHead")
    for text in ("Ticketersteller:", "Ansprechpartner: Ole Brandt"):
        assert text in head
    # Status, Bearbeiter, Art and Priorität are fields in the detail view.
    assert page.locator("#sec-felder select").count() == 4
    assert not page.locator(".col-head").is_visible()

    page.click(_row(b["id"]) + " .ticket-subject")  # another ticket: content changes
    page.wait_for_function(f"modalState && modalState.id === '{b['id']}'")
    assert page.is_visible("#mainContent.split")
    assert "Ansprechpartner:" not in page.inner_text("#modalHead")
    assert page.get_attribute(_row(a["id"]), "aria-current") is None

    page.click(_row(b["id"]) + " .ticket-subject")  # same ticket again: closes
    page.wait_for_function("!modalState")
    assert not page.is_visible("#ticketModal")
    assert page.locator("#mainContent.split").count() == 0

    page.click(_row(a["id"]) + " .ticket-subject")
    page.wait_for_function("!!modalState")
    page.keyboard.press("Escape")
    page.wait_for_function("!modalState")
    assert page.evaluate("document.activeElement.dataset.id") == a["id"]

    page.keyboard.press("Enter")  # on the focused row
    page.wait_for_function(f"modalState && modalState.id === '{a['id']}'")
    page.click("#modalHead .modal-close")
    page.wait_for_function("!modalState")


def test_felder_in_der_detailansicht_und_angaben_in_der_zeile(base_url, page):
    a = _api(base_url, "POST", "/api/tickets", {"message": "A", "fehler": "Drucker A"})
    b = _api(base_url, "POST", "/api/tickets", {"message": "B", "fehler": "Monitor B"})
    _dashboard(base_url, page)
    # All fields at their default: the row shows no infos and no dropdowns.
    assert page.locator(_row(a["id"]) + " select").count() == 0
    assert page.inner_text(_row(a["id"]) + " .ticket-infos") == ""
    page.click(_row(a["id"]) + " .ticket-subject")
    page.wait_for_function("!!modalState")
    page.select_option('#sec-felder [data-feld="status"]', "In Arbeit")
    _until(lambda: _ticket(base_url, a["id"])["status"] == "In Arbeit")
    page.select_option('#sec-felder [data-feld="prioritaet"]', "Hoch")
    _until(lambda: _ticket(base_url, a["id"])["prioritaet"] == "Hoch")
    page.wait_for_function(
        f"document.querySelector('{_row(a['id'])} .ticket-infos').innerText.includes('Hoch')")
    infos = page.inner_text(_row(a["id"]) + " .ticket-infos")
    assert "Status: In Arbeit" in infos and "Priorität: Hoch" in infos and "Bearbeiter" not in infos
    assert _open_id(page) == a["id"]
    # A filter that hides the open ticket leaves the detail area open.
    page.fill("#ticketSearch", "Monitor")
    assert page.locator(_row(a["id"])).count() == 0
    assert page.is_visible("#ticketModal.docked") and _open_id(page) == a["id"]


def test_nicht_loesbar_felder_im_detail_und_wieder_oeffnen(base_url, page):
    a = _api(base_url, "POST", "/api/tickets", {"message": "A", "fehler": "Scanner A"})
    _api(base_url, "PATCH", f"/api/tickets/{a['id']}", {"status": "Nicht lösbar"})
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(base_url + "/archiv")
    page.wait_for_selector(_row(a["id"]))
    # Like the dashboard: no dropdowns in the row, "Nicht lösbar" is the default.
    assert page.locator(_row(a["id"]) + " select").count() == 0
    assert page.inner_text(_row(a["id"]) + " .ticket-infos") == ""
    page.click(_row(a["id"]) + " .ticket-subject")
    page.wait_for_function("!!modalState")
    assert page.locator("#sec-felder select").count() == 4
    page.select_option('#sec-felder [data-feld="prioritaet"]', "Hoch")
    _until(lambda: _ticket(base_url, a["id"], "archiv")["prioritaet"] == "Hoch")
    # A new status reopens the ticket: it leaves the page, the detail closes.
    page.select_option('#sec-felder [data-feld="status"]', "In Arbeit")
    _until(lambda: _ticket(base_url, a["id"])["status"] == "In Arbeit")
    page.wait_for_function("!modalState")
    page.wait_for_selector(_row(a["id"]), state="detached")


def test_erledigte_aufgaben_wie_nicht_loesbar(base_url, page):
    a = _api(base_url, "POST", "/api/tickets", {"message": "A", "fehler": "Konto anlegen", "typ": "Aufgabe"})
    _api(base_url, "PATCH", f"/api/tickets/{a['id']}", {"status": "Erledigt"})
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(base_url + "/aufgaben")
    page.wait_for_selector(_row(a["id"]))
    # "Erledigt" and "Aufgabe" are the defaults here: no infos in the row.
    assert page.inner_text(_row(a["id"]) + " .ticket-infos") == ""
    page.click(_row(a["id"]) + " .ticket-subject")
    page.wait_for_selector("#ticketModal.docked")
    assert page.locator("#sec-felder select").count() == 4
    page.fill("#sec-loesung textarea", "Lizenz zugewiesen")
    page.press("#sec-loesung textarea", "Tab")
    _until(lambda: _ticket(base_url, a["id"], "aufgaben")["loesung"] == "Lizenz zugewiesen")
    page.select_option('#sec-felder [data-feld="status"]', "Offen")
    _until(lambda: _ticket(base_url, a["id"])["status"] == "Offen")
    page.wait_for_function("!modalState")
    page.wait_for_selector(_row(a["id"]), state="detached")


def test_rueckfrage_bei_ungesendetem_kommentar_beim_wechsel(base_url, page):
    a = _api(base_url, "POST", "/api/tickets", {"message": "A", "fehler": "Drucker A"})
    b = _api(base_url, "POST", "/api/tickets", {"message": "B", "fehler": "Monitor B"})
    _dashboard(base_url, page)
    page.click(_row(a["id"]) + " .ticket-subject")
    page.fill("#sec-comments .comment-text", "Noch nicht gesendet")
    page.once("dialog", lambda d: d.dismiss())  # "Abbrechen"
    page.click(_row(b["id"]) + " .ticket-subject")
    page.wait_for_timeout(300)
    assert _open_id(page) == a["id"]
    assert page.input_value("#sec-comments .comment-text") == "Noch nicht gesendet"
    page.once("dialog", lambda d: d.accept())
    page.click(_row(b["id"]) + " .ticket-subject")
    page.wait_for_function(f"modalState && modalState.id === '{b['id']}'")


def test_schmales_fenster_oeffnet_dialog_und_dockt_beim_verbreitern(base_url, page):
    a = _api(base_url, "POST", "/api/tickets", {"message": "A", "fehler": "Drucker A"})
    _dashboard(base_url, page, width=1100)
    page.click(_row(a["id"]) + " .ticket-subject")
    page.wait_for_function("!!modalState")
    assert page.evaluate("document.querySelector('#ticketModal').matches(':modal')")
    assert page.locator("#mainContent.split").count() == 0
    page.fill("#sec-comments .comment-text", "getippt")
    page.set_viewport_size({"width": 1440, "height": 900})
    page.wait_for_selector("#ticketModal.docked")
    assert page.evaluate("!document.querySelector('#ticketModal').matches(':modal')")
    assert page.input_value("#sec-comments .comment-text") == "getippt"
    page.set_viewport_size({"width": 1100, "height": 900})
    page.wait_for_function("document.querySelector('#ticketModal').matches(':modal')")


def test_statusfilter_als_aufklappfeld(base_url, page):
    a = _api(base_url, "POST", "/api/tickets", {"message": "A", "fehler": "Drucker A"})
    _api(base_url, "POST", "/api/tickets", {"message": "B", "fehler": "Monitor B"})
    _api(base_url, "PATCH", f"/api/tickets/{a['id']}", {"status": "Wartet"})
    _dashboard(base_url, page)
    page.click("details.filter-section:has(#statusFilters) > summary")
    page.check('#statusFilters input[data-value="Wartet"]')
    assert page.locator("#ticketsContainer .ticket").count() == 1
    page.click("h1")  # beside the drop-down
    field = page.locator("details.filter-section:has(#statusFilters)")
    assert field.get_attribute("open") is None
    assert field.evaluate("d => getComputedStyle(d.querySelector('summary')).fontWeight") == "700"


def test_link_aus_teams_oeffnet_angedockt(base_url, page):
    a = _api(base_url, "POST", "/api/tickets", {"message": "A", "fehler": "Drucker A"})
    _dashboard(base_url, page, query=f"?ticket={a['id']}")
    page.wait_for_selector("#ticketModal.docked")
    assert _open_id(page) == a["id"]


def test_erledigt_im_detailbereich_schliesst_ihn(base_url, page):
    a = _api(base_url, "POST", "/api/tickets", {"message": "A", "fehler": "Drucker A"})
    _dashboard(base_url, page)
    page.click(_row(a["id"]) + " .ticket-subject")
    page.fill("#sec-loesung textarea", "Neu gestartet")
    page.click("#sec-loesung .act-done")
    page.wait_for_function("!modalState")
    assert page.locator("#mainContent.split").count() == 0
    _until(lambda: _ticket(base_url, a["id"]) is None)  # moved out of the open list


def test_meine_tickets_zeigt_neue_antwort_bis_zum_oeffnen(base_url, page):
    comment = {"id": "c1", "text": "Bitte neu starten", "bilder": [],
               "zeit": "2026-12-15T13:00:00+00:00", "autor": "Moritz",
               "extern": True, "mine": False, "reaktionen": {}}
    ticket = {"id": "t1", "nr": 7, "fehler": "Drucker", "status": "In Arbeit",
              "datum": "2026-12-15T12:00:00+00:00", "nachricht": "x", "bilder": [],
              "bearbeiter": "Moritz", "mitbearbeiter": [], "loesung": "",
              "kommentare": [comment]}
    page.route("**/api/meine/tickets", lambda r: r.fulfill(
        status=200, content_type="application/json", body=json.dumps([ticket])))
    page.goto(base_url + "/mytickets")
    page.wait_for_selector(".row .antwort")
    assert "Neue Antwort der IT" in page.inner_text(".row")
    page.click(".row")
    page.wait_for_selector("#overlay[open]")
    assert not page.locator(".row .antwort").count()
    # Stays read after reloading, until the IT answers again.
    page.reload()
    page.wait_for_selector(".row")
    assert not page.locator(".row .antwort").count()
    ticket["kommentare"].append(dict(comment, id="c2"))
    page.reload()
    page.wait_for_selector(".row .antwort")
