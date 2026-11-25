"""Alle Dialoge sind native <dialog>-Elemente mit initDialog (Escape und Klick
auf den Hintergrund schliessen, siehe common.js). Der Klicktest im Browser
deckt das Verhalten ab, dieser Test verhindert, dass ein Dialog alter Bauart
zurueckkommt."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUELLEN = sorted((ROOT / "templates").glob("*.html")) + [ROOT / "static/js/ticket-notify.js"]


def test_jeder_dialog_ist_nativ_und_initialisiert():
    for f in QUELLEN:
        s = f.read_text(encoding="utf-8")
        ids = re.findall(r'<dialog[^>]*\bid="([^"]+)"', s) + re.findall(r"overlay\.id = '([^']+)'", s)
        for dlg_id in ids:
            assert f"initDialog('{dlg_id}'" in s, f"{f.name}: Dialog {dlg_id} ohne initDialog"
        assert not re.search(r"classList\.(add|remove|contains)\('open'\)", s), \
            f"{f.name}: Dialog ueber die Klasse 'open' statt openDialog/closeDialog"
