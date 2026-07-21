# Normale Nutzer: „Meine Tickets" + intern/extern-Kommentare — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Jeder angemeldete Nutzer bekommt eine eigene „Meine Tickets"-Ansicht; Ticket-Kommentare werden intern/extern getrennt (Melder sieht nur externe + eigene) und sind nach dem Speichern unveränderlich.

**Architecture:** Neues Feld `extern` pro Kommentar. Melder-gescopte Routen liefern serverseitig eine Projektion (nur sichtbare Felder). `reconcile_comments` wird append-only. Benachrichtigung über den bestehenden Teams-Webhook.

**Tech Stack:** Flask (WSGI, `dev:app`), SQLAlchemy Core (`db.py`), server-gerendertes HTML (Jinja2 + Inline-JS), pytest.

## Global Constraints

- **Version:** neue Minor-Version **1.5.0** in `version.py` (neues Feature; 1.4.0 ist bereits getaggt). Nur **einmal** bumpen.
- **Sprachen:** Doku/UI/CHANGELOG/Commits **Deutsch**; Code-Identifier + Kommentare **Englisch**.
- **Vor jedem Commit:** `python -m pytest` — nur mit grünen Tests committen.
- **Kein Push/PR/Merge** ohne Rückfrage.
- **Match Melder→Ticket:** `ticket.nutzer == reporter_name()` (bestehende Funktion; `principal_display_name()` bzw. `'lokal'` im Dev-Modus).
- **Reporter-Routen kein `team_required`**, aber in Prod angemeldet: `if REQUIRE_LOGIN and principal_name() is None: 401`.
- **Bestandskommentare gelten als intern** (`extern=false`).
- Limits: `MAX_COMMENT_LEN`, `MAX_COMMENTS` (bestehend).

---

### Task 1: Kommentar-Feld `extern` + append-only Sperre

**Files:**
- Modify: `dev.py` — `normalize_ticket` (~249), `reconcile_comments` (~1032)
- Test: `tests/test_kommentar_sperre.py` (neu)

**Interfaces:**
- Produces: `reconcile_comments(old_comments, incoming, valid_attachment_ids)` — bestehende Kommentare unveränderlich (Text/Bilder/zeit/autor/extern aus Bestand), kein Löschen, nur neue angehängt; neue Kommentare übernehmen `extern` (bool) aus dem eingehenden Objekt (Default `False`).
- Produces: `normalize_ticket(ticket)` setzt `extern=False` auf jedem Bestandskommentar.

- [ ] **Step 1: Failing tests schreiben**

```python
# tests/test_kommentar_sperre.py
"""Tests fuer das intern/extern-Feld und die append-only Kommentar-Sperre."""
import dev
import db


def _ticket_with_comment(text="alt", extern=False):
    with dev.app.test_request_context():
        t = dev.add_ticket("Max", "Nachricht")
    with dev._data_lock:
        tickets = db.get_tickets()
        me = next(x for x in tickets if x["id"] == t["id"])
        me["kommentare"] = [{"id": "c1", "text": text, "bilder": [],
                             "zeit": "2026-01-01T10:00:00", "autor": "Team",
                             "extern": extern}]
        db.save_tickets(tickets)
    return t


def test_normalize_setzt_extern_false_auf_bestand():
    t = {"kommentare": [{"id": "c1", "text": "x", "zeit": "z", "autor": "a"}]}
    dev.normalize_ticket(t)
    assert t["kommentare"][0]["extern"] is False


def test_bestehender_kommentar_text_unveraenderlich(client):
    t = _ticket_with_comment(text="original")
    client.patch(f"/api/tickets/{t['id']}", json={"kommentare": [
        {"id": "c1", "text": "MANIPULIERT", "bilder": []}]})
    got = client.get("/api/tickets?bucket=alle").get_json()
    ticket = next(x for lst in got.values() for x in lst if x["id"] == t["id"])
    assert ticket["kommentare"][0]["text"] == "original"


def test_bestehender_kommentar_nicht_loeschbar(client):
    t = _ticket_with_comment()
    # Kommentar im PATCH weglassen -> darf nicht verschwinden
    client.patch(f"/api/tickets/{t['id']}", json={"kommentare": []})
    got = client.get("/api/tickets?bucket=alle").get_json()
    ticket = next(x for lst in got.values() for x in lst if x["id"] == t["id"])
    assert any(c["id"] == "c1" for c in ticket["kommentare"])


def test_neuer_kommentar_wird_angehaengt_mit_extern(client):
    t = _ticket_with_comment()
    client.patch(f"/api/tickets/{t['id']}", json={"kommentare": [
        {"id": "c1", "text": "alt", "bilder": []},
        {"id": "c2", "text": "neu extern", "bilder": [], "extern": True}]})
    got = client.get("/api/tickets?bucket=alle").get_json()
    ticket = next(x for lst in got.values() for x in lst if x["id"] == t["id"])
    neu = next(c for c in ticket["kommentare"] if c["id"] == "c2")
    assert neu["text"] == "neu extern"
    assert neu["extern"] is True
```

- [ ] **Step 2: Tests laufen — müssen fehlschlagen**

Run: `python -m pytest tests/test_kommentar_sperre.py -v`
Expected: FAIL (extern fehlt / Text wird überschrieben / Kommentar verschwindet)

- [ ] **Step 3: `normalize_ticket` — extern auf Kommentaren setzen**

In `normalize_ticket`, direkt nach `ticket.setdefault("kommentare", [])` (Zeile ~260) ergänzen:

