"""Teams cards and e-mails. Fire-and-forget through webhooks; a failed
delivery never fails the action that caused it.
"""
from flask import request
import json
import os
import threading
import urllib.request

import auth
from core import app


# Teams notification for new tickets: URL of a Teams workflow ("When a Teams
# webhook request is received"). Empty = feature off. The URL is a secret -
# app setting only, never in the repo.
TEAMS_WEBHOOK_URL = (os.environ.get("TEAMS_WEBHOOK_URL") or "").strip()
EMAIL_WEBHOOK_URL = (os.environ.get("EMAIL_WEBHOOK_URL") or "").strip()  # Power-Automate-Flow
SUPPORT_TEAM_EMAIL = (os.environ.get("SUPPORT_TEAM_EMAIL") or "").strip()  # Team-Verteiler

# ---------------------------------------------------------------------------
# Teams notification (fire-and-forget; ticket creation never fails on this)
# ---------------------------------------------------------------------------

TEAMS_MESSAGE_MAX = 300


def _base_url():
    """Root URL of the current request; None outside a request (daily job,
    tests, console)."""
    try:
        return request.url_root
    except RuntimeError:
        return None


def _link(base_url, path):
    return (base_url.rstrip('/') + path) if base_url else ""


def _assigned_names(ticket):
    """Primary assignee first, then the co-assignees, without duplicates."""
    names = []
    for name in [ticket.get('bearbeiter'), *(ticket.get('mitbearbeiter') or [])]:
        name = (name or '').strip()
        if name and name not in names:
            names.append(name)
    return names


def _assignee_upn(name):
    return (auth.ASSIGNEE_UPN_BY_NAME.get(name.casefold())
            or auth.ASSIGNEE_UPNS.get(name.casefold()))


def _assignee_mentions(ticket):
    """Returns (text, entities) for the Teams @mentions of the primary bearbeiter
    and any co-assignees (mitbearbeiter) whose UPN we know. Empty if none resolve."""
    tags, entities = [], []
    for name in _assigned_names(ticket):
        upn = _assignee_upn(name)
        if upn:
            tag = f"<at>{name}</at>"
            tags.append(tag)
            entities.append({"type": "mention", "text": tag,
                             "mentioned": {"id": upn, "name": name}})
    return ", ".join(tags), entities


def _card_payload(title, facts, ticket, mention_suffix, text=None, link="",
                  link_title="Im Dashboard öffnen"):
    """Adaptive Card in the Bot-Framework envelope the Teams workflow template
    expects: title, facts, an optional text block and a button. Assignees
    whose UPN we know are @mentioned (`mention_suffix` ends that sentence);
    without a mapping their names still show as plain facts. Plain ticket
    data only - no secrets."""
    body = [{"type": "TextBlock", "weight": "Bolder", "size": "Medium", "text": title},
            {"type": "FactSet", "facts": facts}]
    if text is not None:
        body.append({"type": "TextBlock", "wrap": True, "text": text})
    card = {"type": "AdaptiveCard",
            "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
            "version": "1.4", "body": body}
    mention_text, entities = _assignee_mentions(ticket)
    if entities:
        body.insert(1, {"type": "TextBlock", "wrap": True,
                        "text": f"🔔 {mention_text}{mention_suffix}"})
        card["msteams"] = {"entities": entities}
    if link:
        card["actions"] = [{"type": "Action.OpenUrl", "title": link_title, "url": link}]
    return {"type": "message",
            "attachments": [{"contentType": "application/vnd.microsoft.card.adaptive",
                             "content": card}]}


def _shorten(text):
    if len(text) > TEAMS_MESSAGE_MAX:
        return text[:TEAMS_MESSAGE_MAX].rstrip() + "…"
    return text


def _teams_payload(ticket, base_url):
    """Card for a new ticket."""
    nr = ticket.get('nr')
    facts = [
        {"title": "Art", "value": str(ticket.get('typ') or '')},
        {"title": "Betreff", "value": str(ticket.get('fehler') or '')},
        {"title": "Melder", "value": str(ticket.get('nutzer') or '')},
    ]
    if ticket.get('ansprechpartner'):
        facts.append({"title": "Ansprechpartner",
                      "value": str(ticket['ansprechpartner'])})
    if ticket.get('bearbeiter'):
        facts.append({"title": "Bearbeiter", "value": str(ticket['bearbeiter'])})
    if ticket.get('mitbearbeiter'):
        facts.append({"title": "Mitbearbeiter",
                      "value": ", ".join(ticket['mitbearbeiter'])})
    return _card_payload(
        f"Neues Support-Ticket #{nr}" if isinstance(nr, int) else "Neues Support-Ticket",
        facts, ticket, " ist zuständig.",
        text=_shorten(ticket.get('nachricht') or ''),
        link=_link(base_url, "/dashboard"))


