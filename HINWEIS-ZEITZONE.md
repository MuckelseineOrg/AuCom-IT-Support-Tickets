# Hinweis für Moritz: Zeitzonen statt App-Setting `TZ`

Stand 26.11.2026, von Jonathan (mit Claude). Betrifft Code, deshalb liegt
die Umsetzung bei dir.

## Entscheidung

`TZ=Europe/Berlin` wird in der Produktion **nicht** gesetzt. Aufgabe 3.1 in
`AUFTRAG-JONATHAN.md` entfällt damit. Die App bekommt bald Nutzer außerhalb
Deutschlands, zum Beispiel in Dubai. Jeder soll Uhrzeiten in seiner eigenen
Ortszeit sehen.

## Was heute passiert

- Der Server speichert Zeitstempel ohne Zone, etwa mit
  `datetime.now().isoformat()` in `tickets.py`, `boarding.py`, `auth.py` und
  `jobs.py`. Auf App Service ist das UTC, weil `TZ` nie gesetzt war.
- Der Browser zeigt die Zeiten schon dynamisch an (`toLocaleTimeString` in
  `static/js/common.js`, `templates/dashboard.html`,
  `templates/protokoll.html`, `static/js/ticket-notify.js`). Einen Zeitstempel
  ohne Zone liest er aber als seine eigene Ortszeit.
- Ergebnis: In Sendenhorst steht jede Uhrzeit eine Stunde zu früh, im Sommer
  zwei. In Dubai wären es vier.

`TZ=Europe/Berlin` würde das nur für Deutschland reparieren. Dubai läge
weiter drei Stunden daneben. Außerdem wären alte Einträge UTC und neue
deutsche Zeit, beides ohne Zone, und hinterher nicht mehr zu trennen. Dass
heute alles einheitlich UTC ist, macht den Umbau einfach.

## Vorschlag

1. Neue Zeitstempel mit Zone speichern, also
   `datetime.now(timezone.utc).isoformat()`. Ergibt `...T13:00:00+00:00`.
   Am besten über einen Helfer in `core.py`, damit es eine Stelle gibt.
2. Alte Einträge ohne Zone als UTC behandeln. Das stimmt, weil `TZ` nie
   gesetzt war. Entweder eine einmalige Migration in `app.db` und
   `archive.db` oder ein Fallback beim Ausliefern, der `+00:00` anhängt.
3. Im Frontend ändert sich wenig. `new Date(iso)` rechnet einen Zeitstempel
   mit Zone von selbst in die Ortszeit des Betrachters um. Prüfen, ob irgendwo
   Datumsstrings ohne Uhrzeit (`dateStr + 'T00:00:00'`, Deadline) betroffen
   sind. Ein reines Datum soll ein Datum bleiben und nicht verrutschen.

## Stellen mit fester Bezugszeit

Hier gibt es keinen Betrachter, also braucht es einen festen Tag. Vorschlag:
`Europe/Berlin` im Code festschreiben (`zoneinfo.ZoneInfo("Europe/Berlin")`),
nicht über eine Umgebungsvariable.

- `jobs.py`: Datum des täglichen Backups, Überfällig-Erinnerung, Grenze für
  die 90-Tage-Auslagerung und das Aufräumen loser Anhänge
- `boarding.py`: Datum in der Notiz beim Zuweisen (`%d.%m.%Y`)
- `dev.py`: Zeitstempel im Backup-Dateinamen
- Deadline-Vergleich „überfällig": gilt ab Mitternacht deutscher Zeit

## Tests

- Ein neuer Zeitstempel endet auf `+00:00`.
- Ein alter Eintrag ohne Zone wird als UTC ausgeliefert.
- Die Tagesjobs rechnen mit dem Kalendertag in Berlin, auch kurz nach
  Mitternacht deutscher Zeit (dann ist in UTC noch der Vortag).