```python
    ticket.setdefault("kommentare", [])
    for _c in ticket["kommentare"]:
        if isinstance(_c, dict):
            _c.setdefault("extern", False)   # v1.5.0: intern/extern
```

- [ ] **Step 4: `reconcile_comments` — append-only + extern**

`reconcile_comments` ersetzen durch:

```python
def reconcile_comments(old_comments, incoming, valid_attachment_ids):
    """Append-only (v1.5.0): existing comments are immutable (text, images,
    timestamp, author, extern kept from storage) and cannot be removed; only
    unknown ids are appended. New comments capture author + extern flag.
    Comments without text AND images are dropped only when new."""
    prev_by_id = {c.get("id"): c for c in old_comments if isinstance(c, dict)}
    actor = current_user() or "unbekannt"
    result = []
    seen = set()
    # 1) keep every stored comment verbatim, in stored order
    for prev in old_comments:
        if isinstance(prev, dict) and prev.get("id"):
            kept = dict(prev)
            kept.setdefault("extern", False)
            result.append(kept)
            seen.add(prev["id"])
    # 2) append genuinely new comments from the incoming array
    for item in incoming:
        if not isinstance(item, dict):
            continue
        cid = _clean_subfield_id(item.get("id"))
        if cid in seen:
            continue  # existing -> immutable, ignore incoming changes
        text = (item.get("text") or "").strip()[:MAX_COMMENT_LEN]
        bilder = [b for b in (item.get("bilder") or [])
                  if isinstance(b, str) and b in valid_attachment_ids]
        if not text and not bilder:
            continue
        result.append({"id": cid, "text": text, "bilder": bilder,
                       "zeit": datetime.now().isoformat(), "autor": actor,
                       "extern": bool(item.get("extern"))})
        seen.add(cid)
    return result
```

- [ ] **Step 5: Tests laufen — müssen bestehen**

Run: `python -m pytest tests/test_kommentar_sperre.py tests/test_images.py -v`
Expected: PASS (auch die bestehenden Bild-Tests, die reconcile nutzen)

- [ ] **Step 6: Volltest + Commit**

```bash
python -m pytest -q
git add dev.py tests/test_kommentar_sperre.py
git commit -m "feat: Kommentar-Feld extern + append-only Sperre"
```

Hinweis: falls `test_images.py` durch die neue Immutability rot wird (z. B. ein Test, der einen Kommentar-Text ändert oder ein Kommentar-Bild entfernt), den betroffenen Test an das append-only Verhalten anpassen (Änderung/Entfernen ist jetzt bewusst wirkungslos) — nicht die Sperre aufweichen.

---

### Task 2: Melder-Projektion + Route `/api/meine/tickets` und `/meine`

**Files:**
- Modify: `dev.py` — neue Helpers + Routen (bei den anderen Ticket-Routen, ~1969)
- Create: `templates/meine_tickets.html`
- Test: `tests/test_meine_tickets.py` (neu)

**Interfaces:**
- Consumes: `reporter_name()`, `display_name()`, `principal_name()`, `REQUIRE_LOGIN`, `_data_lock`, `db.get_tickets()`.
- Produces: `_reporter_owns(ticket)` → bool; `_project_ticket_for_reporter(ticket)` → dict (sichtbare Felder + gefilterte Kommentare, `autor` als display_name); Route `GET /api/meine/tickets`; Seite `GET /meine`.

- [ ] **Step 1: Failing tests schreiben**

```python
# tests/test_meine_tickets.py
"""Tests fuer die Melder-Selfservice-Ansicht (/api/meine/*)."""
import dev
import db


def _own(client, message="Mein Anliegen"):
    """Ticket, das im Dev-Modus dem 'Melder' (reporter_name()=='lokal') gehoert."""
    with dev.app.test_request_context():
        return dev.add_ticket("lokal", message)


def _foreign():
    with dev.app.test_request_context():
        return dev.add_ticket("Fremd", "Fremdes Ticket")


def _set(ticket_id, **fields):
    with dev._data_lock:
        tickets = db.get_tickets()
        me = next(x for x in tickets if x["id"] == ticket_id)
        me.update(fields)
        db.save_tickets(tickets)


def test_meine_zeigt_nur_eigene(client):
    mine = _own(client)
    other = _foreign()
    ids = {t["id"] for t in client.get("/api/meine/tickets").get_json()}
    assert mine["id"] in ids
    assert other["id"] not in ids


def test_projektion_ohne_interne_felder(client):
    t = _own(client)
    _set(t["id"], prioritaet="Hoch", deadline="2026-01-01",
         schritte=[{"id": "s", "text": "geheim", "done": False}])
    hit = next(x for x in client.get("/api/meine/tickets").get_json()
               if x["id"] == t["id"])
    for verboten in ("prioritaet", "deadline", "schritte", "ruecksprache",
                     "keywords"):
        assert verboten not in hit


def test_projektion_nur_externe_und_eigene_kommentare(client):
    t = _own(client)
    _set(t["id"], kommentare=[
        {"id": "i", "text": "intern", "bilder": [], "zeit": "z",
         "autor": "Team", "extern": False},
        {"id": "e", "text": "extern", "bilder": [], "zeit": "z",
         "autor": "Team", "extern": True},
        {"id": "o", "text": "meiner", "bilder": [], "zeit": "z",
         "autor": "lokal", "extern": False}])
    hit = next(x for x in client.get("/api/meine/tickets").get_json()
               if x["id"] == t["id"])
    texte = {c["text"] for c in hit["kommentare"]}
    assert texte == {"extern", "meiner"}
    assert "intern" not in texte


def test_meine_seite_laedt(client):
    r = client.get("/meine")
    assert r.status_code == 200
    assert "Meine Tickets" in r.get_data(as_text=True)
```

