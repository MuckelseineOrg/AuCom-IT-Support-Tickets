"""Tests fuer die E-Mail-Benachrichtigung (Power-Automate-Webhook): Empfaenger
(zugewiesene Bearbeiter + Team-Verteiler) und die Ausloeser (Zuweisung, Erledigt).
Der Versand selbst (Thread/HTTP) wird nicht ausgeloest; getestet werden Empfaenger-
und Payload-Aufbau sowie die Trigger-Logik im PATCH-Endpoint."""
import notify
import auth
import core


def _create(client, **kw):
    body = {"user": "Max", "message": "Nachricht"}
    body.update(kw)
    r = client.post("/api/tickets", json=body)
    assert r.status_code == 201
    return r.get_json()


def test_recipients_assignees_and_team(monkeypatch):
    monkeypatch.setattr(auth, "ASSIGNEE_UPN_BY_NAME",
                        {"moritz": "moritz@aucom.com", "alex": "alex@aucom.com"})
    monkeypatch.setattr(notify, "SUPPORT_TEAM_EMAIL", "support@aucom.com")
    ticket = {"bearbeiter": "Moritz", "mitbearbeiter": ["Alex"]}
    assert notify._email_recipients(ticket) == [
        "moritz@aucom.com", "alex@aucom.com", "support@aucom.com"]


def test_recipients_without_team(monkeypatch):
    monkeypatch.setattr(auth, "ASSIGNEE_UPN_BY_NAME", {"moritz": "moritz@aucom.com"})
    monkeypatch.setattr(notify, "SUPPORT_TEAM_EMAIL", "")
    ticket = {"bearbeiter": "Moritz", "mitbearbeiter": []}
    assert notify._email_recipients(ticket) == ["moritz@aucom.com"]


def test_payload_has_subject_and_anlass():
    ticket = {"nr": 7, "fehler": "Drucker", "nutzer": "U", "status": "In Arbeit",
              "bearbeiter": "Moritz", "mitbearbeiter": []}
    p = notify._email_payload(ticket, "zuweisung", ["a@x"], None)
    assert p["empfaenger"] == ["a@x"]
    assert p["anlass"] == "zuweisung"
    assert "#7" in p["betreff"]
    assert p["ticket"]["nr"] == 7


def test_assignment_triggers_email(client, monkeypatch):
    calls = []
    monkeypatch.setattr(notify, "notify_email", lambda ticket, anlass: calls.append(anlass))
    t = _create(client)
    client.patch(f"/api/tickets/{t['id']}", json={"bearbeiter": "Moritz"})
    assert "zuweisung" in calls


def test_resolve_triggers_email(client, monkeypatch):
    calls = []
    monkeypatch.setattr(notify, "notify_email", lambda ticket, anlass: calls.append(anlass))
    t = _create(client)
    client.patch(f"/api/tickets/{t['id']}",
                 json={"status": "Erledigt", "loesung": "fertig"})
    assert "erledigt" in calls


def test_mitbearbeiter_add_triggers_assignment_email(client, monkeypatch):
    calls = []
    monkeypatch.setattr(notify, "notify_email", lambda ticket, anlass: calls.append(anlass))
    t = _create(client)
    client.patch(f"/api/tickets/{t['id']}", json={"mitbearbeiter": ["Alex"]})
    assert "zuweisung" in calls


def test_unrelated_change_no_email(client, monkeypatch):
    calls = []
    monkeypatch.setattr(notify, "notify_email", lambda ticket, anlass: calls.append(anlass))
    t = _create(client)
    client.patch(f"/api/tickets/{t['id']}", json={"prioritaet": "Hoch"})
    assert calls == []


# --- Antwort der IT geht an den Melder (Konto des Melders, Link auf /meine) ---

def _capture_mails(monkeypatch):
    sent = []
    monkeypatch.setattr(notify, "EMAIL_WEBHOOK_URL", "http://example.test/hook")

    class _T:
        def __init__(self, target=None, args=(), daemon=None):
            self._args = args

        def start(self):
            sent.append(self._args[1])

    monkeypatch.setattr(notify.threading, "Thread", _T)
    return sent


