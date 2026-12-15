"""The daily job: sweep into the long-term archive, cleanup of orphaned
images, reminders for overdue deadlines, for the start date of onboardings
and for the last working day of offboarding cases.
"""
from flask import request
from datetime import datetime, timedelta, timezone
import threading

import config
import db
import notify
from core import app, _data_lock, berlin_now
from auth import audit
from notify import (_base_url, _offboarding_reminder_payload,
                    _onboarding_reminder_payload, _overdue_teams_payload)
from tickets import ARCHIVE_STATUS, normalize_ticket


# ---------------------------------------------------------------------------
# Long-term archive sweep: once per day (on the first request), resolved
# tickets older than SWEEP_AFTER_DAYS move - with their attachments - into
# archive.db. No external cron needed (single instance / single worker).
# ---------------------------------------------------------------------------

SWEEP_AFTER_DAYS = 90
ORPHAN_ATTACHMENT_HOURS = 24  # grace period for uploads never saved to a comment

SWEEP_RETRY_MINUTES = 15       # pause before a failed sweep is tried again

_sweep_lock = threading.Lock()
_last_sweep_date = None  # process-local cache to spare a kv read per request
_sweep_retry_at = None   # after a failed run: earliest next attempt


def _cleanup_orphan_attachments(tickets):
    """Deletes attachments nothing points to any more: their ticket is gone,
    or the upload was never saved to a comment (older than the grace period)."""
    by_id = {str(t["id"]): t for t in tickets}
    referenced = set()
    for t in tickets:
        referenced.update(t.get("bilder") or [])
        for c in (t.get("kommentare") or []):
            if isinstance(c, dict):
                referenced.update(c.get("bilder") or [])
    grace = (datetime.now(timezone.utc)
             - timedelta(hours=ORPHAN_ATTACHMENT_HOURS)).isoformat()
    doomed = []
    for att in db.get_attachments_index():
        if att["id"] in referenced:
            continue
        ticket = by_id.get(att["ticket_id"])
        if ticket is None:
            doomed.append(att["id"])
        elif att["zeit"] < grace:
            doomed.append(att["id"])
    db.delete_attachments(doomed)
    return len(doomed)


def _sweep_records(get_live, save_live, copy_fn, label):
    """Move resolved onboarding/offboarding records older than SWEEP_AFTER_DAYS
    into the archive (no attachments). Copy-then-delete, like tickets."""
    cutoff = (datetime.now(timezone.utc)
              - timedelta(days=SWEEP_AFTER_DAYS)).isoformat()
    with _data_lock:
        items = get_live()
        keep, move = [], []
        for it in items:
            if (it.get('status') == "Erledigt" and it.get('geloest_am')
                    and it['geloest_am'] < cutoff):
                move.append(it)
            else:
                keep.append(it)
        if move:
            copy_fn(move)
            save_live(keep)
    if move:
        audit("Langzeitarchiv", f"{len(move)} {label} ausgelagert", actor="System")


def run_sweep():
    """Moves resolved tickets older than SWEEP_AFTER_DAYS into the long-term
    archive and cleans up orphaned attachments."""
    cutoff = (datetime.now(timezone.utc)
              - timedelta(days=SWEEP_AFTER_DAYS)).isoformat()
    with _data_lock:
        tickets = db.get_tickets()
        keep, move = [], []
        for t in tickets:
            normalize_ticket(t)
            if (t['status'] in ARCHIVE_STATUS and t.get('geloest_am')
                    and t['geloest_am'] < cutoff):
                move.append(t)
            else:
                keep.append(t)
        if move:
            db.copy_to_archive(move)  # copy first - a crash here just retries
            db.save_tickets(keep, delete_attachments_of=[t['id'] for t in move])
        _cleanup_orphan_attachments(keep)
    if move:
        nrs = ", ".join(f"#{t['nr']}" for t in move if isinstance(t.get('nr'), int))
        audit("Langzeitarchiv",
              f"{len(move)} Ticket(s) ausgelagert" + (f" ({nrs})" if nrs else ""),
              actor="System")
    _sweep_records(db.get_onboardings, db.save_onboardings,
                   db.copy_onboardings_to_archive, "Onboarding(s)")
    _sweep_records(db.get_offboardings, db.save_offboardings,
                   db.copy_offboardings_to_archive, "Offboarding(s)")


BACKUP_KEEP_DAYS = 7  # daily snapshots kept per database


def backup_dir():
    return config.resolve_data_dir() / "backups"


