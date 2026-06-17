"""Central management of the HTTPS certificate (import + fallback + registry).

The main path is the IMPORT of a certificate issued by a CA or the UniFi OS
Console (certificate + private key). If the certificate file already contains
intermediate certificates (a "fullchain" PEM), they are kept and written into
cert.pem so the server presents the complete chain. As a fallback, a
self-signed certificate can still be generated (only for initial
setup/emergencies, not trusted).

Deliberately FREE of Flask/server imports, so the module is testable in
isolation and can also be used by the CLI (generate_cert.py) and by the setup.

Paths are read through functions from os.environ (NOT frozen into constants at
import time) – this way tests can redirect DATA_DIR/SSL_CERT/SSL_KEY
to a temp directory. Never test against the real data.

The central org identity and a history of the active certificate live in
<DATA_DIR>/cert_config.json ("organization-wide stored").
"""
import ipaddress
import json
import math
import os
import shutil
import socket
import subprocess
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed448, ed25519, padding, rsa
from cryptography.x509.oid import NameOID

BASE_DIR = Path(__file__).resolve().parent

DEFAULT_CERT_NAME = "cert.pem"
DEFAULT_KEY_NAME = "key.pem"

# Default org identity. "IT Support Tickets" keeps backward compatibility with
# the value previously hardcoded in generate_cert.py.
ORG_DEFAULTS = {
    "organization": "IT Support Tickets",
    "organizational_unit": "",
    "country": "",        # 2-letter ISO code (e.g. DE) or empty
    "state": "",
    "locality": "",
}

# Serializes all writing certificate operations (import/backup/registry).
_cert_io_lock = threading.Lock()


class CertValidationError(Exception):
    """Carries a user-friendly German message in .message."""

    def __init__(self, message):
        super().__init__(message)
        self.message = message


# ---------------------------------------------------------------------------
# Paths (read fresh from the environment every time – important for tests)
# ---------------------------------------------------------------------------

def _data_dir():
    return Path(os.environ.get("DATA_DIR") or (BASE_DIR / "data"))


def _certs_dir():
    return BASE_DIR / "certs"


def cert_path():
    val = os.environ.get("SSL_CERT")
    return Path(val) if val else _certs_dir() / DEFAULT_CERT_NAME


def key_path():
    val = os.environ.get("SSL_KEY")
    return Path(val) if val else _certs_dir() / DEFAULT_KEY_NAME


def cert_config_file():
    return _data_dir() / "cert_config.json"


def is_onedrive_path(path):
    """True if the path is inside a OneDrive sync folder (sync risk for the
    private key)."""
    return "onedrive" in str(path).lower()


# ---------------------------------------------------------------------------
# Atomic writing – shared with dev.py / manage_users.py via io_utils.
# atomic_write_bytes is re-exported here because generate_cert.py imports it
# as cert_manager.atomic_write_bytes.
# ---------------------------------------------------------------------------

from io_utils import atomic_write_bytes, atomic_write_json as _atomic_write_json


def _to_bytes(data):
    """Accepts str or bytes and strips a possible BOM."""
    if data is None:
        return b""
    if isinstance(data, str):
        return data.lstrip("﻿").encode("utf-8")
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:]
    return data


# ---------------------------------------------------------------------------
# Validation (path-free – takes bytes/objects, fully unit-testable)
# ---------------------------------------------------------------------------

def load_cert(pem_bytes):
    try:
        return x509.load_pem_x509_certificate(_to_bytes(pem_bytes))
    except Exception:
        raise CertValidationError(
            "Das Zertifikat ist nicht lesbar. Erwartet wird PEM-Format "
            "(beginnt mit -----BEGIN CERTIFICATE-----).")


def load_chain(pem_bytes):
    """Reads one or more PEM certificates (chain). Empty -> []."""
    data = _to_bytes(pem_bytes)
    if not data.strip():
        return []
    try:
        return list(x509.load_pem_x509_certificates(data))
    except Exception:
        raise CertValidationError(
            "Die Zertifikatskette ist nicht lesbar (erwartet PEM-Zertifikate).")


