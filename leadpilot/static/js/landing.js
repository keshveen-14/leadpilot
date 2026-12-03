/* Codenixia public site: programs, course finder, booking, enquiry form. All dynamic text goes through esc(). */
const $ = (s, e = document) => e.querySelector(s), $$ = (s, e = document) => [...e.querySelectorAll(s)];
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const inr = n => n ? '₹' + new Intl.NumberFormat('en-IN').format(n) : 'Selection based';
const SUN = '<svg class="i" viewBox="0 0 24 24"><path d="M12 17a5 5 0 1 0 0-10 5 5 0 0 0 0 10M12 1v2M12 21v2M4.2 4.2l1.4 1.4M18.4 18.4l1.4 1.4M1 12h2M21 12h2M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4"/></svg>';
const MOON = '<svg class="i" viewBox="0 0 24 24"><path d="M21 12.8A9 9 0 1 1 11.2 3 7 7 0 0 0 21 12.8z"/></svg>';
const themeBtn = $('#theme');
const paint = () => themeBtn.innerHTML = document.documentElement.dataset.theme === 'dark' ? SUN : MOON; paint();
themeBtn.onclick = () => { const t = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'; document.documentElement.dataset.theme = t; localStorage.setItem('lp-theme', t); paint(); };
const post = async (url, body) => { const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }); const d = await r.json().catch(() => ({})); if (!r.ok) throw new Error(d.error || 'Something went wrong. Please try again.'); return d; };
const openChat = q => { const go = () => window.LeadPilot ? window.LeadPilot.open(q) : setTimeout(go, 150); go(); };

/* hero assistant entry */
$('#askf').onsubmit = e => { e.preventDefault(); const q = $('#askq').value.trim(); openChat(q || undefined); $('#askq').value = ''; };
fetch('/api/public/config').then(r => r.json()).then(c => { $('#askc').innerHTML = c.bot.suggestions.slice(0, 4).map(s => `<button class="chip" type="button">${esc(s)}</button>`).join(''); $$('.chip', $('#askc')).forEach(b => b.onclick = () => openChat(b.textContent)); }).catch(() => { });

/* programs */
let COURSES = [];
const prefill = title => { $('#enqc').value = title; $('#enquire').scrollIntoView(); setTimeout(() => $('#enqf [name=name]').focus({ preventScroll: true }), 400); };
fetch('/api/public/courses').then(r => r.json()).then(cs => {
  COURSES = cs; $('#f-n').textContent = cs.length;
  $('#courses').innerHTML = cs.map(c => `<article class="course"><div class="meta"><span class="tag lv">${esc(c.level)}</span><span class="tag">${c.duration_weeks} weeks</span><span class="tag">${esc(c.mode)}</span></div><h3>${esc(c.title)}</h3><p>${esc(c.description)}</p>
    <div class="fee">${inr(c.fee)}</div><div class="row"><button class="btn sm" data-ask="${esc(c.title)}">Ask about this</button><button class="btn sm primary" data-enq="${esc(c.title)}">Enquire</button></div></article>`).join('');
  $('#enqc').insertAdjacentHTML('beforeend', cs.map(c => `<option>${esc(c.title)}</option>`).join(''));
  $$('[data-ask]').forEach(b => b.onclick = () => openChat(`Tell me about ${b.dataset.ask}: fees, duration and eligibility`)); $$('[data-enq]').forEach(b => b.onclick = () => prefill(b.dataset.enq));
}).catch(() => $('#courses').innerHTML = '<p class="muted">Programs could not be loaded. Please refresh the page.</p>');

/* course finder */
const Q = [['experience', 'How would you describe your experience with coding and data?', [['beginner', 'Just starting'], ['some', 'I know the basics'], ['experienced', 'I build things already']]],
  ['goal', 'What do you want to get out of it?', [['data', 'Work with data'], ['genai', 'Build with LLMs'], ['automation', 'Automate business work'], ['vision', 'Computer vision'], ['deploy', 'Deploy AI systems'], ['prompt', 'Use AI at my job'], ['job', 'An internship or job']]],
  ['budget', 'What budget feels comfortable?', [['10000', 'Up to ₹10,000'], ['20000', 'Up to ₹20,000'], ['99999999', 'Flexible']]], ['max_weeks', 'How long can you commit?', [['6', 'Up to 6 weeks'], ['10', 'Up to 10 weeks'], ['99', 'Whatever it takes']]]];
