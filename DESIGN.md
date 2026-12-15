---
name: AuCom IT-Support Tickets
description: Internes Ticket-, Wissens- und On-/Offboarding-Werkzeug im AuCom-Corporate-Design
colors:
  aucom-orange: "#EB5D0B"
  aucom-grey: "#696158"
  aucom-light: "#ECEBE9"
  white: "#FFFFFF"
  black: "#000000"
  edge: "#8C857C"
  line: "#D9D5CF"
  selected: "#F3F2F0"
  orange-tint: "#FDF1E9"
typography:
  display:
    fontFamily: "DIN Round Pro, Arial, sans-serif"
    fontSize: "22px"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "normal"
  title:
    fontFamily: "DIN Round Pro, Arial, sans-serif"
    fontSize: "21px"
    fontWeight: 700
    lineHeight: 1.25
    letterSpacing: "normal"
  subject:
    fontFamily: "DIN Round Pro, Arial, sans-serif"
    fontSize: "15px"
    fontWeight: 700
    lineHeight: 1.4
    letterSpacing: "normal"
  section:
    fontFamily: "DIN Round Pro, Arial, sans-serif"
    fontSize: "13px"
    fontWeight: 700
    lineHeight: 1.3
    letterSpacing: "normal"
  body:
    fontFamily: "DIN Round Pro, Arial, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.45
    letterSpacing: "normal"
  label:
    fontFamily: "DIN Round Pro, Arial, sans-serif"
    fontSize: "12px"
    fontWeight: 400
    lineHeight: 1.4
    letterSpacing: "normal"
rounded:
  chip: "4px"
  sm: "5px"
  md: "6px"
  bubble: "8px"
  pill: "10px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "18px"
  xl: "24px"
components:
  button-primary:
    backgroundColor: "{colors.aucom-grey}"
    textColor: "{colors.white}"
    rounded: "{rounded.sm}"
    padding: "0 16px"
    height: "34px"
  button-row:
    backgroundColor: "{colors.white}"
    textColor: "{colors.black}"
    rounded: "{rounded.sm}"
    padding: "0 10px"
    height: "30px"
  nav-item:
    backgroundColor: "transparent"
    textColor: "{colors.black}"
    rounded: "{rounded.sm}"
    padding: "0 12px"
    height: "36px"
  input:
    backgroundColor: "{colors.white}"
    textColor: "{colors.black}"
    rounded: "{rounded.sm}"
    padding: "0 10px"
    height: "34px"
  row-ticket:
    backgroundColor: "{colors.white}"
    textColor: "{colors.black}"
    padding: "9px 8px 9px 26px"
  badge-status:
    backgroundColor: "{colors.white}"
    textColor: "{colors.black}"
    rounded: "{rounded.chip}"
    padding: "0 6px"
  badge-typ-fehler:
    backgroundColor: "{colors.aucom-grey}"
    textColor: "{colors.white}"
    rounded: "{rounded.pill}"
    padding: "0 9px"
  badge-typ-aufgabe:
    backgroundColor: "{colors.white}"
    textColor: "{colors.aucom-grey}"
    rounded: "{rounded.pill}"
    padding: "0 9px"
  badge-extern:
    backgroundColor: "{colors.orange-tint}"
    textColor: "{colors.black}"
    rounded: "{rounded.chip}"
    padding: "1px 6px"
  badge-intern:
    backgroundColor: "{colors.aucom-light}"
    textColor: "{colors.aucom-grey}"
    rounded: "{rounded.chip}"
    padding: "1px 6px"
---

# Design System: AuCom IT-Support Tickets

Stand 15.12.2026. Dieses Dokument beschreibt das Zielbild nach Entwurf C
(Tabelle mit linker Leiste und andockendem Detailbereich). Umgesetzt ist es
auf allen Seiten (`templates/seite.html`, Stile in
`static/css/geruest.css`, Formulare zusätzlich `static/css/formular.css`).
Plan und Kontrollansicht liegen unter
`docs/superpowers/plans/2026-12-15-dashboard-entwurf-c-detailbereich.md` und
der gleichnamigen `.html`.

## 1. Overview

**Creative North Star: "Die Werkbank"**

