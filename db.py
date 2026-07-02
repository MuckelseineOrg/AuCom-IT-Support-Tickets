"""SQLite-backed persistence (SQLAlchemy Core) for tickets, users, audit, guest.

Replaces the previous JSON-file store. Each entity is kept as a row with a JSON
``data`` column, so the application keeps working with the same plain dicts/lists
it always used – but with transactional, atomic commits instead of whole-file
rewrites that could corrupt on a crash.

Storage target via DATABASE_URL (e.g. an Azure SQL / PostgreSQL URL); if unset,
a SQLite file ``app.db`` inside the data directory is used
(``sqlite:///<DATA_DIR>/app.db``). On Azure App Service set DATA_DIR=/home/data
(persistent) – or DATABASE_URL for a managed database.

IMPORTANT for SQLite on Azure App Service: keep ONE instance / ONE worker. The
file lives on the Azure Files (SMB) mount where cross-process/instance locking is
unreliable; a single writer is safe. For real scale-out set DATABASE_URL to a
managed database instead.
"""
import json
import logging
import os
import sqlite3
import uuid

from sqlalchemy import (Column, Integer, MetaData, String, Table, Text,
                        create_engine, delete, func, insert, select, text,
                        update)

import config

_log = logging.getLogger("db")

metadata = MetaData()

tickets_t = Table(
    "tickets", metadata,
    Column("id", String, primary_key=True),
    Column("data", Text, nullable=False),
)
users_t = Table(
    "users", metadata,
    Column("name", String, primary_key=True),
    Column("data", Text, nullable=False),
)
audit_t = Table(
    "audit", metadata,
    Column("seq", Integer, primary_key=True, autoincrement=True),
    Column("data", Text, nullable=False),
)
# Generic single-row store for small singletons (currently the guest config).
kv_t = Table(
    "kv", metadata,
    Column("key", String, primary_key=True),
    Column("data", Text, nullable=False),
)

# kv key holding the monotonic ticket counter (running number, never reused).
TICKET_SEQ_KEY = "ticket_seq"

_engine = None


def _database_url():
    url = os.environ.get("DATABASE_URL")
    if url:
        return url
    db_path = config.resolve_data_dir() / "app.db"
    # as_posix() yields forward slashes on every OS; with the leading slash of an
    # absolute POSIX path this becomes the required sqlite:////abs/path form, and
    # on Windows sqlite:///C:/path – both valid for SQLAlchemy.
    return "sqlite:///" + db_path.as_posix()


def engine():
    """Lazily created engine (so tests/callers can set DATA_DIR/DATABASE_URL
    before first use)."""
    global _engine
    if _engine is None:
        url = _database_url()
        kwargs = {"future": True}
        if url.startswith("sqlite"):
            # check_same_thread=False: the Flask app serves requests on several
            # threads; writes are still serialized by the app-level locks.
            # timeout: SQLite busy-timeout (wait instead of "database is locked").
            kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}
            config.resolve_data_dir().mkdir(parents=True, exist_ok=True)
        _engine = create_engine(url, **kwargs)
    return _engine


