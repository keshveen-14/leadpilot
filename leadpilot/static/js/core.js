/* LeadPilot admin core: helpers, overlays, charts, shell, router. Every dynamic value is passed through esc(). */
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const S = { token: localStorage.getItem('lp-token') || '', user: null, route: 'dashboard', notes: [], unread: 0, counts: {}, pages: {} };
const pages = S.pages;

const ICONS = {
  home: 'M3 11l9-8 9 8v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z', users: 'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8M22 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8',
  kanban: 'M4 4h5v16H4zM10 4h5v10h-5zM16 4h4v13h-4z', chat: 'M21 12a8 8 0 0 1-11.6 7.1L3 21l1.9-5.4A8 8 0 1 1 21 12z', calendar: 'M4 6h16v14H4zM4 10h16M8 3v4M16 3v4',
  flow: 'M5 5h5v5H5zM14 14h5v5h-5zM10 7.5h4a2 2 0 0 1 2 2V14', bolt: 'M13 2L4 14h7l-1 8 9-12h-7z', mail: 'M3 6h18v12H3zM3 7l9 6 9-6', send: 'M22 2L11 13M22 2l-7 20-4-9-9-4z',
  book: 'M4 4h7a3 3 0 0 1 3 3v13a2 2 0 0 0-2-2H4zM20 4h-6M20 4v14h-6', help: 'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1 1-1 1.7M12 17h.01',
  sliders: 'M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0M14 4v4M8 10v4M16 16v4', chart: 'M4 20V10M10 20V4M16 20v-8M22 20H2', file: 'M6 2h9l5 5v15H6zM14 2v6h6M9 13h6M9 17h6',
  pulse: 'M3 12h4l3-8 4 16 3-8h4', shield: 'M12 2l8 3v6c0 5-3.5 9-8 11-4.5-2-8-6-8-11V5z', plug: 'M9 2v5M15 2v5M6 7h12v4a6 6 0 0 1-12 0zM12 17v5', list: 'M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01',
  gear: 'M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z',
  search: 'M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16M21 21l-4.3-4.3', bell: 'M18 8a6 6 0 1 0-12 0c0 7-3 9-3 9h18s-3-2-3-9M13.7 21a2 2 0 0 1-3.4 0', sun: 'M12 17a5 5 0 1 0 0-10 5 5 0 0 0 0 10M12 1v2M12 21v2M4.2 4.2l1.4 1.4M18.4 18.4l1.4 1.4M1 12h2M21 12h2M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4',
  moon: 'M21 12.8A9 9 0 1 1 11.2 3 7 7 0 0 0 21 12.8z', menu: 'M3 6h18M3 12h18M3 18h18', plus: 'M12 5v14M5 12h14', x: 'M18 6L6 18M6 6l12 12', down: 'M6 9l6 6 6-6', panel: 'M3 4h18v16H3zM9 4v16',
};
const ico = n => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="${ICONS[n] || ''}"/></svg>`;
const MARK = `<svg class="mark" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="var(--accent)"/><path d="M21 11.5a7 7 0 1 0 0 9" stroke="var(--accent-ink)" stroke-width="3" fill="none" stroke-linecap="round"/><circle cx="22" cy="16" r="2.4" fill="var(--accent-ink)"/></svg>`;

const initials = n => (n || '?').split(/\s+/).map(w => w[0]).slice(0, 2).join('').toUpperCase();
const fmtN = n => new Intl.NumberFormat('en-IN').format(n);
const parseDT = s => new Date(String(s).replace(' ', 'T'));
function ago(s) {
  if (!s) return '';
  const d = (Date.now() - parseDT(s)) / 1000;
  if (d < 90) return 'just now'; if (d < 3600) return Math.round(d / 60) + ' min ago'; if (d < 86400) return Math.round(d / 3600) + ' h ago';
  if (d < 86400 * 14) return Math.round(d / 86400) + ' d ago'; return parseDT(s).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' });
}
const when = s => s ? parseDT(s).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : '';
const pill = (txt, cls) => `<span class="pill ${esc(cls || txt)}">${esc(txt)}</span>`;
const LABEL_STEP = { validate: 'Validate and de-duplicate', score: 'AI lead scoring', auto_reply: 'Personalised auto-reply', alert: 'Team alert', log: 'Data logging', followup: '24h follow-up', rules: 'Automation rules', followup_email: 'Follow-up email' };

async function api(path, opts = {}) {
  const o = { method: opts.method || 'GET', headers: { Authorization: 'Bearer ' + S.token } };
  if (opts.body !== undefined) { o.body = JSON.stringify(opts.body); o.headers['Content-Type'] = 'application/json'; }
  const r = await fetch(path, o);
  if (r.status === 401 && !path.includes('/auth/login')) { logout(); throw new Error('Session expired'); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || 'Request failed');
  return data;
}
async function download(path, name) {
  const r = await fetch(path, { headers: { Authorization: 'Bearer ' + S.token } });
  const a = document.createElement('a'); a.href = URL.createObjectURL(await r.blob()); a.download = name; a.click();
}
const guard = fn => async (...a) => { try { return await fn(...a); } catch (e) { toast(e.message, 'bad'); } };

/* ---------- overlays ---------- */
function toast(msg, kind = '', undo) {
  const t = document.createElement('div'); t.className = 'toast ' + kind; t.innerHTML = `<span>${esc(msg)}</span>${undo ? '<button>Undo</button>' : ''}`;
  $('#toasts').append(t); let done = false;
  const end = () => { if (!done) { done = true; t.remove(); } };
  if (undo) $('button', t).onclick = () => { undo(); end(); };
  setTimeout(end, undo ? 6000 : 3800);
}
function deferred(msg, commit, rollback) {
  let undone = false; toast(msg, '', () => { undone = true; rollback && rollback(); });
  setTimeout(() => { if (!undone) guard(commit)(); }, 6200);
}
let overlay = null;
function closeOverlays() { $$('.scrim,.drawer,.modal,.palette').forEach(e => e.remove()); overlay = null; if (S.lastFocus) S.lastFocus.focus?.(); }
function trap(el) {
  el.addEventListener('keydown', e => {
    if (e.key === 'Escape') return closeOverlays();
    if (e.key !== 'Tab') return;
    const f = $$('button,input,select,textarea,a[href],[tabindex]:not([tabindex="-1"])', el).filter(x => !x.disabled && x.offsetParent);
    if (!f.length) return; const a = f[0], b = f[f.length - 1];
    if (e.shiftKey && document.activeElement === a) { e.preventDefault(); b.focus(); } else if (!e.shiftKey && document.activeElement === b) { e.preventDefault(); a.focus(); }
  });
}
function openDrawer(html) {
  S.lastFocus = document.activeElement; closeOverlays(); S.lastFocus = S.lastFocus;
  const s = document.createElement('div'); s.className = 'scrim'; s.onclick = closeOverlays;
  const d = document.createElement('aside'); d.className = 'drawer'; d.setAttribute('role', 'dialog'); d.setAttribute('aria-modal', 'true'); d.innerHTML = html;
  document.body.append(s, d); trap(d); const f = $('button,input,select', d); f && f.focus(); return d;
}
function openModal({ title, body, actions = [], wide }) {
  S.lastFocus = document.activeElement; closeOverlays();
  const s = document.createElement('div'); s.className = 'scrim'; s.onclick = closeOverlays;
  const m = document.createElement('div'); m.className = 'modal'; m.setAttribute('role', 'dialog'); m.setAttribute('aria-modal', 'true'); if (wide) m.style.width = 'min(820px,94vw)';
  m.innerHTML = `<header><h3>${esc(title)}</h3><button class="icon-btn right" data-x aria-label="Close">${ico('x')}</button></header><div class="mb">${body}</div>` +
    (actions.length ? `<footer>${actions.map((a, i) => `<button class="btn ${a.cls || ''}" data-a="${i}">${esc(a.label)}</button>`).join('')}</footer>` : '');
  document.body.append(s, m); trap(m); $('[data-x]', m).onclick = closeOverlays;
  actions.forEach((a, i) => $(`[data-a="${i}"]`, m).onclick = async ev => { ev.target.disabled = true; try { const r = await a.run(m); if (r !== false) closeOverlays(); } catch (e) { toast(e.message, 'bad'); } ev.target.disabled = false; });
  const f = $('input,select,textarea', m); f && f.focus(); return m;
}
const confirmBox = (title, text, label, run) => openModal({ title, body: `<p style="margin:0">${esc(text)}</p>`, actions: [{ label: 'Cancel', run: () => true }, { label, cls: 'danger', run }] });
const val = (el, n) => { const x = $(`[name="${n}"]`, el); return x ? (x.type === 'checkbox' ? x.checked : x.value) : ''; };

/* ---------- charts (inline SVG, theme-aware) ---------- */
function areaChart(series, h = 210) {
  const w = 700, p = { l: 34, r: 10, t: 12, b: 24 }, max = Math.max(4, ...series.map(s => s.count)), n = series.length;
  const x = i => p.l + (n === 1 ? 0 : i * (w - p.l - p.r) / (n - 1)), y = v => p.t + (h - p.t - p.b) * (1 - v / max);
  const line = series.map((s, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(s.count).toFixed(1)}`).join('');
  const grid = [0, .25, .5, .75, 1].map(f => { const v = Math.round(max * f); return `<line x1="${p.l}" x2="${w - p.r}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)"/><text x="${p.l - 6}" y="${y(v) + 4}" text-anchor="end">${v}</text>`; }).join('');
  const step = Math.ceil(n / 7), labels = series.map((s, i) => i % step === 0 ? `<text x="${x(i)}" y="${h - 6}" text-anchor="middle">${parseDT(s.date).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}</text>` : '').join('');
  const dots = series.map((s, i) => `<circle cx="${x(i)}" cy="${y(s.count)}" r="9" fill="transparent"><title>${esc(s.date)}: ${s.count} leads</title></circle>`).join('');
  return `<svg viewBox="0 0 ${w} ${h}" style="width:100%;height:auto" role="img" aria-label="Leads over time">${grid}<path d="${line}L${x(n - 1)},${y(0)}L${x(0)},${y(0)}Z" fill="var(--accent)" opacity=".12"/><path d="${line}" fill="none" stroke="var(--accent)" stroke-width="2.2" stroke-linejoin="round"/>${labels}${dots}</svg>`;
}
function columns(vals, labels, h = 150) {
  const max = Math.max(1, ...vals), w = 300, bw = w / vals.length;
  return `<svg viewBox="0 0 ${w} ${h + 22}" style="width:100%;height:auto" role="img">${vals.map((v, i) => { const bh = (h - 18) * v / max; return `<rect x="${i * bw + 10}" y="${h - bh}" width="${bw - 20}" height="${bh}" rx="3" fill="var(--accent)" opacity="${.35 + .13 * i}"><title>${labels[i]}: ${v}</title></rect><text x="${i * bw + bw / 2}" y="${h - bh - 5}" text-anchor="middle">${v}</text><text x="${i * bw + bw / 2}" y="${h + 15}" text-anchor="middle">${labels[i]}</text>`; }).join('')}</svg>`;
}
function donut(items, size = 140) {
  const tot = items.reduce((a, b) => a + b.n, 0) || 1, cols = ['var(--accent)', 'var(--hot)', 'var(--warm)', 'var(--cold)', 'var(--ok)', 'var(--line-2)'], r = 52, c = 2 * Math.PI * r; let off = 0;
  const arcs = items.map((it, i) => { const len = c * it.n / tot, s = `<circle r="${r}" cx="70" cy="70" fill="none" stroke="${cols[i % 6]}" stroke-width="18" stroke-dasharray="${len} ${c - len}" stroke-dashoffset="${-off}" transform="rotate(-90 70 70)"><title>${esc(it.name)}: ${it.n}</title></circle>`; off += len; return s; }).join('');
  return `<div class="row" style="gap:18px"><svg viewBox="0 0 140 140" width="${size}" height="${size}" role="img">${arcs}<text x="70" y="74" text-anchor="middle" style="font-size:18px;font-weight:600;fill:var(--ink)">${tot}</text></svg><div class="col" style="gap:5px">${items.map((it, i) => `<span class="small"><i class="dot" style="background:${cols[i % 6]};display:inline-block;margin-right:6px"></i>${esc(it.name)} <b class="num">${it.n}</b></span>`).join('')}</div></div>`;
}
const hbars = (items, lab = 'name', n = 'n') => { const m = Math.max(1, ...items.map(i => i[n])); return items.length ? items.map(i => `<div class="bar"><span title="${esc(i[lab])}" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(i[lab])}</span><div class="tr"><i style="width:${100 * i[n] / m}%"></i></div><b class="num">${i[n]}</b></div>`).join('') : '<div class="empty small">No data in this period</div>'; };
function countUp(el, to, dec = 0, suffix = '') {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) { el.textContent = to.toLocaleString('en-IN') + suffix; return; }
  const t0 = performance.now(), dur = 700; const tick = t => { const k = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - k, 3); el.textContent = (to * e).toFixed(dec).replace(/\B(?=(\d{3})+(?!\d))/g, ',') + suffix; if (k < 1) requestAnimationFrame(tick); }; requestAnimationFrame(tick);
}
const skeleton = () => `<div class="page"><div class="skel" style="height:34px;width:220px;margin-bottom:18px"></div><div class="skel" style="height:96px;margin-bottom:16px"></div><div class="grid g2"><div class="skel" style="height:260px"></div><div class="skel" style="height:260px"></div></div></div>`;
const timeline = (steps, retryRun) => {
  const mx = Math.max(1, ...steps.map(s => s.latency_ms));
  return `<div class="flow">${steps.map(s => `<div class="step ${esc(s.status)}"><div class="node">${s.status === 'ok' ? '✓' : s.status === 'failed' ? '!' : '–'}</div><div><div class="nm">${esc(LABEL_STEP[s.name] || s.name)}</div>
    ${s.detail ? `<div class="dt">${esc(s.detail)}</div>` : ''}${s.error ? `<div class="er">${esc(s.error)}</div>` : ''}<div class="lat"><i style="width:${Math.max(3, 100 * s.latency_ms / mx)}%"></i></div></div>
    <div class="ms">${s.latency_ms} ms${retryRun && s.status !== 'ok' && s.name !== 'followup_email' ? `<br><button class="btn sm" data-retry="${retryRun}" data-step="${esc(s.name)}" style="margin-top:4px">Retry</button>` : ''}</div></div>`).join('')}</div>`;
};
document.addEventListener('click', guard(async e => {
  const b = e.target.closest('[data-retry]'); if (!b) return;
  b.disabled = true; await api(`/api/admin/workflows/${b.dataset.retry}/retry`, { method: 'POST', body: { step: b.dataset.step } }); toast('Step re-run'); render(true);
}));