- [ ] **Step 2: Tests laufen — müssen fehlschlagen**

Run: `python -m pytest tests/test_meine_tickets.py -v`
Expected: FAIL (404 / Routen fehlen)

- [ ] **Step 3: Helpers + Routen in `dev.py`**

Vor `@app.route('/api/tickets')` (~1969) einfügen:

```python
def _reporter_owns(ticket):
    """True if the ticket was reported by the currently signed-in user
    (matched by display name, the value stored as 'nutzer')."""
    return (ticket.get('nutzer') or '') == reporter_name()


# Fields a reporter may see. Everything else (prio, deadline, ruecksprache,
# schritte, keywords, source, geloest_am, ...) stays internal.
_REPORTER_FIELDS = ("id", "nr", "fehler", "nachricht", "status", "loesung",
                    "bearbeiter", "mitbearbeiter", "datum", "bilder")


def _project_ticket_for_reporter(ticket):
    """Server-side projection: only reporter-visible fields, only external or
    own comments, comment authors rendered as display names."""
    me = current_user()
    out = {k: ticket.get(k) for k in _REPORTER_FIELDS}
    komm = []
    for c in (ticket.get('kommentare') or []):
        if not isinstance(c, dict):
            continue
        if c.get('extern') or c.get('autor') == me:
            komm.append({"id": c.get('id'), "text": c.get('text') or '',
                         "bilder": c.get('bilder') or [],
                         "zeit": c.get('zeit'),
                         "autor": display_name(c.get('autor') or ''),
                         "extern": bool(c.get('extern'))})
    out["kommentare"] = komm
    return out


@app.route('/meine')
def meine_tickets():
    if REQUIRE_LOGIN and principal_name() is None:
        return redirect(url_for('landing'))
    return render_template('meine_tickets.html')


@app.route('/api/meine/tickets')
def api_meine_tickets():
    """Reporter self-service: the signed-in user's own tickets as a projection."""
    if REQUIRE_LOGIN and principal_name() is None:
        return jsonify({"error": "Nicht angemeldet"}), 401
    with _data_lock:
        tickets = db.get_tickets()
    mine = []
    for t in tickets:
        normalize_ticket(t)
        if _reporter_owns(t):
            mine.append(_project_ticket_for_reporter(t))
    mine.sort(key=lambda h: h.get('datum') or '', reverse=True)
    return jsonify(mine)
```

- [ ] **Step 4: Template `templates/meine_tickets.html`**

Neues Template im AuCom-Stil (Struktur/CSS an `templates/wissen.html` angelehnt: Container, Suchfeld weglassen, Liste + Detail-Modal). Kernpunkte:
- Titel `<h1>👤 Meine Tickets</h1>`, Zurück-Link `/` .
- Liste lädt `GET /api/meine/tickets`. Pro Ticket eine `.row` (klickbar) mit Nr., Betreff, Status.
- Detail-Modal (Overlay wie in `wissen.html`) zeigt: Betreff, Status, Bearbeiter (+Mitbearbeiter), Nachricht, Bilder (`/api/meine/bilder/<id>`), Lösung (falls vorhanden), Kommentare (extern-Badge nur informativ), und ein Eingabefeld „Kommentar hinzufügen" → `POST /api/meine/tickets/<id>/kommentar` (Task 4).
- `common.js` einbinden (`apiFetch`), `escapeHtml`, `fmtStamp` wie in `wissen.html`.

Vollständiges Grundgerüst (dann in Task 4 der Kommentar-POST ergänzt):

