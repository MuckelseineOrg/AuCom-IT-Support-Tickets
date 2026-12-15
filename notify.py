"""Teams cards for the IT channel and direct messages to the reporter.
Fire-and-forget through webhooks; a failed delivery never fails the action
that caused it.
"""
from flask import request
import json
import os
import queue
import threading
import time
import urllib.error
import urllib.request

import auth
from core import app


# Teams notification for new tickets: URL of a Teams workflow ("When a Teams
# webhook request is received"). Empty = feature off. The URL is a secret -
# app setting only, never in the repo.
TEAMS_WEBHOOK_URL = (os.environ.get("TEAMS_WEBHOOK_URL") or "").strip()
# Second Teams workflow: posts a card as direct message to the reporter.
# Same rules: empty = feature off, the URL is a secret.
TEAMS_DM_WEBHOOK_URL = (os.environ.get("TEAMS_DM_WEBHOOK_URL") or "").strip()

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
                  link_title="Im Dashboard öffnen", text_title=None):
    """Adaptive Card in the Bot-Framework envelope the Teams workflow template
    expects: title, facts, an optional text block and a button. Assignees
    whose UPN we know are @mentioned (`mention_suffix` ends that sentence);
    without a mapping their names still show as plain facts. Plain ticket
    data only - no secrets."""
    body = [{"type": "TextBlock", "weight": "Bolder", "size": "Medium", "text": title},
            {"type": "FactSet", "facts": facts}]
    if text is not None:
        if text_title:
            body.append({"type": "TextBlock", "weight": "Bolder", "text": text_title})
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


RETRY_DELAYS = (2, 10)  # seconds before the 2nd and 3rd attempt
SEND_QUEUE_MAX = 200


def _retryable(exc):
    """Only errors where the flow surely did not take the message: no
    connection, throttled (429) or a server error (5xx). A timeout is not
    retried - the flow may have got the request, a retry could post twice."""
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code == 429 or exc.code >= 500
    return (isinstance(exc, urllib.error.URLError)
            and not isinstance(exc.reason, TimeoutError))


def _post_teams(url, payload):
    """Delivery with up to len(RETRY_DELAYS) retries, 5 s timeout each.
    Failures are logged, never raised. Returns True when the request went
    through."""
    data = json.dumps(payload).encode("utf-8")
    for delay in (0, *RETRY_DELAYS):
        time.sleep(delay)
        try:
            req = urllib.request.Request(
                url, data=data, headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=5).read()
            return True
        except Exception as exc:
            app.logger.warning("Teams-Benachrichtigung fehlgeschlagen", exc_info=True)
            if not _retryable(exc):
                return False
    return False


# One sender thread drains a bounded queue: a burst of events neither starts
# a thread per message nor piles up without limit, and cards keep their order.
_queue = queue.Queue(maxsize=SEND_QUEUE_MAX)
_worker = None
_worker_lock = threading.Lock()


def _drain():
    while True:
        url, payload = _queue.get()
        try:
            _post_teams(url, payload)
        except Exception:  # never let one message stop the sender
            app.logger.exception("Teams-Versand abgebrochen")


def _ensure_worker():
    global _worker
    with _worker_lock:
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_drain, name="teams-sender", daemon=True)
            _worker.start()


def _send(url, payload):
    """Fire-and-forget: queue the message for the sender thread. A full
    queue drops it with a log entry instead of blocking the request."""
    try:
        _queue.put_nowait((url, payload))
    except queue.Full:
        app.logger.warning("Teams-Warteschlange voll, Nachricht verworfen")
        return
    _ensure_worker()


def notify_teams(ticket):
    """Sends the new-ticket card in a background thread. No-op without URL."""
    if TEAMS_WEBHOOK_URL:
        _send(TEAMS_WEBHOOK_URL, _teams_payload(ticket, _base_url()))


def _comment_teams_payload(ticket, text, base_url, bilder=0):
    """Card: a reporter added an external comment (with `bilder` screenshots)
    to their ticket."""
    nr = ticket.get('nr')
    facts = [
        {"title": "Betreff", "value": str(ticket.get('fehler') or '')},
        {"title": "Melder", "value": str(ticket.get('nutzer') or '')},
    ]
    if bilder:
        facts.append({"title": "Anhänge", "value": f"{bilder} Bild(er)"})
    # The button opens the ticket's dialog right away (?ticket=, see dashboard.html).
    return _card_payload(
        f"💬 Neue Melder-Rückmeldung zu #{nr}" if isinstance(nr, int)
        else "💬 Neue Melder-Rückmeldung",
        facts, ticket, ", bitte antworten.",
        text=_shorten(text), text_title="Nachricht",
        link=_link(base_url, f"/dashboard?ticket={ticket.get('id', '')}"))


def notify_teams_comment(ticket, text, bilder=0):
    """Sends the reporter-comment card in a background thread. No-op without URL."""
    if TEAMS_WEBHOOK_URL:
        _send(TEAMS_WEBHOOK_URL,
              _comment_teams_payload(ticket, text, _base_url(), bilder))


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


def _de_date(iso):
    """'2026-08-01' -> '01.08.2026'; no date -> '–'."""
    return ".".join(reversed(iso.split("-"))) if iso else "–"


def _when(days):
    return {0: "heute", 1: "morgen"}.get(days, f"in {days} Tagen")


def _tasks_fact(entry):
    tasks = entry.get('tasks') or []
    return {"title": "Aufgaben",
            "value": f"{sum(1 for t in tasks if t.get('erledigt'))}/{len(tasks)} erledigt"}


