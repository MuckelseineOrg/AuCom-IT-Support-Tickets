# Handover und ToDo liegen auf Branch `roadmap`

**HANDOVER.md und TODO.md werden ausschließlich auf dem Branch `roadmap`
gepflegt.** Dort sind sie immer auf dem aktuellsten Stand und dürfen neuer
sein als dieser Branch.

Auf allen anderen Branches gibt es bewusst **nur diesen Verweis**, keine eigenen
Kopien. So gibt es genau eine Wahrheit für Handover und ToDo.

```bash
git checkout roadmap
```

Ohne den Branch zu wechseln:

```bash
git show origin/roadmap:HANDOVER.md
git show origin/roadmap:TODO.md
```

Der Changelog ([CHANGELOG.md](CHANGELOG.md)) gehört zum Code und wird in den
Code-Branches gepflegt. Auf `roadmap` liegt eine Kopie, damit das Handover
darauf verweisen kann. Dasselbe gilt für die Anleitung
[docs/email-benachrichtigung-einrichten.md](docs/email-benachrichtigung-einrichten.md).
Wer eine der beiden Dateien ändert, spiegelt sie nach `roadmap`.
