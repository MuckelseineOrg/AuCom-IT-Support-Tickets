"""Tests fuer das Offboarding-Modul: Persistenz, Kern (Fall + Auto-Status),
Vorlagen-Editor und Retention/Archiv."""
from datetime import datetime, timedelta

import pytest

import db
import dev


# --- Phase 1: Persistenz ---

def test_offboarding_roundtrip_and_counter():
    n1 = db.next_offboarding_nr()
    n2 = db.next_offboarding_nr()
    assert n2 == n1 + 1
    db.save_offboardings([{"id": "off-1", "nr": n1, "name": "Max", "status": "Offen"}])
    got = db.get_offboardings()
    assert any(o["id"] == "off-1" and o["name"] == "Max" for o in got)


def test_copy_records_to_archive_idempotent():
    rec = {"id": "off-arch-1", "nr": 1, "name": "Erika", "status": "Erledigt"}
    assert db.copy_offboardings_to_archive([rec]) == 1
    assert db.copy_offboardings_to_archive([rec]) == 1  # kein Duplikat
    archived = db.get_archive_offboardings()
    assert sum(1 for x in archived if x["id"] == "off-arch-1") == 1