def _post_teams(url, payload):
    """One delivery attempt, 5 s timeout. Failures are logged, never raised.
    Returns True when the request went through."""
    try:
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=5).read()
        return True
    except Exception:
        app.logger.warning("Teams-Benachrichtigung fehlgeschlagen", exc_info=True)
        return False


def _send(url, payload):
    """Fire-and-forget delivery in a background thread."""
    threading.Thread(target=_post_teams, args=(url, payload), daemon=True).start()


def notify_teams(ticket):
    """Sends the new-ticket card in a background thread. No-op without URL."""
    if TEAMS_WEBHOOK_URL:
        _send(TEAMS_WEBHOOK_URL, _teams_payload(ticket, _base_url()))


def _comment_teams_payload(ticket, text, base_url):
    """Card: a reporter added an external comment to their ticket."""
    nr = ticket.get('nr')
    facts = [
        {"title": "Betreff", "value": str(ticket.get('fehler') or '')},
        {"title": "Melder", "value": str(ticket.get('nutzer') or '')},
    ]
    return _card_payload(
        f"💬 Neue Melder-Rückmeldung zu #{nr}" if isinstance(nr, int)
        else "💬 Neue Melder-Rückmeldung",
        facts, ticket, ", bitte antworten.",
        text=_shorten(text), link=_link(base_url, "/dashboard"))


def notify_teams_comment(ticket, text):
    """Sends the reporter-comment card in a background thread. No-op without URL."""
    if TEAMS_WEBHOOK_URL:
        _send(TEAMS_WEBHOOK_URL, _comment_teams_payload(ticket, text, _base_url()))


def _overdue_teams_payload(ticket, base_url):
    """Card for an overdue deadline (reminder)."""
    nr = ticket.get('nr')
    facts = [
        {"title": "Betreff", "value": str(ticket.get('fehler') or '')},
        {"title": "Fällig am", "value": str(ticket.get('deadline') or '')},
        {"title": "Melder", "value": str(ticket.get('nutzer') or '')},
    ]
    if ticket.get('bearbeiter'):
        facts.append({"title": "Bearbeiter", "value": str(ticket['bearbeiter'])})
    if ticket.get('mitbearbeiter'):
        facts.append({"title": "Mitbearbeiter",
                      "value": ", ".join(ticket['mitbearbeiter'])})
    return _card_payload(
        f"⏰ Überfällig: Ticket #{nr}" if isinstance(nr, int) else "⏰ Überfälliges Ticket",
        facts, ticket, ", bitte kümmern.", link=_link(base_url, "/dashboard"))


# ---------------------------------------------------------------------------
# E-Mail notification (fire-and-forget via Power-Automate webhook). Sending is
# configured in the flow; the app only POSTs recipients + ticket data.
# ---------------------------------------------------------------------------

def _email_recipients(ticket):
    """Empfaenger einer Ticket-Mail: zugewiesene Bearbeiter (Primaer +
    Mitbearbeiter, per UPN) plus optionaler Team-Verteiler."""
    emails = []
    for name in _assigned_names(ticket):
        upn = _assignee_upn(name)
        if upn and upn not in emails:
            emails.append(upn)
    if SUPPORT_TEAM_EMAIL and SUPPORT_TEAM_EMAIL not in emails:
        emails.append(SUPPORT_TEAM_EMAIL)
    return emails


# Anlaesse, deren Mail an das Konto des Melders geht (Link auf /meine).
_REPORTER_ANLAESSE = ("antwort", "melder_zuweisung", "melder_erledigt")