def _onboarding_reminder_payload(entry, days, base_url):
    """Card: the start date of an open onboarding is `days` days away. Tags
    the whole IT team, like the offboarding reminder."""
    answers = entry.get('antworten') or {}
    facts = [
        {"title": "Person",
         "value": f"{answers.get('vorname', '')} {answers.get('nachname', '')}".strip()},
        {"title": "Startdatum", "value": _de_date(answers.get('startdatum') or '')},
        {"title": "Abteilung", "value": str(answers.get('abteilung') or '')},
        _tasks_fact(entry),
    ]
    if entry.get('bearbeiter'):
        facts.append({"title": "Bearbeiter", "value": str(entry['bearbeiter'])})
    return _card_payload(
        f"Onboarding #{entry['nr']}: Start am {_de_date(answers.get('startdatum') or '')} ({_when(days)})", facts,
        {'mitbearbeiter': list(auth.ASSIGNEES)}, ": bitte die offenen Aufgaben prüfen.",
        link=_link(base_url, "/onboarding"), link_title="Öffnen")


def _offboarding_reminder_payload(entry, days, base_url):
    """Card: the last working day of an open offboarding case is `days` days
    away. Tags the whole IT team, like the card for a new case."""
    facts = [
        {"title": "Person", "value": str(entry.get('name') or '')},
        {"title": "Letzter Arbeitstag", "value": _de_date(entry['letzter_arbeitstag'])},
        {"title": "Austritt", "value": _de_date(entry.get('austrittsdatum') or '')},
        _tasks_fact(entry),
    ]
    if entry.get('bearbeiter'):
        facts.append({"title": "Bearbeiter", "value": str(entry['bearbeiter'])})
    return _card_payload(
        f"Offboarding #{entry['nr']}: letzter Arbeitstag am {_de_date(entry['letzter_arbeitstag'])} ({_when(days)})",
        facts,
        {'mitbearbeiter': list(auth.ASSIGNEES)}, ": bitte die offenen Aufgaben prüfen.",
        link=_link(base_url, "/offboarding"), link_title="Öffnen")


# ---------------------------------------------------------------------------
# Direct message to the reporter (fire-and-forget). The second workflow posts
# the card as Flow bot into the chat with the account in `empfaenger`.
# ---------------------------------------------------------------------------

# Occasion -> (title, text). The bot shows up as "Workflows" in Teams, so
# every title names the sender. Nobody reads replies to the Flow bot, so every
# text sends the reporter to the ticket system.
_REPORTER_CARDS = {
    "antwort": (
        "IT-Support: Antwort zu Ihrem Ticket{nr}",
        "Die IT hat auf Ihr Ticket geantwortet. Bitte im Ticketsystem unter "
        "„Meine Tickets“ ansehen und dort antworten, nicht in diesem Chat."),
    "melder_zuweisung": (
        "IT-Support: Ihr Ticket{nr} wird bearbeitet",
        "Stand und Rückfragen stehen im Ticketsystem unter „Meine Tickets“. "
        "Bitte dort antworten, nicht in diesem Chat."),
    "melder_erledigt": (
        "IT-Support: Ihr Ticket{nr} ist erledigt",
        "Besteht das Problem weiter, schreiben Sie bitte im Ticketsystem "
        "unter „Meine Tickets“ einen Kommentar, nicht in diesem Chat. Das "
        "Ticket wird dann wieder geöffnet."),
}


def _reporter_payload(ticket, anlass, base_url):
    """Card for the reporter, plus the account the workflow sends it to."""
    nr = ticket.get('nr')
    title, text = _REPORTER_CARDS[anlass]
    facts = [
        {"title": "Betreff", "value": str(ticket.get('fehler') or '')},
        {"title": "Status", "value": str(ticket.get('status') or '')},
    ]
    if anlass == "melder_zuweisung":
        facts.append({"title": "Bearbeiter", "value": str(ticket.get('bearbeiter') or '')})
    if anlass == "melder_erledigt" and ticket.get('loesung'):
        facts.append({"title": "Lösung", "value": _shorten(str(ticket['loesung']))})
    # No ticket for the mentions: an @mention would ping the assignee.
    payload = _card_payload(
        title.format(nr=f" #{nr}" if isinstance(nr, int) else ""), facts, {}, "",
        text=text, link=_link(base_url, "/mytickets"), link_title="Meine Tickets öffnen")
    payload["empfaenger"] = ticket['nutzer_upn']
    return payload


def notify_reporter(ticket, anlass):
    """Sends the card for the reporter in a background thread. anlass:
    'antwort' | 'melder_zuweisung' | 'melder_erledigt'. No-op without URL;
    tickets without a stored UPN (entered by the team, or reported before
    v1.5.0) get no message."""
    if TEAMS_DM_WEBHOOK_URL and ticket.get('nutzer_upn'):
        _send(TEAMS_DM_WEBHOOK_URL, _reporter_payload(ticket, anlass, _base_url()))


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
    """Teams-Karte bei Zuweisung eines On-/Offboarding-Vorgangs
    (fire-and-forget wie bei Tickets). art: 'Onboarding' | 'Offboarding';
    person ist der Name der betroffenen Person. No-op ohne Bearbeiter/URL."""
    bearbeiter = (entry.get('bearbeiter') or '').strip()
    if not bearbeiter:
        return
    nr = entry.get('nr')
    if TEAMS_WEBHOOK_URL:
        _send(TEAMS_WEBHOOK_URL, _card_payload(
            f"{art} #{nr} zugewiesen" if isinstance(nr, int) else f"{art} zugewiesen",
            [{"title": "Person", "value": person},
             {"title": "Bearbeiter", "value": bearbeiter}],
            {'bearbeiter': bearbeiter}, " ist zuständig.",
            link=_link(_base_url(), link_path), link_title="Öffnen"))
