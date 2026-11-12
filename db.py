"""SQLite-backed persistence (SQLAlchemy Core) for tickets and audit.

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
import os
import sqlite3
import uuid

from sqlalchemy import (Column, Integer, LargeBinary, MetaData, String, Table,
                        Text, create_engine, delete, func, insert, select,
                        text, update)

import config

metadata = MetaData()

tickets_t = Table(
    "tickets", metadata,
    Column("id", String, primary_key=True),
    Column("data", Text, nullable=False),
)
onboarding_t = Table(
    "onboarding", metadata,
    Column("id", String, primary_key=True),
    Column("data", Text, nullable=False),
)
offboarding_t = Table(
    "offboarding", metadata,
    Column("id", String, primary_key=True),
    Column("data", Text, nullable=False),
)
audit_t = Table(
    "audit", metadata,
    Column("seq", Integer, primary_key=True, autoincrement=True),
    Column("data", Text, nullable=False),
)
# Generic single-row store for small singletons (e.g. small counters).
kv_t = Table(
    "kv", metadata,
    Column("key", String, primary_key=True),
    Column("data", Text, nullable=False),
)

# Image attachments for tickets/comments. Blobs live in the DB so the admin
# backup snapshot covers them; growth is bounded by the 90-day archive sweep.
attachments_t = Table(
    "attachments", metadata,
    Column("id", String, primary_key=True),
    Column("ticket_id", String, nullable=False),
    Column("kommentar_id", String, nullable=True),  # NULL = attached to the report
    Column("filename", String, nullable=False),
    Column("mime", String, nullable=False),
    Column("size", Integer, nullable=False),
    Column("zeit", String, nullable=False),
    Column("data", LargeBinary, nullable=False),
)

# kv key holding the monotonic ticket counter (running number, never reused).
TICKET_SEQ_KEY = "ticket_seq"
ONBOARDING_SEQ_KEY = "onboarding_seq"
OFFBOARDING_SEQ_KEY = "offboarding_seq"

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
# Init
# ---------------------------------------------------------------------------

def init_db():
    """Create tables (idempotent)."""
    metadata.create_all(engine())


# ---------------------------------------------------------------------------
# Running ticket number (monotonic, never reused – survives deletions)
# ---------------------------------------------------------------------------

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


def save_tickets(tickets, insert_attachments=(), delete_attachments_of=()):
    """Persist the full ticket list atomically (replace-all in one transaction).
    Ensures every ticket has an id. Attachment rows to add (insert_attachments)
    and ticket ids whose attachments go away (delete_attachments_of) are written
    in the SAME transaction, so a ticket never exists without its images or the
    other way round."""
    payload = []
    for t in tickets:
        if not t.get("id"):
            t["id"] = uuid.uuid4().hex
        payload.append({"id": str(t["id"]), "data": _dumps(t)})
    gone = [str(i) for i in delete_attachments_of]
    with engine().begin() as conn:
        conn.execute(delete(tickets_t))
        if payload:
            conn.execute(insert(tickets_t), payload)
        for att in insert_attachments:
            conn.execute(insert(attachments_t).values(**att))
        if gone:
            conn.execute(delete(attachments_t)
                         .where(attachments_t.c.ticket_id.in_(gone)))


# ---------------------------------------------------------------------------
# Onboarding submissions
# ---------------------------------------------------------------------------

def next_onboarding_nr():
    """Allocate and persist the next running onboarding number (monotonic)."""
    with engine().begin() as conn:
        row = conn.execute(
            select(kv_t.c.data).where(kv_t.c.key == ONBOARDING_SEQ_KEY)).first()
        nxt = (int(json.loads(row[0])) if row else 0) + 1
        if row:
            conn.execute(update(kv_t).where(kv_t.c.key == ONBOARDING_SEQ_KEY)
                         .values(data=_dumps(nxt)))
        else:
            conn.execute(insert(kv_t).values(key=ONBOARDING_SEQ_KEY, data=_dumps(nxt)))
        return nxt


def get_onboardings():
    """All onboarding submissions as a list of dicts, in insertion order."""
    with engine().connect() as conn:
        rows = conn.execute(
            select(onboarding_t.c.data).order_by(text("rowid"))).all()
    return [json.loads(r[0]) for r in rows]


def save_onboardings(items):
    """Persist the full onboarding list atomically (replace-all)."""
    payload = []
    for o in items:
        if not o.get("id"):
            o["id"] = uuid.uuid4().hex
        payload.append({"id": str(o["id"]), "data": _dumps(o)})
    with engine().begin() as conn:
        conn.execute(delete(onboarding_t))
        if payload:
            conn.execute(insert(onboarding_t), payload)


# ---------------------------------------------------------------------------
# Offboarding cases
# ---------------------------------------------------------------------------

def next_offboarding_nr():
    """Allocate and persist the next running offboarding number (monotonic)."""
    with engine().begin() as conn:
        row = conn.execute(
            select(kv_t.c.data).where(kv_t.c.key == OFFBOARDING_SEQ_KEY)).first()
        nxt = (int(json.loads(row[0])) if row else 0) + 1
        if row:
            conn.execute(update(kv_t).where(kv_t.c.key == OFFBOARDING_SEQ_KEY)
                         .values(data=_dumps(nxt)))
        else:
            conn.execute(insert(kv_t).values(key=OFFBOARDING_SEQ_KEY, data=_dumps(nxt)))
        return nxt


def get_offboardings():
    """All offboarding cases as a list of dicts, in insertion order."""
    with engine().connect() as conn:
        rows = conn.execute(
            select(offboarding_t.c.data).order_by(text("rowid"))).all()
    return [json.loads(r[0]) for r in rows]


def save_offboardings(items):
    """Persist the full offboarding list atomically (replace-all)."""
    payload = []
    for o in items:
        if not o.get("id"):
            o["id"] = uuid.uuid4().hex
        payload.append({"id": str(o["id"]), "data": _dumps(o)})
    with engine().begin() as conn:
        conn.execute(delete(offboarding_t))
        if payload:
            conn.execute(insert(offboarding_t), payload)


# ---------------------------------------------------------------------------
# Attachments (image blobs)
# ---------------------------------------------------------------------------

_ATT_META_COLS = [attachments_t.c.id, attachments_t.c.ticket_id,
                  attachments_t.c.kommentar_id, attachments_t.c.filename,
                  attachments_t.c.mime, attachments_t.c.size,
                  attachments_t.c.zeit]


def insert_attachment(att):
    with engine().begin() as conn:
        conn.execute(insert(attachments_t).values(**att))


def get_attachment(att_id):
    """Full attachment row (including blob) or None."""
    with engine().connect() as conn:
        row = conn.execute(select(attachments_t)
                           .where(attachments_t.c.id == att_id)).mappings().first()
    return dict(row) if row else None


def get_attachments_meta(ticket_id):
    """All attachment rows of one ticket, without the blob."""
    with engine().connect() as conn:
        rows = conn.execute(select(*_ATT_META_COLS)
                            .where(attachments_t.c.ticket_id == str(ticket_id))
                            ).mappings().all()
    return [dict(r) for r in rows]


def count_attachments(ticket_id, kommentar_id):
    cond = (attachments_t.c.kommentar_id.is_(None) if kommentar_id is None
            else attachments_t.c.kommentar_id == kommentar_id)
    with engine().connect() as conn:
        return conn.execute(
            select(func.count()).select_from(attachments_t)
            .where(attachments_t.c.ticket_id == str(ticket_id)).where(cond)
        ).scalar()


def delete_attachments(ids):
    ids = list(ids)
    if not ids:
        return
    with engine().begin() as conn:
        conn.execute(delete(attachments_t).where(attachments_t.c.id.in_(ids)))


def delete_attachments_by_comment(ticket_id, comment_ids):
    comment_ids = list(comment_ids)
    if not comment_ids:
        return
    with engine().begin() as conn:
        conn.execute(delete(attachments_t)
                     .where(attachments_t.c.ticket_id == str(ticket_id))
                     .where(attachments_t.c.kommentar_id.in_(comment_ids)))


def delete_attachments_for_tickets(ticket_ids):
    ticket_ids = [str(t) for t in ticket_ids]
    if not ticket_ids:
        return
    with engine().begin() as conn:
        conn.execute(delete(attachments_t)
                     .where(attachments_t.c.ticket_id.in_(ticket_ids)))


def get_attachments_index():
    """Slim index of all attachments (id, ticket_id, kommentar_id, zeit) for
    the orphan sweep."""
    with engine().connect() as conn:
        rows = conn.execute(select(attachments_t.c.id, attachments_t.c.ticket_id,
                                   attachments_t.c.kommentar_id,
                                   attachments_t.c.zeit)).mappings().all()
    return [dict(r) for r in rows]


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
# Generic kv access
# ---------------------------------------------------------------------------

def get_kv(key):
    """Value stored under `key` in the kv table, or None."""
    with engine().connect() as conn:
        row = conn.execute(
            select(kv_t.c.data).where(kv_t.c.key == key)).first()
    return json.loads(row[0]) if row else None


def set_kv(key, value):
    """Insert or update `key` in the kv table."""
    blob = _dumps(value)
    with engine().begin() as conn:
        exists = conn.execute(
            select(kv_t.c.key).where(kv_t.c.key == key)).first()
        if exists:
            conn.execute(update(kv_t).where(kv_t.c.key == key).values(data=blob))
        else:
            conn.execute(insert(kv_t).values(key=key, data=blob))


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


# ---------------------------------------------------------------------------
# Long-term archive: second SQLite file in DATA_DIR. Deliberately always
# SQLite (even with DATABASE_URL set) - see the langzeitarchiv design spec.
# ---------------------------------------------------------------------------

archive_metadata = MetaData()
archive_tickets_t = tickets_t.to_metadata(archive_metadata)
archive_attachments_t = attachments_t.to_metadata(archive_metadata)
archive_onboarding_t = onboarding_t.to_metadata(archive_metadata)
archive_offboarding_t = offboarding_t.to_metadata(archive_metadata)

_archive_engine = None


def archive_db_path():
    return config.resolve_data_dir() / "archive.db"


def archive_engine():
    """Lazily created engine for archive.db; creates file + tables on first use."""
    global _archive_engine
    if _archive_engine is None:
        config.resolve_data_dir().mkdir(parents=True, exist_ok=True)
        _archive_engine = create_engine(
            "sqlite:///" + archive_db_path().as_posix(), future=True,
            connect_args={"check_same_thread": False, "timeout": 30})
        archive_metadata.create_all(_archive_engine)
    return _archive_engine


def copy_to_archive(tickets):
    """Copy tickets and their attachments into archive.db. Idempotent: an
    existing ticket row is REPLACED (after an interrupted sweep the ticket may
    have been edited live - the archive must hold the version that is about to
    leave the live DB), existing attachments are skipped. Does NOT delete
    anything from the live DB - the caller removes live rows only after this
    returns."""
    ids = [str(t["id"]) for t in tickets]
    if not ids:
        return 0
    with engine().connect() as conn:
        att_rows = conn.execute(
            select(attachments_t).where(attachments_t.c.ticket_id.in_(ids))
        ).mappings().all()
    with archive_engine().begin() as conn:
        conn.execute(delete(archive_tickets_t)
                     .where(archive_tickets_t.c.id.in_(ids)))
        conn.execute(insert(archive_tickets_t),
                     [{"id": str(t["id"]), "data": _dumps(t)} for t in tickets])
        att_ids = [r["id"] for r in att_rows]
        have_att = set()
        if att_ids:
            have_att = set(conn.execute(
                select(archive_attachments_t.c.id)
                .where(archive_attachments_t.c.id.in_(att_ids))).scalars())
        new_att = [dict(r) for r in att_rows if r["id"] not in have_att]
        if new_att:
            conn.execute(insert(archive_attachments_t), new_att)
    return len(ids)


def get_archive_tickets():
    with archive_engine().connect() as conn:
        rows = conn.execute(
            select(archive_tickets_t.c.data).order_by(text("rowid"))).all()
    return [json.loads(r[0]) for r in rows]


def update_archive_ticket(ticket_id, changes):
    """Merge `changes` into one archived ticket. Returns the updated ticket,
    None if the id is unknown."""
    with archive_engine().begin() as conn:
        row = conn.execute(select(archive_tickets_t.c.data)
                           .where(archive_tickets_t.c.id == ticket_id)).first()
        if row is None:
            return None
        ticket = json.loads(row[0])
        ticket.update(changes)
        conn.execute(update(archive_tickets_t)
                     .where(archive_tickets_t.c.id == ticket_id)
                     .values(data=_dumps(ticket)))
    return ticket


def delete_archive_ticket(ticket_id):
    """Remove one archived ticket together with its attachments. Returns the
    removed ticket, None if the id is unknown."""
    with archive_engine().begin() as conn:
        row = conn.execute(select(archive_tickets_t.c.data)
                           .where(archive_tickets_t.c.id == ticket_id)).first()
        if row is None:
            return None
        conn.execute(delete(archive_attachments_t)
                     .where(archive_attachments_t.c.ticket_id == ticket_id))
        conn.execute(delete(archive_tickets_t)
                     .where(archive_tickets_t.c.id == ticket_id))
    return json.loads(row[0])


def get_archive_attachment(att_id):
    with archive_engine().connect() as conn:
        row = conn.execute(select(archive_attachments_t)
                           .where(archive_attachments_t.c.id == att_id)
                           ).mappings().first()
    return dict(row) if row else None


def backup_archive_to(target):
    """Consistent snapshot of archive.db (same online-backup mechanism as the
    live DB). FileNotFoundError if no archive exists yet."""
    if not archive_db_path().exists():
        raise FileNotFoundError("Noch kein Langzeitarchiv vorhanden.")
    dest = sqlite3.connect(str(target))
    try:
        raw = archive_engine().raw_connection()
        try:
            raw.driver_connection.backup(dest)
        finally:
            raw.close()
    finally:
        dest.close()


def _copy_records_to_archive(table, items):
    """Copy plain JSON records (onboarding/offboarding, no attachments) into
    archive.db. Idempotent: rows that already exist are skipped. Does NOT delete
    from the live DB - the caller removes live rows only after this returns."""
    ids = [str(i["id"]) for i in items]
    if not ids:
        return 0
    with archive_engine().begin() as conn:
        have = set(conn.execute(
            select(table.c.id).where(table.c.id.in_(ids))).scalars())
        payload = [{"id": str(i["id"]), "data": _dumps(i)}
                   for i in items if str(i["id"]) not in have]
        if payload:
            conn.execute(insert(table), payload)
    return len(ids)


def copy_onboardings_to_archive(items):
    return _copy_records_to_archive(archive_onboarding_t, items)


def copy_offboardings_to_archive(items):
    return _copy_records_to_archive(archive_offboarding_t, items)


def _get_archive_records(table):
    with archive_engine().connect() as conn:
        rows = conn.execute(select(table.c.data).order_by(text("rowid"))).all()
    return [json.loads(r[0]) for r in rows]


def get_archive_onboardings():
    return _get_archive_records(archive_onboarding_t)


def get_archive_offboardings():
    return _get_archive_records(archive_offboarding_t)
