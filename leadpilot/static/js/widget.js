/* LeadPilot chat widget. Embed with <script src="https://your-host/widget.js"></script>.
   Self-contained (Shadow DOM), streams replies, supports voice input, language switching, citations and human takeover. */
(function () {
  if (window.LeadPilot) return;
  const src = document.currentScript && document.currentScript.src;
  const API = src ? new URL(src).origin : location.origin;
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  let sid = localStorage.getItem('lp-sid'); if (!sid) { sid = 's' + Math.random().toString(36).slice(2, 12) + Date.now().toString(36); localStorage.setItem('lp-sid', sid); }
  const S = { lang: 'auto', busy: false, started: false, lastAdmin: 0, cfg: null, pollTimer: null };

  const host = document.createElement('div'); host.id = 'lp-widget'; document.body.appendChild(host);
  const root = host.attachShadow({ mode: 'open' });
  root.innerHTML = `<style>
  :host{all:initial;--brand:#6d4aff;--bg:#fff;--ink:#12181f;--muted:#66727f;--line:#e1e6eb;--soft:#f3f6f8;--bubble:#eef2f4;font-family:"IBM Plex Sans",system-ui,-apple-system,"Segoe UI",sans-serif}
  :host([data-theme=dark]){--bg:#131a21;--ink:#e7ecf0;--muted:#8995a1;--line:#243039;--soft:#0d1217;--bubble:#1d2832}
  *{box-sizing:border-box}button,input,select{font:inherit;color:inherit}
  .fab{position:fixed;right:20px;bottom:20px;z-index:2147483000;height:54px;padding:0 20px 0 16px;border-radius:27px;border:0;background:linear-gradient(120deg,#22d3ee,#6d4aff 55%,#d946ef);color:#fff;display:flex;align-items:center;gap:10px;cursor:pointer;font-weight:600;box-shadow:0 10px 30px -8px rgba(0,0,0,.45);transition:transform .15s}
  .fab:hover{transform:translateY(-2px)}.fab svg{width:22px;height:22px;stroke:#fff;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
  .panel{position:fixed;right:20px;bottom:88px;z-index:2147483001;width:384px;height:min(600px,calc(100vh - 110px));background:var(--bg);color:var(--ink);border:1px solid var(--line);border-radius:16px;display:none;flex-direction:column;overflow:hidden;box-shadow:0 24px 60px -16px rgba(0,0,0,.5)}
  .panel.open{display:flex;animation:in .18s ease-out}@keyframes in{from{opacity:0;transform:translateY(10px)}}
  header{background:linear-gradient(120deg,#0891b2,#6d4aff 60%,#c026d3);color:#fff;padding:14px 16px;display:flex;align-items:center;gap:10px}header b{display:block;font-size:15px}header small{opacity:.85;font-size:12px}
  .av{width:34px;height:34px;border-radius:50%;background:rgba(255,255,255,.2);display:grid;place-items:center;font-weight:700;font-size:13px}
  header select{margin-left:auto;background:rgba(255,255,255,.18);border:0;border-radius:6px;padding:4px 6px;color:#fff;font-size:12.5px}header select option{color:#111}
  .x{background:none;border:0;color:#fff;cursor:pointer;font-size:22px;line-height:1;padding:2px 6px}
  .msgs{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:10px;background:var(--soft)}
  .m{max-width:86%;padding:9px 13px;border-radius:14px;font-size:14.5px;line-height:1.5;background:var(--bubble);word-wrap:break-word}.m p{margin:0 0 6px}.m p:last-child{margin:0}.m ul{margin:4px 0 4px 18px;padding:0}
  .m.user{align-self:flex-end;background:var(--brand);color:#fff;border-bottom-right-radius:4px}.m.bot{align-self:flex-start;border-bottom-left-radius:4px}.m.human{align-self:flex-start;background:#dff3e8;color:#12351f}.m.note{align-self:center;background:none;color:var(--muted);font-size:12.5px;text-align:center}
  .meta{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px;align-items:center}.src{font-size:11.5px;padding:2px 8px;border-radius:10px;border:1px solid var(--line);color:var(--muted);background:var(--bg)}
  .fb{margin-left:auto;display:flex;gap:4px}.fb button{border:1px solid var(--line);background:var(--bg);border-radius:6px;font-size:11.5px;padding:2px 7px;cursor:pointer;color:var(--muted)}.fb button:hover{border-color:var(--brand);color:var(--brand)}.fb button.on{background:var(--brand);color:#fff;border-color:var(--brand)}
  .act{display:inline-block;margin-top:8px;padding:8px 13px;border-radius:8px;background:var(--brand);color:#fff;text-decoration:none;font-size:13.5px;font-weight:600}
  .chips{display:flex;flex-wrap:wrap;gap:6px}.chip{border:1px solid var(--brand);color:var(--brand);background:var(--bg);border-radius:16px;padding:5px 11px;font-size:13px;cursor:pointer}.chip:hover{background:var(--brand);color:#fff}
  .typing{display:flex;gap:4px;padding:12px 14px}.typing i{width:7px;height:7px;border-radius:50%;background:var(--muted);animation:b 1s infinite}.typing i:nth-child(2){animation-delay:.15s}.typing i:nth-child(3){animation-delay:.3s}@keyframes b{0%,60%,100%{opacity:.3}30%{opacity:1;transform:translateY(-3px)}}
  form{display:flex;gap:6px;padding:10px;border-top:1px solid var(--line);background:var(--bg)}input{flex:1;min-width:0;height:42px;border-radius:21px;border:1px solid var(--line);padding:0 16px;background:var(--soft);outline:none}input:focus{border-color:var(--brand)}
  .ib{width:42px;height:42px;border-radius:50%;border:1px solid var(--line);background:var(--bg);cursor:pointer;display:grid;place-items:center;flex:none}.ib.send{background:var(--brand);border-color:var(--brand)}.ib svg{width:18px;height:18px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}.ib.send svg{stroke:#fff}.ib.rec{background:#b3261e;border-color:#b3261e;color:#fff}
  .foot{font-size:11px;color:var(--muted);text-align:center;padding:0 0 8px;background:var(--bg)}
  @media(max-width:480px){.panel{right:0;bottom:0;width:100vw;height:100vh;border-radius:0}.fab{right:14px;bottom:14px}}
  @media(prefers-reduced-motion:reduce){*{animation:none!important}}
  </style>
  <button class="fab" id="fab" aria-label="Open chat assistant"><svg viewBox="0 0 24 24"><path d="M21 12a8 8 0 0 1-11.6 7.1L3 21l1.9-5.4A8 8 0 1 1 21 12z"/></svg><span id="fl">Ask us</span></button>
  <section class="panel" id="panel" role="dialog" aria-label="Chat assistant"><header><div class="av" id="av">AI</div><div><b id="bn">Assistant</b><small>Codenixia admissions</small></div><select id="lg" aria-label="Language"></select><button class="x" id="cl" aria-label="Close chat">×</button></header>
  <div class="msgs" id="msgs" aria-live="polite"></div>
  <form id="f"><input id="in" type="text" placeholder="Type your question" aria-label="Message" autocomplete="off" maxlength="600"><button type="button" class="ib" id="mic" aria-label="Speak your question" hidden><svg viewBox="0 0 24 24"><path d="M12 15a3 3 0 0 0 3-3V6a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3zM19 11a7 7 0 0 1-14 0M12 18v3"/></svg></button><button class="ib send" aria-label="Send"><svg viewBox="0 0 24 24"><path d="M22 2L11 13M22 2l-7 20-4-9-9-4z"/></svg></button></form><div class="foot" id="ft">Powered by LeadPilot · AI answers may contain mistakes</div></section>`;
  const $ = s => root.querySelector(s);
  const theme = () => host.setAttribute('data-theme', document.documentElement.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'));
  theme(); new MutationObserver(theme).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  const msgs = $('#msgs'), input = $('#in'), scroll = () => msgs.scrollTop = msgs.scrollHeight;

  function md(t) {
    const lines = esc(t).split('\n'); let out = '', list = false;
    for (const l of lines) { const b = l.match(/^\s*([-*•])\s+(.*)/); if (b) { if (!list) { out += '<ul>'; list = true; } out += `<li>${b[2]}</li>`; } else { if (list) { out += '</ul>'; list = false; } if (l.trim()) out += `<p>${l}</p>`; } }
    return (out + (list ? '</ul>' : '')).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>');
  }
  const add = (cls, html) => { const d = document.createElement('div'); d.className = 'm ' + cls; d.innerHTML = html; msgs.appendChild(d); scroll(); return d; };
  const typing = () => { const d = add('bot', '<div class="typing"><i></i><i></i><i></i></div>'); d.style.padding = '0'; return d; };

  async function init() {
    try { S.cfg = await (await fetch(API + '/api/public/config')).json(); } catch { S.cfg = { bot: { name: 'Assistant', greeting: 'Hello! How can I help you today?', suggestions: [], color: '#6d4aff' }, languages: [{ code: 'auto', label: 'Auto' }] }; }
    const b = S.cfg.bot; host.style.setProperty('--brand', b.color); host.style.cssText += `;--brand:${b.color}`; $('#bn').textContent = b.name; $('#av').textContent = b.name.slice(0, 2).toUpperCase();
    $('#lg').innerHTML = S.cfg.languages.map(l => `<option value="${esc(l.code)}">${esc(l.label)}</option>`).join(''); $('#lg').onchange = e => { S.lang = e.target.value; };
    add('bot', md(b.greeting) + (b.hours_message ? `<div class="meta"><span class="src">${esc(b.hours_message)}</span></div>` : ''));
    if (b.suggestions.length) { const w = document.createElement('div'); w.className = 'chips'; w.id = 'sg'; w.innerHTML = b.suggestions.map(s => `<button type="button" class="chip">${esc(s)}</button>`).join(''); msgs.appendChild(w); w.querySelectorAll('.chip').forEach(c => c.onclick = () => send(c.textContent)); }
  }

  async function send(text) {
    text = (text || '').trim(); if (!text || S.busy) return; S.busy = true; input.value = ''; const sg = $('#sg'); sg && sg.remove(); S.started = true; startPoll();
    add('user', esc(text)); const t = typing();
    try {
      const res = await fetch(API + '/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ session_id: sid, message: text, language: S.lang, source: 'widget', utm: location.search.slice(1, 100) }) });
      if (!res.ok) { const e = await res.json().catch(() => ({})); t.remove(); add('note', esc(e.error || 'Something went wrong. Please try again.')); S.busy = false; return; }
      const rd = res.body.getReader(), dec = new TextDecoder(); let buf = '', meta = null, bubble = null, acc = '';
      const handle = (ev, data) => {
        if (ev === 'meta') { meta = data; t.remove(); if (data.mode === 'human') add('note', 'A member of our team is handling this chat and will reply here shortly.'); else { bubble = add('bot', ''); } }
        else if (ev === 'token' && bubble) { acc += data.t; bubble.innerHTML = md(acc); scroll(); }
        else if (ev === 'done' && bubble && meta) finish(bubble, meta);
      };
      for (;;) { const { done, value } = await rd.read(); if (done) break; buf += dec.decode(value, { stream: true }); let i; while ((i = buf.indexOf('\n\n')) >= 0) { const raw = buf.slice(0, i); buf = buf.slice(i + 2); const ev = (raw.match(/^event: (.*)$/m) || [])[1], d = (raw.match(/^data: (.*)$/m) || [])[1]; if (ev && d) handle(ev, JSON.parse(d)); } }
    } catch { t.remove(); add('note', 'Connection problem. Please check your internet and try again.'); }
    S.busy = false; input.focus();
  }

  function finish(bubble, meta) {
    const m = document.createElement('div'); m.className = 'meta';
    (meta.citations || []).forEach(c => { const s = document.createElement('span'); s.className = 'src'; s.textContent = c.title.replace(/^Course: /, ''); s.title = 'Source'; m.appendChild(s); });
    if (meta.message_id) { const fb = document.createElement('span'); fb.className = 'fb'; fb.innerHTML = '<button type="button" aria-label="Helpful">Helpful</button><button type="button" aria-label="Not helpful">Not helpful</button>';
      [1, -1].forEach((v, i) => fb.children[i].onclick = () => { fetch(API + '/api/chat/feedback', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message_id: meta.message_id, value: v }) }); [...fb.children].forEach(x => x.classList.remove('on')); fb.children[i].classList.add('on'); }); m.appendChild(fb); }
    bubble.appendChild(m);
    (meta.actions || []).forEach(a => { if (a.type === 'book') { const l = document.createElement('a'); l.className = 'act'; l.textContent = a.label; l.href = API + '/#book'; if (location.origin === API) l.onclick = () => { $('#panel').classList.remove('open'); }; else l.target = '_blank'; bubble.appendChild(document.createElement('br')); bubble.appendChild(l); } });
    if (meta.lead_captured) add('note', 'Your details were shared with our admissions team.'); scroll();
  }

  function startPoll() {
    if (S.pollTimer) return;
    S.pollTimer = setInterval(async () => {
      try { const r = await (await fetch(`${API}/api/chat/poll?session=${encodeURIComponent(sid)}&after=${S.lastAdmin}`)).json(); r.messages.forEach(m => { S.lastAdmin = Math.max(S.lastAdmin, m.id); add('human', md(m.content)); if (!$('#panel').classList.contains('open')) $('#fl').textContent = 'New reply'; }); } catch { }
    }, 4000);
  }

  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (SR) { const mic = $('#mic'); mic.hidden = false; let rec = null;
    mic.onclick = () => { if (rec) { rec.stop(); return; } rec = new SR(); rec.lang = { hi: 'hi-IN' }[S.lang] || 'en-IN'; rec.interimResults = false; mic.classList.add('rec');
      rec.onresult = e => { input.value = e.results[0][0].transcript; send(input.value); }; rec.onend = () => { mic.classList.remove('rec'); rec = null; }; rec.onerror = () => { mic.classList.remove('rec'); rec = null; }; rec.start(); }; }

  const open = q => { $('#panel').classList.add('open'); $('#fl').textContent = 'Ask us'; $('#fab').setAttribute('aria-label', 'Close chat'); if (!msgs.children.length) init().then(() => q && send(q)); else if (q) send(q); setTimeout(() => input.focus(), 50); };
  const close = () => { $('#panel').classList.remove('open'); $('#fab').setAttribute('aria-label', 'Open chat assistant'); };
  $('#fab').onclick = () => $('#panel').classList.contains('open') ? close() : open();
  $('#cl').onclick = close; $('#f').onsubmit = e => { e.preventDefault(); send(input.value); };
  root.addEventListener('keydown', e => { if (e.key === 'Escape') close(); });
  window.LeadPilot = { open, close };
})();