```html
<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Meine Tickets – IT Support</title>
    <link rel="stylesheet" href="/static/css/aucom.css">
    <style>
        :root { --aucom-grey:#696158; --aucom-orange:#EB5D0B;
                --aucom-light:#ECEBE9; --white:#FFF; }
        body { font-family: Arial, sans-serif; background: var(--aucom-light);
               color:#000; padding:24px; }
        .container { max-width:900px; margin:0 auto; }
        h1 { color:var(--aucom-grey); font-size:22px; }
        .btn-nav { display:inline-block; margin-top:10px; background:var(--white);
                   color:var(--aucom-grey); border:1px solid #cfcac3; border-radius:4px;
                   padding:8px 14px; text-decoration:none; font-size:13px; }
        .row { background:var(--white); border-left:3px solid var(--aucom-orange);
               border-radius:4px; padding:12px 14px; margin-bottom:8px; cursor:pointer; }
        .row .betreff { font-weight:700; }
        .row .meta { color:var(--aucom-grey); font-size:12px; }
        .empty { color:var(--aucom-grey); text-align:center; padding:40px 0; }
        .overlay { position:fixed; inset:0; background:rgba(0,0,0,0.45);
                   display:none; align-items:center; justify-content:center; padding:20px; }
        .overlay.open { display:flex; }
        .dialog { background:var(--white); border-top:4px solid var(--aucom-orange);
                  border-radius:4px; width:100%; max-width:640px; max-height:85vh;
                  overflow-y:auto; padding:22px; }
        .dialog h2 { color:var(--aucom-grey); font-size:18px; }
        .dialog h3 { color:var(--aucom-grey); font-size:13px; text-transform:uppercase;
                     margin:16px 0 6px; }
        .msg,.loesung { background:var(--aucom-light); border-radius:4px;
                        padding:10px 12px; white-space:pre-wrap; font-size:14px; }
        .comment { border-left:3px solid #cfcac3; padding:6px 10px; margin-bottom:8px;
                   font-size:14px; white-space:pre-wrap; }
        .comment .meta { color:var(--aucom-grey); font-size:12px; margin-top:4px; }
        .badge { background:var(--aucom-orange); color:#fff; border-radius:3px;
                 font-size:11px; padding:1px 6px; }
        .att-thumbs img { width:72px; height:72px; object-fit:cover; border-radius:4px;
                          border:1px solid #cfcac3; margin:4px 4px 0 0; cursor:pointer; }
        .close-btn { float:right; background:none; border:none; font-size:22px;
                     color:var(--aucom-grey); cursor:pointer; }
        .cbox { width:100%; min-height:60px; padding:8px; border:1px solid #cfcac3;
                border-radius:4px; font-family:inherit; font-size:14px; margin-top:6px; }
        .send { margin-top:8px; background:var(--aucom-orange); color:#fff; border:none;
                border-radius:4px; padding:8px 14px; cursor:pointer; }
        .app-version { text-align:center; color:var(--aucom-grey); font-size:11px;
                       opacity:.6; margin-top:24px; }
    </style>
</head>
<body>
    <div class="container">
        <h1>👤 Meine Tickets</h1>
        <a href="/" class="btn-nav">← Zur Startseite</a>
        <div id="list"><div class="empty">Lade…</div></div>
    </div>
    <div class="overlay" id="overlay" onclick="if(event.target===this) closeDetail()">
        <div class="dialog" id="dialog"></div>
    </div>
    <footer class="app-version">Version {{ app_version }}</footer>
    <script src="/static/js/common.js"></script>
    <script>
        let TICKETS = [];
        function escapeHtml(s){return String(s==null?'':s).replaceAll('&','&amp;')
            .replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;");}
        function fmtStamp(iso){ if(!iso) return ''; const d=new Date(iso);
            return isNaN(d)?'':d.toLocaleDateString('de-DE')+' '+d.toLocaleTimeString('de-DE',{hour:'2-digit',minute:'2-digit'});}
        function thumbs(ids){ if(!ids||!ids.length) return '';
            return '<div class="att-thumbs">'+ids.map(id=>`<img src="/api/meine/bilder/${escapeHtml(id)}" loading="lazy" onclick="window.open('/api/meine/bilder/${escapeHtml(id)}','_blank')">`).join('')+'</div>';}
        function render(){
            const box=document.getElementById('list'); box.textContent='';
            if(!TICKETS.length){ box.innerHTML='<div class="empty">Noch keine eigenen Tickets.</div>'; return; }
            for(const t of TICKETS){
                const row=document.createElement('div'); row.className='row';
                row.onclick=()=>openDetail(t.id);
                row.innerHTML=`<div class="betreff">${Number.isInteger(t.nr)?'#'+t.nr+' · ':''}${escapeHtml(t.fehler||'')}</div>
                    <div class="meta">${escapeHtml(t.status||'')} · ${escapeHtml(fmtStamp(t.datum))}</div>`;
                box.appendChild(row);
            }
        }
        function openDetail(id){
            const t=TICKETS.find(x=>x.id===id); if(!t) return;
            const bearb=[t.bearbeiter,...(t.mitbearbeiter||[])].filter(Boolean).join(', ')||'noch offen';
            const comments=(t.kommentare||[]).map(c=>`<div class="comment">${escapeHtml(c.text||'')}${thumbs(c.bilder)}
                <div class="meta">${escapeHtml(c.autor||'')}${c.zeit?' · '+escapeHtml(fmtStamp(c.zeit)):''}</div></div>`).join('')
                || '<div class="meta">Noch keine Rückmeldungen.</div>';
            document.getElementById('dialog').innerHTML=`
                <button class="close-btn" onclick="closeDetail()">×</button>
                <h2>${Number.isInteger(t.nr)?'#'+t.nr+' · ':''}${escapeHtml(t.fehler||'')}</h2>
                <div class="meta">Status: ${escapeHtml(t.status||'')} · Bearbeiter: ${escapeHtml(bearb)}</div>
                <h3>Anliegen</h3><div class="msg">${escapeHtml(t.nachricht||'')}</div>${thumbs(t.bilder)}
                ${t.loesung?`<h3>Lösung</h3><div class="loesung">${escapeHtml(t.loesung)}</div>`:''}
                <h3>Verlauf</h3>${comments}
                <h3>Kommentar hinzufügen</h3>
                <textarea class="cbox" id="newComment" maxlength="2000" placeholder="Rückmeldung an die IT…"></textarea>
                <button class="send" onclick="sendComment('${escapeHtml(t.id)}')">Senden</button>`;
            document.getElementById('overlay').classList.add('open');
        }
        function closeDetail(){ document.getElementById('overlay').classList.remove('open'); }
        document.addEventListener('keydown',e=>{ if(e.key==='Escape') closeDetail(); });
        async function sendComment(id){ /* Task 4 */ }
        async function load(){
            try{ const r=await apiFetch('/api/meine/tickets'); TICKETS=r.ok?await r.json():[]; }
            catch(e){ TICKETS=[]; }
            render();
        }
        load();
    </script>
</body>
</html>
```

- [ ] **Step 5: Tests laufen — müssen bestehen**

Run: `python -m pytest tests/test_meine_tickets.py -v`
Expected: PASS

- [ ] **Step 6: Volltest + Commit**

```bash
python -m pytest -q
git add dev.py templates/meine_tickets.html tests/test_meine_tickets.py
git commit -m "feat: Melder-Ansicht Meine Tickets + Projektions-API"
```

