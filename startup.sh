#!/usr/bin/env bash
# Azure App Service (Linux) Startup Command für die Flask-WSGI-App.
#
# Bewusst EIN Worker: SQLite liegt auf dem /home-Share (SMB), dessen
# Datei-Locking über Prozesse/Instanzen hinweg unzuverlässig ist; die
# In-Process-Locks der App sichern nur EINEN Prozess. Nebenläufigkeit über
# Threads, nicht über zusätzliche Worker. NICHT skalieren, ohne vorher
# DATABASE_URL auf eine verwaltete DB umzustellen (siehe DEPLOY-AZURE.md).
#
# App Service als Startup Command eintragen:  startup.sh
exec gunicorn --bind=0.0.0.0:${PORT:-8000} --workers 1 --threads 4 --timeout 120 dev:app