def load_private_key(pem_bytes, passphrase=None):
    data = _to_bytes(pem_bytes)
    pw = passphrase
    if isinstance(pw, str):
        pw = pw.encode("utf-8") if pw else None
    try:
        return serialization.load_pem_private_key(data, password=pw)
    except TypeError:
        # Key is encrypted, but no passphrase was passed.
        raise CertValidationError(
            "Der private Schlüssel ist passwortgeschützt. Bitte die Passphrase angeben.")
    except ValueError:
        if pw:
            raise CertValidationError(
                "Die Passphrase ist falsch oder die Datei ist kein gültiger "
                "privater Schlüssel.")
        raise CertValidationError(
            "Der private Schlüssel ist nicht lesbar. Erwartet wird ein PEM-Schlüssel "
            "(-----BEGIN PRIVATE KEY----- o.ä.).")
    except Exception:
        raise CertValidationError("Der private Schlüssel ist nicht lesbar.")


def key_matches_cert(key, cert):
    """True if the private key belongs to the certificate. Compares the public
    keys as DER (works for RSA/EC/Ed25519/Ed448)."""
    enc = serialization.Encoding.DER
    fmt = serialization.PublicFormat.SubjectPublicKeyInfo
    try:
        return key.public_key().public_bytes(enc, fmt) == \
            cert.public_key().public_bytes(enc, fmt)
    except Exception:
        return False


def cert_validity(cert):
    not_after = getattr(cert, "not_valid_after_utc", None) or \
        cert.not_valid_after.replace(tzinfo=timezone.utc)
    not_before = getattr(cert, "not_valid_before_utc", None) or \
        cert.not_valid_before.replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    # Round the remaining time so a cert with a few hours left does not report
    # "0 days left" (round up while still valid); expired certs stay strictly
    # negative so the "ABGELAUFEN" checks keying off days_left < 0 still fire.
    secs = (not_after - now).total_seconds()
    days_left = math.ceil(secs / 86400) if secs >= 0 else math.floor(secs / 86400)
    return {
        "not_before": not_before,
        "not_after": not_after,
        "days_left": days_left,
        "is_expired": now > not_after,
        "is_not_yet_valid": now < not_before,
    }


def cert_sans(cert):
    """DNS and IP SANs as a list of strings (like server_runtime.cert_info)."""
    try:
        san = cert.extensions.get_extension_for_class(
            x509.SubjectAlternativeName).value
        names = [str(n) for n in san.get_values_for_type(x509.DNSName)]
        names += [str(ip) for ip in san.get_values_for_type(x509.IPAddress)]
        return names
    except x509.ExtensionNotFound:
        return []


def is_ca_cert(cert):
    try:
        bc = cert.extensions.get_extension_for_class(x509.BasicConstraints).value
        return bool(bc.ca)
    except x509.ExtensionNotFound:
        return False


def _verify_signed_by(child, parent):
    """Raises an exception if 'child' was NOT signed by the public key of
    'parent'."""
    pub = parent.public_key()
    sig = child.signature
    tbs = child.tbs_certificate_bytes
    halg = child.signature_hash_algorithm
    if isinstance(pub, rsa.RSAPublicKey):
        pub.verify(sig, tbs, padding.PKCS1v15(), halg)
    elif isinstance(pub, ec.EllipticCurvePublicKey):
        pub.verify(sig, tbs, ec.ECDSA(halg))
    elif isinstance(pub, (ed25519.Ed25519PublicKey, ed448.Ed448PublicKey)):
        pub.verify(sig, tbs)
    else:
        raise ValueError("Unbekannter Schlüsseltyp für die Signaturprüfung.")


def is_self_signed(cert):
    if cert.subject != cert.issuer:
        return False
    try:
        _verify_signed_by(cert, cert)
    except Exception:
        # Subject==Issuer, but signature not verifiable – treat as self-signed
        # anyway (it is in any case not CA-confirmed).
        pass
    return True


def fingerprint(cert):
    raw = cert.fingerprint(hashes.SHA256()).hex()
    return ":".join(raw[i:i + 2] for i in range(0, len(raw), 2)).upper()