Das System ist eine aufgeräumte Werkbank: Werkzeuge liegen griffbereit, aber die
Arbeitsfläche bleibt frei. Die Arbeitsfläche ist weiß (`#FFFFFF`), Leiste,
Tagesbänder und getönte Innenflächen sind AuCom-Hell (`#ECEBE9`). Struktur
entsteht durch Tonwert-Schichtung und 1px-Linien (`#D9D5CF`), nicht durch Karten,
Schatten oder Rahmen-Deko. Das gedeckte AuCom-Grau (`#696158`) ist der Anker für
Überschriften, Logo, gefüllte Schaltflächen und ruhige Sekundärinformation; das
AuCom-Orange (`#EB5D0B`) ist der einzige Akzent und wird bewusst sparsam gesetzt.

Zwei Publika teilen sich die Fläche. Das Team arbeitet täglich in einer dichten
Tabelle mit Filtern und einem Detailbereich daneben; der gelegentliche Melder
bekommt eine reduzierte, unmissverständliche Ansicht. Beide sprechen dieselbe
visuelle Sprache, aber die Dichte skaliert mit der Rolle: Team-Tiefe hier,
Melder-Klarheit dort.

Das System weist ausdrücklich zurück: den überladenen Enterprise-Look von Jira
oder ServiceNow mit Feld- und Menüwust; verspielt-buntes Consumer-Design; und den
generischen Bootstrap-/Admin-Template-Look von der Stange. Es sieht nach AuCom aus,
nicht nach Framework-Default.

**Key Characteristics:**
- Weiße Arbeitsfläche, hellgraue Leiste; Tickets als Tabellenzeilen mit Trennlinie.
- Orange nur als Prioritätsbalken, Legende und Fokuslinie. Nie Fläche unter weißer Schrift.
- Flach im Ruhezustand; Schatten nur an Aufklappern und am Dialog.
- 5px-Radius für Eingaben und Schaltflächen; DIN Round Pro als einzige Schriftfamilie.
- Beschriftete Angaben statt Symbolen. Symbole tragen nur die drei offenen Status.
- Dichte folgt der Rolle: Team dicht, Melder ruhig.

## 2. Colors

Ein gedeckter, warmneutraler Grund mit genau einem sättigungsstarken Akzent. Die
Farbwerte folgen dem AuCom-Brandguide (Visual Identity, Mai 2026). Kontur, Linie,
Auswahlton und Orange-Tönung sind abgeleitete UI-Farben.

### Primary
- **AuCom-Orange** (`#EB5D0B`): Der einzige Akzent. Prioritätsbalken für Hoch und
  Dringend, Prioritätslegende, Fokuslinie, Kante des „Für Melder sichtbar"-Badges.
  Auf ≤10 % jeder Ansicht begrenzt.

### Neutral
- **AuCom-Grau** (`#696158`): Seitentitel, Abschnittsüberschriften, Meta-Angaben,
  Feldbeschriftungen, die einzeilige Nachrichtenvorschau in der Liste, gefüllte
  Schaltflächen und der Prioritätsbalken für Mittel.
- **AuCom-Hell** (`#ECEBE9`): Linke Leiste, Tagesband, aktiver Filter, Hover der
  Zeilenaktionen, getönte Innenflächen.
- **Weiß** (`#FFFFFF`): Arbeitsfläche, Eingabefelder, Zeilenaktionen.
- **Abschnitt** (`#F5F4F2`): Werkzeugleiste als Band über die volle Breite,
  Spaltenkopf der Tabelle.
- **Detail** (`#EFEDEA`): Detailbereich des Tickets, eine Stufe dunkler als der
  Abschnitt; Eingabefelder darin bleiben weiß.
- **Schwarz** (`#000000`): Betreff, Nachricht im Detailbereich, Kommentare, Werte
  hinter Beschriftungen.
- **Kontur** (`#8C857C`): Rahmen von Eingaben, Zeilenaktionen, Filterfeldern und
  Statuskennzeichen; Prioritätsbalken für Niedrig; Linie unter dem Spaltenkopf.
- **Linie** (`#D9D5CF`): Trennlinien zwischen Zeilen und Bereichen. Trägt keine
  Information und darf deshalb unter 3:1 liegen.