def run_backup(day):
    """Snapshot of app.db and archive.db into DATA_DIR/backups, named by day
    (SQLite online backup - consistent while the app keeps running). Keeps
    the newest BACKUP_KEEP_DAYS files per database. The folder lies on the
    same share as the databases: it covers a broken or emptied database,
    not the loss of the storage itself."""
    # ponytail: full copies of both files every day. If the archive grows
    # large, thin out its copies (it only changes when the sweep moves tickets).
    folder = backup_dir()
    folder.mkdir(parents=True, exist_ok=True)
    db.backup_sqlite_to(folder / f"app-{day}.db")
    try:
        db.backup_archive_to(folder / f"archive-{day}.db")
    except FileNotFoundError:
        pass  # no long-term archive yet
    for prefix in ("app-", "archive-"):
        for old in sorted(folder.glob(prefix + "*.db"))[:-BACKUP_KEEP_DAYS]:
            old.unlink()


DAILY_JOBS = ("deadline", "onboarding", "offboarding", "backup")
_jobs_thread = None  # the running background thread of the daily jobs


def _pending_jobs(today):
    """Daily jobs not yet finished today (kv 'daily_jobs': date + done list)."""
    state = db.get_kv("daily_jobs") or {}
    done = state.get("done", []) if state.get("date") == today else []
    return [j for j in DAILY_JOBS if j not in done]


def _run_daily_jobs(base_url, today, pending):
    """Thread target of the daily background work: reminders for overdue
    deadlines and for on- and offboarding cases, then the backup. Each job is
    stamped done on its own; a failed or interrupted one is tried again
    after a pause on the same day, the finished ones are skipped (reminders
    already delivered are flagged and never sent twice). Never raises."""
    global _sweep_retry_at
    steps = {"deadline": lambda: notify_overdue(base_url),
             "onboarding": lambda: notify_onboarding_start(base_url),
             "offboarding": lambda: notify_offboarding_last_day(base_url),
             "backup": lambda: run_backup(today)}
    failed = False
    for name in pending:
        try:
            steps[name]()
        except Exception:
            failed = True
            app.logger.exception("Tagesjob %s fehlgeschlagen", name)
            if name == "backup":
                audit("Sicherung", "Tagessicherung fehlgeschlagen, neuer Versuch in "
                      f"{SWEEP_RETRY_MINUTES} Minuten", actor="System")
            continue
        state = db.get_kv("daily_jobs") or {}
        done = state.get("done", []) if state.get("date") == today else []
        db.set_kv("daily_jobs", {"date": today, "done": done + [name]})
    if failed:
        _sweep_retry_at = berlin_now() + timedelta(minutes=SWEEP_RETRY_MINUTES)


@app.before_request
def _daily_sweep():
    global _last_sweep_date, _sweep_retry_at, _jobs_thread
    now = berlin_now()
    today = now.date().isoformat()

    def nothing_to_do():
        return (_last_sweep_date == today
                or (_sweep_retry_at and now < _sweep_retry_at)
                or (_jobs_thread is not None and _jobs_thread.is_alive()))

    if nothing_to_do():
        return None
    with _sweep_lock:
        if nothing_to_do():
            return None
        if db.get_kv("last_sweep") != today:
            try:
                run_sweep()
            except Exception:
                # Not stamped as done: the sweep is tried again after a pause
                # instead of being skipped until tomorrow.
                app.logger.exception("Langzeitarchiv-Sweep fehlgeschlagen")
                audit("Langzeitarchiv", "Sweep fehlgeschlagen, neuer Versuch in "
                      f"{SWEEP_RETRY_MINUTES} Minuten", actor="System")
                _sweep_retry_at = now + timedelta(minutes=SWEEP_RETRY_MINUTES)
                return None
            db.set_kv("last_sweep", today)
            db.set_kv("daily_jobs", {"date": today, "done": []})
        _sweep_retry_at = None
        pending = _pending_jobs(today)
        if pending:
            # Reminders and the backup run in the background: webhook latency
            # and copying the databases must not delay a request. Not stamped
            # as done here: a restart before they finish runs them again.
            _jobs_thread = threading.Thread(
                target=_run_daily_jobs, args=(request.url_root, today, pending),
                daemon=True)
            _jobs_thread.start()
            return None
        _last_sweep_date = today
    return None


def _parse_day(value):
    """A stored date as date, or None. Lenient with older values without
    leading zeros ('2026-9-1'); an unreadable value only skips its own
    record instead of stopping the reminders for all others."""
    try:
        return datetime.strptime(str(value), "%Y-%m-%d").date()
    except ValueError:
        return None