def order_chain(leaf, chain):
    """Sorts the intermediate certificates in the order leaf -> ... -> root
    based on issuer/subject. Returns (ordered_list, warnings)."""
    by_subject = {c.subject.rfc4514_string(): c for c in chain}
    ordered, warnings, seen = [], [], set()
    current = leaf
    while True:
        nxt = by_subject.get(current.issuer.rfc4514_string())
        if nxt is None:
            break
        fp = nxt.fingerprint(hashes.SHA256())
        if fp in seen:
            warnings.append("Die Zertifikatskette enthält eine Schleife.")
            break
        ordered.append(nxt)
        seen.add(fp)
        if nxt.subject == nxt.issuer:  # root reached
            break
        current = nxt
    leftover = [c for c in chain
                if c.fingerprint(hashes.SHA256()) not in seen]
    if leftover:
        warnings.append("Einige Zertifikate der Kette passten nicht zur "
                        "Reihenfolge und wurden unverändert übernommen.")
        ordered.extend(leftover)
    return ordered, warnings


def _split_fullchain(cert_pem):
    """Splits a possibly combined 'fullchain' PEM into
    (leaf, [further_certs])."""
    certs = load_chain(cert_pem)
    if not certs:
        raise CertValidationError(
            "Es wurde kein Zertifikat gefunden (PEM erwartet).")
    return certs[0], certs[1:]


def validate_import(cert_pem, key_pem, passphrase=None):
    """Fully checks certificate + key.

    Returns:
      {ok, errors[], warnings[], info{...}, normalized{cert,key}|None}
    'normalized' contains PEM bytes RE-SERIALIZED via cryptography – this
    automatically cleans up CRLF/BOM/whitespace and is ready to write. If the
    certificate file carries intermediates (fullchain), they are appended to
    the leaf so the server presents a complete chain from a single file.
    Raises CertValidationError on missing/unreadable mandatory inputs.
    """
    if not _to_bytes(cert_pem).strip():
        raise CertValidationError(
            "Zertifikat fehlt – Datei hochladen oder PEM-Text einfügen.")
    if not _to_bytes(key_pem).strip():
        raise CertValidationError(
            "Privater Schlüssel fehlt – Datei hochladen oder PEM-Text einfügen.")

    errors, warnings = [], []
    leaf, extra = _split_fullchain(cert_pem)
    key = load_private_key(key_pem, passphrase)

    chain_certs = list(extra)

    if not key_matches_cert(key, leaf):
        errors.append("Der private Schlüssel passt nicht zum Zertifikat "
                      "(unterschiedliche öffentliche Schlüssel).")

    val = cert_validity(leaf)
    if val["is_expired"]:
        errors.append("Das Zertifikat ist am "
                      f"{val['not_after'].strftime('%d.%m.%Y')} abgelaufen.")
    if val["is_not_yet_valid"]:
        errors.append("Das Zertifikat wird erst ab "
                      f"{val['not_before'].strftime('%d.%m.%Y')} gültig.")

    sans = cert_sans(leaf)
    if not sans:
        warnings.append("Das Zertifikat enthält keine SANs – moderne Browser "
                        "zeigen evtl. eine Warnung.")
    selfsigned = is_self_signed(leaf)
    if selfsigned:
        warnings.append("Selbstsigniertes Zertifikat – Browser zeigen eine "
                        "Warnung (nicht von einer CA bestätigt).")
    if is_ca_cert(leaf):
        warnings.append("Dies sieht aus wie ein CA-Zertifikat, nicht wie ein "
                        "Server-Zertifikat.")
    if not val["is_expired"] and 0 <= val["days_left"] <= 30:
        warnings.append(f"Das Zertifikat läuft in {val['days_left']} Tagen ab.")

    ordered_chain = []
    if chain_certs:
        ordered_chain, chain_warn = order_chain(leaf, chain_certs)
        warnings.extend(chain_warn)

    ok = not errors
    normalized = None
    if ok:
        cert_bytes = leaf.public_bytes(serialization.Encoding.PEM)
        if ordered_chain:
            cert_bytes += b"".join(c.public_bytes(serialization.Encoding.PEM)
                                   for c in ordered_chain)
        normalized = {
            "cert": cert_bytes,
            "key": key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption()),
        }

    info = {
        "subject": leaf.subject.rfc4514_string(),
        "issuer": leaf.issuer.rfc4514_string(),
        "sans": sans,
        "not_before": val["not_before"],
        "not_after": val["not_after"],
        "days_left": val["days_left"],
        "kind": "self-signed" if selfsigned else "ca",
        "fingerprint_sha256": fingerprint(leaf),
        "chain_len": len(ordered_chain),
    }
    return {"ok": ok, "errors": errors, "warnings": warnings,
            "info": info, "normalized": normalized}