/* ---------- theme ---------- */
function setTheme(t) { document.documentElement.dataset.theme = t; localStorage.setItem('lp-theme', t); const b = $('#theme'); if (b) b.innerHTML = ico(t === 'dark' ? 'sun' : 'moon'); }
const toggleTheme = () => setTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark');

/* ---------- shell ---------- */
const NAV = [
  ['Overview', [['dashboard', 'Dashboard', 'home']]],
  ['Engage', [['leads', 'Leads', 'users'], ['pipeline', 'Pipeline', 'kanban'], ['conversations', 'Conversations', 'chat'], ['bookings', 'Bookings', 'calendar']]],
  ['Automate', [['workflows', 'Workflows', 'flow'], ['rules', 'Automation rules', 'bolt', 1], ['templates', 'Email templates', 'mail', 1], ['outbox', 'Outbox', 'send']]],
  ['Knowledge', [['knowledge', 'Knowledge base', 'book', 1], ['unanswered', 'Unanswered questions', 'help'], ['studio', 'Chatbot studio', 'sliders', 1]]],
  ['Insights', [['analytics', 'Analytics', 'chart'], ['reports', 'Reports', 'file', 1], ['observability', 'AI observability', 'pulse', 1]]],
  ['System', [['team', 'Team and roles', 'shield'], ['integrations', 'Integrations', 'plug', 1], ['audit', 'Audit log', 'list', 1], ['settings', 'Settings', 'gear', 1]]],
];
const allowed = () => NAV.flatMap(g => g[1]).filter(i => !i[3] || S.user.role === 'admin');

