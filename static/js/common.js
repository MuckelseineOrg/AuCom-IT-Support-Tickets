/* Shared front-end helpers. Loaded before the inline page scripts that use
   them (analogous to ticket-notify.js). Keep this dependency-free. */

/* HTML-escape a value before inserting it into innerHTML. Was previously
   duplicated identically across six templates. */
function escapeHtml(text) {
    return String(text == null ? '' : text)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

/* Thumbnails of attachments; a click opens the file. `base` is the image
   endpoint of the viewer's access path: /api/bilder/ (team),
   /api/archiv/bilder/ (archive) or /api/meine/bilder/ (reporter). A file
   that is no image (PDF) shows an icon. */
function attThumbs(ids, base) {
    if (!ids || !ids.length) return '';
    return '<div class="att-thumbs">' + ids.map(id =>
        `<img src="${base}${escapeHtml(id)}" alt="Anhang" loading="lazy" onerror="this.onerror=null;this.src='/static/img/pdf.svg'"
              onclick="openAttachment(this, '${base}${escapeHtml(id)}')">`
    ).join('') + '</div>';
}

/* Attachment in a pop-up above the page instead of a new tab: an image as
   such, a PDF (its thumbnail fell back to the PDF icon) in the browser's
   viewer. Escape, the close button or a click beside it closes the pop-up. */
function openAttachment(thumb, url) {
    let dlg = document.getElementById('attViewer');
    if (!dlg) {
        dlg = document.createElement('dialog');
        dlg.id = 'attViewer';
        dlg.className = 'att-viewer';
        dlg.setAttribute('aria-label', 'Anhang');
        dlg.addEventListener('click', e => { if (e.target === dlg) dlg.close(); });
        document.body.appendChild(dlg);
    }
    url = escapeHtml(url);
    const pdf = thumb.src.endsWith('/static/img/pdf.svg');
    dlg.innerHTML = `<button class="att-viewer-close" title="Schließen" onclick="this.closest('dialog').close()">×</button>
        ${pdf ? `<iframe src="${url}" title="Anhang"></iframe>` : `<img src="${url}" alt="Anhang">`}
        <a href="${url}" target="_blank" rel="noopener">In neuem Tab öffnen</a>`;
    dlg.showModal();
}

/* Message text with screenshots at their place: "[Bild 2]" stands for the
   second id in `ids` (report form, IMAGE_MARK_RE in tickets.py). Marks
   without a file stay text. */
const IMAGE_MARK = /\[Bild (\d+)\]/;

function messageWithImages(text, ids, base) {
    ids = ids || [];
    return escapeHtml(text).replace(new RegExp(IMAGE_MARK, 'g'), (mark, n) => {
        const id = ids[n - 1];
        return id ? `<img class="att-inline" src="${base}${escapeHtml(id)}" alt="${mark}" title="${mark}" loading="lazy"
                          onerror="this.onerror=null;this.src='/static/img/pdf.svg'"
                          onclick="openAttachment(this, '${base}${escapeHtml(id)}')">` : mark;
    });
}

/* The ids of `ids` that no mark in `text` places: they keep the row of
   thumbnails below the text. */
function unplacedImages(text, ids) {
    const placed = new Set([...String(text || '').matchAll(new RegExp(IMAGE_MARK, 'g'))].map(m => Number(m[1]) - 1));
    return (ids || []).filter((id, i) => !placed.has(i));
}

/* Reactions on comments (dashboard and "Meine Tickets"). The keys are what
   the server stores (REACTIONS in tickets.py). */
const REACTIONS = {
    daumen_hoch: ['👍', 'Daumen hoch'], daumen_runter: ['👎', 'Daumen runter'],
    lachen: ['😂', 'Lachen'], weinen: ['😢', 'Weinen'], herz: ['❤️', 'Herz'],
};

/* Reaction bar of one comment. `data` is {key: {anzahl, mine, namen}} from
   the API. With `canReact` every emoji is a button that calls the page's
   reactTo(commentId, key); without, only the chosen ones are shown. Chosen
   ones come first: the rest stays invisible until the pointer is over the
   comment (aucom.css) and must not leave gaps in between. */
function reactionsHtml(data, commentId, canReact) {
    data = data || {};
    const keys = Object.keys(REACTIONS);
    return keys.filter(k => data[k]).concat(keys.filter(k => !data[k])).map(key => {
        const r = data[key];
        if (!r && !canReact) return '';
        const [emoji, label] = REACTIONS[key];
        const title = escapeHtml(r ? `${label}: ${r.namen.join(', ')}` : label);
        const cls = 'rx' + (r ? '' : ' empty') + (r && r.mine ? ' mine' : '');
        const inner = emoji + (r ? ` <span>${r.anzahl}</span>` : '');
        return canReact
            ? `<button type="button" class="${cls}" title="${title}" aria-label="${title}"
                       aria-pressed="${!!(r && r.mine)}"
                       onclick="reactTo('${escapeHtml(commentId)}','${key}')">${inner}</button>`
            : `<span class="${cls}" title="${title}">${inner}</span>`;
    }).join('');
}

/* True if the response says "sign in again". Behind Easy Auth an expired
   session shows up as 401 or as a redirect to the Microsoft login. Requests
   are sent with redirect: 'manual' (see apiFetch) - a followed redirect ends
   as a CORS error that looks like a network failure. Our own API never
   redirects, so every redirect means the login. */
function loginExpired(response) {
    return response.status === 401 || response.type === 'opaqueredirect';
}

/* Reload so Easy Auth can send the user through the Microsoft login and
   back. At most once a minute: a rejection that survives a fresh login must
   not turn into a reload loop. */
function reloadForLogin() {
    let last = 0;
    try { last = Number(sessionStorage.getItem('loginReload')) || 0; } catch (e) { /* no storage */ }
    if (Date.now() - last < 60000) return;
    try { sessionStorage.setItem('loginReload', String(Date.now())); } catch (e) { /* no storage */ }
    window.location.reload();
}

/* Central fetch wrapper for the API: an expired sign-in reloads the page
   (see loginExpired). X-Requested-With marks the call as a script request,
   which lets Easy Auth answer 401 instead of redirecting. 403 (keine Team-/
   Admin-Rolle) surfaces as an error. Other non-OK statuses pass through so
   callers can inspect them. */
async function apiFetch(url, options) {
    const opts = Object.assign({ redirect: 'manual' }, options);
    opts.headers = Object.assign({ 'X-Requested-With': 'XMLHttpRequest' }, opts.headers);
    const response = await fetch(url, opts);
    if (loginExpired(response)) {
        reloadForLogin();
        throw new Error('Nicht angemeldet');
    }
    if (response.status === 403) {
        throw new Error('Keine Berechtigung');
    }
    return response;
}

/* A failed load must not look like an empty list. */
function showLoadError(boxId) {
    const box = document.getElementById(boxId);
    if (box) box.innerHTML = '<div class="empty">Laden fehlgeschlagen. Bitte die Seite neu laden.</div>';
}

/* JSON for a list view - or null, after showing the load error in `boxId`. */
async function loadJson(url, boxId) {
    try {
        const response = await apiFetch(url);
        if (response.ok) return await response.json();
    } catch (e) { /* shown below */ }
    showLoadError(boxId);
    return null;
}

/* Show a status/error message in element `id` and scroll it into view.
   `cls` is a class string ('ok' | 'err'), never a boolean. Empty text
   hides the element. */
function showMsg(id, text, cls) {
    const el = document.getElementById(id);
    if (!el) return;
    el.textContent = text;
    el.className = 'msg ' + (cls || 'ok');
    el.style.display = text ? 'block' : 'none';
    if (text) el.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

/* ISO date 'YYYY-MM-DD' -> 'DD.MM.YYYY'; other values pass through. */
function fmtDate(iso) {
    if (!iso) return '';
    const [y, m, d] = String(iso).split('-');
    return (d && m && y) ? `${d}.${m}.${y}` : iso;
}

/* ISO timestamp -> date and time in the viewer's local time, zero-padded
   ('02.01.2026, 09:05'). The one format for timestamps on every page. */
function fmtStamp(iso) {
    if (!iso) return '';
    const d = new Date(iso);
    if (isNaN(d)) return '';
    return d.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' }) +
           ', ' + d.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' });
}

/* Regroups tickets by the viewer's local calendar day of 'datum'. The server
   groups by the UTC day, which is the wrong day around midnight. */
function groupByLocalDay(grouped) {
    const p = n => String(n).padStart(2, '0');
    const out = {};
    for (const t of Object.values(grouped).flat()) {
        const d = new Date(t.datum);
        const day = `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
        (out[day] = out[day] || []).push(t);
    }
    return out;
}

/* Dialogs are native <dialog> elements styled as a full-screen overlay
   (class overlay or modal-overlay, see aucom.css). showModal() keeps the
   focus inside and makes the page behind inert. Escape and a click on the
   dimmed background call onDismiss, so a page can still ask before closing
   (unsent comment, unsaved solution). Pages close with closeDialog(). */
function openDialog(id) {
    const dlg = document.getElementById(id);
    if (dlg.open) return;
    dlg.showModal();
    // showModal() focuses the first button (focus ring on the close button)
    // and may scroll to it. Focus the dialog itself instead, Tab goes on.
    dlg.tabIndex = -1;
    dlg.focus({ preventScroll: true });
    dlg.scrollTop = 0;
}

function closeDialog(id) {
    const dlg = document.getElementById(id);
    if (!dlg.open) return;
    dlg.dataset.closing = '1';
    dlg.close();
}

function initDialog(id, onDismiss) {
    const dlg = document.getElementById(id);
    dlg.addEventListener('cancel', e => { e.preventDefault(); onDismiss(); });
    dlg.addEventListener('click', e => { if (e.target === dlg) onDismiss(); });
    // The browser may close on its own: Escape twice without a click in
    // between skips the cancellable 'cancel'. Reopen and dismiss the normal
    // way so the page's question about unsaved input still comes.
    dlg.addEventListener('close', () => {
        if (dlg.dataset.closing) { delete dlg.dataset.closing; return; }
        dlg.showModal();
        onDismiss();
    });
}
