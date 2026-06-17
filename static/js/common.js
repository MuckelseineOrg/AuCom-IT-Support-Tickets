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

/* Central fetch wrapper: if the session expired (401) redirect to the login
   page (returning here afterwards), and surface an admin-only API (403) as an
   error. Other non-OK statuses pass through so callers can inspect them.
   Replaces the per-template copies in dashboard/benutzer/einstellungen/status/
   server_einstellungen/zertifikat/protokoll. */
async function apiFetch(url, options) {
    const response = await fetch(url, options);
    if (response.status === 401) {
        window.location.href = '/login?next=' +
            encodeURIComponent(window.location.pathname);
        throw new Error('Nicht angemeldet');
    }
    if (response.status === 403) {
        throw new Error('Nur für Administratoren');
    }
    return response;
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