# ---------------------------------------------------------------------------
# Org identity + registry (cert_config.json)
# ---------------------------------------------------------------------------

def _load_raw_config():
    p = cert_config_file()
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}
    return {}


def load_org_config():
    org = dict(ORG_DEFAULTS)
    stored = _load_raw_config().get("org") or {}
    org.update({k: v for k, v in stored.items() if k in ORG_DEFAULTS})
    return org


def validate_org_config(org):
    """None if valid – otherwise a German error message."""
    if not isinstance(org, dict):
        return "Ungültige Org-Konfiguration."
    country = (org.get("country") or "").strip()
    if country and len(country) != 2:
        return "Land muss ein 2-Buchstaben-Code sein (z.B. DE) oder leer bleiben."
    labels = {"organization": "Organisation",
              "organizational_unit": "Abteilung",
              "state": "Bundesland", "locality": "Ort"}
    for key, label in labels.items():
        val = org.get(key) or ""
        if len(val) > 64:
            return f"{label} ist zu lang (max. 64 Zeichen)."
        if any(ord(c) < 32 for c in val):
            return f"{label} enthält ungültige Steuerzeichen."
    return None


def save_org_config(org):
    err = validate_org_config(org)
    if err:
        raise CertValidationError(err)
    clean = dict(ORG_DEFAULTS)
    clean.update({k: (org.get(k) or "").strip() for k in ORG_DEFAULTS})
    if clean["country"]:
        clean["country"] = clean["country"].upper()
    cfg = _load_raw_config()
    cfg["org"] = clean
    _atomic_write_json(cert_config_file(), cfg)
    return clean


def iso(v):
    """ISO-8601 string for a datetime, else the value unchanged."""
    return v.isoformat() if hasattr(v, "isoformat") else v


# Internal alias kept for the writers below.
_iso = iso


def jsonify_cert_info(info):
    """Copy of a cert-info dict with the datetime fields (not_before/not_after)
    turned into ISO strings - ready for jsonify. Shared with the web layer
    (dev.py) so the datetime->JSON rule lives in one place."""
    out = dict(info)
    for key in ("not_before", "not_after"):
        if key in out:
            out[key] = iso(out[key])
    return out


def _record_active(info, actor):
    cfg = _load_raw_config()
    now_iso = datetime.now().isoformat()
    new_active = {
        "imported_at": now_iso,
        "by": actor,
        "kind": info.get("kind"),
        "subject": info.get("subject"),
        "issuer": info.get("issuer"),
        "fingerprint_sha256": info.get("fingerprint_sha256"),
        "not_before": _iso(info.get("not_before")),
        "not_after": _iso(info.get("not_after")),
        "sans": info.get("sans", []),
    }
    old = cfg.get("active")
    if old:
        old = dict(old)
        old["replaced_at"] = now_iso
        hist = cfg.get("history") or []
        hist.append(old)
        cfg["history"] = hist[-50:]   # oldest entries drop out
    cfg["active"] = new_active
    _atomic_write_json(cert_config_file(), cfg)


def registry():
    cfg = _load_raw_config()
    return {"active": cfg.get("active"), "history": cfg.get("history") or []}


# ---------------------------------------------------------------------------
# Import (write path with backup/rollback)
# ---------------------------------------------------------------------------

def _backup_existing(paths):
    existing = [Path(p) for p in paths if p and Path(p).exists()]
    if not existing:
        return None
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    bdir = existing[0].parent / "backup" / ts
    bdir.mkdir(parents=True, exist_ok=True)
    saved = []
    for p in existing:
        dest = bdir / p.name
        try:
            shutil.copy2(p, dest)
            saved.append((p, dest))
        except OSError:
            pass
    return {"dir": bdir, "files": saved}


