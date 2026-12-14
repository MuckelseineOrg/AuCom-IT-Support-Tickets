"""Rollen und Ticketbesitz haengen am Anmeldenamen (UPN), nicht an der
Entra-Object-ID (R06). Die Tests halten das heutige Verhalten mit getrennten
Konten fest, damit eine Aenderung daran bewusst geschieht:

- Umbenennung: das Konto mit dem neuen UPN verliert Rolle und eigene
  Tickets, bis Rollenliste bzw. Ticket nachgezogen sind.
- Wiedervergabe: wer eine frei gewordene Adresse bekommt, erbt Rolle und
  eigene Tickets des Vorbesitzers.

Was dann zu tun ist, steht in DEPLOY-AZURE.md (Abschnitt Rollen).
"""
PRINCIPAL = "X-MS-CLIENT-PRINCIPAL-NAME"


def _as(upn):
    return {PRINCIPAL: upn}


def _report(client, upn):
    r = client.post("/api/mitarbeiter/tickets", headers=_as(upn),
                    json={"message": "Mein Anliegen"})
    assert r.status_code == 201
    return r.get_json()["id"]


def _mine(client, upn):
    return {t["id"] for t in client.get("/api/meine/tickets", headers=_as(upn)).get_json()}


def test_umbenennung_verliert_eigene_tickets(client, prod_mode):
    prod_mode()
    tid = _report(client, "eva.alt@aucom.com")
    assert tid in _mine(client, "eva.alt@aucom.com")
    assert tid not in _mine(client, "eva.neu@aucom.com")


def test_umbenennung_verliert_die_rolle_bis_die_liste_angepasst_ist(client, prod_mode):
    prod_mode(team=["eva.alt@aucom.com"])
    assert client.get("/api/tickets", headers=_as("eva.alt@aucom.com")).status_code == 200
    assert client.get("/api/tickets", headers=_as("eva.neu@aucom.com")).status_code == 403
    prod_mode(team=["eva.neu@aucom.com"])
    assert client.get("/api/tickets", headers=_as("eva.neu@aucom.com")).status_code == 200


def test_wiedervergebene_adresse_erbt_tickets_und_rolle(client, prod_mode):
    # Two different people, one address over time: the app cannot tell them apart.
    prod_mode(team=["it@aucom.com"])
    tid = _report(client, "it@aucom.com")
    nachfolger = _as("IT@aucom.com")  # same UPN, other spelling, other person
    assert tid in _mine(client, "IT@aucom.com")
    assert client.get("/api/tickets", headers=nachfolger).status_code == 200
