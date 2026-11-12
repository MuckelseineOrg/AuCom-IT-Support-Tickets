/* Pop-up bei neu erstellten Tickets (egal ob manuell oder automatisch angelegt).
   Eigenständiges Modul – wird per
     <script src="/static/js/ticket-notify.js" data-current-user="..."></script>
   in alle angemeldeten Seiten eingebunden und pollt die Ticket-Liste selbst.

   Gemeldet wird ein Ticket nur, wenn
     1. es NEU erstellt wurde: unbekannte ID über ALLE Buckets hinweg – ein aus
        dem Archiv wieder geöffnetes Ticket ist also kein "neues" Ticket – und
     2. der Bearbeiter "Nicht zugewiesen" (leer) ist ODER dem angemeldeten
        Benutzer entspricht (Vergleich wie der Login: ohne Groß-/Kleinschreibung).

   Die gesehenen Ticket-IDs werden in localStorage gehalten. Dadurch löst ein
   Ticket, das bei GESCHLOSSENEM Browser erstellt wurde, beim nächsten Aufruf
   ein Pop-up aus (wichtig für automatisch erstellte Tickets, z.B. nachts) – und
   ein bloßer Seitenwechsel verschluckt nichts. Nur beim ALLERERSTEN Aufruf
   (noch kein gespeicherter Stand) gilt der Bestand als bekannt und löst keine
   Pop-ups aus. Sämtliche Ticket-Inhalte werden ausschließlich per textContent
   in die Seite geschrieben (kein HTML aus Ticket-Texten). */
