"""Test fuer den generischen kv-Store."""
import db
import dev  # noqa: F401  # stellt sicher, dass init_db bereits lief


def test_get_set_kv_roundtrip():
    db.set_kv("test_key", {"a": 1})
    assert db.get_kv("test_key") == {"a": 1}
    db.set_kv("test_key", "zwei")
    assert db.get_kv("test_key") == "zwei"
    assert db.get_kv("gibts_nicht") is None