function shell() {
  const collapsed = localStorage.getItem('lp-collapsed') === '1';
  $('#root').innerHTML = `<div class="app ${collapsed ? 'collapsed' : ''}" id="app">
  <header class="topbar">
    <button class="icon-btn" id="burger" aria-label="Toggle navigation">${ico('panel')}</button>
    <div class="brand">${MARK}<b>Codenixia</b><span class="prod">LeadPilot</span></div>
    <button class="search-btn" id="pal" aria-label="Search or jump to">${ico('search')}<span>Search leads or jump to a page</span><kbd>Ctrl K</kbd></button>
    <div class="row right">
      <button class="icon-btn" id="bell" aria-label="Notifications">${ico('bell')}<span class="badge-dot" id="bellN" hidden></span></button>
      <button class="icon-btn" id="theme" aria-label="Switch between light and dark theme"></button>
      <button class="row btn ghost" id="um" aria-label="Account menu"><span class="avatar">${esc(initials(S.user.name))}</span><span class="small" style="text-align:left"><b>${esc(S.user.name)}</b><br><span class="muted">${esc(S.user.role)}</span></span></button>
    </div></header>
  <nav class="side" aria-label="Main">${NAV.map(([g, items]) => { const vis = items.filter(i => !i[3] || S.user.role === 'admin'); return vis.length ? `<div class="grp">${esc(g)}</div>` + vis.map(i => `<button class="nav-a" data-nav="${i[0]}" title="${esc(i[1])}">${ico(i[2])}<span class="t">${esc(i[1])}</span><span class="cnt" data-cnt="${i[0]}" hidden></span></button>`).join('') : ''; }).join('')}
    <div class="side-foot"><span class="dot" id="hdot"></span><span class="t" id="htxt">Checking AI providers</span></div></nav>
  <main id="view"></main></div>`;
  setTheme(document.documentElement.dataset.theme);
  $('#theme').onclick = toggleTheme;
  $('#burger').onclick = () => { if (innerWidth <= 860) $('#app').classList.toggle('open'); else { const c = $('#app').classList.toggle('collapsed'); localStorage.setItem('lp-collapsed', c ? '1' : '0'); } };
  $('#pal').onclick = palette;
  $('#um').onclick = e => { e.stopPropagation(); menu(`<div class="mi"><b>${esc(S.user.name)}</b><br><span class="muted small">${esc(S.user.email)}</span></div><div class="mi btnlike" id="so">Sign out</div>`); $('#so').onclick = logout; };
  $('#bell').onclick = e => { e.stopPropagation(); S.unread = 0; updateBell(); menu(S.notes.length ? S.notes.map(n => `<div class="mi">${esc(n.text)}<br><span class="muted small">${ago(n.at)}</span></div>`).join('') : '<div class="mi muted">No new activity yet. Events appear here as they happen.</div>'); };
  $$('[data-nav]').forEach(b => b.onclick = () => { location.hash = '#/' + b.dataset.nav; $('#app').classList.remove('open'); });
  providerHealth(); refreshCounts();
}
function menu(html) { $$('.menu').forEach(m => m.remove()); const m = document.createElement('div'); m.className = 'menu'; m.innerHTML = html; document.body.append(m); setTimeout(() => document.addEventListener('click', () => m.remove(), { once: true }), 0); }
function updateBell() { const b = $('#bellN'); if (!b) return; b.hidden = !S.unread; b.textContent = S.unread > 9 ? '9+' : S.unread; }
async function providerHealth() {
  try { const h = await (await fetch('/api/health')).json(); const on = h.ai.length; $('#hdot').className = 'dot ' + (on ? 'ok' : 'warm'); $('#htxt').textContent = on ? `AI: ${h.ai.join(' + ')}` : 'AI: offline fallback mode'; } catch { }
}
async function refreshCounts() {
  try {
    const [u, c] = await Promise.all([api('/api/admin/unanswered'), api('/api/admin/conversations')]);
    S.counts = { unanswered: u.length, conversations: c.reduce((a, x) => a + (x.unread || 0), 0) };
    $$('[data-cnt]').forEach(el => { const n = S.counts[el.dataset.cnt]; el.hidden = !n; el.textContent = n || ''; });
  } catch { }
}

