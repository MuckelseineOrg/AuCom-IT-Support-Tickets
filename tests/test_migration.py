"""Tests fuer die kv-Migration guest -> staff (v0.8.0)."""
import json

from sqlalchemy import delete, insert, select

import db
import dev  # noqa: F401  # stellt sicher, dass init_db bereits lief


def _kv_raw(key):
    with db.engine().connect() as conn:
        row = conn.execute(
            select(db.kv_t.c.data).where(db.kv_t.c.key == key)).first()
    return json.loads(row[0]) if row else None


def _kv_write_raw(key, value):
    with db.engine().begin() as conn:
        conn.execute(delete(db.kv_t).where(db.kv_t.c.key == key))
        conn.execute(insert(db.kv_t).values(key=key, data=json.dumps(value)))


def _kv_delete_raw(key):
    with db.engine().begin() as conn:
        conn.execute(delete(db.kv_t).where(db.kv_t.c.key == key))


def test_migration_renames_guest_to_staff_and_keeps_hash():
    _kv_delete_raw("staff")
    _kv_write_raw("guest", {"password_hash": "HASH", "epoch": 7,
                            "title": "Guestuser AuCom"})
    db.init_db()
    staff = _kv_raw("staff")
    assert staff["password_hash"] == "HASH"
    assert staff["epoch"] == 7
    assert staff["title"] == "Mitarbeiter AuCom"
    assert _kv_raw("guest") is None


def test_migration_is_noop_without_guest_key():
    _kv_delete_raw("guest")
    _kv_delete_raw("staff")
    db.init_db()
    assert _kv_raw("staff") is None


def test_migration_does_not_overwrite_existing_staff():
    _kv_write_raw("staff", {"password_hash": "NEW", "epoch": 1})
    _kv_write_raw("guest", {"password_hash": "OLD", "epoch": 9})
    db.init_db()
    assert _kv_raw("staff")["password_hash"] == "NEW"
    assert _kv_raw("guest") is None


def test_get_set_kv_roundtrip():
    db.set_kv("test_key", {"a": 1})
    assert db.get_kv("test_key") == {"a": 1}
    db.set_kv("test_key", "zwei")
    assert db.get_kv("test_key") == "zwei"
    assert db.get_kv("gibts_nicht") is None
