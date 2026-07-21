---
name: AuCom IT-Support Tickets
description: Internes Ticket-, Wissens- und On-/Offboarding-Werkzeug im AuCom-Corporate-Design
colors:
  aucom-orange: "#EB5D0B"
  aucom-grey: "#696158"
  aucom-light: "#ECEBE9"
  white: "#FFFFFF"
  black: "#000000"
  stroke: "#cfcac3"
typography:
  display:
    fontFamily: "DIN Round Pro, Arial, sans-serif"
    fontSize: "22px"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "normal"
  title:
    fontFamily: "DIN Round Pro, Arial, sans-serif"
    fontSize: "18px"
    fontWeight: 700
    lineHeight: 1.3
    letterSpacing: "normal"
  section:
    fontFamily: "DIN Round Pro, Arial, sans-serif"
    fontSize: "13px"
    fontWeight: 700
    lineHeight: 1.3
    letterSpacing: "0.02em"
  body:
    fontFamily: "DIN Round Pro, Arial, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: "normal"
  label:
    fontFamily: "DIN Round Pro, Arial, sans-serif"
    fontSize: "12px"
    fontWeight: 400
    lineHeight: 1.4
    letterSpacing: "normal"
rounded:
  chip: "3px"
  sm: "4px"
  bubble: "8px"
  pill: "12px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "18px"
  xl: "24px"
components:
  button-primary:
    backgroundColor: "{colors.aucom-orange}"
    textColor: "{colors.white}"
    rounded: "{rounded.sm}"
    padding: "8px 14px"
  button-nav:
    backgroundColor: "{colors.white}"
    textColor: "{colors.aucom-grey}"
    rounded: "{rounded.sm}"
    padding: "8px 14px"
  input-search:
    backgroundColor: "{colors.white}"
    textColor: "{colors.black}"
    rounded: "{rounded.sm}"
    padding: "10px"
  card-ticket:
    backgroundColor: "{colors.white}"
    textColor: "{colors.black}"
    rounded: "{rounded.sm}"
    padding: "12px 14px"
  badge-extern:
    backgroundColor: "{colors.aucom-orange}"
    textColor: "{colors.white}"
    rounded: "{rounded.chip}"
    padding: "1px 6px"
  badge-intern:
    backgroundColor: "{colors.stroke}"
    textColor: "{colors.aucom-grey}"
    rounded: "{rounded.chip}"
    padding: "1px 6px"
---

# Design System: AuCom IT-Support Tickets

## 1. Overview

**Creative North Star: "Die Werkbank"**

Das System ist eine aufgeräumte Werkbank: Werkzeuge liegen griffbereit, aber die
Arbeitsfläche bleibt frei. Weiße Flächen (`#FFFFFF`) schweben auf einem gedeckten
hellen Grund (`#ECEBE9`); Struktur entsteht durch Tonwert-Schichtung und dünne
Konturen (`#cfcac3`), nicht durch Schatten oder Rahmen-Deko. Das gedeckte AuCom-Grau
(`#696158`) ist der Anker für Überschriften, Logo und ruhige Sekundärinformation;
das AuCom-Orange (`#EB5D0B`) ist der einzige Akzent und wird bewusst sparsam gesetzt
— es markiert das eine, worauf es gerade ankommt.

Zwei Publika teilen sich die Fläche. Das Team arbeitet täglich in dichten
Übersichten (Dashboard-Karten, Filter, Detail-Dialog); der gelegentliche Melder
bekommt eine reduzierte, unmissverständliche Ansicht. Beide sprechen dieselbe
visuelle Sprache, aber die Dichte skaliert mit der Rolle: Team-Tiefe hier,
Melder-Klarheit dort.

Das System weist ausdrücklich zurück: den überladenen Enterprise-Look von Jira
oder ServiceNow mit Feld- und Menüwust; verspielt-buntes Consumer-Design; und den
generischen Bootstrap-/Admin-Template-Look von der Stange. Es sieht nach AuCom aus,
nicht nach Framework-Default.