/* ---------- router ---------- */
let renderToken = 0;
async function render(soft) {
  const name = (location.hash.replace('#/', '') || 'dashboard').split('?')[0];
  const ok = allowed().find(i => i[0] === name) ? name : 'dashboard'; S.route = ok;
  $$('[data-nav]').forEach(b => b.classList.toggle('on', b.dataset.nav === ok));
  const v = $('#view'), my = ++renderToken; if (!soft) { v.innerHTML = skeleton(); v.scrollTop = 0; }
  try { const html = document.createElement('div'); await pages[ok](html); if (my === renderToken) { v.replaceChildren(html); } }
  catch (e) { if (my === renderToken) v.innerHTML = `<div class="page"><div class="panel"><div class="empty"><b>This page could not load</b>${esc(e.message)}<br><br><button class="btn" onclick="render()">Try again</button></div></div></div>`; }
}
window.addEventListener('hashchange', () => render());

/* ---------- command palette ---------- */
function palette() {
  S.lastFocus = document.activeElement; closeOverlays();
  const s = document.createElement('div'); s.className = 'scrim'; s.onclick = closeOverlays;
  const p = document.createElement('div'); p.className = 'palette'; p.setAttribute('role', 'dialog'); p.setAttribute('aria-label', 'Command palette');
  p.innerHTML = '<input type="text" placeholder="Type a page, action or lead name" aria-label="Search"><div id="pl" style="max-height:52vh;overflow:auto;padding-bottom:8px"></div>';
  document.body.append(s, p); trap(p);
  const inp = $('input', p), list = $('#pl', p); let items = [], sel = 0, leadHits = [];
  const actions = [['Add a lead', () => pages._addLead && pages._addLead()], ['Switch theme', toggleTheme], ['Open public site', () => window.open('/', '_blank')], ['Sign out', logout]];
  const draw = () => {
    const q = inp.value.toLowerCase(); items = [];
    allowed().filter(i => i[1].toLowerCase().includes(q)).forEach(i => items.push({ g: 'Go to', t: i[1], ic: i[2], run: () => location.hash = '#/' + i[0] }));
    actions.filter(a => a[0].toLowerCase().includes(q)).forEach(a => items.push({ g: 'Actions', t: a[0], ic: 'bolt', run: a[1] }));
    leadHits.forEach(l => items.push({ g: 'Leads', t: `${l.name || l.email} · ${l.course || 'no course'}`, ic: 'users', run: () => pages._openLead && pages._openLead(l.id) }));
    sel = Math.min(sel, Math.max(0, items.length - 1)); let g = '';
    list.innerHTML = items.length ? items.map((it, i) => (it.g !== g ? `<div class="grp">${g = it.g}</div>` : '') + `<div class="it ${i === sel ? 'on' : ''}" data-i="${i}">${ico(it.ic)}<span>${esc(it.t)}</span></div>`).join('') : '<div class="empty small">Nothing matches that search</div>';
    $$('.it', list).forEach(e => e.onclick = () => run(+e.dataset.i));
  };
  const run = i => { const it = items[i]; closeOverlays(); it && setTimeout(it.run, 0); };
  let t; inp.oninput = () => { sel = 0; draw(); clearTimeout(t); t = setTimeout(async () => { const q = inp.value.trim(); if (q.length < 2) { leadHits = []; return draw(); } try { leadHits = await api('/api/admin/search?q=' + encodeURIComponent(q)); draw(); } catch { } }, 220); };
  inp.onkeydown = e => { if (e.key === 'ArrowDown') { sel = Math.min(items.length - 1, sel + 1); draw(); e.preventDefault(); } else if (e.key === 'ArrowUp') { sel = Math.max(0, sel - 1); draw(); e.preventDefault(); } else if (e.key === 'Enter') run(sel); };
  draw(); inp.focus();
}
let gKey = 0;
document.addEventListener('keydown', e => {
  if (!S.user) return; const typing = /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName);
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); palette(); }
  else if (!typing && e.key === 'g') gKey = Date.now();
  else if (!typing && Date.now() - gKey < 900) { const m = { d: 'dashboard', l: 'leads', p: 'pipeline', c: 'conversations', b: 'bookings', w: 'workflows' }[e.key]; if (m) location.hash = '#/' + m; gKey = 0; }
});

