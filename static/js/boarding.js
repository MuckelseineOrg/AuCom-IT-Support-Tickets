/* Shared logic of the onboarding and offboarding overviews: filters, list,
   archive switch, assignment and the task checklist in the dialog. The page
   sets BOARDING before loading this file:
     { api, status, buckets, bearbeiter, empty, rowName(o), rowMeta(o) }
   and defines openModal(id) and initDialog('modal', closeModal) itself. */

let items = [];
let filter = 'Alle';
let current = null;  // case open in the dialog
let showArchive = false;

function statusClass(s) { return 'status-' + (s || '').toLowerCase().replaceAll(' ', ''); }
function progress(o) {
    const t = o.tasks || [];
    return t.length ? `${t.filter(x => x.erledigt).length}/${t.length} erledigt` : '';
}

function renderFilters() {
    const el = document.getElementById('filters');
    el.innerHTML = ['Alle', ...BOARDING.status].map(s =>
        `<button class="filter-btn${filter === s ? ' active' : ''}" onclick="setFilter('${s}')">${escapeHtml(s)}</button>`
    ).join('');
}
function setFilter(s) { filter = s; renderFilters(); renderList(); }

function renderList() {
    const el = document.getElementById('list');
    const shown = items.filter(o => filter === 'Alle' || o.status === filter);
    if (!shown.length) { el.innerHTML = `<div class="empty">${escapeHtml(BOARDING.empty)}</div>`; return; }
    shown.sort((a, b) => (b.nr || 0) - (a.nr || 0));  // newest first
    el.innerHTML = shown.map(o => {
        const bearbSel = `<option value=""${!o.bearbeiter ? ' selected' : ''}>Nicht zugewiesen</option>` +
            BOARDING.bearbeiter.map(b =>
                `<option value="${escapeHtml(b)}"${b === o.bearbeiter ? ' selected' : ''}>${escapeHtml(b)}</option>`).join('');
        const bearbRow = showArchive
            ? (o.bearbeiter ? `<div class="meta">Bearbeiter: ${escapeHtml(o.bearbeiter)}</div>` : '')
            : `<div class="meta" style="margin-top:6px;" onclick="event.stopPropagation()">
                Bearbeiter: <select onchange="changeBearbeiter('${o.id}', this.value)">${bearbSel}</select>
            </div>`;
        return `<div class="row" onclick="openModal('${o.id}')">
            <div class="head">
                <span class="nr">#${o.nr}</span>
                <span class="name">${escapeHtml(BOARDING.rowName(o))}</span>
                <span class="status-badge ${statusClass(o.status)}">${escapeHtml(o.status)}</span>
                <span class="progress">${progress(o)}</span>
            </div>
            <div class="meta">${BOARDING.rowMeta(o)}</div>
            ${bearbRow}
        </div>`;
    }).join('');
}

// Work steps = one line each, without the bullet. Must match _task_steps()
// in boarding.py.
function stepsOf(t) {
    return (t.arbeitsschritte || '').split('\n')
        .map(l => l.trim().replace(/^[•\-]+/, '').trim()).filter(Boolean);
}
// Older cases have no step ticks yet: derive them from erledigt.
function stepState(t, n) {
    const s = t.schritte;
    return Array.isArray(s) && s.length === n ? s.map(Boolean) : Array(n).fill(!!t.erledigt);
}
function setDone(i, done) {
    document.getElementById(`erl-${i}`).checked = done;
    document.getElementById(`task-${i}`).classList.toggle('done', done);
}
function toggleTask(i, n, done) {
    for (let j = 0; j < n; j++) document.getElementById(`erl-${i}-${j}`).checked = done;
    setDone(i, done);
}
function toggleStep(i, n) {
    let all = true;
    for (let j = 0; j < n; j++) all = all && document.getElementById(`erl-${i}-${j}`).checked;
    setDone(i, all);
}

