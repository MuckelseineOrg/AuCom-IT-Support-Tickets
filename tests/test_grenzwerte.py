"""Grenzwerte kommen vom Server (F7): Wer eine Konstante aendert, bekommt sie
in jedem Formular, ohne das HTML anzufassen."""
import pathlib
import re

import boarding
import tickets

TEMPLATES = pathlib.Path(__file__).resolve().parents[1] / "templates"


def test_kein_template_nennt_einen_grenzwert_als_feste_zahl():
    fest = [f"{p.name}: {m.group(0)}" for p in sorted(TEMPLATES.glob("*.html"))
            for m in re.finditer(r'maxlength="\d+"', p.read_text(encoding="utf-8"))]
    assert fest == []


def test_textlaengen_folgen_den_konstanten(client, monkeypatch):
    monkeypatch.setattr(tickets, "MAX_LOESUNG_LEN", 1234)
    monkeypatch.setattr(tickets, "MAX_COMMENT_LEN", 2345)
    monkeypatch.setattr(tickets, "MAX_MESSAGE_LEN", 3456)
    monkeypatch.setattr(tickets, "MAX_USER_LEN", 123)
    monkeypatch.setattr(boarding, "MAX_ONBOARDING_FIELD_LEN", 4567)
    monkeypatch.setattr(boarding, "MAX_OFFBOARDING_NAME", 111)
    dashboard = client.get("/dashboard").get_data(as_text=True)
    assert 'maxlength="1234"' in dashboard      # Loesung
    assert 'maxlength="2345"' in dashboard      # Kommentar
    assert 'maxlength="3456"' in dashboard      # Nachricht
    assert 'maxlength="123"' in dashboard       # Betreff
    assert 'maxlength="1234"' in client.get("/wissen").get_data(as_text=True)
    assert 'maxlength="2345"' in client.get("/mytickets").get_data(as_text=True)
    formular = client.get("/mitarbeiter").get_data(as_text=True)
    # Ihr Anliegen is no textarea any more: the limit is checked on sending.
    assert 'max. 3456 Zeichen' in formular and 'maxlength="123"' in formular
    assert 'maxlength="4567"' in client.get("/onboarding/neu").get_data(as_text=True)
    assert 'maxlength="111"' in client.get("/offboarding/neu").get_data(as_text=True)


def test_bildgrenzen_folgen_den_konstanten(client, monkeypatch):
    monkeypatch.setattr(tickets, "MAX_IMAGES_PER_COMMENT", 7)
    monkeypatch.setattr(tickets, "MAX_IMAGES_PER_REPORT", 9)
    monkeypatch.setattr(tickets, "MAX_IMAGE_BYTES", 3 * 1024 * 1024)
    dashboard = client.get("/dashboard").get_data(as_text=True)
    assert "Maximal 7 Bilder je Kommentar" in dashboard
    assert "max. 3 MB" in dashboard
    formular = client.get("/mitarbeiter").get_data(as_text=True)
    assert "Maximal 9 Dateien" in formular and "max. 3 MB" in formular
