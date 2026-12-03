/* Admin pages, part 1: dashboard, leads (+ detail drawer, import), pipeline, conversations, bookings, workflows, outbox. */
const STATUSES = ['new', 'contacted', 'qualified', 'won', 'lost'];
const head = (t, sub, extra = '') => `<div class="page-head"><div><h1>${esc(t)}</h1>${sub ? `<p>${esc(sub)}</p>` : ''}</div><div class="row right wrap">${extra}</div></div>`;
const users = async () => S.users || (S.users = await api('/api/admin/users'));
const statusSel = (id, cur) => `<select data-st="${id}" aria-label="Lead status" style="width:auto;min-height:28px;padding:2px 8px">${STATUSES.map(s => `<option ${s === cur ? 'selected' : ''}>${s}</option>`).join('')}</select>`;

/* ---------------------------------------------------------------- dashboard */
pages.dashboard = async el => {
  const days = +(sessionStorage.getItem('lp-days') || 30);
  const [s, ins, tasks] = await Promise.all([api(`/api/admin/summary?days=${days}`), api(`/api/admin/insights?days=${days}`), api('/api/admin/tasks?mine=1')]);
  const k = s.kpis, d = k.total - k.total_prev, undone = s.checklist.filter(c => !c.done);
  const fun = s.funnel, fmax = Math.max(1, fun[0].count);
  el.innerHTML = `<div class="page">${head('Dashboard', `Lead performance for the last ${days} days`,
    `<select id="rng" aria-label="Date range" style="width:auto">${[7, 30, 90].map(n => `<option value="${n}" ${n === days ? 'selected' : ''}>Last ${n} days</option>`).join('')}</select>
     ${S.user.role === 'admin' ? '<button class="btn" id="rep">Generate weekly report</button>' : ''}<button class="btn primary" id="addl">${ico('plus')}Add lead</button>`)}
  ${undone.length ? `<div class="panel" style="margin-bottom:16px"><header><h3>Finish setting up</h3><span class="muted small right">${s.checklist.length - undone.length} of ${s.checklist.length} done</span></header><div class="body">${s.checklist.map(c => `<div class="chk"><span class="tick ${c.done ? 'on' : ''}">${c.done ? '✓' : ''}</span><a href="${c.to}" style="color:var(--ink);${c.done ? 'text-decoration:line-through;color:var(--muted)' : ''}">${esc(c.label)}</a></div>`).join('')}</div></div>` : ''}
  <div class="kpis">
    <div class="kpi"><div class="l">New leads</div><div class="v num" data-to="${k.total}">0</div><div class="d ${d >= 0 ? 'up' : 'down'}">${d >= 0 ? '+' : ''}${d} vs previous ${days} days</div></div>
    <div class="kpi"><div class="l">Hot leads</div><div class="v num" data-to="${k.hot}">0</div><div class="d muted">${k.total ? Math.round(100 * k.hot / k.total) : 0}% of new leads</div></div>
    <div class="kpi"><div class="l">Conversion to won</div><div class="v num" data-to="${k.conversion}" data-dec="1" data-suf="%">0</div><div class="d muted">${fun[3].count} won of ${k.total}</div></div>
    <div class="kpi"><div class="l">Avg first response</div><div class="v num" data-to="${k.avg_response_min}" data-dec="1" data-suf=" min">0</div><div class="d muted">Lead created to first email</div></div>
    <div class="kpi"><div class="l">Workflow success</div><div class="v num" data-to="${k.workflow_success}" data-suf="%">0</div><div class="d muted">${s.chatbot.answer_rate}% of chat questions answered</div></div></div>
  <div class="grid g2" style="margin-bottom:16px">
    <div class="panel"><header><h3>Leads over time</h3></header><div class="body">${areaChart(s.series)}</div></div>
    <div class="panel"><header><h3>AI insights</h3><span class="pill ${ins.provider === 'offline' ? 'skipped' : 'ok'} right">${esc(ins.provider === 'offline' ? 'rule-based' : ins.provider)}</span></header><div class="body col" style="gap:14px">
      ${ins.insights.map((t, i) => `<div class="row" style="align-items:flex-start;gap:12px"><span class="avatar sm">${i + 1}</span><span>${esc(t)}</span></div>`).join('') || '<span class="muted">No insights yet.</span>'}</div></div></div>
  <div class="grid g3" style="margin-bottom:16px">
    <div class="panel"><header><h3>Pipeline funnel</h3></header><div class="body">${fun.map(f => `<div class="bar" style="grid-template-columns:90px 1fr 36px"><span>${esc(f.stage)}</span><div class="tr"><i style="width:${100 * f.count / fmax}%"></i></div><b class="num">${f.count}</b></div>`).join('')}</div></div>
    <div class="panel"><header><h3>Lead score distribution</h3></header><div class="body">${columns(s.score_bins, ['0-19', '20-39', '40-59', '60-79', '80+'])}</div></div>
    <div class="panel"><header><h3>Lead sources</h3></header><div class="body">${hbars(s.by_source)}</div></div></div>
  <div class="grid g3">
    <div class="panel"><header><h3>Live activity</h3></header><div class="body feed" id="feed">${s.activity.map(a => `<div class="f"><span class="dot ok" style="margin-top:7px"></span><div>${esc(a.text)}<br><span class="muted small">${ago(a.created_at)}</span></div></div>`).join('') || '<div class="empty small">Activity will appear here as leads arrive.</div>'}</div></div>
    <div class="panel"><header><h3>Open follow-ups</h3><span class="muted small right">${s.tasks.overdue ? `<b style="color:var(--bad)">${s.tasks.overdue} overdue</b>` : `${s.tasks.open} open`}</span></header><div class="body">
      ${tasks.slice(0, 6).map(t => `<div class="chk"><input type="checkbox" data-task="${t.id}" aria-label="Mark done"><div><div>${esc(t.title)}</div><div class="small ${t.due_at < new Date().toISOString().replace('T', ' ') ? 'down' : 'muted'}">${esc(t.lead_name || '')} · due ${when(t.due_at)}</div></div></div>`).join('') || '<div class="empty small"><b>All caught up</b>No open follow-up tasks.</div>'}</div></div>
    <div class="panel"><header><h3>Chatbot health</h3></header><div class="body col"><div class="row"><span>Conversations</span><b class="right num">${s.chatbot.conversations}</b></div><div class="row"><span>Questions answered</span><b class="right num">${s.chatbot.answer_rate}%</b></div>
      <div class="row"><span>Helpful / not helpful</span><b class="right num">${s.chatbot.up} / ${s.chatbot.down}</b></div><div class="row"><span>Open knowledge gaps</span><b class="right num">${s.unanswered_open}</b></div>
      <a class="btn" href="#/unanswered" style="justify-content:center">Review unanswered questions</a></div></div></div></div>`;
  $$('.v[data-to]', el).forEach(v => countUp(v, +v.dataset.to, +(v.dataset.dec || 0), v.dataset.suf || ''));
  $('#rng', el).onchange = e => { sessionStorage.setItem('lp-days', e.target.value); render(); };
  $('#addl', el).onclick = () => pages._addLead();
  const rep = $('#rep', el); if (rep) rep.onclick = guard(async () => { const r = await api('/api/admin/reports/generate', { method: 'POST', body: { days: 7 } }); openModal({ title: r.title, wide: 1, body: `<pre>${esc(r.body)}</pre>`, actions: [{ label: 'Close', run: () => true }] }); });
  $$('[data-task]', el).forEach(c => c.onchange = guard(async () => { await api(`/api/admin/tasks/${c.dataset.task}`, { method: 'PATCH', body: { done: true } }); toast('Task completed'); render(true); }));
};

