# TODO

Offene Aufgaben und Ideen für das Ticketsystem. Diese Liste wird laufend
gepflegt — **vor der Arbeit hier reinschauen** und Erledigtes abhaken.

Unter jedem Punkt steht der abgestimmte Umfang (Entscheidungen aus der Planung).

Die Liste wurde am 26.11.2026 auf Wunsch von Moritz geleert. Der Stand davor
steht in der Git-Historie dieses Branches, zuletzt in Commit `d43bcaf`.

## Offen

- [ ] **Onboarding: Checkboxen zum Abarbeiten wie beim Offboarding**
  *(2026-11-26, offen)*
  - Wunsch Moritz (26.11.): Öffnet ein Team-Mitglied in der
    Onboarding-Übersicht ein eingegangenes Onboarding, soll es dort wie beim
    Offboarding Checkboxen zum Abarbeiten geben.
  - Heute: Der Dialog der Übersicht (`openModal` in
    `templates/onboarding.html`) zeigt Status, Bearbeiter und die Antworten
    des Formulars nur zum Lesen. Den Status („Neu", „In Bearbeitung",
    „Erledigt") setzt das Team von Hand über das Dropdown in der Liste
    (`api_onboarding_update` in `boarding.py`).
  - Vorbild Offboarding: Aufgaben aus einer Vorlage, je Aufgabe ein Haken und
    eine Notiz, ein Button „Speichern". Der Status ergibt sich aus dem
    Fortschritt (`_instantiate_tasks`, `_offboarding_status`,
    `api_offboarding_update` in `boarding.py`, Dialog in
    `templates/offboarding.html`).
  - [ ] Klären: Woran hängen die Haken? An den Antworten des Formulars (je
    bestellter Position ein Haken, zum Beispiel Laptop oder Teams) oder an
    einer eigenen Aufgaben-Vorlage wie beim Offboarding.
  - [ ] Klären: Ergibt sich der Status dann aus den Haken, oder bleibt das
    Dropdown.
  - [ ] Umsetzung mit Tests und Klicktest im Browser.