- **Auswahl** (`#F3F2F0`): Hintergrund des geöffneten Tickets in der Liste.
- **Orange-Tönung** (`#FDF1E9`): Badge „Für Melder sichtbar", eigene Reaktion,
  eigene Beiträge im Melder-Verlauf.

### Kontraste

| Paarung | Kontrast |
| --- | --- |
| Schwarz auf Weiß | 21:1 |
| AuCom-Grau auf Weiß | 6,08:1 |
| AuCom-Grau auf AuCom-Hell | 5,11:1 |
| AuCom-Grau auf Auswahl | 5,44:1 |
| Kontur auf Weiß | 3,65:1 |
| Orange auf Weiß (Balken, Fokus) | 3,44:1 |

### Named Rules
**Die Ein-Akzent-Regel.** Orange trägt höchstens ~10 % einer Ansicht. Wird alles
orange, ist nichts mehr betont. Im Zweifel Grau oder eine getönte Fläche nehmen.

**Die Kein-Weiß-auf-Orange-Regel.** Weiße Schrift auf Orange erreicht nur 3,44:1
und kommt nicht vor. Gefüllte Schaltflächen sind grau, Badges auf Orange-Tönung
tragen schwarze Schrift.

**Die Fließtext-Regel.** Längerer Text ist Schwarz auf Weiß. Grau ist für
Überschriften, Meta, Beschriftungen und die einzeilige Vorschau in der Liste.

## 3. Typography

**Display/Body Font:** DIN Round Pro (Fallback Arial, sans-serif) — eine einzige
Familie in den Schnitten 400, 500 (Medium) und 700. Der Brandguide sieht Arial für
interne Dokumente vor; Web-Anwendungen nennt er nicht. Die App bleibt bei
DIN Round Pro, die Schriftdateien liegen unter `static/fonts/`.

**Character:** Humanistisch-runde Grotesk aus dem AuCom-Corporate-Design; sachlich,
freundlich, gut lesbar bei kleinen Größen. Kein Font-Pairing — Hierarchie entsteht
über Gewicht und Größe, nicht über eine zweite Familie.

**Grundgröße:** 15px bei Zeilenhöhe 1,4 für Bedienelemente und Navigation.

### Hierarchy
- **Display** (700, 22px, 1.2): Seitentitel (`h1`), in Grau. Es gibt bewusst keine
  Hero-Größe — dies ist ein Werkzeug, kein Marketing.
- **Title** (700, 21px, 1.25): Betreff im Detailbereich, in Schwarz.
- **Subject** (700, 15px, 1.4): Betreff in der Ticketliste, in Schwarz.
- **Section** (700, 13px): Abschnittsüberschriften im Detailbereich, in Grau.
- **Body** (400, 14px, 1.45): Nachricht, Lösung, Kommentare, in Schwarz.
- **Label** (400, 12–13px): Meta, Feldbeschriftungen, Tagesband, Zähler, in Grau.
  Nummer und Uhrzeit mit tabellarischen Ziffern.

### Named Rules
**Die Eine-Familie-Regel.** Nur DIN Round Pro. Keine zweite Schrift einführen;
Betonung kommt aus Gewicht (700) und Größe, nicht aus einem neuen Font.

**Die Satzschreibung-Regel.** Titel, Überschriften und Beschriftungen in normaler
Groß- und Kleinschreibung. Versalien nur für sehr kurze Marken über einem größeren
Titel, wie die Art („FEHLER", „AUFGABE") im Kopf des Detailbereichs.

## 4. Layout

### Seitengerüst (Team-Ansichten)
- **Linke Leiste** (216px, AuCom-Hell, rechts 1px Linie): oben das Primary Logo in
  64px Höhe, darunter die Navigationsziele untereinander mit Zählern am rechten
  Rand, unten Anmeldung, „Verwaltung" und „Abmelden".
- **Titelbereich** (92px): Seitentitel und Unterzeile links, die Identity Mark oben
  rechts in mindestens 68px (Mindestgröße laut Brandguide).
- **Werkzeugleiste** in zwei Zeilen zwischen 1px Linien: oben Suche, Sortierung
  und rechts „Neues Ticket erstellen"; darunter „Aktionen & Filter", die Filter als
  Aufklappfelder und rechts „Protokoll".