def _dumps(obj):
    return json.dumps(obj, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Init + one-time migration of the legacy JSON files
# ---------------------------------------------------------------------------

def init_db():
    """Create tables (idempotent) and, on a fresh DB, import the legacy JSON
    files from the data directory exactly once."""
    eng = engine()
    metadata.create_all(eng)
    _import_legacy_json(eng)
    # Must run AFTER the legacy import (it writes to kv, which would otherwise
    # make the guest-import "table empty" check skip the guest config).
    _migrate_ticket_nr(eng)


def _table_empty(conn, table):
    return conn.execute(select(func.count()).select_from(table)).scalar() == 0


def _read_json_file(path):
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        _log.warning("Legacy-Import: %s nicht lesbar (%s)", path.name, exc)
    return None


def _import_legacy_json(eng):
    data_dir = config.resolve_data_dir()
    with eng.begin() as conn:
        # tickets.json -> list of dicts
        if _table_empty(conn, tickets_t):
            items = _read_json_file(data_dir / "tickets.json")
            if isinstance(items, list) and items:
                rows = []
                for t in items:
                    if not t.get("id"):           # ensure the id lives IN the data too
                        t["id"] = uuid.uuid4().hex
                    rows.append({"id": str(t["id"]), "data": _dumps(t)})
                conn.execute(insert(tickets_t), rows)
                _log.info("Legacy-Import: %d Tickets übernommen", len(items))
        # users.json -> {name: {...}}
        if _table_empty(conn, users_t):
            users = _read_json_file(data_dir / "users.json")
            if isinstance(users, dict) and users:
                conn.execute(insert(users_t), [
                    {"name": k, "data": _dumps(v)} for k, v in users.items()])
                _log.info("Legacy-Import: %d Benutzer übernommen", len(users))
        # audit.json -> list of entries
        if _table_empty(conn, audit_t):
            log = _read_json_file(data_dir / "audit.json")
            if isinstance(log, list) and log:
                conn.execute(insert(audit_t), [{"data": _dumps(e)} for e in log])
                _log.info("Legacy-Import: %d Protokoll-Einträge übernommen", len(log))
        # guest.json -> single dict
        if _table_empty(conn, kv_t):
            guest = _read_json_file(data_dir / "guest.json")
            if isinstance(guest, dict) and guest:
                conn.execute(insert(kv_t), {"key": "guest", "data": _dumps(guest)})
                _log.info("Legacy-Import: Gast-Konfiguration übernommen")


# ---------------------------------------------------------------------------
# Running ticket number (monotonic, never reused – survives deletions)
# ---------------------------------------------------------------------------

def _migrate_ticket_nr(eng):
    """One-time backfill: assign a running ``nr`` to existing tickets that lack
    one (in insertion/rowid order) and seed the counter accordingly. Idempotent
    – does nothing once every ticket has a number."""
    with eng.begin() as conn:
        rows = conn.execute(
            select(tickets_t.c.id, tickets_t.c.data).order_by(text("rowid"))).all()
        if not rows:
            return
        max_nr = 0
        missing = []
        for tid, blob in rows:
            t = json.loads(blob)
            if isinstance(t.get("nr"), int):
                max_nr = max(max_nr, t["nr"])
            else:
                missing.append((tid, t))
        nr = max_nr
        for tid, t in missing:
            nr += 1
            t["nr"] = nr
            conn.execute(update(tickets_t).where(tickets_t.c.id == tid)
                         .values(data=_dumps(t)))
        if missing:
            _log.info("Migration: %d Tickets eine laufende Nummer zugewiesen",
                      len(missing))
        # Counter must be at least the highest assigned number.
        row = conn.execute(
            select(kv_t.c.data).where(kv_t.c.key == TICKET_SEQ_KEY)).first()
        cur = int(json.loads(row[0])) if row else 0
        if nr > cur:
            if row:
                conn.execute(update(kv_t).where(kv_t.c.key == TICKET_SEQ_KEY)
                             .values(data=_dumps(nr)))
            else:
                conn.execute(insert(kv_t).values(key=TICKET_SEQ_KEY, data=_dumps(nr)))


def next_ticket_nr():
    """Allocate and persist the next running ticket number atomically.
    Monotonic across the process; numbers are never reused, even after a ticket
    is deleted."""
    with engine().begin() as conn:
        row = conn.execute(
            select(kv_t.c.data).where(kv_t.c.key == TICKET_SEQ_KEY)).first()
        nxt = (int(json.loads(row[0])) if row else 0) + 1
        if row:
            conn.execute(update(kv_t).where(kv_t.c.key == TICKET_SEQ_KEY)
                         .values(data=_dumps(nxt)))
        else:
            conn.execute(insert(kv_t).values(key=TICKET_SEQ_KEY, data=_dumps(nxt)))
        return nxt


# ---------------------------------------------------------------------------
# Tickets
# ---------------------------------------------------------------------------

def get_tickets():
    """All tickets as a list of dicts, in insertion order."""
    with engine().connect() as conn:
        rows = conn.execute(
            select(tickets_t.c.data).order_by(text("rowid"))).all()
    return [json.loads(r[0]) for r in rows]


def save_tickets(tickets):
    """Persist the full ticket list atomically (replace-all in one transaction).
    Ensures every ticket has an id."""
    payload = []
    for t in tickets:
        if not t.get("id"):
            t["id"] = uuid.uuid4().hex
        payload.append({"id": str(t["id"]), "data": _dumps(t)})
    with engine().begin() as conn:
        conn.execute(delete(tickets_t))
        if payload:
            conn.execute(insert(tickets_t), payload)


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

def get_users():
    """User accounts as {name: {...}}."""
    with engine().connect() as conn:
        rows = conn.execute(select(users_t.c.name, users_t.c.data)).all()
    return {r[0]: json.loads(r[1]) for r in rows}


def save_users(users):
    """Persist the full user dict atomically (replace-all)."""
    payload = [{"name": k, "data": _dumps(v)} for k, v in users.items()]
    with engine().begin() as conn:
        conn.execute(delete(users_t))
        if payload:
            conn.execute(insert(users_t), payload)


# ---------------------------------------------------------------------------
# Audit log (append + cap)
# ---------------------------------------------------------------------------

def get_audit():
    """All audit entries in chronological order."""
    with engine().connect() as conn:
        rows = conn.execute(
            select(audit_t.c.data).order_by(audit_t.c.seq)).all()
    return [json.loads(r[0]) for r in rows]


def append_audit(entry, max_entries):
    """Append one entry; trim the oldest beyond max_entries. One transaction."""
    with engine().begin() as conn:
        conn.execute(insert(audit_t), {"data": _dumps(entry)})
        count = conn.execute(select(func.count()).select_from(audit_t)).scalar()
        if count > max_entries:
            n = count - max_entries
            oldest = conn.execute(
                select(audit_t.c.seq).order_by(audit_t.c.seq).limit(n)
            ).scalars().all()
            if oldest:
                conn.execute(delete(audit_t).where(audit_t.c.seq.in_(oldest)))


# ---------------------------------------------------------------------------
# Guest config (single row in kv)
# ---------------------------------------------------------------------------

def get_guest():
    with engine().connect() as conn:
        row = conn.execute(
            select(kv_t.c.data).where(kv_t.c.key == "guest")).first()
    return json.loads(row[0]) if row else {}


def save_guest(data):
    blob = _dumps(data)
    with engine().begin() as conn:
        exists = conn.execute(
            select(kv_t.c.key).where(kv_t.c.key == "guest")).first()
        if exists:
            conn.execute(update(kv_t).where(kv_t.c.key == "guest").values(data=blob))
        else:
            conn.execute(insert(kv_t).values(key="guest", data=blob))


# ---------------------------------------------------------------------------
# Backup (SQLite-Snapshot fuer den Admin-Download)
# ---------------------------------------------------------------------------

def backup_sqlite_to(target):
    """Schreibt einen konsistenten Snapshot der SQLite-Datenbank nach `target`
    (SQLite-Online-Backup-API statt Datei-Kopie - keine Torn Reads, auch wenn
    parallel geschrieben wird). Wirft RuntimeError, wenn die App nicht auf
    SQLite laeuft (DATABASE_URL zeigt auf eine verwaltete DB; Backups macht
    dort der Datenbankdienst selbst)."""
    eng = engine()
    if eng.url.get_backend_name() != "sqlite":
        raise RuntimeError("Backup-Download gibt es nur bei SQLite-Datenhaltung")
    dest = sqlite3.connect(str(target))
    try:
        raw = eng.raw_connection()
        try:
            # .driver_connection = das rohe sqlite3.Connection hinter dem Pool
            raw.driver_connection.backup(dest)
        finally:
            raw.close()
    finally:
        dest.close()