def test_antwort_mail_geht_an_das_konto_des_melders(monkeypatch):
    sent = _capture_mails(monkeypatch)
    monkeypatch.setattr(auth, "ASSIGNEE_UPN_BY_NAME", {"moritz": "moritz@aucom.com"})
    ticket = {"nr": 7, "fehler": "Drucker", "nutzer": "Eva Beispiel",
              "nutzer_upn": "eva.beispiel@aucom.com", "status": "In Arbeit",
              "bearbeiter": "Moritz", "mitbearbeiter": []}
    with core.app.test_request_context(base_url="http://support.test"):
        notify.notify_email(ticket, "antwort")
    assert len(sent) == 1
    assert sent[0]["empfaenger"] == ["eva.beispiel@aucom.com"]
    assert sent[0]["anlass"] == "antwort"
    assert "Antwort" in sent[0]["betreff"] and "#7" in sent[0]["betreff"]
    assert sent[0]["ticket"]["link"] == "http://support.test/meine"


def test_antwort_mail_entfaellt_ohne_konto_des_melders(monkeypatch):
    sent = _capture_mails(monkeypatch)
    monkeypatch.setattr(notify, "SUPPORT_TEAM_EMAIL", "support@aucom.com")
    notify.notify_email({"nr": 7, "fehler": "Drucker", "nutzer": "Max"}, "antwort")
    assert sent == []


def test_melder_kommentar_mail_geht_an_die_bearbeiter(monkeypatch):
    sent = _capture_mails(monkeypatch)
    monkeypatch.setattr(auth, "ASSIGNEE_UPN_BY_NAME", {"moritz": "moritz@aucom.com"})
    monkeypatch.setattr(notify, "SUPPORT_TEAM_EMAIL", "")
    ticket = {"nr": 7, "fehler": "Drucker", "nutzer": "Eva Beispiel",
              "nutzer_upn": "eva.beispiel@aucom.com", "bearbeiter": "Moritz"}
    with core.app.test_request_context(base_url="http://support.test"):
        notify.notify_email(ticket, "melder_kommentar")
    assert sent[0]["empfaenger"] == ["moritz@aucom.com"]
    assert "Melder" in sent[0]["betreff"]
    assert sent[0]["ticket"]["link"] == "http://support.test/dashboard"


# --- Melder wird bei Zuweisung und Erledigt per Mail informiert ---

def test_erledigt_und_zuweisung_benachrichtigen_auch_den_melder(client, monkeypatch):
    calls = []
    monkeypatch.setattr(notify, "notify_email", lambda ticket, anlass: calls.append(anlass))
    t = _create(client)
    client.patch(f"/api/tickets/{t['id']}", json={"bearbeiter": "Moritz"})
    assert "melder_zuweisung" in calls
    client.patch(f"/api/tickets/{t['id']}",
                 json={"status": "Erledigt", "loesung": "fertig"})
    assert "melder_erledigt" in calls


def test_mitbearbeiter_benachrichtigt_den_melder_nicht(client, monkeypatch):
    calls = []
    monkeypatch.setattr(notify, "notify_email", lambda ticket, anlass: calls.append(anlass))
    t = _create(client)
    client.patch(f"/api/tickets/{t['id']}", json={"mitbearbeiter": ["Alex"]})
    assert "melder_zuweisung" not in calls


def test_melder_erledigt_mail_geht_an_den_melder_mit_loesung(monkeypatch):
    sent = _capture_mails(monkeypatch)
    ticket = {"nr": 7, "fehler": "Drucker", "nutzer": "Eva Beispiel",
              "nutzer_upn": "eva.beispiel@aucom.com", "status": "Erledigt",
              "bearbeiter": "Moritz", "loesung": "Treiber neu installiert"}
    with core.app.test_request_context(base_url="http://support.test"):
        notify.notify_email(ticket, "melder_erledigt")
    assert sent[0]["empfaenger"] == ["eva.beispiel@aucom.com"]
    assert sent[0]["ticket"]["loesung"] == "Treiber neu installiert"
    assert sent[0]["ticket"]["link"] == "http://support.test/meine"


def test_melder_zuweisung_mail_ohne_loesung_und_ohne_konto_keine_mail(monkeypatch):
    sent = _capture_mails(monkeypatch)
    ticket = {"nr": 7, "fehler": "Drucker", "nutzer_upn": "eva@aucom.com",
              "bearbeiter": "Moritz", "loesung": "Entwurf"}
    with core.app.test_request_context(base_url="http://support.test"):
        notify.notify_email(ticket, "melder_zuweisung")
        notify.notify_email({"nr": 8, "fehler": "X"}, "melder_zuweisung")
    assert len(sent) == 1
    assert sent[0]["empfaenger"] == ["eva@aucom.com"]
    assert "loesung" not in sent[0]["ticket"]