- Leiste und Werkzeugleiste stehen fest. Liste und Detailbereich scrollen einzeln.

### Ticketliste als Tabelle
- Spaltenkopf (Ticket, Status, Bearbeiter, Aktionen) in 12px fett, Grau, mit 1px
  Kontur darunter; er bleibt beim Scrollen stehen.
- Zeilenraster bei 1440px: `fit-content(300px) minmax(0,1fr) 132px 168px 312px`,
  14px Spaltenabstand. Oben Betreff und einzeilige Nachricht, Status und
  Bearbeiter als Auswahlfelder; darunter Nummer, Art, Status, Ticketersteller,
  Ansprechpartner, Uhrzeit und „Mehr". Aktionen rechtsbündig über beide Zeilen.
- Tagesband 28px hoch in AuCom-Hell. Zwischen den Zeilen 1px Linie.
- Unter 1280px rückt die Nachricht unter den Betreff, die Aktionen stehen unter
  den Auswahlfeldern.

### Detailbereich
- Ab 1280px dockt das geöffnete Ticket rechts an. Die Liste wird 452px breit und
  zeigt Einträge in Postfach-Form; das geöffnete Ticket ist in Auswahl-Grau
  hinterlegt und trägt als einziges die Zeilenaktionen.
- Ein zweiter Klick auf das geöffnete Ticket, × oder Escape schließen ihn; die
  Tabelle steht dann wieder über die volle Breite.
- Unter 1280px öffnet das Ticket als Dialog über der abgedunkelten Seite.
- Textspalte höchstens 680px breit.
- **Kopf in vier Zeilen:** Nummer, Art als Marke, Status mit Symbol; „Ticketersteller:
  **Name** · Ansprechpartner: **Name**"; „Datum, Uhrzeit · Priorität: **Wert** ·
  Bearbeiter: **Name**"; darunter der bearbeitbare Betreff. Beschriftung in Grau,
  Werte in Schwarz.

## 5. Elevation

Flach im Ruhezustand. Tiefe entsteht über Tonwert-Schichtung — weiße Arbeitsfläche
neben hellgrauer Leiste, Tagesbänder und Auswahl in Grau — und über Linien.

### Shadow Vocabulary
- **Aufklapp-Schatten** (`box-shadow: 0 4px 12px rgba(0,0,0,0.12)`): geöffnete
  Filterfelder und das Formular „Neues Ticket erstellen".
- **Dialog-Schatten** (`box-shadow: 0 10px 40px rgba(0,0,0,0.28)`): Ticket als
  Dialog unter 1280px, Vorschlags- und Bestätigungsdialoge.

### Named Rules
**Die Flach-im-Ruhezustand-Regel.** Zeilen und Flächen haben keinen Schatten.
Hover ändert nur den Hintergrund (`#F8F7F6` an Zeilen, `#E1DFDB` an der Navigation,
AuCom-Hell an Zeilenaktionen), ohne Bewegung.

## 6. Components

### Buttons
- **Shape:** 5px Radius, durchgehend.
- **Primary** (`button-primary`): Graue Fläche, weiße Schrift, 34px hoch, 14px fett.
  „Neues Ticket erstellen", „Ticket hinzufügen", „Senden". Hover: `opacity: 0.9`.
- **Zeilenaktion** (`button-row`): Weiß mit 1px Kontur, schwarze Schrift, 30px hoch,
  13px fett. „Mir zuweisen", „Erledigt", „Nicht lösbar". Immer sichtbar in der
  Tabelle, in der geteilten Liste nur am geöffneten Ticket.
- **Hinzufügen** („+ Schritt hinzufügen", „Bild anhängen"): gestrichelte Kontur,
  graue Schrift, ohne Fläche.

### Inputs / Fields
- **Style:** Weiße Fläche, 1px Kontur (`#8C857C`), 5px Radius, 34px hoch; in
  Tabellenzeilen 30px.
- **Filterfeld:** Aufklappfeld mit 30px Höhe und Pfeil; die Checkboxen liegen in
  einer weißen Liste mit Aufklapp-Schatten darunter. Ein gesetzter Filter färbt das
  geschlossene Feld AuCom-Hell und setzt es fett.