**Key Characteristics:**
- Heller, gedeckter Arbeitsgrund; weiße Karten als Werkstücke darauf.
- Orange nur als seltener Akzent — Rarität ist der Punkt.
- Flach im Ruhezustand; Tiefe nur als Reaktion (Hover, Dialog).
- Durchgängig 4px-Radius; DIN Round Pro als einzige Schriftfamilie.
- Dichte folgt der Rolle: Team dicht, Melder ruhig.

## 2. Colors

Ein gedeckter, warmneutraler Grund mit genau einem sättigungsstarken Akzent.

### Primary
- **AuCom-Orange** (`#EB5D0B`): Der einzige Akzent. Primär-Buttons, Fokus-Ränder,
  aktive Zustände, linker Karten-Streifen, „extern"-Badge, hohe/dringende
  Priorität. Auf ≤10 % jeder Ansicht begrenzt.

### Neutral
- **AuCom-Grau** (`#696158`): Anker für Überschriften, Logo, Sekundärtext, Meta-
  Angaben und ruhige Badges. Nicht für lange Fließtexte auf hellem Grund.
- **AuCom-Hell** (`#ECEBE9`): Seiten-Hintergrund und getönte Innenflächen
  (Nachrichten-/Lösungsboxen).
- **Weiß** (`#FFFFFF`): Karten, Dialoge, Eingabefelder — die „Werkstücke".
- **Schwarz** (`#000000`): Fließtext auf weißem/hellem Grund.
- **Kontur-Grau** (`#cfcac3`): Ränder von Eingaben, Karten-Trennlinien, dezente
  Umrandungen.

### Named Rules
**Die Ein-Akzent-Regel.** Orange trägt höchstens ~10 % einer Ansicht. Wird alles
orange, ist nichts mehr betont. Im Zweifel Grau oder eine getönte Fläche nehmen.

**Die Fließtext-Regel.** Längerer Text ist Schwarz auf Weiß/Hell, niemals Grau —
Grau ist für Überschriften, Meta und Labels. Grauer Fließtext verfehlt 4,5:1.

## 3. Typography

**Display/Body Font:** DIN Round Pro (Fallback Arial, sans-serif) — eine einzige
Familie in den Schnitten 400, 500 (Medium) und 700.

**Character:** Humanistisch-runde Grotesk aus dem AuCom-Corporate-Design; sachlich,
freundlich, gut lesbar bei kleinen Größen. Kein Font-Pairing — Hierarchie entsteht
über Gewicht und Größe, nicht über eine zweite Familie.

### Hierarchy
- **Display** (700, 22px, 1.2): Seitentitel (`h1`), in Grau. Es gibt bewusst keine
  Hero-Größe — dies ist ein Werkzeug, kein Marketing.
- **Title** (700, 18px, 1.3): Dialog-/Modal-Titel, in Grau.
- **Section** (700, 13px, leicht gesperrt): Abschnittsüberschriften (`h3`), oft in
  Versalien, in Grau — gliedern den Detail-Dialog und die Seitenbereiche.
- **Body** (400, 14px, 1.5): Nachrichten, Lösungen, Kommentare, in Schwarz.
- **Label** (400, 12px) / **Meta** (11px): Autor, Zeitstempel, Zähler, in Grau.

### Named Rules
**Die Eine-Familie-Regel.** Nur DIN Round Pro. Keine zweite Schrift einführen;
Betonung kommt aus Gewicht (700) und Größe, nicht aus einem neuen Font.

## 4. Elevation

Flach im Ruhezustand. Tiefe wird über Tonwert-Schichtung erzeugt — weiße Flächen
auf hellem Grund, getönte Boxen (`#ECEBE9`) innerhalb weißer Karten — und nur
sparsam über weiche Schatten. Schatten sind ambient, nie hart.

### Shadow Vocabulary
- **Ruhe-Schatten** (`box-shadow: 0 1px 3px rgba(0,0,0,0.08)`): Karten, Dialoge,
  die Landing-Karte — kaum sichtbare Abhebung vom Grund.
- **Hover-Schatten** (`box-shadow: 0 2px 8px rgba(0,0,0,0.1)`): Ticket-Karte beim
  Überfahren, zusammen mit leichtem `translateY`.