def _restore_backup(backup):
    if not backup:
        return
    for orig, dest in backup["files"]:
        try:
            shutil.copy2(dest, orig)
        except OSError:
            pass


def _current_user_sid():
    """SID of the process identity (so the account the server actually runs
    under keeps access to the key). Uses whoami; None if unavailable."""
    try:
        out = subprocess.run(["whoami", "/user", "/fo", "csv", "/nh"],
                             capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return None
    for field in (out.stdout or "").replace('"', "").split(","):
        field = field.strip()
        if field.upper().startswith("S-1-"):
            return field
    return None


def harden_key_permissions(path):
    """Sets restrictive permissions on the private key. None on success,
    otherwise an error message (best-effort – does not abort the import)."""
    path = Path(path)
    if os.name != "nt":
        try:
            os.chmod(path, 0o600)
            return None
        except OSError as exc:
            return str(exc)
    try:
        subprocess.run(["icacls", str(path), "/inheritance:r"],
                       capture_output=True, text=True, timeout=15)
        grant = ["icacls", str(path), "/grant:r",
                 "*S-1-5-18:(F)", "*S-1-5-32-544:(F)"]
        # Grant the identity the server runs under (its SID), not only the
        # interactive %USERNAME%: a service account different from the importing
        # user would otherwise be locked out and TLS could not load the key.
        sid = _current_user_sid()
        if sid:
            grant.append(f"*{sid}:(F)")
        else:
            user = os.environ.get("USERNAME")
            if user:
                grant.append(f"{user}:(F)")
        out = subprocess.run(grant, capture_output=True, text=True, timeout=15)
        if out.returncode != 0:
            return (out.stderr or out.stdout or "icacls fehlgeschlagen").strip()
        # Verify the key is still readable by THIS process; if removing
        # inheritance locked us out, warn instead of letting TLS fail silently.
        try:
            with open(path, "rb"):
                pass
        except OSError as exc:
            return (f"Schlüssel nach dem Härten nicht mehr lesbar ({exc}). "
                    "Bitte SSL_KEY-Dateirechte prüfen (icacls).")
        return None
    except (OSError, subprocess.SubprocessError) as exc:
        return str(exc)


def import_certificate(cert_pem, key_pem, passphrase=None,
                       *, actor="unbekannt", kind=None):
    """Validates and installs a certificate. Writes key/cert atomically with
    backup and rollback on partial failure. Any intermediates bundled in the
    certificate file are written into cert.pem. Returns the info dict.
    Raises CertValidationError on hard errors."""
    result = validate_import(cert_pem, key_pem, passphrase)
    if not result["ok"]:
        raise CertValidationError(" ".join(result["errors"]))
    norm = result["normalized"]
    info = dict(result["info"])
    if kind:
        info["kind"] = kind

    cp, kp = cert_path(), key_path()
    with _cert_io_lock:
        cp.parent.mkdir(parents=True, exist_ok=True)
        backup = _backup_existing([kp, cp])
        try:
            atomic_write_bytes(kp, norm["key"])
            atomic_write_bytes(cp, norm["cert"])
        except Exception:
            _restore_backup(backup)
            raise
        perm_err = harden_key_permissions(kp)
        info["permission_warning"] = perm_err
        try:
            _record_active(info, actor)
        except OSError:
            pass   # registry is convenience, no reason to fail the import
    return info


# ---------------------------------------------------------------------------
# Self-signed certificate (fallback)
# ---------------------------------------------------------------------------

def build_san(extra_names):
    """SANs: localhost, 127.0.0.1, host name + all additional names/IPs."""
    dns_names = {"localhost", socket.gethostname().lower()}
    ips = {ipaddress.ip_address("127.0.0.1")}
    for name in extra_names or []:
        name = (name or "").strip()
        if not name:
            continue
        try:
            ips.add(ipaddress.ip_address(name))
        except ValueError:
            dns_names.add(name.lower())
    return ([x509.DNSName(n) for n in sorted(dns_names)]
            + [x509.IPAddress(ip) for ip in sorted(ips, key=str)])


def _subject_name(common_name, org):
    attrs = [x509.NameAttribute(NameOID.COMMON_NAME, common_name)]
    mapping = [
        (NameOID.ORGANIZATION_NAME, org.get("organization")),
        (NameOID.ORGANIZATIONAL_UNIT_NAME, org.get("organizational_unit")),
        (NameOID.COUNTRY_NAME, org.get("country")),
        (NameOID.STATE_OR_PROVINCE_NAME, org.get("state")),
        (NameOID.LOCALITY_NAME, org.get("locality")),
    ]
    for oid, val in mapping:
        val = (val or "").strip()
        if val:   # do NOT include empty fields in the subject
            attrs.append(x509.NameAttribute(oid, val))
    return x509.Name(attrs)


def generate_self_signed(names=None, days=825, org=None):
    """Generates a self-signed RSA-2048 certificate with the central org
    identity. Returns (cert_pem, key_pem) – does NOT write."""
    names = [n for n in (names or []) if (n or "").strip()]
    org = org if org is not None else load_org_config()
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    common_name = names[0] if names else socket.gethostname().lower()
    subject = issuer = _subject_name(common_name, org)
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=days))
        .add_extension(x509.SubjectAlternativeName(build_san(names)),
                       critical=False)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None),
                       critical=True)
        .sign(key, hashes.SHA256())
    )
    cert_pem = cert.public_bytes(serialization.Encoding.PEM)
    key_pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption())
    return cert_pem, key_pem