- **Schnellfilter:** zusammenhängende Gruppe „Alle / Meine / Nicht zugewiesen" mit
  Zähler, 6px Radius; die aktive Auswahl ist grau gefüllt mit weißer Schrift.

### Focus
2px Linie in AuCom-Orange mit 2px Abstand (`:focus-visible`), an allen
Bedienelementen und an Ticketzeilen. Ersetzt den bisherigen orangen Rand.

### Signature — der Prioritätsbalken
Jede Ticketzeile trägt links einen Balken, dessen **Breite** die Priorität kodiert:
3px Kontur-Grau (niedrig), 6px AuCom-Grau (mittel), 10px Orange (hoch), 15px Orange
(dringend). Die Legende über der Liste zeigt dieselben Balken. Die Priorität steht
zusätzlich als Wort im Detailbereich und für Screenreader.

### Chips / Badges
- **Status** (`badge-status`, 4px Radius): weiße Fläche, 1px Kontur, schwarze
  Schrift, mit Symbol (🟠 Offen, 🔧 In Arbeit, ⏸ Wartet). Keine Farbflächen.
- **Art** (`badge-typ-*`, 10px Radius, Versalien 11px): „Fehler" grau gefüllt,
  „Aufgabe" weiß mit grauer Kontur. In der Liste steht die Art als Text.
- **Sichtbarkeit von Kommentaren:** „Für Melder sichtbar" auf Orange-Tönung mit
  oranger Kante und schwarzer Schrift (`badge-extern`), „intern" auf AuCom-Hell in
  Grau (`badge-intern`). Ohne Symbol.

### Navigation
- Linke Leiste mit `nav-item`: schwarze Schrift 15px, 36px hoch, Zähler grau am
  rechten Rand, Hover `#E1DFDB`. Text-Links (Verwaltung, Abmelden, Protokoll)
  unterstrichen.

### Symbole
Im Detailbereich tragen nur die drei offenen Status ein Symbol. Art, Ticketersteller,
Bearbeiter und Anhänge stehen als Wort. Liste und Werkzeugleiste behalten vorerst
die Symbole vor der Art und an der Sortierung.

### Signature — Melder-Verlauf (Chat-Bubbles)
In „Meine Tickets" wird der Kommentarverlauf als Chat dargestellt: eigene Beiträge
rechts, orange getönt (`#FDF1E9`) mit orangem Kantenstreifen; IT-Antworten links,
grau getönt (`#F5F4F2`). 8px Radius. Trennt die zwei Stimmen ohne Worte.

## 7. Do's and Don'ts

### Do:
- **Do** Orange als seltenen Akzent einsetzen (≤10 % je Ansicht) — Priorität,
  Fokus, das eine Wichtige.
- **Do** Fließtext in Schwarz auf Weiß setzen; Grau nur für Überschriften, Meta,
  Beschriftungen und die einzeilige Vorschau.
- **Do** Angaben beschriften („Priorität: Hoch") statt sie hinter Symbolen aufzureihen.
- **Do** Flächen flach lassen; Schatten nur an Aufklappern und Dialogen.
- **Do** DIN Round Pro als einzige Familie verwenden; Hierarchie über Gewicht/Größe.
- **Do** 5px Radius für Eingaben und Schaltflächen halten (4px Statuskennzeichen,
  6px Aufklapper und Schnellfilter, 10px Art-Marke, 8px Chat-Bubbles).
- **Do** die Identity Mark oben rechts in mindestens 68px setzen.

### Don't:
- **Don't** den überladenen Jira/ServiceNow-Enterprise-Look bauen — keine Feld-
  und Menüwust, keine Spalten über Status, Bearbeiter und Aktionen hinaus.
- **Don't** weiße Schrift auf Orange setzen.
- **Don't** Tickets wieder als Karten mit Schatten oder Hover-Versatz stapeln.
- **Don't** verspielt-buntes Consumer-Design einführen; es ist ein Arbeitswerkzeug.
- **Don't** den generischen Bootstrap-/Admin-Template-Look übernehmen.
- **Don't** eine zweite Schriftfamilie oder grauen Fließtext einführen.
- **Don't** Aktionen nur per Hover zeigen.
- **Don't** dekorative Glas-/Blur-Effekte oder Verlaufstext verwenden.