const ans = {};
$('#wiz').innerHTML = Q.map(([k, t, o]) => `<div class="q"><h3>${esc(t)}</h3><div class="opts" data-k="${k}" role="radiogroup" aria-label="${esc(t)}">${o.map(([v, l]) => `<button type="button" class="opt" role="radio" aria-checked="false" data-v="${v}">${esc(l)}</button>`).join('')}</div></div>`).join('');
$$('.opts').forEach(g => $$('.opt', g).forEach(b => b.onclick = async () => {
  $$('.opt', g).forEach(x => { x.classList.remove('on'); x.setAttribute('aria-checked', 'false'); }); b.classList.add('on'); b.setAttribute('aria-checked', 'true'); ans[g.dataset.k] = b.dataset.v;
  if (Object.keys(ans).length < 4) return;
  try {
    const r = await post('/api/public/recommend', ans);
    $('#rec').innerHTML = r.map((c, i) => `<article class="course"><div class="meta"><span class="tag lv">${i === 0 ? 'Best match' : 'Also consider'}</span><span class="tag">${c.duration_weeks} weeks</span></div><h3>${esc(c.title)}</h3>
      <div><div class="row sm" style="justify-content:space-between"><span class="muted">Fit</span><b>${c.fit}%</b></div><div class="fit"><i style="width:${c.fit}%"></i></div></div><p>${esc(c.reason)}</p><div class="fee">${inr(c.fee)}</div><button class="btn sm primary" data-enq="${esc(c.title)}">Talk to a counsellor about this</button></article>`).join('');
    $$('#rec [data-enq]').forEach(x => x.onclick = () => prefill(x.dataset.enq)); $('#rec').scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  } catch (e) { $('#rec').innerHTML = `<p class="err">${esc(e.message)}</p>`; }
}));

/* booking */
let day = null, slot = null;
const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
async function initDays() {
  const ds = Array.from({ length: 12 }, (_, i) => { const d = new Date(); d.setDate(d.getDate() + i); return d; });
  const avail = await Promise.all(ds.map(d => fetch('/api/public/slots?date=' + iso(d)).then(r => r.json()).catch(() => [])));
  const ok = ds.map((d, i) => ({ d, slots: avail[i] })).filter(x => x.slots.some(s => s.available));
  $('#days').innerHTML = ok.length ? ok.map(x => `<button type="button" class="day" data-d="${iso(x.d)}" role="tab"><span>${x.d.toLocaleDateString('en-IN', { weekday: 'short' })}</span><b>${x.d.getDate()}</b><span>${x.d.toLocaleDateString('en-IN', { month: 'short' })}</span></button>`).join('') : '<p class="muted">No open slots in the next two weeks. Please send an enquiry instead.</p>';
  const pick = (iso_, slots) => { day = iso_; slot = null; $$('.day').forEach(b => b.classList.toggle('on', b.dataset.d === iso_)); $('#bbtn').disabled = true; $('#picked').textContent = 'Now choose a time.';
    $('#slots').innerHTML = slots.map(s => `<button type="button" class="slot" data-t="${s.time}" ${s.available ? '' : 'disabled'}>${s.time}</button>`).join('');
    $$('.slot').forEach(b => b.onclick = () => { slot = b.dataset.t; $$('.slot').forEach(x => x.classList.toggle('on', x === b)); $('#bbtn').disabled = false; $('#picked').innerHTML = `<b>${new Date(day).toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' })}</b> at <b>${slot}</b> IST`; }); };
  $$('.day').forEach(b => b.onclick = () => pick(b.dataset.d, ok.find(x => iso(x.d) === b.dataset.d).slots)); if (ok.length) $('.day').click();
}
initDays();
$('#bookf').onsubmit = async e => {
  e.preventDefault(); const f = e.target, btn = $('#bbtn'); $('#berr').textContent = ''; btn.disabled = true; btn.textContent = 'Booking...';
  try { const r = await post('/api/public/bookings', { name: f.name.value, email: f.email.value, phone: f.phone.value, slot: `${day} ${slot}` });
    $('#bookcard').innerHTML = `<div class="ok-box"><div class="tick">✓</div><h3>You're booked</h3><p class="muted">${esc(r.slot)} (IST)<br>A confirmation with a calendar invite is on its way to your inbox.</p></div>`; }
  catch (er) { $('#berr').textContent = er.message; btn.disabled = false; btn.textContent = 'Confirm booking'; if (/slot/i.test(er.message)) initDays(); }
};

/* enquiry */
$('#enqf').onsubmit = async e => {
  e.preventDefault(); const f = e.target, btn = $('#ebtn'); $('#eerr').textContent = ''; btn.disabled = true; btn.textContent = 'Sending...';
  try { await post('/api/leads', { name: f.name.value, email: f.email.value, phone: f.phone.value, course: f.course.value, message: f.message.value, website_url: f.website_url.value, utm: location.search.slice(1, 120) });
    $('#enqcard').innerHTML = `<div class="ok-box"><div class="tick">✓</div><h3>Thank you, ${esc(f.name.value.split(' ')[0])}</h3><p class="muted">We've received your enquiry and sent a confirmation to ${esc(f.email.value)}. A counsellor will reach out within one working day.</p></div>`; }
  catch (er) { $('#eerr').textContent = er.message; btn.disabled = false; btn.textContent = 'Send enquiry'; }
};

/* faq */
fetch('/api/public/faq').then(r => r.json()).then(fs => $('#faqs').innerHTML = fs.map(f => `<details class="faq"><summary>${esc(f.q)}</summary><p>${esc(f.a)}</p></details>`).join('')).catch(() => { });
