# Product

## Register

product

## Platform

web

## Users

Zwei Gruppen teilen sich dieselbe App. Das **IT-Support-Team** (wenige Personen,
u. a. Moritz, Jonathan, Alex, Tobias) arbeitet täglich im Dashboard: Tickets
sichten, zuweisen, kommentieren, abschließen, dazu Wissensdatenbank und
On-/Offboarding. Alle übrigen **Tenant-Mitarbeiter** sind Melder — sie öffnen die
App nur gelegentlich, um ein Anliegen zu melden oder den Stand ihrer eigenen
Tickets zu sehen. Die Anmeldung läuft in Produktion über Azure Entra
(Easy Auth); die Rolle (Team/Admin vs. Melder) ergibt sich aus den
App-Settings.

## Product Purpose

Internes IT-Support-Ticketsystem der AuCom. Es bündelt bisher verstreute Kanäle
(Teams-Zuruf, MS-Forms, SharePoint-Planner) an einem Ort: Tickets melden und
bearbeiten, eine Wissensdatenbank aus gelösten Fällen, sowie On- und
Offboarding-Checklisten. Erfolg heißt: das Team behält ohne Reibung den
Überblick, und Melder wissen jederzeit, was mit ihrem Anliegen passiert.

## Positioning

Ein aufgeräumtes, hauseigenes Ticketsystem, das genau die AuCom-Abläufe
abbildet — ohne den Ballast großer Enterprise-Suites.

## Brand Personality

Sachlich, ruhig, verlässlich. Ein Arbeitswerkzeug im AuCom-Corporate-Design
(DIN Round Pro, Orange als Akzent, gedecktes Grau): effizient für den täglichen
Gebrauch des Teams, zugleich so klar, dass auch ein einmaliger Melder sich
sofort zurechtfindet. Kein Marketing-Ton, keine Verspieltheit.

## Anti-references

Kein überladenes Enterprise-Ticketsystem im Stil von Jira oder ServiceNow mit
Feld- und Menüwust. Kein verspielt-buntes Consumer-Design. Kein generischer
Bootstrap-/Admin-Template-Look von der Stange.

## Design Principles

Übersicht vor Dichte — das Team sieht auf einen Blick, was ansteht; Details
kommen on demand im Detail-Dialog, statt alles gleichzeitig zu zeigen.

Ein Klick weniger — häufige Aktionen wie Zuweisen, Erledigen oder Kommentieren
gehen ohne Umwege; der Server vergibt Zeitstempel und Regeln, damit der Nutzer
nicht mehr tippt als nötig.

Zwei Publika, eine App — Team-Tiefe und Melder-Einfachheit bleiben sauber
getrennt (intern/extern), ohne dem einen das andere zuzumuten.

AuCom, nicht Template — das Corporate Design wird konsequent, aber zurückhaltend
eingesetzt; das Werkzeug tritt hinter die Aufgabe zurück.

Serverwahrheit — Status, Zeitstempel und Rollen kommen vom Server; die UI zeigt
den echten Stand, keine optimistische Fiktion.

## Accessibility & Inclusion

Keine formalen Vorgaben, aber vernünftige Defaults: ausreichender Kontrast von
AuCom-Grau und -Orange auf hellem Grund, volle Tastaturbedienbarkeit der
Dialoge und Respekt vor `prefers-reduced-motion`. Die UI ist durchgehend
deutschsprachig.
