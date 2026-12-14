/* Pop-up bei neuen Vorgängen: Tickets, Onboardings und Offboardings (egal ob
   manuell oder automatisch angelegt).
   Eigenständiges Modul – wird per
     <script src="/static/js/ticket-notify.js" data-current-user="..."></script>
   in alle angemeldeten Seiten eingebunden und pollt die Listen selbst.

   Gemeldet wird ein Vorgang nur, wenn
     1. er NEU erstellt wurde: unbekannte ID über ALLE Buckets hinweg – ein aus
        dem Archiv wieder geöffnetes Ticket ist also kein "neuer" Vorgang – und
     2. der Bearbeiter "Nicht zugewiesen" (leer) ist ODER dem angemeldeten
        Benutzer entspricht (Vergleich wie der Login: ohne Groß-/Kleinschreibung).

   Die gesehenen IDs werden in localStorage gehalten. Dadurch löst ein Vorgang,
   der bei GESCHLOSSENEM Browser entstanden ist, beim nächsten Aufruf ein
   Pop-up aus (wichtig für automatisch erstellte Tickets, z.B. nachts) – und
   ein bloßer Seitenwechsel verschluckt nichts. Nur beim ALLERERSTEN Aufruf
   (noch kein gespeicherter Stand) gilt der Bestand als bekannt und löst keine
   Pop-ups aus. Sämtliche Inhalte werden ausschließlich per textContent in die
   Seite geschrieben (kein HTML aus fremden Texten). */
