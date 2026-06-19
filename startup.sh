#!/usr/bin/env bash
# Azure App Service (Linux) Startup Command für die Flask-WSGI-App.
#
# Bewusst EIN Worker: der JSON-Datei-Speicher + der In-Process-Lock sind nur
# innerhalb EINES Prozesses sicher. Nebenläufigkeit über Threads, nicht über
# zusätzliche Worker. NICHT auf mehrere Instanzen skalieren, ohne vorher die
# Datenhaltung auf eine Datenbank umzustellen (siehe DEPLOY-AZURE.md).
#
# App Service als Startup Command eintragen:  startup.sh
exec gunicorn --bind=0.0.0.0:${PORT:-8000} --workers 1 --threads 4 --timeout 120 dev:app
