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

/* Central fetch wrapper: on 401 (Anmeldung abgelaufen/fehlend) reload the
   page - Easy Auth intercepts the navigation and sends the user through the
   Microsoft login and back. 403 (keine Team-/Admin-Rolle) surfaces as an
   error. Other non-OK statuses pass through so callers can inspect them. */
async function apiFetch(url, options) {
    const response = await fetch(url, options);
    if (response.status === 401) {
        window.location.reload();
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

/* Show a status/error message in element `id`. `cls` is a class string
   ('ok' | 'err' | ...); for backward compatibility a boolean is also accepted
   (true -> 'ok', false -> 'err'). Empty text hides the element. */
function showMsg(id, text, cls) {
    const el = document.getElementById(id);
    if (!el) return;
    if (cls === true) cls = 'ok';
    else if (cls === false) cls = 'err';
    el.textContent = text;
    el.className = 'msg ' + (cls || 'ok');
    el.style.display = text ? 'block' : 'none';
}