### Named Rules
**Die Flach-im-Ruhezustand-Regel.** Flächen liegen ruhig. Ein stärkerer Schatten
erscheint nur als Antwort auf einen Zustand (Hover, geöffneter Dialog), nie als
Dauer-Deko.

## 5. Components

### Buttons
- **Shape:** Sanft gerundet (4px), durchgehend.
- **Primary** (`button-primary`): Orange Fläche, weißer Text, Padding `8px 14px` —
  Senden/Bestätigen (Melder-Kommentar, Team-Senden, Landing-CTA). Hover:
  `opacity: 0.9`.
- **Nav/Sekundär** (`button-nav`): Weiße Fläche, grauer Text, 1px Kontur (`#cfcac3`).
  Hover: Rand und Text wechseln auf Orange. Für Navigation und ruhige Aktionen.

### Inputs / Fields
- **Style:** Weiße Fläche, 1px Kontur (`#cfcac3`), 4px Radius (`input-search`).
- **Focus:** Rand wechselt auf Orange, `outline: none` — der einzige Fokus-Akzent.

### Cards / Containers
- **Corner Style:** 4px.
- **Background:** Weiß auf hellem Grund; getönte Innenboxen (`#ECEBE9`) für
  Nachricht/Lösung.
- **Shadow Strategy:** Ruhe-Schatten; Hover-Schatten nur bei klickbaren Karten
  (siehe Elevation).
- **Signature — der Prioritäts-Streifen.** Ticket-Karten tragen links einen
  farbigen Streifen, dessen **Breite** die Priorität kodiert: 4px grau (niedrig),
  9px grau (mittel), 15px orange (hoch), 22px orange (dringend). Breite = Dringlichkeit,
  auf einen Blick lesbar.

### Chips / Badges
- **Typ-Pill** (`.ticket-typ`, 12px Radius): „Fehler" grau gefüllt, „Aufgabe" weiß
  mit grauer Kontur.
- **Sichtbarkeits-Badge** (3px Radius): „🌐 Für Melder sichtbar" orange gefüllt
  (`badge-extern`), „🔒 intern" grau gefüllt (`badge-intern`).

### Navigation
- Header-Nav aus `button-nav`-Buttons (Startseite, Nicht lösbar, Wissensdatenbank).
  Text-Links (Verwaltung/Abmelden) in Grau, Hover Orange.

### Signature — Melder-Verlauf (Chat-Bubbles)
In „Meine Tickets" wird der Kommentarverlauf als Chat dargestellt: eigene Beiträge
rechts, orange getönt (`#fdf1e9`) mit orangem Kantenstreifen; IT-Antworten links,
grau getönt (`#f5f4f2`). 8px Radius. Trennt die zwei Stimmen ohne Worte.

## 6. Do's and Don'ts

### Do:
- **Do** Orange als seltenen Akzent einsetzen (≤10 % je Ansicht) — Primär-Aktion,
  Fokus, das eine Wichtige.
- **Do** Fließtext in Schwarz auf Weiß/Hell setzen; Grau nur für Überschriften,
  Meta und Labels (Kontrast ≥4,5:1).
- **Do** Flächen flach lassen; Schatten nur als Zustandsantwort (Hover/Dialog).
- **Do** DIN Round Pro als einzige Familie verwenden; Hierarchie über Gewicht/Größe.
- **Do** 4px-Radius durchhalten (12px nur für Typ-Pills, 8px nur für Chat-Bubbles).

### Don't:
- **Don't** den überladenen Jira/ServiceNow-Enterprise-Look bauen — keine Feld-
  und Menüwust, keine gleichförmigen Karten-Raster endlos gestapelt.
- **Don't** verspielt-buntes Consumer-Design einführen; es ist ein Arbeitswerkzeug.
- **Don't** den generischen Bootstrap-/Admin-Template-Look übernehmen.
- **Don't** eine zweite Schriftfamilie oder graue Fließtexte einführen.
- **Don't** Orange großflächig fluten — das zerstört die Ein-Akzent-Regel.
- **Don't** dekorative Glas-/Blur-Effekte oder Verlaufstext verwenden.