/* ---------------------------------------------------------------- leads */
const LV = { q: '', status: '', label: '', source: '', owner: '', sort: 'created_at', dir: 'desc', page: 1, sel: new Set() };
const VIEWS = { all: {}, hot: { label: 'Hot' }, mine: { owner: 'me' }, fresh: { status: 'new' }, unassigned: { owner: 'none' } };
const savedViews = () => JSON.parse(localStorage.getItem('lp-views') || '{}');

pages.leads = async el => {
  const us = await users();
  el.innerHTML = `<div class="page">${head('Leads', 'Everyone who has enquired, scored and ranked by AI', `<button class="btn" id="imp">Import CSV</button><button class="btn" id="exp">Export CSV</button><button class="btn primary" id="addl">${ico('plus')}Add lead</button>`)}
  <div class="panel"><div class="toolbar">
    <input type="search" id="q" placeholder="Search name, email, phone or course" aria-label="Search leads" value="${esc(LV.q)}">
    <select id="fs" aria-label="Status"><option value="">All statuses</option>${STATUSES.map(s => `<option ${LV.status === s ? 'selected' : ''}>${s}</option>`).join('')}</select>
    <select id="fl" aria-label="Score label"><option value="">All scores</option>${['Hot', 'Warm', 'Cold'].map(s => `<option ${LV.label === s ? 'selected' : ''}>${s}</option>`).join('')}</select>
    <select id="fo" aria-label="Owner"><option value="">Any owner</option><option value="me" ${LV.owner === 'me' ? 'selected' : ''}>My leads</option><option value="none" ${LV.owner === 'none' ? 'selected' : ''}>Unassigned</option>${us.map(u => `<option value="${u.id}" ${LV.owner == u.id ? 'selected' : ''}>${esc(u.name)}</option>`).join('')}</select>
    <select id="fv" aria-label="Saved views" class="right"><option value="">Views</option><option value="all">All leads</option><option value="hot">Hot leads</option><option value="mine">My leads</option><option value="fresh">Needs first contact</option><option value="unassigned">Unassigned</option>${Object.keys(savedViews()).map(n => `<option value="s:${esc(n)}">${esc(n)}</option>`).join('')}<option value="save">Save current view...</option></select></div>
    <div id="bulk"></div><div id="lt" class="tbl-wrap"><div class="skel" style="height:300px;margin:16px"></div></div></div></div>`;
  const apply = o => { Object.assign(LV, { q: '', status: '', label: '', source: '', owner: '', page: 1 }, o); render(); };
  const load = guard(async () => {
    const qs = new URLSearchParams({ q: LV.q, status: LV.status, label: LV.label, owner: LV.owner, sort: LV.sort, dir: LV.dir, page: LV.page, per: 25 });
    const r = await api('/api/admin/leads?' + qs); const t = $('#lt', el);
    const th = (k, l) => `<th class="sort" data-sort="${k}" aria-sort="${LV.sort === k ? (LV.dir === 'asc' ? 'ascending' : 'descending') : 'none'}">${l}${LV.sort === k ? (LV.dir === 'asc' ? ' ▲' : ' ▼') : ''}</th>`;
    t.innerHTML = r.items.length ? `<table><thead><tr><th><input type="checkbox" id="all" aria-label="Select all"></th>${th('name', 'Lead')}${th('course', 'Interested in')}${th('score', 'Score')}${th('status', 'Status')}<th>Owner</th>${th('created_at', 'Created')}</tr></thead><tbody>${r.items.map(l => `<tr class="click" data-id="${l.id}">
      <td><input type="checkbox" data-sel="${l.id}" ${LV.sel.has(l.id) ? 'checked' : ''} aria-label="Select lead"></td>
      <td><b>${esc(l.name || '(no name)')}</b><div class="sub">${esc(l.email)}</div>${l.tags.filter(t => t !== 'demo').slice(0, 3).map(t => `<span class="tag">${esc(t)}</span>`).join('')}</td>
      <td>${esc(l.course || 'Not specified')}<div class="sub">${esc(l.source)}</div></td><td class="nowrap"><span class="score num">${l.score}</span> ${pill(l.label)}</td><td>${statusSel(l.id, l.status)}</td>
      <td>${l.owner_name ? `<span class="row" style="gap:6px"><span class="avatar sm">${esc(initials(l.owner_name))}</span>${esc(l.owner_name.split(' ')[0])}</span>` : '<span class="muted">Unassigned</span>'}</td><td class="muted nowrap">${ago(l.created_at)}</td></tr>`).join('')}</tbody></table>
      <div class="pager"><span>${(r.page - 1) * r.per + 1}-${Math.min(r.total, r.page * r.per)} of ${r.total}</span><button class="btn sm right" id="pv" ${r.page <= 1 ? 'disabled' : ''}>Previous</button><button class="btn sm" id="nx" ${r.page * r.per >= r.total ? 'disabled' : ''}>Next</button></div>`
      : `<div class="empty"><b>No leads match these filters</b>Clear a filter, or add a lead manually.</div>`;
    bulk();
    $$('[data-sort]', t).forEach(h => h.onclick = () => { LV.dir = LV.sort === h.dataset.sort && LV.dir === 'desc' ? 'asc' : 'desc'; LV.sort = h.dataset.sort; load(); });
    $$('tr.click', t).forEach(tr => tr.onclick = e => { if (!e.target.closest('select,input')) openLead(+tr.dataset.id); });
    $$('[data-st]', t).forEach(s => s.onchange = guard(async () => { await api(`/api/admin/leads/${s.dataset.st}`, { method: 'PATCH', body: { status: s.value } }); toast(`Status changed to ${s.value}`); }));
    $$('[data-sel]', t).forEach(c => c.onchange = () => { c.checked ? LV.sel.add(+c.dataset.sel) : LV.sel.delete(+c.dataset.sel); bulk(); });
    const all = $('#all', t); if (all) all.onchange = () => { $$('[data-sel]', t).forEach(c => { c.checked = all.checked; all.checked ? LV.sel.add(+c.dataset.sel) : LV.sel.delete(+c.dataset.sel); }); bulk(); };
    const pv = $('#pv', t), nx = $('#nx', t); if (pv) pv.onclick = () => { LV.page--; load(); }; if (nx) nx.onclick = () => { LV.page++; load(); };
  });
  const bulk = () => {
    const b = $('#bulk', el); if (!LV.sel.size) { b.innerHTML = ''; return; }
    b.innerHTML = `<div class="bulkbar"><b>${LV.sel.size} selected</b><select id="bs" aria-label="Bulk action" style="width:auto"><option value="">Choose action</option>${STATUSES.map(s => `<option value="status:${s}">Mark as ${s}</option>`).join('')}${us.map(u => `<option value="assign:${u.id}">Assign to ${esc(u.name)}</option>`).join('')}${S.user.role === 'admin' ? '<option value="delete:">Delete leads</option>' : ''}</select><button class="btn sm ghost right" id="bc">Clear</button></div>`;
    $('#bc', el).onclick = () => { LV.sel.clear(); load(); };
    $('#bs', el).onchange = guard(async e => { const [a, v] = e.target.value.split(':'); if (!a) return; const ids = [...LV.sel];
      const go = async () => { await api('/api/admin/leads/bulk', { method: 'POST', body: { ids, action: a, value: v } }); LV.sel.clear(); toast(`${ids.length} leads updated`); load(); };
      a === 'delete' ? confirmBox('Delete leads', `Permanently delete ${ids.length} leads and their history?`, 'Delete', go) : go(); });
  };
  let t; $('#q', el).oninput = e => { clearTimeout(t); t = setTimeout(() => { LV.q = e.target.value; LV.page = 1; load(); }, 250); };
  [['fs', 'status'], ['fl', 'label'], ['fo', 'owner']].forEach(([id, k]) => $('#' + id, el).onchange = e => { LV[k] = e.target.value; LV.page = 1; load(); });
  $('#fv', el).onchange = e => { const v = e.target.value; if (v === 'save') { const n = prompt('Name this view'); if (n) { const sv = savedViews(); sv[n] = { q: LV.q, status: LV.status, label: LV.label, owner: LV.owner }; localStorage.setItem('lp-views', JSON.stringify(sv)); toast('View saved'); render(); } } else if (v.startsWith('s:')) apply(savedViews()[v.slice(2)]); else if (v) apply(VIEWS[v]); };
  $('#addl', el).onclick = () => pages._addLead(); $('#imp', el).onclick = importModal;
  $('#exp', el).onclick = guard(() => download('/api/admin/leads.csv?' + new URLSearchParams({ q: LV.q, status: LV.status, label: LV.label, owner: LV.owner }), 'leads.csv'));
  await load();
};