def _email_payload(ticket, anlass, empfaenger, base_url):
    nr = ticket.get('nr')
    titel = {"zuweisung": "Ticket zugewiesen",
             "erledigt": "Ticket erledigt",
             "melder_kommentar": "Neue Rückmeldung vom Melder",
             "antwort": "Neue Antwort der IT",
             "melder_zuweisung": "Ihr Ticket wird bearbeitet",
             "melder_erledigt": "Ihr Ticket ist erledigt"}.get(anlass, "Ticket-Update")
    page = "/meine" if anlass in _REPORTER_ANLAESSE else "/dashboard"
    nr_str = f" #{nr}" if isinstance(nr, int) else ""
    payload = {
        "empfaenger": empfaenger,
        "betreff": f"[Support{nr_str}] {titel}: {ticket.get('fehler', '')}",
        "anlass": anlass,
        "ticket": {
            "nr": nr,
            "betreff": ticket.get('fehler', ''),
            "melder": ticket.get('nutzer', ''),
            "status": ticket.get('status', ''),
            "bearbeiter": ticket.get('bearbeiter', ''),
            "mitbearbeiter": ticket.get('mitbearbeiter', []),
            "link": _link(base_url, page),
        },
    }
    if anlass == "melder_erledigt":
        payload["ticket"]["loesung"] = ticket.get('loesung', '')
    return payload


def notify_email(ticket, anlass):
    """Fire-and-forget E-Mail ueber den Power-Automate-Webhook (EMAIL_WEBHOOK_URL).
    No-op ohne URL oder ohne Empfaenger. anlass: 'zuweisung' | 'erledigt' |
    'melder_kommentar' go to the assignees; 'antwort' | 'melder_zuweisung' |
    'melder_erledigt' go to the reporter's account (tickets without a stored
    UPN get no mail)."""
    if not EMAIL_WEBHOOK_URL:
        return
    if anlass in _REPORTER_ANLAESSE:
        empfaenger = [ticket['nutzer_upn']] if ticket.get('nutzer_upn') else []
    else:
        empfaenger = _email_recipients(ticket)
    if empfaenger:
        _send(EMAIL_WEBHOOK_URL,
              _email_payload(ticket, anlass, empfaenger, _base_url()))


def notify_boarding_new(art, entry, person, link_path):
    """Teams-Karte in den IT-Kanal bei neuem On-/Offboarding; getaggt wird das
    ganze IT-Team (Bearbeiterliste aus TEAM_USERS + ADMIN_USERS, soweit die
    UPN bekannt ist). Fire-and-forget, no-op ohne TEAMS_WEBHOOK_URL."""
    if not TEAMS_WEBHOOK_URL:
        return
    nr = entry.get('nr')
    _send(TEAMS_WEBHOOK_URL, _card_payload(
        f"Neues {art} #{nr}" if isinstance(nr, int) else f"Neues {art}",
        [{"title": "Person", "value": person},
         {"title": "Von", "value": entry.get('eingereicht_von')
                                   or entry.get('erstellt_von') or ''}],
        {'mitbearbeiter': list(auth.ASSIGNEES)}, ": neuer Vorgang zum Übernehmen.",
        link=_link(_base_url(), link_path), link_title="Öffnen"))


def notify_boarding_assigned(art, entry, person, link_path):
    """Teams-Karte + E-Mail bei Zuweisung eines On-/Offboarding-Vorgangs
    (fire-and-forget wie bei Tickets). art: 'Onboarding' | 'Offboarding';
    person ist der Name der betroffenen Person. No-op ohne Bearbeiter/URLs."""
    bearbeiter = (entry.get('bearbeiter') or '').strip()
    if not bearbeiter:
        return
    nr = entry.get('nr')
    link = _link(_base_url(), link_path)
    if TEAMS_WEBHOOK_URL:
        _send(TEAMS_WEBHOOK_URL, _card_payload(
            f"{art} #{nr} zugewiesen" if isinstance(nr, int) else f"{art} zugewiesen",
            [{"title": "Person", "value": person},
             {"title": "Bearbeiter", "value": bearbeiter}],
            {'bearbeiter': bearbeiter}, " ist zuständig.",
            link=link, link_title="Öffnen"))
    if EMAIL_WEBHOOK_URL:
        empfaenger = _email_recipients({'bearbeiter': bearbeiter,
                                        'mitbearbeiter': []})
        if empfaenger:
            nr_str = f" #{nr}" if isinstance(nr, int) else ""
            payload = {
                "empfaenger": empfaenger,
                "betreff": f"[{art}{nr_str}] Zugewiesen: {person}",
                "anlass": "zuweisung",
                # Same shape as the ticket mails so the Power-Automate flow
                # parses it unchanged.
                "ticket": {
                    "nr": nr,
                    "betreff": f"{art}: {person}",
                    "melder": entry.get('eingereicht_von')
                              or entry.get('erstellt_von') or '',
                    "status": entry.get('status', ''),
                    "bearbeiter": bearbeiter,
                    "mitbearbeiter": [],
                    "link": link,
                },
            }
            _send(EMAIL_WEBHOOK_URL, payload)