/* ---------- live events ---------- */
let es, softTimer;
function connectEvents() {
  if (es) es.close(); es = new EventSource('/api/events?token=' + encodeURIComponent(S.token));
  es.onmessage = m => {
    const ev = JSON.parse(m.data); S.notes.unshift(ev); S.notes = S.notes.slice(0, 20); S.unread++; updateBell();
    if (['lead.created', 'booking.created', 'chat.message'].includes(ev.type)) toast(ev.text);
    if (S.onEvent) S.onEvent(ev);
    clearTimeout(softTimer); softTimer = setTimeout(() => { refreshCounts(); const typing = /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName); if (!$('.drawer,.modal,.palette') && !typing && ['dashboard', 'leads', 'pipeline', 'workflows', 'unanswered', 'bookings', 'outbox'].includes(S.route)) render(true); }, 1500);
  };
}

/* ---------- login / boot ---------- */
function logout() { localStorage.removeItem('lp-token'); S.token = ''; S.user = null; es && es.close(); loginView(); }
function loginView() {
  closeOverlays();
  $('#root').innerHTML = `<div class="login"><form class="box" id="lf"><div class="row" style="margin-bottom:6px">${MARK}<b style="font-size:20px;letter-spacing:-.02em">Codenixia</b><span class="muted" style="padding-left:10px;border-left:1px solid var(--line-2)">LeadPilot</span></div>
  <p class="muted" style="margin:0 0 18px">Sign in to manage leads, conversations and automations.</p>
  <div class="col"><label class="field"><span>Email</span><input type="email" name="email" value="admin@codenixia.com" autocomplete="username" required></label>
  <label class="field"><span>Password</span><input type="password" name="password" autocomplete="current-password" required></label>
  <div id="le" class="small" style="color:var(--bad);min-height:18px"></div><button class="btn primary" style="justify-content:center;height:38px">Sign in</button></div>
  <div class="small muted" style="margin-top:16px;line-height:1.7">Demo accounts<br>Admin: admin@codenixia.com / Admin@123<br>Counsellor: counsellor@codenixia.com / Counsel@123</div>
  <div class="row" style="margin-top:14px"><button type="button" class="btn sm ghost" id="lt">Switch theme</button><a class="small right" href="/">View public site</a></div></form></div>`;
  $('#lt').onclick = toggleTheme;
  $('#lf').onsubmit = async e => {
    e.preventDefault(); const f = e.target; $('#le').textContent = '';
    try { const r = await api('/api/auth/login', { method: 'POST', body: { email: f.email.value, password: f.password.value } }); S.token = r.token; localStorage.setItem('lp-token', r.token); S.user = r.user; start(); }
    catch (er) { $('#le').textContent = er.message; }
  };
}
function start() { shell(); connectEvents(); if (!location.hash) location.hash = '#/dashboard'; render(); }
async function boot() {
  if (!S.token) return loginView();
  try { S.user = await api('/api/auth/me'); start(); } catch { loginView(); }
}