pages._addLead = () => openModal({
  title: 'Add a lead', body: `<div class="col"><div class="grid g21"><label class="field"><span>Name</span><input type="text" name="name"></label><label class="field"><span>Email</span><input type="email" name="email"></label>
  <label class="field"><span>Phone</span><input type="text" name="phone"></label><label class="field"><span>Interested in</span><input type="text" name="course"></label></div><label class="field"><span>Notes</span><textarea name="message"></textarea></label><span class="small muted">The full workflow runs: validation, scoring, auto-reply, alert and logging.</span></div>`,
  actions: [{ label: 'Cancel', run: () => true }, { label: 'Add lead and run workflow', cls: 'primary', run: async m => { await api('/api/admin/leads', { method: 'POST', body: { name: val(m, 'name'), email: val(m, 'email'), phone: val(m, 'phone'), course: val(m, 'course'), message: val(m, 'message'), source: 'manual' } }); toast('Lead added. Workflow started.'); render(true); } }]
});

function parseCSV(text) {
  const rows = []; let row = [], cell = '', q = false;
  for (let i = 0; i < text.length; i++) { const c = text[i];
    if (q) { if (c === '"' && text[i + 1] === '"') { cell += '"'; i++; } else if (c === '"') q = false; else cell += c; }
    else if (c === '"') q = true; else if (c === ',') { row.push(cell); cell = ''; } else if (c === '\n' || c === '\r') { if (c === '\r' && text[i + 1] === '\n') i++; row.push(cell); rows.push(row); row = []; cell = ''; } else cell += c; }
  if (cell || row.length) { row.push(cell); rows.push(row); } return rows.filter(r => r.some(x => x.trim()));
}
function importModal() {
  let data = [];
  const m = openModal({ title: 'Import leads from CSV', wide: 1, body: `<label class="field"><span>Choose a CSV file with a header row</span><input type="file" accept=".csv,text/csv" id="cf"></label><div id="map" style="margin-top:16px"></div>`,
    actions: [{ label: 'Cancel', run: () => true }, { label: 'Import valid rows', cls: 'primary', run: async mm => {
      if (!data.length) { toast('Choose a file first', 'bad'); return false; } const map = {}; ['name', 'email', 'phone', 'course'].forEach(f => map[f] = +val(mm, 'm_' + f));
      const rows = data.slice(1).map(r => Object.fromEntries(Object.entries(map).map(([f, i]) => [f, i >= 0 ? (r[i] || '').trim() : ''])));
      const r = await api('/api/admin/leads/import', { method: 'POST', body: { rows } }); toast(`${r.imported} imported, ${r.skipped} skipped`); render(true); } }] });
  $('#cf', m).onchange = e => { const f = e.target.files[0]; if (!f) return; const rd = new FileReader(); rd.onload = () => {
    data = parseCSV(String(rd.result)); const hd = data[0] || [], auto = k => hd.findIndex(h => new RegExp(k, 'i').test(h));
    const sel = (f, rx) => `<label class="field"><span>${f}</span><select name="m_${f}"><option value="-1">Not in file</option>${hd.map((h, i) => `<option value="${i}" ${auto(rx) === i ? 'selected' : ''}>${esc(h)}</option>`).join('')}</select></label>`;
    const ei = auto('mail'), ok = data.slice(1).filter(r => /^[^@\s]+@[^@\s]+\.[a-z]{2,}$/i.test((r[ei] || '').trim())).length;
    $('#map', m).innerHTML = `<div class="grid g21">${sel('name', 'name')}${sel('email', 'mail')}${sel('phone', 'phone|mobile')}${sel('course', 'course|interest')}</div><p class="small muted">${data.length - 1} rows found. About ${ok} have a valid email.</p>
      <div class="tbl-wrap"><table><thead><tr>${hd.map(h => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${data.slice(1, 6).map(r => `<tr>${r.map(c => `<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`; }; rd.readAsText(f); };
}

/* ---- lead detail drawer ---- */
async function openLead(id) {
  const [d, us] = await Promise.all([api(`/api/admin/leads/${id}`), users()]); const l = d.lead, run = d.runs[0];
  const dr = openDrawer(`<header><span class="avatar">${esc(initials(l.name))}</span><div><h3>${esc(l.name || l.email)}</h3><div class="small muted">${esc(l.email)}${l.phone ? ' · ' + esc(l.phone) : ''}</div></div>
    <div class="right row"><span class="score num">${l.score}</span>${pill(l.label)}<button class="icon-btn" data-x aria-label="Close">${ico('x')}</button></div></header>
  <div class="sec"><div class="grid g21"><label class="field"><span>Status</span>${statusSel(l.id, l.status).replace('style="width:auto;min-height:28px;padding:2px 8px"', '')}</label>
    <label class="field"><span>Owner</span><select id="own"><option value="">Unassigned</option>${us.map(u => `<option value="${u.id}" ${u.id === l.owner_id ? 'selected' : ''}>${esc(u.name)}</option>`).join('')}</select></label></div>
    <label class="field" style="margin-top:10px"><span>Tags (comma separated)</span><input type="text" id="tags" value="${esc(l.tags.join(', '))}"></label>
    <div class="small muted" style="margin-top:8px">Interested in ${esc(l.course || 'an unspecified program')} · source ${esc(l.source)} · language ${esc(l.language)} · created ${when(l.created_at)}</div></div>
  <div class="sec"><h4>AI assessment</h4><p style="margin:0 0 6px"><b>${esc(l.summary || 'Not scored yet')}</b></p>${l.next_action ? `<p style="margin:0 0 6px"><span class="muted">Next action:</span> ${esc(l.next_action)}</p>` : ''}<p class="small muted" style="margin:0 0 12px">${esc(l.reasoning)}</p>
    ${l.message ? `<p class="small" style="margin:0 0 12px"><span class="muted">Their message:</span> ${esc(l.message)}</p>` : ''}
    <div class="row wrap"><button class="btn sm" id="rs">Re-score</button><button class="btn sm" id="rr">Run workflow again</button><button class="btn sm" id="sf">Simulate 24h later</button>${S.user.role === 'admin' ? '<button class="btn sm danger" id="del">Delete</button>' : ''}</div></div>
  ${d.duplicates.length ? `<div class="sec"><h4>Possible duplicates</h4>${d.duplicates.map(x => `<div class="row" style="padding:4px 0"><span>${esc(x.name)} <span class="muted small">${esc(x.email)}</span></span><button class="btn sm right" data-merge="${x.id}">Merge into this lead</button></div>`).join('')}</div>` : ''}
  <div class="sec"><h4>Workflow${run ? ` run #${run.id} · ${esc(run.trigger)}` : ''}</h4>${run ? timeline(run.steps, run.id) : '<span class="muted">No workflow has run for this lead.</span>'}</div>
  ${d.bookings.length ? `<div class="sec"><h4>Counselling bookings</h4>${d.bookings.map(b => `<div class="row" style="padding:3px 0">${when(b.slot_start)} ${pill(b.status)}</div>`).join('')}</div>` : ''}
  <div class="sec"><h4>Conversation (${d.messages.length})</h4>${d.messages.length ? `<div class="col" style="gap:8px">${d.messages.slice(-10).map(m => `<div class="m ${m.role === 'user' ? 'user' : m.role === 'admin' ? 'admin' : ''}" style="max-width:90%;${m.role === 'user' ? '' : ''}">${esc(m.content)}<div class="meta">${esc(m.role === 'assistant' ? 'AI · ' + (m.provider || '') : m.role)}</div></div>`).join('')}</div>` : '<span class="muted">No chat transcript. This lead came through the ' + esc(l.source) + '.</span>'}</div>
  <div class="sec"><h4>Follow-up tasks</h4>${d.tasks.map(t => `<div class="chk"><input type="checkbox" data-t="${t.id}" ${t.done ? 'checked' : ''} aria-label="Done"><span style="${t.done ? 'text-decoration:line-through' : ''}">${esc(t.title)}</span><span class="small right ${!t.done && t.due_at < new Date().toISOString().replace('T', ' ') ? 'down' : 'muted'}">${when(t.due_at)}</span></div>`).join('')}
    <div class="row" style="margin-top:8px"><input type="text" id="tt" placeholder="New task, e.g. Call about batch dates"><input type="datetime-local" id="td" style="width:200px"><button class="btn sm" id="ta">Add</button></div></div>
  <div class="sec"><h4>Notes</h4><div class="row"><input type="text" id="nt" placeholder="Add a note for your team"><button class="btn sm" id="na">Add note</button></div>
    ${d.notes.map(n => `<div style="padding:8px 0;border-bottom:1px solid var(--line)">${esc(n.text)}<div class="small muted">${esc(n.author)} · ${ago(n.created_at)}</div></div>`).join('')}</div>
  <div class="sec"><h4>Emails sent</h4>${d.emails.map(e => `<div class="row small" style="padding:3px 0"><span>${esc(e.subject)}</span><span class="right">${pill(e.status)}</span></div>`).join('') || '<span class="muted small">None yet.</span>'}</div>
  ${d.audit.length ? `<div class="sec"><h4>Activity</h4>${d.audit.map(a => `<div class="small" style="padding:2px 0">${esc(a.user_name)}: ${esc(a.detail)} <span class="muted">${ago(a.created_at)}</span></div>`).join('')}</div>` : ''}`);
  const reload = () => { openLead(id); render(true); }, P = (path, body, msg) => guard(async () => { await api(path, { method: 'POST', body: body || {} }); msg && toast(msg); reload(); });
  $('[data-x]', dr).onclick = closeOverlays;
  $('[data-st]', dr).onchange = guard(async e => { await api(`/api/admin/leads/${id}`, { method: 'PATCH', body: { status: e.target.value } }); toast('Status updated'); render(true); });
  $('#own', dr).onchange = guard(async e => { await api(`/api/admin/leads/${id}`, { method: 'PATCH', body: { owner_id: e.target.value ? +e.target.value : null } }); toast('Owner updated'); render(true); });
  $('#tags', dr).onchange = guard(async e => { await api(`/api/admin/leads/${id}`, { method: 'PATCH', body: { tags: e.target.value.split(',').map(t => t.trim()).filter(Boolean) } }); toast('Tags saved'); });
  $('#rs', dr).onclick = guard(async () => { const r = await api(`/api/admin/leads/${id}/rescore`, { method: 'POST' }); toast(`Scored ${r.score} (${r.label}) via ${r.provider}`); reload(); });
  $('#rr', dr).onclick = P(`/api/admin/leads/${id}/rerun`, null, 'Workflow started'); $('#sf', dr).onclick = P(`/api/admin/leads/${id}/simulate-followup`, null, 'Follow-up nudge sent (check the Outbox)');
  const del = $('#del', dr); if (del) del.onclick = () => { closeOverlays(); deferred('Lead deleted', () => api(`/api/admin/leads/${id}`, { method: 'DELETE' }).then(() => render(true)), () => render(true)); };
  $$('[data-merge]', dr).forEach(b => b.onclick = () => confirmBox('Merge leads', 'Move notes, tasks and chats from the other lead into this one, then remove it?', 'Merge', guard(async () => { await api(`/api/admin/leads/${b.dataset.merge}/merge`, { method: 'POST', body: { into: id } }); toast('Leads merged'); reload(); })));
  $$('[data-t]', dr).forEach(c => c.onchange = guard(async () => { await api(`/api/admin/tasks/${c.dataset.t}`, { method: 'PATCH', body: { done: c.checked } }); reload(); }));
  $('#ta', dr).onclick = P(`/api/admin/leads/${id}/tasks`, null) && guard(async () => { await api(`/api/admin/leads/${id}/tasks`, { method: 'POST', body: { title: $('#tt', dr).value, due_at: $('#td', dr).value } }); toast('Task added'); reload(); });
  $('#na', dr).onclick = guard(async () => { await api(`/api/admin/leads/${id}/notes`, { method: 'POST', body: { text: $('#nt', dr).value } }); toast('Note added'); reload(); });
}
pages._openLead = guard(openLead);

/* ---------------------------------------------------------------- pipeline */
pages.pipeline = async el => {
  const mine = sessionStorage.getItem('lp-mine') === '1';
  const r = await api(`/api/admin/leads?per=200&sort=score&dir=desc${mine ? '&owner=me' : ''}`);
  el.innerHTML = `<div class="page">${head('Pipeline', 'Drag a lead card to a new stage. Changes save instantly.', `<label class="row small"><input type="checkbox" class="switch" id="mine" ${mine ? 'checked' : ''}>My leads only</label>`)}
  <div class="board">${STATUSES.map(s => { const ls = r.items.filter(l => l.status === s); return `<section class="colm" data-col="${s}" aria-label="${s}"><h3>${pill(s)}<span class="muted num">${ls.length}</span></h3><div class="cards">${ls.map(l => `<article class="card" draggable="true" data-id="${l.id}" tabindex="0">
    <div class="row"><b style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(l.name || l.email)}</b><span class="score num right">${l.score}</span></div><div class="small muted" style="margin:3px 0 7px">${esc(l.course || 'No course yet')}</div>
    <div class="row">${pill(l.label)}${l.owner_name ? `<span class="avatar sm right" title="${esc(l.owner_name)}">${esc(initials(l.owner_name))}</span>` : ''}</div></article>`).join('') || '<div class="small muted" style="padding:10px">Nothing here yet</div>'}</div></section>`; }).join('')}</div></div>`;
  $('#mine', el).onchange = e => { sessionStorage.setItem('lp-mine', e.target.checked ? '1' : '0'); render(); };
  let dragId = null;
  $$('.card', el).forEach(c => { c.ondragstart = e => { dragId = +c.dataset.id; c.classList.add('drag'); e.dataTransfer.setData('text/plain', dragId); }; c.ondragend = () => c.classList.remove('drag'); c.onclick = () => openLead(+c.dataset.id); c.onkeydown = e => e.key === 'Enter' && openLead(+c.dataset.id); });
  $$('.colm', el).forEach(col => { col.ondragover = e => { e.preventDefault(); col.classList.add('over'); }; col.ondragleave = () => col.classList.remove('over');
    col.ondrop = guard(async e => { e.preventDefault(); col.classList.remove('over'); if (!dragId) return; await api(`/api/admin/leads/${dragId}`, { method: 'PATCH', body: { status: col.dataset.col } }); toast(`Moved to ${col.dataset.col}`); render(true); }); });
};

/* ---------------------------------------------------------------- conversations */
pages.conversations = async el => {
  const list = await api('/api/admin/conversations'); let cur = +(sessionStorage.getItem('lp-conv') || 0);
  el.innerHTML = `<div class="page">${head('Conversations', 'Live chats from the website widget. Take over from the bot at any time.')}<div class="panel chat"><div class="list">${list.map(c => `<div class="li ${c.id === cur ? 'on' : ''}" data-c="${c.id}"><div class="row"><b>${esc(c.lead_name || 'Anonymous visitor')}</b>${c.unread ? `<span class="cnt pill Hot right">${c.unread}</span>` : `<span class="small muted right">${ago(c.updated_at)}</span>`}</div>
    <div class="small muted" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(c.last_message || '')}</div><div class="row" style="margin-top:4px">${pill(c.mode === 'human' ? 'Human' : 'Bot', c.mode === 'human' ? 'new' : 'cold')}<span class="small muted">${c.n} messages · ${esc(c.language)}</span></div></div>`).join('') || '<div class="empty"><b>No conversations yet</b>Open the public site and try the chat widget.</div>'}</div>
    <div class="thread" id="th"><div class="empty"><b>Select a conversation</b>Pick a chat from the list to read it.</div></div></div></div>`;
  const open = async (id, keep) => {
    cur = id; sessionStorage.setItem('lp-conv', id); $$('.li', el).forEach(x => x.classList.toggle('on', +x.dataset.c === id));
    const d = await api(`/api/admin/conversations/${id}`), c = d.conversation, th = $('#th', el), human = c.mode === 'human';
    const typed = keep ? ($('#rt', el) || {}).value : '';
    th.innerHTML = `<div class="row" style="padding:12px 16px;border-bottom:1px solid var(--line)"><div><b>${esc(c.lead_name || 'Anonymous visitor')}</b><div class="small muted">${esc(c.lead_email || 'Contact not captured yet')}</div></div><div class="row right">${c.lead_id ? `<button class="btn sm" id="vl">View lead</button>` : ''}${human ? '<button class="btn sm" id="hb">Hand back to bot</button>' : '<button class="btn sm primary" id="to">Take over chat</button>'}</div></div>
      <div class="msgs" id="ms">${d.messages.map(m => `<div class="m ${m.role === 'user' ? 'user' : m.role === 'admin' ? 'admin' : ''}">${esc(m.content)}<div class="meta">${m.role === 'assistant' ? 'AI · ' + esc(m.provider) + (m.latency_ms ? ' · ' + m.latency_ms + ' ms' : '') + (m.feedback ? (m.feedback > 0 ? ' · helpful' : ' · not helpful') : '') : esc(m.role === 'admin' ? 'Team' : 'Visitor')} · ${when(m.created_at)}</div></div>`).join('')}</div>
      <div class="row" style="padding:12px 16px;border-top:1px solid var(--line)">${human ? `<input type="text" id="rt" placeholder="Reply as ${esc(S.user.name)}" aria-label="Reply" value="${esc(typed)}"><button class="btn primary" id="rb">Send</button>` : '<span class="small muted">The AI assistant is replying. Take over to answer personally.</span>'}</div>`;
    const ms = $('#ms', el); ms.scrollTop = ms.scrollHeight;
    const vl = $('#vl', el); if (vl) vl.onclick = () => openLead(c.lead_id);
    const to = $('#to', el); if (to) to.onclick = guard(async () => { await api(`/api/admin/conversations/${id}/takeover`, { method: 'POST' }); toast('You are now chatting with the visitor'); open(id); });
    const hb = $('#hb', el); if (hb) hb.onclick = guard(async () => { await api(`/api/admin/conversations/${id}/handback`, { method: 'POST' }); toast('Handed back to the AI'); open(id); });
    const send = guard(async () => { const t = $('#rt', el).value.trim(); if (!t) return; await api(`/api/admin/conversations/${id}/reply`, { method: 'POST', body: { text: t } }); open(id); setTimeout(() => $('#rt', el) && $('#rt', el).focus(), 50); });
    const rb = $('#rb', el); if (rb) { rb.onclick = send; $('#rt', el).onkeydown = e => e.key === 'Enter' && send(); }
  };
  $$('.li', el).forEach(x => x.onclick = () => open(+x.dataset.c));
  if (cur && list.find(c => c.id === cur)) await open(cur);
  clearInterval(S.poll); S.poll = setInterval(() => { if (S.route !== 'conversations') return clearInterval(S.poll); if (cur && !$('.drawer,.modal')) { const live = $('#th'); if (live && document.activeElement.id !== 'rt') open(cur, true).catch(() => { }); } }, 4000);
};

/* ---------------------------------------------------------------- bookings (week view) */
pages.bookings = async el => {
  const off = +(sessionStorage.getItem('lp-week') || 0), now = new Date(), mon = new Date(now.getFullYear(), now.getMonth(), now.getDate() - ((now.getDay() + 6) % 7) + off * 7);
  const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  const [bk, st] = await Promise.all([api(`/api/admin/bookings?start=${iso(mon)}&days=7`), api('/api/admin/settings')]);
  const av = st.availability, hours = Array.from({ length: av.end - av.start }, (_, i) => av.start + i), days = Array.from({ length: 7 }, (_, i) => new Date(mon.getFullYear(), mon.getMonth(), mon.getDate() + i));
  el.innerHTML = `<div class="page">${head('Bookings', 'Free counselling sessions booked through the website and chat', `<button class="btn" id="pw">Previous week</button><button class="btn" id="tw">This week</button><button class="btn" id="nw">Next week</button>`)}
  <div class="panel tbl-wrap"><div class="week"><div class="h"></div>${days.map(d => `<div class="h ${iso(d) === iso(now) ? 'up' : ''}">${d.toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' })}</div>`).join('')}
  ${hours.map(h => `<div class="t">${h > 12 ? h - 12 : h}${h >= 12 ? ' pm' : ' am'}</div>` + days.map(d => `<div>${bk.filter(b => b.slot_start.startsWith(iso(d)) && +b.slot_start.slice(11, 13) === h && b.status === 'confirmed').map(b => `<div class="bk" data-l="${b.lead_id}" title="${esc(b.name)}">${b.slot_start.slice(11, 16)} ${esc(b.name)}</div>`).join('')}</div>`).join('')).join('')}</div></div>
  <p class="small muted">${bk.filter(b => b.status === 'confirmed').length} confirmed sessions this week. Change working hours in Settings.</p></div>`;
  const wk = n => () => { sessionStorage.setItem('lp-week', n === 0 ? 0 : off + n); render(); };
  $('#pw', el).onclick = wk(-1); $('#nw', el).onclick = wk(1); $('#tw', el).onclick = wk(0);
  $$('.bk', el).forEach(b => b.onclick = () => b.dataset.l && openLead(+b.dataset.l));
};

/* ---------------------------------------------------------------- workflows & outbox */
pages.workflows = async el => {
  const f = sessionStorage.getItem('lp-wf') || '', runs = (await api('/api/admin/workflows?limit=40')).filter(r => !f || r.status === f);
  el.innerHTML = `<div class="page">${head('Workflow runs', 'Every automation run, step by step, with timing. Retry any step that failed.', `<select id="wf" aria-label="Filter runs" style="width:auto"><option value="">All runs</option>${['ok', 'partial', 'failed'].map(s => `<option ${f === s ? 'selected' : ''}>${s}</option>`).join('')}</select>`)}
  ${runs.map((r, i) => `<details class="panel" style="margin-bottom:10px" ${i < 2 ? 'open' : ''}><summary class="row" style="padding:14px 16px;cursor:pointer;list-style:none"><b>Run #${r.id}</b><span>${esc(r.lead_name || 'Lead #' + r.lead_id)}</span>${r.label ? pill(r.label) : ''}<span class="muted small">${esc(r.trigger)}</span><span class="right row">${pill(r.status)}<span class="small muted">${ago(r.created_at)}</span></span></summary><div class="body" style="padding-top:0">${timeline(r.steps, r.id)}</div></details>`).join('') || '<div class="panel"><div class="empty"><b>No runs match</b>Submit a lead from the public site to trigger a workflow.</div></div>'}</div>`;
  $('#wf', el).onchange = e => { sessionStorage.setItem('lp-wf', e.target.value); render(); };
};
pages.outbox = async el => {
  const rows = await api('/api/admin/outbox');
  el.innerHTML = `<div class="page">${head('Outbox', 'Every email the system sends. Without SMTP or Resend credentials, messages are saved as simulated so you can still review them.')}
  <div class="panel tbl-wrap">${rows.length ? `<table><thead><tr><th>To</th><th>Subject</th><th>Lead</th><th>Status</th><th>When</th></tr></thead><tbody>${rows.map(o => `<tr class="click" data-o="${o.id}"><td>${esc(o.to_email)}</td><td>${esc(o.subject)}</td><td>${esc(o.lead_name || '')}</td><td>${pill(o.status)}${o.error ? `<div class="small down">${esc(o.error)}</div>` : ''}</td><td class="muted nowrap">${ago(o.created_at)}</td></tr>`).join('')}</tbody></table>` : '<div class="empty"><b>No emails yet</b>Emails appear here after a lead is captured.</div>'}</div></div>`;
  $$('[data-o]', el).forEach(tr => tr.onclick = () => { const o = rows.find(x => x.id === +tr.dataset.o); openModal({ title: o.subject, body: `<div class="small muted" style="margin-bottom:10px">To ${esc(o.to_email)} · ${esc(o.status)}</div><pre>${esc(o.body)}</pre>`, actions: [{ label: 'Close', run: () => true }] }); });
};
