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