def notify_overdue(base_url=None):
    """Daily job: sends ONE Teams reminder per open ticket whose deadline has
    passed. A ticket is flagged (deadline_notified) only AFTER its reminder
    went through, so a failed delivery is retried on the next run. No-op
    without a webhook URL. Returns the tickets that were newly flagged."""
    if not notify.TEAMS_WEBHOOK_URL:
        return []
    today = berlin_now().date()
    if base_url is None:
        base_url = _base_url()
    with _data_lock:
        tickets = db.get_tickets()
    due = [t for t in map(normalize_ticket, tickets)
           if (t.get('status') not in ARCHIVE_STATUS
               and (t.get('deadline') or '')
               and (_parse_day(t['deadline']) or today) < today
               and not t.get('deadline_notified'))]
    sent = [t for t in due
            if notify._post_teams(notify.TEAMS_WEBHOOK_URL, _overdue_teams_payload(t, base_url))]
    if sent:
        # Flag by id + deadline: a deadline changed in the meantime keeps its
        # own, still pending reminder.
        delivered = {t['id']: t['deadline'] for t in sent}
        with _data_lock:
            tickets = db.get_tickets()
            for t in tickets:
                if delivered.get(t.get('id')) == t.get('deadline'):
                    t['deadline_notified'] = True
            db.save_tickets(tickets)
        nrs = ", ".join(f"#{t['nr']}" for t in sent if isinstance(t.get('nr'), int))
        audit("Deadline überschritten",
              f"{len(sent)} überfällige(s) Ticket(s)" + (f" ({nrs})" if nrs else ""),
              actor="System")
    return sent


# Reminders before the date of an open case: key -> days before. The
# narrowest window reached counts, each once per date. Not only on the exact
# day: the job runs on the first request of a day, and a weekend may bring
# none. A window missed entirely is not sent late (a case created 10 days
# ahead gets the 14-day reminder, not the 30-day one).
ONBOARDING_REMINDERS = {"30": 30, "14": 14, "7": 7}   # before the start date
OFFBOARDING_REMINDERS = {"woche": 7, "tag": 1}        # before the last working day


def _reminder_due(entry, day, windows, today):
    """(key, days) of the reminder that is due for this open case whose date
    is `day`, else None."""
    if not day or entry.get('status') == "Erledigt":
        return None
    parsed = _parse_day(day)
    if parsed is None:
        return None
    days = (parsed - today).days
    reached = [k for k, before in windows.items() if 0 <= days <= before]
    if not reached:
        return None
    key = min(reached, key=windows.get)
    if (entry.get('erinnert') or {}).get(key) == day:
        return None
    return key, days


def _remind(get_items, save_items, date_of, windows, payload, art, base_url):
    """Teams reminders for the open cases of one kind. A case is flagged
    (erinnert, with the date) only AFTER its reminder went through, so a
    failed delivery is retried and a changed date is reminded again. No-op
    without a webhook URL. Returns the cases a reminder was sent for."""
    if not notify.TEAMS_WEBHOOK_URL:
        return []
    today = berlin_now().date()
    if base_url is None:
        base_url = _base_url()
    with _data_lock:
        items = get_items()
    sent, delivered = [], {}
    for o in items:
        due = _reminder_due(o, date_of(o), windows, today)
        if due and notify._post_teams(notify.TEAMS_WEBHOOK_URL, payload(o, due[1], base_url)):
            sent.append(o)
            delivered[o['id']] = (due[0], date_of(o))
    if sent:
        with _data_lock:
            items = get_items()
            for o in items:
                key, day = delivered.get(o['id'], (None, None))
                if key and date_of(o) == day:
                    o.setdefault('erinnert', {})[key] = day
            save_items(items)
        nrs = ", ".join(f"#{o['nr']}" for o in sent)
        audit(f"{art}-Erinnerung", f"{len(sent)} Erinnerung(en) ({nrs})", actor="System")
    return sent


def notify_onboarding_start(base_url=None):
    """Daily job: Teams reminders for open onboardings 30, 14 and 7 days
    before the start date (see _remind)."""
    return _remind(db.get_onboardings, db.save_onboardings,
                   lambda o: (o.get('antworten') or {}).get('startdatum'),
                   ONBOARDING_REMINDERS, _onboarding_reminder_payload, "Onboarding", base_url)


def notify_offboarding_last_day(base_url=None):
    """Daily job: Teams reminders for open offboarding cases, one week and
    one day before the last working day (see _remind)."""
    return _remind(db.get_offboardings, db.save_offboardings,
                   lambda o: o.get('letzter_arbeitstag'),
                   OFFBOARDING_REMINDERS, _offboarding_reminder_payload, "Offboarding", base_url)
