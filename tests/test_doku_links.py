"""Jeder relative Link in den Markdown-Dateien des Repos fuehrt zu einer
Datei (B4). Faengt ab, dass eine Datei verschwindet und ein Verweis stehen
bleibt."""
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
# Ohne CHANGELOG.md: alte Eintraege bleiben unangetastet und duerfen auf
# Dateien verweisen, die es nicht mehr gibt.
DOCS = ["CLAUDE.md", "README.md", "DEPLOY-AZURE.md", "DOCS-AUF-ROADMAP.md"]
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


@pytest.mark.parametrize("doc", DOCS)
def test_relative_links_fuehren_zu_einer_datei(doc):
    text = (ROOT / doc).read_text(encoding="utf-8")
    kaputt = []
    for target in LINK.findall(text):
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        if not (ROOT / target.split("#", 1)[0]).exists():
            kaputt.append(target)
    assert kaputt == []