---

### Task 3: Melder-gescopter Bild-Endpoint `/api/meine/bilder/<att_id>`

**Files:**
- Modify: `dev.py` — Route neben `api_get_image` (~2259)
- Test: `tests/test_meine_tickets.py`

**Interfaces:**
- Consumes: `_reporter_owns`, `db.get_tickets`, `db.get_attachment`.
- Produces: `GET /api/meine/bilder/<att_id>` — 200 nur, wenn `att_id` in den melder-sichtbaren Referenzen (Ticket-`bilder` + `bilder` externer/eigener Kommentare eines eigenen Tickets); sonst 404.

- [ ] **Step 1: Failing tests**

```python
def test_meine_bilder_eigenes_ok_fremdes_404(client):
    import io
    PNG = (b"\x89PNG\r\n\x1a\n" + b"\x00"*40)
    mine = _own(client)
    _set(mine["id"], bilder=["att-mine"])
    db.insert_attachment({"id": "att-mine", "ticket_id": mine["id"],
                          "kommentar_id": None, "filename": "m.png",
                          "mime": "image/png", "size": 3,
                          "zeit": "2026-01-01T10:00:00", "data": PNG})
    other = _foreign()
    _set(other["id"], bilder=["att-foreign"])
    db.insert_attachment({"id": "att-foreign", "ticket_id": other["id"],
                          "kommentar_id": None, "filename": "f.png",
                          "mime": "image/png", "size": 3,
                          "zeit": "2026-01-01T10:00:00", "data": PNG})
    assert client.get("/api/meine/bilder/att-mine").status_code == 200
    assert client.get("/api/meine/bilder/att-foreign").status_code == 404


def test_meine_bilder_interner_kommentar_404(client):
    PNG = (b"\x89PNG\r\n\x1a\n" + b"\x00"*40)
    t = _own(client)
    _set(t["id"], kommentare=[{"id": "ic", "text": "intern", "bilder": ["att-int"],
                              "zeit": "z", "autor": "Team", "extern": False}])
    db.insert_attachment({"id": "att-int", "ticket_id": t["id"],
                          "kommentar_id": "ic", "filename": "i.png",
                          "mime": "image/png", "size": 3,
                          "zeit": "2026-01-01T10:00:00", "data": PNG})
    assert client.get("/api/meine/bilder/att-int").status_code == 404
```

- [ ] **Step 2: Tests laufen — müssen fehlschlagen**

Run: `python -m pytest tests/test_meine_tickets.py -k bilder -v`
Expected: FAIL (404-Route fehlt / liefert falsch)

- [ ] **Step 3: Route implementieren**

Nach `api_get_image` (~2271) einfügen:

```python
def _reporter_visible_att_ids():
    """All attachment ids the signed-in reporter may fetch: ticket-level
    screenshots plus images on external/own comments of their own tickets."""
    me = current_user()
    ids = set()
    with _data_lock:
        tickets = db.get_tickets()
    for t in tickets:
        if (t.get('nutzer') or '') != reporter_name():
            continue
        ids.update(t.get('bilder') or [])
        for c in (t.get('kommentare') or []):
            if isinstance(c, dict) and (c.get('extern') or c.get('autor') == me):
                ids.update(c.get('bilder') or [])
    return ids


@app.route('/api/meine/bilder/<att_id>')
def api_meine_image(att_id):
    if REQUIRE_LOGIN and principal_name() is None:
        return jsonify({"error": "Nicht angemeldet"}), 401
    if att_id not in _reporter_visible_att_ids():
        return jsonify({"error": "Bild nicht gefunden"}), 404
    att = db.get_attachment(att_id)
    if att is None:
        return jsonify({"error": "Bild nicht gefunden"}), 404
    resp = app.response_class(att["data"], mimetype=att["mime"])
    resp.headers["Content-Disposition"] = f'inline; filename="{att["filename"]}"'
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Cache-Control"] = "private, max-age=3600"
    return resp
```

- [ ] **Step 4: Tests laufen — müssen bestehen**

Run: `python -m pytest tests/test_meine_tickets.py -k bilder -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
python -m pytest -q
git add dev.py tests/test_meine_tickets.py
git commit -m "feat: melder-gescopter Bild-Endpoint /api/meine/bilder"
```

---

### Task 4: Melder-Kommentar anhängen `POST /api/meine/tickets/<id>/kommentar`

**Files:**
- Modify: `dev.py` — Route + `templates/meine_tickets.html` (`sendComment`)
- Test: `tests/test_meine_tickets.py`

**Interfaces:**
- Consumes: `_reporter_owns`, `MAX_COMMENT_LEN`, `MAX_COMMENTS`, `_data_lock`, `db`, `audit`, `notify_teams_comment` (Task 5 — bis dahin Aufruf weglassen bzw. no-op).
- Produces: `POST /api/meine/tickets/<id>/kommentar` — Body `{"text": "..."}`, hängt einen Kommentar `extern=True`, `autor=current_user()` an; 404 bei fremdem/fehlendem Ticket; 400 bei leer/zu lang/zu viele.

- [ ] **Step 1: Failing tests**