(function () {
    'use strict';

    // Original-Anzeigename ("Moritz") als PATCH-Wert beim Übernehmen; der
    // kleingeschriebene Wert dient wie bisher nur dem Relevanz-Vergleich.
    const CURRENT_USER_RAW = ((document.currentScript &&
        document.currentScript.getAttribute('data-current-user')) || '').trim();
    const CURRENT_USER = CURRENT_USER_RAW.toLowerCase();
    const POLL_MS = 5000;
    const STORE_KEY = 'tn_seen_ids_v1';
    // Obergrenze gegen unbegrenztes Wachsen (bucket=alle enthält auch das
    // Archiv). Bei normalem Ticket-Aufkommen über Jahre nicht erreicht;
    // älteste Einträge fallen zuerst heraus.
    const MAX_SEEN = 5000;

    let knownIds = loadSeen();  // Set oder null (= noch nie ein Bestand gespeichert)
    let stopped = false;   // 401 -> Polling beenden (Anmeldung abgelaufen)
    let polling = false;   // verhindert überlappende Abrufe bei langsamem Netz
    let queue = [];        // gemeldete, noch nicht bestätigte Tickets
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

    function isRelevant(ticket) {
        const bearbeiter = String(ticket.bearbeiter == null ? '' : ticket.bearbeiter)
            .trim().toLowerCase();
        return bearbeiter === '' ||
            (CURRENT_USER !== '' && bearbeiter === CURRENT_USER);
    }

    async function poll() {
        if (stopped || polling) return;
        polling = true;
        try {
            let response;
            try {
                response = await fetch('/api/tickets?bucket=alle', {
                    headers: { 'Accept': 'application/json',
                               'X-Requested-With': 'XMLHttpRequest' },
                    redirect: 'manual'  // Login-Umleitung nicht verfolgen
                });
            } catch (error) {
                return;  // Netzwerkfehler – nächstes Intervall versucht es erneut
            }
            // Anmeldung abgelaufen (401 oder Umleitung zum Login)
            if (response.status === 401 || response.type === 'opaqueredirect') { stopped = true; return; }
            if (!response.ok) return;

            let grouped;
            try {
                grouped = await response.json();
            } catch (error) {
                return;
            }

            const tickets = [];
            for (const date of Object.keys(grouped)) {
                for (const ticket of grouped[date]) tickets.push(ticket);
            }

            if (knownIds === null) {
                // Allererster Aufruf (kein gespeicherter Stand) = Bestand
                // aufnehmen, keine Pop-ups
                knownIds = new Set(tickets.map(t => String(t.id)));
                saveSeen(knownIds);
                return;
            }

            const fresh = [];
            let changed = false;
            for (const ticket of tickets) {
                const id = String(ticket.id);
                if (knownIds.has(id)) continue;
                knownIds.add(id);
                changed = true;
                if (isRelevant(ticket)) fresh.push(ticket);
            }
            if (changed) saveSeen(knownIds);
            // Neueste zuerst anzeigen
            fresh.sort((a, b) => String(b.datum).localeCompare(String(a.datum)));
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
            display: flex; align-items: center; justify-content: center;
            z-index: 1000; padding: 20px;
        }
        .tn-overlay[hidden] { display: none; }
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

        overlay = document.createElement('div');
        overlay.className = 'tn-overlay';
        overlay.setAttribute('hidden', '');

        const dialog = document.createElement('div');
        dialog.className = 'tn-dialog';
        dialog.setAttribute('role', 'dialog');
        dialog.setAttribute('aria-modal', 'true');
        dialog.setAttribute('aria-labelledby', 'tn-title');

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

        // Klick auf den abgedunkelten Hintergrund oder Escape schließt ebenfalls
        overlay.addEventListener('click', (event) => {
            if (event.target === overlay) closePopup();
        });
        document.addEventListener('keydown', (event) => {
            if (event.key === 'Escape' && overlay && !overlay.hasAttribute('hidden')) {
                closePopup();
            }
        });

        document.body.appendChild(overlay);
    }

    function formatWhen(iso) {
        const date = new Date(iso);
        if (isNaN(date)) return '';
        const time = date.toLocaleTimeString('de-DE',
            { hour: '2-digit', minute: '2-digit' }) + ' Uhr';
        const heute = new Date();
        return date.toDateString() === heute.toDateString()
            ? time
            : date.toLocaleDateString('de-DE') + ', ' + time;
    }

    function entryNode(ticket) {
        const item = document.createElement('div');
        item.className = 'tn-ticket';

        const head = document.createElement('div');
        head.className = 'tn-ticket-head';

        const typ = document.createElement('span');
        typ.className = 'tn-typ';
        typ.textContent = (ticket.typ === 'Aufgabe' ? '🗒️ ' : '⚠️ ') +
            (ticket.typ || 'Fehler');

        const betreff = document.createElement('span');
        betreff.className = 'tn-betreff';
        betreff.textContent = ticket.fehler || '';

        head.appendChild(typ);
        head.appendChild(betreff);

        const bearbeiter = String(ticket.bearbeiter || '').trim();
        const meta = document.createElement('div');
        meta.className = 'tn-meta';
        meta.textContent = '👤 ' + (ticket.nutzer || '?') +
            ' · ' + formatWhen(ticket.datum) +
            ' · ' + (bearbeiter === ''
                ? 'Nicht zugewiesen'
                : 'Ihnen zugewiesen (' + bearbeiter + ')');

        const message = document.createElement('div');
        message.className = 'tn-message';
        message.textContent = ticket.nachricht || '';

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
            claim.addEventListener('click', () => claimTicket(ticket, claim));
            item.appendChild(claim);
        }
        return item;
    }

    async function claimTicket(ticket, button) {
        button.disabled = true;
        button.textContent = 'Übernehme…';
        let failure = 'Übernehmen fehlgeschlagen – erneut versuchen';
        try {
            const response = await fetch('/api/tickets/' +
                    encodeURIComponent(String(ticket.id)), {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ bearbeiter: CURRENT_USER_RAW })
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
        // Kommen weitere Tickets an, solange das Pop-up offen ist, werden sie
        // in dasselbe Fenster aufgenommen (kein Stapel von Dialogen)
        queue = fresh.concat(queue);
        titleEl.textContent = queue.length === 1
            ? '🔔 Neues Support-Ticket'
            : '🔔 ' + queue.length + ' neue Support-Tickets';
        listEl.textContent = '';
        for (const ticket of queue) listEl.appendChild(entryNode(ticket));
        if (overlay.hasAttribute('hidden')) {
            lastFocus = document.activeElement;
            overlay.removeAttribute('hidden');
        }
        okBtn.focus();
    }

    function closePopup() {
        queue = [];
        overlay.setAttribute('hidden', '');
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