(function () {
    'use strict';

    // Original-Anzeigename ("Moritz") als PATCH-Wert beim Übernehmen; der
    // kleingeschriebene Wert dient wie bisher nur dem Relevanz-Vergleich.
    const CURRENT_USER_RAW = ((document.currentScript &&
        document.currentScript.getAttribute('data-current-user')) || '').trim();
    const CURRENT_USER = CURRENT_USER_RAW.toLowerCase();
    const POLL_MS = 5000;
    // v2: die gemerkten IDs tragen seit den Boarding-Quellen ein Präfix
    // ("ticket:", "onboarding:", "offboarding:").
    const STORE_KEY = 'tn_seen_ids_v2';
    // Obergrenze gegen unbegrenztes Wachsen (bucket=alle enthält auch das
    // Archiv). Bei normalem Ticket-Aufkommen über Jahre nicht erreicht;
    // älteste Einträge fallen zuerst heraus.
    const MAX_SEEN = 5000;

    // Datum aus "JJJJ-MM-TT" für die Anzeige
    function fmtDate(iso) {
        const parts = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso));
        return parts ? parts[3] + '.' + parts[2] + '.' + parts[1] : String(iso || '');
    }

    // One brief call for all three sources: only the fields the pop-up
    // shows (no comments, no form answers).
    const URL_BRIEF = '/api/vorgaenge/kurz';

    // Die drei Quellen: `list` holt die Einträge aus der Antwort, `view` baut
    // daraus die Anzeige, `patch` ist der Endpunkt zum Übernehmen.
    const SOURCES = [
        {
            kind: 'ticket', label: 'Support-Ticket', plural: 'Support-Tickets',
            patch: '/api/tickets/',
            list: data => data.ticket,
            view: t => ({
                typ: (t.typ === 'Aufgabe' ? '🗒️ ' : '⚠️ ') + (t.typ || 'Fehler'),
                betreff: t.fehler || '',
                person: t.nutzer || '?',
                text: t.nachricht || ''
            })
        },
        {
            kind: 'onboarding', label: 'Onboarding', plural: 'Onboardings',
            patch: '/api/onboarding/',
            list: data => data.onboarding,
            view: o => ({
                typ: 'Onboarding',
                betreff: ((o.vorname || '') + ' ' + (o.nachname || '')).trim(),
                person: o.eingereicht_von || '?',
                text: [o.startdatum ? 'Start: ' + fmtDate(o.startdatum) : '',
                       o.abteilung || ''].filter(Boolean).join(' · ')
            })
        },
        {
            kind: 'offboarding', label: 'Offboarding', plural: 'Offboardings',
            patch: '/api/offboarding/',
            list: data => data.offboarding,
            view: o => ({
                typ: 'Offboarding',
                betreff: o.name || '',
                person: o.erstellt_von || '?',
                text: o.letzter_arbeitstag
                    ? 'Letzter Arbeitstag: ' + fmtDate(o.letzter_arbeitstag) : ''
            })
        }
    ];

    let knownIds = loadSeen();  // Set oder null (= noch nie ein Bestand gespeichert)
    let stopped = false;   // 401 -> Polling beenden (Anmeldung abgelaufen)
    let polling = false;   // verhindert überlappende Abrufe bei langsamem Netz
    let queue = [];        // gemeldete, noch nicht bestätigte Vorgänge
    let lastFocus = null;  // Fokus nach dem Schließen wiederherstellen

    // ---- Persistenz der gesehenen IDs (localStorage) -----------------------

    function loadSeen() {
        try {
            const raw = window.localStorage.getItem(STORE_KEY);
            if (raw === null) return null;            // erster Aufruf überhaupt
            const arr = JSON.parse(raw);
            return Array.isArray(arr) ? new Set(arr.map(String)) : null;
        } catch (error) {
            return null;  // localStorage gesperrt/Quota/kaputt -> wie erster Aufruf
        }
    }

    function saveSeen(set) {
        // Cap the in-memory Set ITSELF (not just the persisted copy) so memory
        // and localStorage stay identical. Set preserves insertion order ->
        // newest last; drop the oldest at the front. Otherwise, after >MAX_SEEN
        // IDs, a reload would restore only the last MAX_SEEN and a still-present
        // (archived) ticket whose ID was trimmed would re-trigger a pop-up.
        if (set.size > MAX_SEEN) {
            const keep = Array.from(set).slice(set.size - MAX_SEEN);
            set.clear();
            keep.forEach(id => set.add(id));
        }
        try {
            window.localStorage.setItem(STORE_KEY, JSON.stringify(Array.from(set)));
        } catch (error) {
            /* localStorage nicht verfügbar/voll – Persistenz entfällt still,
               die In-Memory-Erkennung läuft weiter */
        }
    }

    // ---- Erkennung ---------------------------------------------------------

    function isRelevant(item) {
        const bearbeiter = String(item.bearbeiter == null ? '' : item.bearbeiter)
            .trim().toLowerCase();
        return bearbeiter === '' ||
            (CURRENT_USER !== '' && bearbeiter === CURRENT_USER);
    }

    // Ein Eintrag im Pop-up: { source, raw }
    function keyOf(entry) {
        return entry.source.kind + ':' + entry.raw.id;
    }

    async function fetchBrief() {
        let response;
        try {
            response = await fetch(URL_BRIEF, {
                headers: { 'Accept': 'application/json',
                           'X-Requested-With': 'XMLHttpRequest' },
                redirect: 'manual'  // Login-Umleitung nicht verfolgen
            });
        } catch (error) {
            return null;  // Netzwerkfehler – nächstes Intervall versucht es erneut
        }
        // Anmeldung abgelaufen (401 oder Umleitung zum Login)
        if (response.status === 401 || response.type === 'opaqueredirect') {
            stopped = true;
            return null;
        }
        if (!response.ok) return null;
        try {
            return await response.json();
        } catch (error) {
            return null;
        }
    }

    async function poll() {
        if (stopped || polling) return;
        polling = true;
        try {
            const data = await fetchBrief();
            // The page can use the same answer (dashboard: open on-/offboarding
            // counts) instead of fetching it again. null = failed.
            document.dispatchEvent(new CustomEvent('tn:vorgaenge', { detail: data }));
            if (stopped) return;
            const lists = SOURCES.map(source => {
                const list = data ? source.list(data) : null;
                return Array.isArray(list) ? list : null;
            });

            const entries = [];
            lists.forEach((list, i) => {
                if (list) {
                    for (const raw of list) entries.push({ source: SOURCES[i], raw });
                }
            });

            if (knownIds === null) {
                // Allererster Aufruf (kein gespeicherter Stand) = Bestand
                // aufnehmen, keine Pop-ups. Fehlt eine Quelle, wird nichts
                // gemerkt – sonst gälte ihr Bestand beim nächsten Abruf als neu.
                if (lists.some(list => list === null)) return;
                knownIds = new Set(entries.map(keyOf));
                saveSeen(knownIds);
                return;
            }

            const fresh = [];
            let changed = false;
            for (const entry of entries) {
                const key = keyOf(entry);
                if (knownIds.has(key)) continue;
                knownIds.add(key);
                changed = true;
                if (isRelevant(entry.raw)) fresh.push(entry);
            }
            if (changed) saveSeen(knownIds);
            // Neueste zuerst anzeigen
            fresh.sort((a, b) => String(b.raw.datum).localeCompare(String(a.raw.datum)));
            if (fresh.length) showPopup(fresh);
        } finally {
            polling = false;
        }
    }

    // ---- Pop-up (Overlay + Dialog) -----------------------------------------

    let overlay = null;
    let titleEl = null;
    let listEl = null;
    let okBtn = null;

    const CSS = `
        .tn-overlay {
            position: fixed; inset: 0;
            background: rgba(0, 0, 0, 0.45);
            align-items: center; justify-content: center;
            padding: 20px;
        }
        .tn-dialog {
            background: var(--white, #FFFFFF);
            border-top: 4px solid var(--aucom-orange, #EB5D0B);
            border-radius: 4px;
            box-shadow: 0 8px 30px rgba(0, 0, 0, 0.25);
            width: 100%; max-width: 520px;
            max-height: 80vh;
            display: flex; flex-direction: column;
        }
        .tn-title {
            color: var(--aucom-grey, #696158);
            font-size: 18px; font-weight: 700;
            padding: 18px 20px 12px;
        }
        .tn-list { overflow-y: auto; padding: 0 20px; }
        .tn-ticket {
            background: var(--aucom-light, #ECEBE9);
            border-left: 3px solid var(--aucom-orange, #EB5D0B);
            border-radius: 4px;
            padding: 12px; margin-bottom: 10px;
        }
        .tn-ticket-head {
            display: flex; gap: 8px; align-items: baseline;
            flex-wrap: wrap; margin-bottom: 4px;
        }
        .tn-typ {
            font-size: 11px; font-weight: 700;
            text-transform: uppercase; letter-spacing: 0.03em;
            color: var(--aucom-grey, #696158);
            white-space: nowrap;
        }
        .tn-betreff { font-weight: 700; color: var(--black, #000000); }
        .tn-meta {
            font-size: 12px; color: var(--aucom-grey, #696158);
            margin-bottom: 6px;
        }
        .tn-message {
            font-size: 13px; line-height: 1.5; color: var(--black, #000000);
            display: -webkit-box; -webkit-line-clamp: 4;
            -webkit-box-orient: vertical; overflow: hidden;
            overflow-wrap: anywhere;
        }
        .tn-claim {
            background: transparent;
            color: var(--aucom-grey, #696158);
            border: 1px solid #cfcac3; border-radius: 4px;
            padding: 5px 12px; margin-top: 8px;
            font-family: inherit; font-size: 12px; font-weight: 700;
            cursor: pointer;
            transition: color 0.15s, border-color 0.15s;
        }
        .tn-claim:hover:enabled {
            color: var(--aucom-orange, #EB5D0B);
            border-color: var(--aucom-orange, #EB5D0B);
        }
        .tn-claim:disabled { opacity: 0.6; cursor: default; }
        .tn-claimed {
            display: inline-block; margin-top: 8px;
            font-size: 12px; font-weight: 700;
            color: var(--aucom-orange, #EB5D0B);
        }
        .tn-footer { padding: 12px 20px 18px; text-align: right; }
        .tn-ok {
            background: var(--aucom-orange, #EB5D0B);
            color: var(--white, #FFFFFF);
            border: none; border-radius: 4px;
            padding: 10px 24px;
            font-family: inherit; font-size: 14px; font-weight: 700;
            cursor: pointer;
            transition: opacity 0.2s;
        }
        .tn-ok:hover { opacity: 0.9; }
    `;

    function ensurePopup() {
        if (overlay) return;

        const style = document.createElement('style');
        style.textContent = CSS;
        document.head.appendChild(style);

        // Native <dialog> (see openDialog in common.js): it opens above an
        // open ticket dialog, which also lives in the browser's top layer.
        overlay = document.createElement('dialog');
        overlay.id = 'tn-overlay';
        overlay.className = 'overlay tn-overlay';
        overlay.setAttribute('aria-labelledby', 'tn-title');

        const dialog = document.createElement('div');
        dialog.className = 'tn-dialog';

        titleEl = document.createElement('h2');
        titleEl.id = 'tn-title';
        titleEl.className = 'tn-title';

        listEl = document.createElement('div');
        listEl.className = 'tn-list';

        okBtn = document.createElement('button');
        okBtn.type = 'button';
        okBtn.className = 'tn-ok';
        okBtn.textContent = 'OK';
        okBtn.addEventListener('click', closePopup);

        const footer = document.createElement('div');
        footer.className = 'tn-footer';
        footer.appendChild(okBtn);

        dialog.appendChild(titleEl);
        dialog.appendChild(listEl);
        dialog.appendChild(footer);
        overlay.appendChild(dialog);

        document.body.appendChild(overlay);
        // Klick auf den abgedunkelten Hintergrund oder Escape schließt ebenfalls
        initDialog('tn-overlay', closePopup);
    }

    function formatWhen(iso) {
        const date = new Date(iso);
        if (isNaN(date)) return '';
        const time = date.toLocaleTimeString('de-DE',
            { hour: '2-digit', minute: '2-digit' }) + ' Uhr';
        const heute = new Date();
        return date.toDateString() === heute.toDateString()
            ? time
            : date.toLocaleDateString('de-DE',
                { day: '2-digit', month: '2-digit', year: 'numeric' }) + ', ' + time;
    }

    function entryNode(entry) {
        const view = entry.source.view(entry.raw);
        const item = document.createElement('div');
        item.className = 'tn-ticket';

        const head = document.createElement('div');
        head.className = 'tn-ticket-head';

        const typ = document.createElement('span');
        typ.className = 'tn-typ';
        typ.textContent = view.typ;

        const betreff = document.createElement('span');
        betreff.className = 'tn-betreff';
        betreff.textContent = view.betreff;

        head.appendChild(typ);
        head.appendChild(betreff);

        const bearbeiter = String(entry.raw.bearbeiter || '').trim();
        const meta = document.createElement('div');
        meta.className = 'tn-meta';
        meta.textContent = '👤 ' + view.person +
            ' · ' + formatWhen(entry.raw.datum) +
            ' · ' + (bearbeiter === ''
                ? 'Nicht zugewiesen'
                : 'Ihnen zugewiesen (' + bearbeiter + ')');

        const message = document.createElement('div');
        message.className = 'tn-message';
        message.textContent = view.text;

        item.appendChild(head);
        item.appendChild(meta);
        item.appendChild(message);
        // Nicht zugewiesen -> direkt aus dem Pop-up übernehmen (ein Klick).
        // Der Server validiert den Namen gegen die Bearbeiter-Liste.
        if (bearbeiter === '' && CURRENT_USER_RAW !== '') {
            const claim = document.createElement('button');
            claim.type = 'button';
            claim.className = 'tn-claim';
            claim.textContent = '👤 Übernehmen';
            claim.addEventListener('click', () => claimEntry(entry, claim));
            item.appendChild(claim);
        }
        return item;
    }

    async function claimEntry(entry, button) {
        button.disabled = true;
        button.textContent = 'Übernehme…';
        let failure = 'Übernehmen fehlgeschlagen – erneut versuchen';
        try {
            const response = await fetch(entry.source.patch +
                    encodeURIComponent(String(entry.raw.id)), {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                // nur_wenn_frei: if someone else claimed it meanwhile, the
                // server answers 409 and the button shows who has it.
                body: JSON.stringify({ bearbeiter: CURRENT_USER_RAW, nur_wenn_frei: true })
            });
            if (response.ok) {
                const done = document.createElement('span');
                done.className = 'tn-claimed';
                done.textContent = '✓ Übernommen (' + CURRENT_USER_RAW + ')';
                button.replaceWith(done);
                return;
            }
            try {
                const data = await response.json();
                if (data && data.error) failure = data.error;
            } catch (error) { /* Fehlertext ist optional */ }
        } catch (error) { /* Netzwerkfehler -> Standardtext */ }
        button.disabled = false;
        button.textContent = failure;
    }

    function showPopup(fresh) {
        ensurePopup();
        // Kommen weitere Vorgänge an, solange das Pop-up offen ist, werden sie
        // in dasselbe Fenster aufgenommen (kein Stapel von Dialogen)
        queue = fresh.concat(queue);
        const kinds = new Set(queue.map(entry => entry.source.kind));
        titleEl.textContent = queue.length === 1
            ? '🔔 Neues ' + queue[0].source.label
            : '🔔 ' + queue.length + ' neue ' +
              (kinds.size === 1 ? queue[0].source.plural : 'Vorgänge');
        listEl.textContent = '';
        for (const entry of queue) listEl.appendChild(entryNode(entry));
        if (!overlay.open) {
            lastFocus = document.activeElement;
            openDialog('tn-overlay');
        }
        okBtn.focus();
    }

    function closePopup() {
        queue = [];
        closeDialog('tn-overlay');
        if (lastFocus && typeof lastFocus.focus === 'function' &&
                document.contains(lastFocus)) {
            lastFocus.focus();
        }
        lastFocus = null;
    }

    // ---- Start --------------------------------------------------------------

    function start() {
        poll();
        setInterval(poll, POLL_MS);
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', start);
    } else {
        start();
    }
})();