```python
def test_melder_kommentar_anhaengen(client):
    t = _own(client)
    r = client.post(f"/api/meine/tickets/{t['id']}/kommentar",
                    json={"text": "Gibt es Neuigkeiten?"})
    assert r.status_code == 201
    hit = next(x for x in client.get("/api/meine/tickets").get_json()
               if x["id"] == t["id"])
    neu = [c for c in hit["kommentare"] if c["text"] == "Gibt es Neuigkeiten?"]
    assert len(neu) == 1 and neu[0]["extern"] is True


def test_melder_kommentar_fremdes_ticket_404(client):
    other = _foreign()
    r = client.post(f"/api/meine/tickets/{other['id']}/kommentar",
                    json={"text": "hallo"})
    assert r.status_code == 404


def test_melder_kommentar_leer_400(client):
    t = _own(client)
    r = client.post(f"/api/meine/tickets/{t['id']}/kommentar", json={"text": "   "})
    assert r.status_code == 400


def test_melder_kommentar_zu_lang_400(client):
    t = _own(client)
    r = client.post(f"/api/meine/tickets/{t['id']}/kommentar",
                    json={"text": "x" * (dev.MAX_COMMENT_LEN + 1)})
    assert r.status_code == 400
```

- [ ] **Step 2: Tests laufen — müssen fehlschlagen**

Run: `python -m pytest tests/test_meine_tickets.py -k kommentar -v`
Expected: FAIL

- [ ] **Step 3: Route implementieren**

Nach `api_meine_tickets` einfügen:

```python
@app.route('/api/meine/tickets/<ticket_id>/kommentar', methods=['POST'])
def api_meine_add_comment(ticket_id):
    if REQUIRE_LOGIN and principal_name() is None:
        return jsonify({"error": "Nicht angemeldet"}), 401
    data = request.get_json(silent=True) or {}
    text = (data.get('text') or '').strip()
    if not text:
        return jsonify({"error": "Kommentar darf nicht leer sein."}), 400
    if len(text) > MAX_COMMENT_LEN:
        return jsonify({"error": f"Kommentar zu lang (max. {MAX_COMMENT_LEN})."}), 400
    with _data_lock:
        tickets = db.get_tickets()
        ticket = next((t for t in tickets if str(t['id']) == ticket_id), None)
        if ticket is None or not _reporter_owns(ticket):
            return jsonify({"error": "Ticket nicht gefunden"}), 404
        normalize_ticket(ticket)
        if len(ticket['kommentare']) >= MAX_COMMENTS:
            return jsonify({"error": f"Zu viele Kommentare (max. {MAX_COMMENTS})."}), 400
        ticket['kommentare'].append({
            "id": uuid.uuid4().hex, "text": text, "bilder": [],
            "zeit": datetime.now().isoformat(), "autor": current_user() or "unbekannt",
            "extern": True})
        db.save_tickets(tickets)
    audit("Melder-Kommentar", ticket_summary(ticket), ticket['id'])
    notify_teams_comment(ticket, text)
    return jsonify({"ok": True}), 201
```

Bis Task 5 umgesetzt ist, die Zeile `notify_teams_comment(ticket, text)` auskommentieren oder einen Stub `def notify_teams_comment(ticket, text): pass` oben ergänzen (in Task 5 ersetzt).

- [ ] **Step 4: `sendComment` im Template ausfüllen**

In `templates/meine_tickets.html` die Stub-Funktion ersetzen:

```javascript
        async function sendComment(id){
            const el=document.getElementById('newComment');
            const text=(el.value||'').trim(); if(!text) return;
            const r=await apiFetch('/api/meine/tickets/'+encodeURIComponent(id)+'/kommentar',
                {method:'POST', headers:{'Content-Type':'application/json'},
                 body:JSON.stringify({text})});
            if(r.ok){ await load(); openDetail(id); }
            else { alert('Konnte nicht senden.'); }
        }
```

- [ ] **Step 5: Tests laufen — müssen bestehen**

Run: `python -m pytest tests/test_meine_tickets.py -k kommentar -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
python -m pytest -q
git add dev.py templates/meine_tickets.html tests/test_meine_tickets.py
git commit -m "feat: Melder kann externe Kommentare anhaengen"
```

---

### Task 5: Teams-Benachrichtigung bei Melder-Kommentar

**Files:**
- Modify: `dev.py` — neben `notify_teams` (~757)
- Test: `tests/test_meine_tickets.py`

**Interfaces:**
- Consumes: `_assignee_mentions`, `_post_teams`, `TEAMS_WEBHOOK_URL`, `TEAMS_MESSAGE_MAX`.
- Produces: `_comment_teams_payload(ticket, text, base_url)` → dict; `notify_teams_comment(ticket, text)` (threaded, no-op ohne URL).

- [ ] **Step 1: Failing test**

```python
def test_comment_payload_mentions_assignee(monkeypatch):
    monkeypatch.setattr(dev, "ASSIGNEE_UPN_BY_NAME", {"moritz": "moritz@x"})
    ticket = {"nr": 7, "bearbeiter": "Moritz", "mitbearbeiter": [],
              "fehler": "B", "nutzer": "lokal"}
    payload = dev._comment_teams_payload(ticket, "neue Info", None)
    entities = payload["attachments"][0]["content"].get("msteams", {}).get("entities", [])
    assert {e["mentioned"]["name"] for e in entities} == {"Moritz"}
```

- [ ] **Step 2: Test laufen — muss fehlschlagen**

Run: `python -m pytest tests/test_meine_tickets.py -k payload -v`
Expected: FAIL (`_comment_teams_payload` fehlt)

- [ ] **Step 3: Implementieren**

Nach `notify_teams` (~768) einfügen:

```python
def _comment_teams_payload(ticket, text, base_url):
    """Adaptive Card: a reporter added an external comment to their ticket."""
    if len(text) > TEAMS_MESSAGE_MAX:
        text = text[:TEAMS_MESSAGE_MAX].rstrip() + "…"
    nr = ticket.get('nr')
    facts = [
        {"title": "Betreff", "value": str(ticket.get('fehler') or '')},
        {"title": "Melder", "value": str(ticket.get('nutzer') or '')},
    ]
    card = {
        "type": "AdaptiveCard",
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "version": "1.4",
        "body": [
            {"type": "TextBlock", "weight": "Bolder", "size": "Medium",
             "text": f"💬 Neue Melder-Rückmeldung zu #{nr}" if isinstance(nr, int)
                     else "💬 Neue Melder-Rückmeldung"},
            {"type": "FactSet", "facts": facts},
            {"type": "TextBlock", "wrap": True, "text": text},
        ],
    }
    mention_text, entities = _assignee_mentions(ticket)
    if entities:
        card["body"].insert(1, {"type": "TextBlock", "wrap": True,
                                "text": f"🔔 {mention_text}, bitte antworten."})
        card["msteams"] = {"entities": entities}
    if base_url:
        card["actions"] = [{"type": "Action.OpenUrl", "title": "Im Dashboard öffnen",
                            "url": base_url.rstrip('/') + "/dashboard"}]
    return {"type": "message",
            "attachments": [{"contentType": "application/vnd.microsoft.card.adaptive",
                             "content": card}]}


def notify_teams_comment(ticket, text):
    """Sends the reporter-comment card in a background thread. No-op without URL."""
    url = TEAMS_WEBHOOK_URL
    if not url:
        return
    try:
        base_url = request.url_root
    except RuntimeError:
        base_url = None
    payload = _comment_teams_payload(ticket, text, base_url)
    threading.Thread(target=_post_teams, args=(url, payload), daemon=True).start()
```

Falls in Task 4 ein Stub `notify_teams_comment` angelegt wurde: diesen entfernen.

- [ ] **Step 4: Test laufen — muss bestehen**

Run: `python -m pytest tests/test_meine_tickets.py -k payload -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
python -m pytest -q
git add dev.py tests/test_meine_tickets.py
git commit -m "feat: Teams-Benachrichtigung bei Melder-Kommentar"
```

---

### Task 6: Team-UI — intern/extern-Toggle, extern-Badge, keine Edit/Delete an Bestand

**Files:**
- Modify: `templates/dashboard.html` — `fillComments` (~1721), Kommentar-Rendering, Senden-Map (~1502 / ~1848)
- Test: manuell (UI); Regressionsschutz durch bestehende + Task-1-Tests

**Interfaces:**
- Consumes: `/api/tickets` (Kommentare tragen jetzt `extern`), PATCH `/api/tickets` (append-only serverseitig).

- [ ] **Step 1: `modalState.kommentare` trägt `extern`**

Bei allen Stellen, die Kommentare in `modalState` laden (Zeilen ~1502 und ~1912/1914), das Feld `extern` übernehmen. In der Ladefunktion (~1502):

```javascript
                kommentare: (ticket.kommentare || []).map(c => ({
                    id: c.id, text: c.text || '', zeit: c.zeit || null,
                    autor: c.autor || null, bilder: c.bilder || [],
                    extern: !!c.extern })),
```

Und beim Mergen fremder Kommentare (~1914) analog `extern: !!c.extern` ergänzen.

- [ ] **Step 2: `fillComments` — gespeicherte read-only, neue mit extern-Checkbox**

`fillComments` so anpassen, dass ein Kommentar mit `c.zeit` (gespeichert) **ohne** Textarea/Löschen/Bild-Button gerendert wird (nur Text + Meta + Badge), und nur neue (ohne `zeit`) editierbar sind — mit einer extern-Checkbox:

```javascript
        function fillComments() {
            if (!READONLY && modalState.kommentare.filter(c => !c.zeit).length === 0) {
                modalState.kommentare.push({ id: uid(), text: '', zeit: null,
                    autor: null, bilder: [], extern: false });
            }
            const boxes = modalState.kommentare.map(c => {
                const idE = escapeHtml(c.id);
                const badge = c.extern ? '<span class="badge">🌐 extern</span>'
                                       : '<span class="badge int">intern</span>';
                if (c.zeit) {  // gespeichert -> unveraenderlich
                    const meta = `${escapeHtml(c.autor || '')} · ${escapeHtml(fmtStamp(c.zeit))} ${badge}`;
                    return `<div class="comment-box">
                        <div class="comment-ro">${escapeHtml(c.text)}</div>
                        ${renderThumbs(c.bilder, null)}
                        <div class="comment-meta"><span>${meta}</span></div></div>`;
                }
                const attach = `<button class="att-add" onclick="pickCommentImage('${idE}')">📎 Bild</button>`;
                const toggle = `<label class="ext-toggle"><input type="checkbox" ${c.extern ? 'checked' : ''}
                                 onchange="setCommentExtern('${idE}', this.checked)"> extern (für Melder sichtbar)</label>`;
                return `<div class="comment-box">
                    <textarea class="comment-text" maxlength="2000" placeholder="Kommentar / Info…"
                              oninput="setCommentText('${idE}', this.value)" onchange="commentBlur('${idE}')"
                              onpaste="commentPaste(event, '${idE}')">${escapeHtml(c.text)}</textarea>
                    ${renderThumbs(c.bilder, c.id)}
                    <div class="comment-meta"><span>${toggle}</span><span>${attach}</span></div></div>`;
            });
            const addBtn = READONLY ? '' : `<button class="add-row" onclick="addComment()">+ Kommentar hinzufügen</button>`;
            document.getElementById('sec-comments').innerHTML =
                `<h3>Kommentare / Infos</h3>${boxes.join('') || '<div class="modal-meta">Keine Kommentare.</div>'}${addBtn}`;
        }
```