function taskHtml(t, i) {
    const steps = stepsOf(t);
    const state = stepState(t, steps.length);
    const n = steps.length;
    const dis = showArchive ? 'disabled' : '';  // archive: nothing can be saved
    return `<div class="task ${t.erledigt ? 'done' : ''}" id="task-${i}">
        <div class="top">
            <input type="checkbox" id="erl-${i}" ${t.erledigt ? 'checked' : ''} ${dis}
                   onchange="toggleTask(${i}, ${n}, this.checked)">
            <span class="titel">${escapeHtml(t.titel)}</span>
        </div>
        ${steps.map((s, j) => `<label class="step">
            <input type="checkbox" id="erl-${i}-${j}" ${state[j] ? 'checked' : ''} ${dis}
                   onchange="toggleStep(${i}, ${n})"> ${escapeHtml(s)}</label>`).join('')}
        <div class="detail">
            <textarea id="notiz-${i}" placeholder="Notiz" ${showArchive ? 'readonly' : ''}>${escapeHtml(t.notiz || '')}</textarea>
        </div>
    </div>`;
}

// The tasks grouped by bucket: the defined buckets first, then any others
// the case brings along (from an older template), tasks without one last.
function tasksHtml(o) {
    const tasks = o.tasks || [];
    const extra = [...new Set(tasks.map(t => t.bucket || ''))]
        .filter(b => b && !BOARDING.buckets.includes(b));
    return [...BOARDING.buckets, ...extra, ''].map(b => {
        const inBucket = tasks.map((t, i) => ({ t, i })).filter(x => (x.t.bucket || '') === b);
        return inBucket.length ? `<div class="bucket"><h3>${escapeHtml(b || 'Allgemein')}</h3>
            ${inBucket.map(x => taskHtml(x.t, x.i)).join('')}</div>` : '';
    }).join('');
}

function saveBarHtml() {
    return showArchive
        ? `<div class="savehint">Archiviert – schreibgeschützt.</div>`
        : `<div class="savebar">
            <button class="btn" onclick="saveCase()">Speichern</button>
            <span class="savehint" id="savehint"></span></div>`;
}

// What changed in the dialog against the loaded state. Per task only the
// changed fields, null = unchanged, so saving does not overwrite the ticks
// and notes of a colleague.
function collectTasks() {
    return (current.tasks || []).map((t, i) => {
        const erl = document.getElementById(`erl-${i}`);
        const notiz = document.getElementById(`notiz-${i}`);
        if (!erl || !notiz) return null;
        const change = {};
        const steps = stepsOf(t);
        if (steps.length) {
            const before = stepState(t, steps.length);
            const now = steps.map((_, j) => document.getElementById(`erl-${i}-${j}`).checked);
            if (now.some((v, j) => v !== before[j]))
                change.schritte = now.map((v, j) => v !== before[j] ? v : null);
        } else if (erl.checked !== !!t.erledigt) change.erledigt = erl.checked;
        if (notiz.value.trim() !== (t.notiz || '')) change.notiz = notiz.value;
        return Object.keys(change).length ? change : null;
    });
}

// Saves the ticks and notes plus `extra` fields of the page.
async function saveCase(extra = {}) {
    const hint = document.getElementById('savehint');
    const body = { ...extra };
    const tasks = collectTasks();
    if (tasks.some(t => t !== null)) body.tasks = tasks;
    if (!Object.keys(body).length) { closeModal(); return; }  // nothing changed
    try {
        const resp = await apiFetch(`${BOARDING.api}/${current.id}`, {
            method: 'PATCH', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body)
        });
        if (resp.ok) {
            await loadList();
            closeModal();
        } else {
            const data = await resp.json().catch(() => ({}));
            hint.textContent = data.error || 'Speichern fehlgeschlagen.';
        }
    } catch (e) { hint.textContent = 'Netzwerkfehler.'; }
}

function closeModal() { closeDialog('modal'); current = null; }

async function changeBearbeiter(id, bearbeiter) {
    try {
        const resp = await apiFetch(`${BOARDING.api}/${id}`, {
            method: 'PATCH', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ bearbeiter })
        });
        if (resp.ok) { await loadList(); }
        else { alert('Zuweisung fehlgeschlagen.'); }
    } catch (e) { alert('Netzwerkfehler.'); }
}

function toggleArchive(ev) {
    ev.preventDefault();
    showArchive = !showArchive;
    document.getElementById('archiveToggle').textContent =
        showArchive ? '↩ Aktuelle Fälle' : 'Langzeitarchiv';
    loadList();
}

async function loadList() {
    const data = await loadJson(showArchive ? `${BOARDING.api}/archiv` : BOARDING.api, 'list');
    if (data === null) return;
    items = data;
    renderFilters();
    renderList();
}
