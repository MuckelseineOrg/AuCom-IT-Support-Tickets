"""Generates a self-signed TLS certificate for HTTPS operation (fallback).

The RECOMMENDED approach is to import a certificate issued by your CA or the
UniFi OS Console via the web admin area (the certificate page).
A self-signed certificate produces a company-wide warning in the browser
(the connection is still encrypted) and serves only for the initial setup
or for emergencies.

Usage:
  python generate_cert.py                          (localhost + machine name)
  python generate_cert.py tickets.firma.local 192.168.1.50
                                                   (additional names/IPs)
Optional:
  --out DIRECTORY      Target directory (default: certs/ next to this script)
  --days DAYS          Validity in days (default: 825)

The organization (O/OU/country/...) is read CENTRALLY from data/cert_config.json
(web admin area, "org identity"); if it is missing, "IT Support Tickets" applies.
Result: cert.pem (public) and key.pem (private key - keep it secret!).
"""
import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv

import cert_manager

# Load config.ini so SSL_CERT/SSL_KEY are honoured (cert_manager.cert_path()
# reads them). Otherwise a regenerated certificate would land in certs/ while
# the server keeps loading the configured path and reports "Zertifikat fehlt".
load_dotenv(Path(__file__).parent / "config.ini")


def main():
    parser = argparse.ArgumentParser(
        description="Selbstsigniertes TLS-Zertifikat erzeugen (Fallback)")
    parser.add_argument("names", nargs="*",
                        help="Zusätzliche Hostnamen oder IP-Adressen des Servers")
    parser.add_argument("--out", default=None,
                        help="Zielverzeichnis (Standard: aktiver SSL_CERT/SSL_KEY-Pfad)")
    parser.add_argument("--days", type=int, default=825,
                        help="Gültigkeit in Tagen (Standard: 825)")
    args = parser.parse_args()

    if args.out:
        out_dir = Path(args.out)
        cert_file = out_dir / "cert.pem"
        key_file = out_dir / "key.pem"
    else:
        # Default to the paths the server actually loads (honours SSL_CERT/
        # SSL_KEY from config.ini), so the new certificate becomes the active one
        # and the registry refresh below always fires.
        cert_file = cert_manager.cert_path()
        key_file = cert_manager.key_path()
        out_dir = cert_file.parent

    if cert_file.exists() or key_file.exists():
        answer = input(f"{cert_file.name}/{key_file.name} existieren bereits"
                        f" in {out_dir} – überschreiben? [j/N] ").strip().lower()
        if answer not in ("j", "ja", "y", "yes"):
            sys.exit("Abbruch – nichts geändert.")

    # Generation + org identity live centrally in cert_manager (no duplicates).
    org = cert_manager.load_org_config()
    cert_pem, key_pem = cert_manager.generate_self_signed(args.names, args.days, org)

    out_dir.mkdir(parents=True, exist_ok=True)
    cert_manager.atomic_write_bytes(key_file, key_pem)
    cert_manager.atomic_write_bytes(cert_file, cert_pem)
    perm_err = cert_manager.harden_key_permissions(key_file)

    # If we wrote the active path, update the registry accordingly
    # so that web status and CLI see the same certificate.
    try:
        if cert_file.resolve() == cert_manager.cert_path().resolve():
            cert_manager.refresh_registry_from_disk(actor="CLI (generate_cert.py)")
    except OSError:
        pass

    san_display = ", ".join(
        str(getattr(n, "value", n)) for n in cert_manager.build_san(args.names))
    print(f"Selbstsigniertes Zertifikat erstellt ({args.days} Tage gültig):")
    print(f"  {cert_file}")
    print(f"  {key_file}  (privater Schlüssel – geheim halten!)")
    print(f"  Organisation: {org.get('organization') or '(keine)'}")
    print(f"  Gültig für:   {san_display}")
    if perm_err:
        print(f"  Hinweis: Dateirechte konnten nicht gehärtet werden ({perm_err}).")
    print("  Hinweis: Browser zeigen bei selbstsignierten Zertifikaten eine "
          "Warnung.\n  Für ein warnungsfreies Zertifikat: Web-Adminbereich → "
          "„Zertifikat“ → Import.")


if __name__ == "__main__":
    main()