- [ ] **Step 3: `setCommentExtern` ergänzen + `deleteComment` nur für ungespeicherte**

Nach `setCommentText` (~1794) einfügen:

```javascript
        function setCommentExtern(id, val) {
            const c = modalState.kommentare.find(x => x.id === id);
            if (c && !c.zeit) c.extern = val;
        }
```

`deleteComment` (~1819) darf nur ungespeicherte entfernen — Guard:

```javascript
        function deleteComment(id) {
            const c = modalState.kommentare.find(x => x.id === id);
            if (c && c.zeit) return;  // gespeicherte sind gesperrt
            modalState.kommentare = modalState.kommentare.filter(x => x.id !== id);
            fillComments();
        }
```

- [ ] **Step 4: Senden — `extern` mitschicken**

In der Senden-Map (`saveModal`, ~1848) das Feld mitgeben:

```javascript
                kommentare: modalState.kommentare
                    .filter(c => (c.text || '').trim() || (c.bilder || []).length)
                    .map(c => ({ id: c.id, text: c.text, bilder: c.bilder,
                                 extern: !!c.extern })),
```

(Falls die bestehende Map anders aussieht: nur das Feld `extern: !!c.extern` je Kommentar ergänzen — Rest unverändert lassen.)

- [ ] **Step 5: CSS für Badge/Toggle/read-only ergänzen** (im `<style>` von dashboard.html)

```css
        .badge { background: var(--aucom-orange); color:#fff; border-radius:3px;
                 font-size:11px; padding:1px 6px; }
        .badge.int { background:#cfcac3; color:var(--aucom-grey); }
        .comment-ro { white-space:pre-wrap; font-size:14px; padding:6px 0; }
        .ext-toggle { font-size:12px; color:var(--aucom-grey); }
```

- [ ] **Step 6: Manuell prüfen + Regressionstest + Commit**

Manuell (Dev-Server): Team legt Kommentar an, extern-Häkchen; nach Speichern read-only + Badge; kein Löschen möglich.

```bash
python dev.py   # kurz sichten, dann stoppen
python -m pytest -q
git add templates/dashboard.html
git commit -m "feat: Team-UI intern/extern-Kommentare + Sperre der Bedienelemente"
```

---

### Task 7: Landing-Button „Meine Tickets"

**Files:**
- Modify: `templates/landing.html` (~123 Choices-Block)

**Interfaces:**
- Consumes: Route `/meine` (Task 2).

- [ ] **Step 1: Button ergänzen**

Im `.choices`-Block nach dem „Ticket erstellen"-Button einfügen (für jeden angemeldeten Nutzer, ohne `{% if %}`):

```html
            <a class="choice secondary" href="/meine">
                Meine Tickets
                <span class="desc">Status &amp; Rückmeldungen zu eigenen Anliegen</span>
            </a>
```

- [ ] **Step 2: Manuell prüfen + Commit**

```bash
python -m pytest -q
git add templates/landing.html
git commit -m "feat: Landing-Button Meine Tickets"
```

---

### Task 8: Release-Pflege (v1.5.0)

**Files:**
- Modify: `version.py`, `CHANGELOG.md`, `TODO.md`, `HANDOVER.md`

- [ ] **Step 1: Version bumpen** — `version.py`: `__version__ = "1.5.0"`.

- [ ] **Step 2: CHANGELOG** — neuer Abschnitt `## [1.5.0] – 2026-07-21` unter `[Unreleased]`, Kategorien **Hinzugefügt** (Meine-Tickets-Ansicht, intern/extern-Kommentare, Melder-Kommentar + Teams-Benachrichtigung) und **Geändert** (Kommentare append-only/unveränderlich, rückwirkend).

- [ ] **Step 3: TODO** — die zwei Punkte „Normale Nutzer…" und „Ticket-Kommentare nicht mehr bearbeitbar" auf `[x] *(v1.5.0)*` setzen.

- [ ] **Step 4: HANDOVER** — Stand auf v1.5.0 / Branch `normale-nutzer` aktualisieren; nächste Schritte anpassen (verbleibend: Itemea, MCP, Resourcenliste).

- [ ] **Step 5: Volltest + Release-Commit + Tag**

```bash
python -m pytest -q
git add version.py CHANGELOG.md TODO.md HANDOVER.md
git commit -m "v1.5.0: Meine-Tickets-Ansicht + intern/extern-Kommentare"
git tag v1.5.0
```

---

## Self-Review

**Spec-Abdeckung:** Migration (T1 normalize), Anzeigename-Match (T2 `_reporter_owns`), Team-Default intern + Toggle (T6, T1 reconcile), Melder-Ping (T5), Bilder-Ansicht text-only Kommentare (T3 Endpoint, T4 nur Text), Projektion ohne interne Felder (T2), Kommentar-Sperre append-only (T1), Landing-Button (T7). Alle Spec-Punkte haben eine Task.

**Placeholder-Scan:** `sendComment` ist in T2 bewusst Stub, in T4 ausgefüllt (querverwiesen). `notify_teams_comment` in T4 als Stub, in T5 ersetzt (querverwiesen). Keine offenen TBD.

**Typkonsistenz:** `_reporter_owns`, `_project_ticket_for_reporter`, `_reporter_visible_att_ids`, `notify_teams_comment`, `_comment_teams_payload` — Namen über Tasks hinweg identisch verwendet. Kommentar-Objektform `{id,text,bilder,zeit,autor,extern}` durchgängig.