def create_self_signed_and_import(names=None, days=825, *, actor="unbekannt"):
    """Generates a self-signed certificate and installs it directly."""
    cert_pem, key_pem = generate_self_signed(names, days)
    return import_certificate(cert_pem, key_pem, actor=actor, kind="self-signed")


# ---------------------------------------------------------------------------
# Status / diagnostics (for the web status page and startup_checks)
# ---------------------------------------------------------------------------

def active_cert_info():
    """Metadata of the certificate currently stored on disk."""
    cp = cert_path()
    if not cp.exists():
        return {"vorhanden": False, "datei": str(cp)}
    try:
        cert = load_cert(cp.read_bytes())
    except CertValidationError as exc:
        return {"vorhanden": True, "datei": str(cp), "fehler": exc.message}
    except OSError as exc:
        return {"vorhanden": True, "datei": str(cp),
                "fehler": f"nicht lesbar: {exc}"}
    val = cert_validity(cert)
    return {
        "vorhanden": True,
        "datei": str(cp),
        "subject": cert.subject.rfc4514_string(),
        "issuer": cert.issuer.rfc4514_string(),
        "sans": cert_sans(cert),
        "not_before": val["not_before"],
        "not_after": val["not_after"],
        "days_left": val["days_left"],
        "is_expired": val["is_expired"],
        "kind": "self-signed" if is_self_signed(cert) else "ca",
        "fingerprint_sha256": fingerprint(cert),
        "key_vorhanden": key_path().exists(),
        "onedrive_warnung": is_onedrive_path(key_path()),
    }


def check_active_loadable():
    """None if cert+key are present, readable and matching each other (and not
    expired) – otherwise a German error message. Missing files are NOT reported
    here (server_runtime.startup_checks checks that separately)."""
    cp, kp = cert_path(), key_path()
    if not (cp.exists() and kp.exists()):
        return None
    try:
        cert = load_cert(cp.read_bytes())
        key = load_private_key(kp.read_bytes())
    except CertValidationError as exc:
        return exc.message
    except OSError as exc:
        return f"Zertifikat/Schlüssel nicht lesbar: {exc}"
    if not key_matches_cert(key, cert):
        return "Der private Schlüssel passt nicht zum Zertifikat."
    val = cert_validity(cert)
    if val["is_expired"]:
        return ("Das Zertifikat ist am "
                f"{val['not_after'].strftime('%d.%m.%Y')} abgelaufen.")
    return None


def refresh_registry_from_disk(actor="CLI"):
    """Records the certificate from disk as 'active' in the registry
    (e.g. after a CLI renew via generate_cert.py)."""
    info = active_cert_info()
    if not info.get("vorhanden") or "fehler" in info:
        return
    try:
        _record_active(info, actor)
    except OSError:
        pass
