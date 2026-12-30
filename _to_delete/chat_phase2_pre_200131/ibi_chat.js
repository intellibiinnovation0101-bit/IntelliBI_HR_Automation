/* IntelliBI Chat - the one window every portal loads (/ibi/chat.js). Byte-identical in every portal; no portal-specific code.
   It does nothing until the portal says chat is on for this person (GET <api>/config). Classes are all prefixed ibc-.
   data-csrf: the header name the portal wants on its POSTs. data-ready: the element that appears once the person is signed in. */
(function () {
'use strict';
if (window.__ibiChat) return;
window.__ibiChat = 1;
const SC = document.currentScript, D = (SC && SC.dataset) || {};
const CSRF = D.csrf || 'x-ibi', READY = D.ready || '#who', API = D.api || '/api/chat';
const $ = (s, r) => (r || document).querySelector(s);
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const sv = (d, w) => '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="' + (w || 2) + '" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + d + '</svg>';
const IC = {
  chat: sv('<path d="M21 11.5a8.4 8.4 0 0 1-9 8.4 8.6 8.6 0 0 1-3.6-.8L3 21l1.9-5.2A8.4 8.4 0 1 1 21 11.5z"/>'),
  search: sv('<circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/>'),
  x: sv('<path d="M18 6 6 18M6 6l12 12"/>', 2.2),
  exp: sv('<path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/>'),
  shr: sv('<path d="M4 14h6v6M20 10h-6V4M14 10l7-7M3 21l7-7"/>'),
  back: sv('<path d="m15 18-6-6 6-6"/>', 2.2),
  plus: sv('<path d="M12 5v14M5 12h14"/>', 2.2),
  send: sv('<path d="m22 2-11 11M22 2l-7 20-4-9-9-4z"/>', 2.2),
  chk: sv('<path d="m5 12 4 4 10-10"/>', 2.4),
  chk2: sv('<path d="m1.5 12.5 4 4 9-10M10 15l1.5 1.5 9-10"/>', 2.4),
  clk: sv('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>', 2.2),
  bad: sv('<circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16h.01"/>', 2.2),
  vol: sv('<path d="M11 5 6 9H3v6h3l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13"/>'),
  mute: sv('<path d="M11 5 6 9H3v6h3l5 4z"/><path d="m22 9-6 6M16 9l6 6"/>'),
  moon: sv('<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>'),
  bell: sv('<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>'),
  belloff: sv('<path d="M6 8a6 6 0 0 1 9-5.2M18 8c0 4 1 6.5 2 8M3 17s3-2 3-9M10.3 21a1.94 1.94 0 0 0 3.4 0M2 2l20 20"/>')
};
const S = {
  cfg: null, ws: null, up: false, stopped: false, delay: 1000, me: null, convs: new Map(), prefs: { sound: true, dnd: false, dnd_from: '', dnd_to: '', preview: 'full' },
  open: false, x: false, view: 'list', cur: null, q: '', newMode: false, res: { people: [], msgs: [], q: '' }, typing: {}, pq: '', timers: {}, lastSound: 0, base: document.title, toast: null, toastT: 0, sr: ''
};
const uid = () => (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random().toString(16).slice(2)).slice(0, 40);
const nowS = () => Math.floor(Date.now() / 1000);
async function api(path, body) {
  const r = await fetch(API + path, { method: body ? 'POST' : 'GET', credentials: 'same-origin', headers: Object.assign({ 'content-type': 'application/json' }, body ? { [CSRF]: '1' } : {}), body: body ? JSON.stringify(body) : undefined });
  if (!r.ok) throw new Error(String(r.status));
  return r.json();
}
const hue = id => { let h = 0; for (const c of String(id)) h = (h * 31 + c.charCodeAt(0)) % 360; return h; };
const ini = n => String(n || '?').split(/\s+/).filter(Boolean).map(w => w[0]).slice(0, 2).join('').toUpperCase();
function avatar(p, s, pr) {
  p = p || { id: '', name: '?' };
  return '<span class="ibc-av" style="--s:' + s + 'px;background:hsl(' + hue(p.id) + ' 52% 36%)">' + esc(ini(p.name)) + (pr === false ? '' : '<i class="pr ' + (p.on ? 'on' : 'off') + '"></i>') + '</span>';
}
function fmtT(ts) { const d = new Date(ts * 1000); let h = d.getHours(); const m = d.getMinutes(), ap = h >= 12 ? 'pm' : 'am'; h = h % 12 || 12; return h + ':' + String(m).padStart(2, '0') + ' ' + ap; }
function dayLabel(ts) {
  const d = new Date(ts * 1000), t = new Date(), y = new Date(Date.now() - 864e5);
  if (d.toDateString() === t.toDateString()) return 'Today';
  if (d.toDateString() === y.toDateString()) return 'Yesterday';
  return d.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: d.getFullYear() === t.getFullYear() ? undefined : 'numeric' });
}
function ago(ts) {
  const s = nowS() - ts; if (s < 45) return 'now'; if (s < 3600) return Math.max(1, Math.round(s / 60)) + 'm';
  const d = new Date(ts * 1000); if (d.toDateString() === new Date().toDateString()) return fmtT(ts);
  return dayLabel(ts);
}
const conv = id => S.convs.get(id);
const sorted = () => [...S.convs.values()].sort((a, b) => ((b.last && b.last.ts) || 0) - ((a.last && a.last.ts) || 0));
const unreadTotal = () => { let n = 0; S.convs.forEach(c => { n += c.unread || 0; }); return n; };
function mkConv(o) {
  const old = S.convs.get(o.id);
  const c = Object.assign({ msgs: [], more: false, loaded: false, unread: 0, mute: false, peer_read: 0, peer_delivered: 0, last_seq: 0, read_seq: 0, last: null }, old || {}, o);
  S.convs.set(c.id, c);
  return c;
}
function addMsg(c, m) {
  let i = c.msgs.findIndex(x => (m.cid && x.cid === m.cid) || (m.seq && x.seq === m.seq));
  if (i >= 0) { Object.assign(c.msgs[i], m); c.msgs[i].st = ''; } else {
    c.msgs.push(m);
    c.msgs.sort((a, b) => (a.seq === Infinity ? 1e15 : a.seq) - (b.seq === Infinity ? 1e15 : b.seq) || a.ts - b.ts);
  }
  const real = c.msgs.filter(x => x.seq !== Infinity);
  if (real.length) { const l = real[real.length - 1]; c.last = { from: l.from, text: l.text, ts: l.ts, seq: l.seq }; c.last_seq = Math.max(c.last_seq, l.seq); }
}
function tick(c, m) {
  if (m.st === 'pn') return '<span class="ibc-tk" title="Sending">' + IC.clk + '</span>';
  if (m.st === 'fail') return '<span class="ibc-tk fail" title="Not sent">' + IC.bad + '</span>';
  if (m.seq <= c.peer_read) return '<span class="ibc-tk rd" title="Read">' + IC.chk2 + '</span>';
  if (m.seq <= c.peer_delivered) return '<span class="ibc-tk" title="Delivered">' + IC.chk2 + '</span>';
  return '<span class="ibc-tk" title="Sent">' + IC.chk + '</span>';
}

/* ------------------------------------------------------------------ connection */
function setConn(t) { S.connState = t; const e = $('#ibcConn'); if (e) { e.classList.toggle('on', t !== 'up' && !S.stopped); e.textContent = t === 'connecting' ? 'Connecting…' : 'Reconnecting… your messages will be sent when the connection returns.'; } }
function later() {
  setConn('down'); clearTimeout(S.timers.re);
  const d = S.delay * (0.75 + Math.random() * 0.5); S.delay = Math.min(30000, S.delay * 2);
  S.timers.re = setTimeout(connect, d);
}
function stop(why) {
  S.stopped = true; clearInterval(S.timers.ping); clearInterval(S.timers.renew); clearTimeout(S.timers.re);
  if (S.ws) { try { S.ws.close(); } catch (e) { /* closing */ } }
  S.note = why === 'not-eligible' ? 'Chat is not available for your account.' : 'Chat is switched off. Sign in again to use it.';
  const b = $('#ibcBtn'); if (b && why === 'not-eligible') b.hidden = true;
  render();
}
async function connect() {
  if (S.stopped || S.ws) return;
  setConn('connecting');
  let t;
  try { t = await api('/ticket', {}); } catch (e) { later(); return; }
  if (!t || !t.ok) { if (t && (t.why === 'off' || t.why === 'not-eligible')) stop(t.why); else if (t && t.why === 'signed-out') { stop('signed-out'); } else later(); return; }
  let ws;
  try { ws = new WebSocket(S.cfg.ws); } catch (e) { later(); return; }
  S.ws = ws;
  ws.onopen = () => ws.send(JSON.stringify({ t: 'auth', ticket: t.ticket }));
  ws.onmessage = ev => { try { on(JSON.parse(ev.data)); } catch (e) { /* a bad frame is ignored */ } };
  ws.onclose = () => { if (S.ws === ws) { S.ws = null; S.up = false; clearInterval(S.timers.ping); clearInterval(S.timers.renew); if (!S.stopped) later(); render(); } };
}
const tx = o => { if (S.ws && S.up) { S.ws.send(JSON.stringify(o)); return true; } return false; };
function focusNow() { tx({ t: 'focus', on: document.hasFocus() && !document.hidden }); }
async function renew() { try { const t = await api('/ticket', {}); if (t && t.ok) tx({ t: 'renew', ticket: t.ticket }); } catch (e) { /* next round */ } }

function on(f) {
  switch (f.t) {
    case 'hello': {
      S.up = true; S.delay = 1000; S.me = f.me; S.prefs = f.prefs || S.prefs; setConn('up');
      const ids = new Set();
      (f.convs || []).forEach(c => { ids.add(c.id); const o = mkConv(c); if (c.last && !o.msgs.length) { /* list preview only */ } });
      S.convs.forEach((c, id) => { if (!ids.has(id) && c.msgs.every(m => m.st !== 'pn')) S.convs.delete(id); });
      clearInterval(S.timers.ping); S.timers.ping = setInterval(() => tx({ t: 'ping' }), 25000);
      clearInterval(S.timers.renew); S.timers.renew = setInterval(renew, 15 * 60000);
      focusNow();
      S.convs.forEach(c => {                 // catch up on what was missed, then send what could not be sent
        if (c.loaded) tx({ t: 'since', conv: c.id, after: c.msgs.reduce((a, m) => (m.seq !== Infinity ? Math.max(a, m.seq) : a), 0) });
        c.msgs.filter(m => m.st === 'pn' || m.st === 'fail').forEach(m => { m.st = 'pn'; tx({ t: 'send', conv: c.id, cid: m.cid, text: m.text }); });
      });
      if (S.cur && S.open && conv(S.cur)) markRead(conv(S.cur));
      render(); break;
    }
    case 'pong': case 'renewed': break;
    case 'msg': incoming(f); break;
    case 'ack': { const c = conv(f.conv); if (c) { const m = c.msgs.find(x => x.cid === f.cid); if (m) { m.seq = f.seq; m.id = f.id; m.ts = f.ts; m.st = ''; } c.last_seq = Math.max(c.last_seq, f.seq); c.read_seq = Math.max(c.read_seq, f.seq); addMsg(c, m || { cid: f.cid, seq: f.seq, ts: f.ts, from: S.me.id, text: '' }); render(); } break; }
    case 'receipt': { const c = conv(f.conv); if (c) { if (f.kind === 'read') { c.peer_read = Math.max(c.peer_read, f.seq); c.peer_delivered = Math.max(c.peer_delivered, f.seq); } else c.peer_delivered = Math.max(c.peer_delivered, f.seq); render(); } break; }
    case 'readsync': { const c = conv(f.conv); if (c) { c.read_seq = Math.max(c.read_seq, f.seq); c.unread = f.unread; if (S.toast === c.id) hideToast(); render(); } break; }
    case 'typing': { const c = conv(f.conv); if (c) { clearTimeout(S.typing[c.id]); S.typing[c.id] = setTimeout(() => { delete S.typing[c.id]; render(); }, 4000); render(); } break; }
    case 'presence': { S.convs.forEach(c => { if (c.peer && c.peer.id === f.emp) { c.peer.on = f.on; c.peer.seen = f.seen; } }); render(); break; }
    case 'opened': { if (f.conv) { const c = mkConv(f.conv); if (S.pendingOpen === f.ref) { S.pendingOpen = null; openConv(c.id); } else render(); } break; }
    case 'history': { const c = conv(f.conv); if (c) { const box = $('#ibcMsgs'), h0 = box ? box.scrollHeight : 0, keep = S.older; (f.msgs || []).forEach(m => addMsg(c, m)); c.more = !!f.more; c.loaded = true; S.older = false; render(); if (keep && box) { const b2 = $('#ibcMsgs'); b2.scrollTop = b2.scrollHeight - h0; } } break; }
    case 'since': { const c = conv(f.conv); if (c) { (f.msgs || []).forEach(m => addMsg(c, m)); if (S.open && S.cur === c.id) markRead(c); render(); } break; }
    case 'results': if (f.q === S.q.trim().slice(0, 100)) { S.res.msgs = f.items || []; render(); } break;
    case 'people': if (f.ref === 'p' + S.pq) { S.res.people = f.items || []; render(); } break;
    case 'prefs': S.prefs = f.prefs; render(); break;
    case 'muted': { const c = conv(f.conv); if (c) { c.mute = !!f.on; render(); } break; }
    case 'error': {
      if (f.cid) { S.convs.forEach(c => c.msgs.forEach(m => { if (m.cid === f.cid && m.st === 'pn') { m.st = 'fail'; m.err = f.text; } })); }
      else if (f.text) S.note = f.text;
      render(); break;
    }
    case 'bye': if (f.why === 'auth' || f.why === 'not-eligible' || f.why === 'signed-out') { S.ws && S.ws.close(); setTimeout(async () => { try { const t = await api('/ticket', {}); if (t && t.ok) { S.stopped = false; connect(); } else stop(t && t.why); } catch (e) { later(); } }, 1500); } break;
    default: break;
  }
}
function incoming(f) {
  let c = conv(f.conv);
  if (!c) c = mkConv({ id: f.conv, peer: Object.assign({ on: true }, f.card || { id: f.from, name: f.from }), last_seq: 0 });
  const dup = c.msgs.some(m => m.seq === f.seq);
  addMsg(c, { seq: f.seq, id: f.id, cid: f.cid, from: f.from, text: f.text, ts: f.ts });
  if (f.from === S.me.id) { c.read_seq = Math.max(c.read_seq, f.seq); render(); return; }
  if (dup) return;
  clearTimeout(S.typing[c.id]); delete S.typing[c.id];
  const looking = S.open && S.cur === c.id && S.view === 'thread' && document.hasFocus() && !document.hidden;
  if (looking) markRead(c); else c.unread = (c.unread || 0) + 1;
  if (!looking && f.present) notify(c, f);
  render();
}
function markRead(c) {
  if (c.last_seq > c.read_seq && tx({ t: 'read', conv: c.id, seq: c.last_seq })) { c.read_seq = c.last_seq; c.unread = 0; }
  else if (c.last_seq <= c.read_seq) c.unread = 0;
}

/* ------------------------------------------------------------------ notification: sound, small toast, header badge, tab title */
function inDnd() {
  if (S.prefs.dnd) return true;
  const a = S.prefs.dnd_from, b = S.prefs.dnd_to; if (!a || !b) return false;
  const d = new Date(), m = d.getHours() * 60 + d.getMinutes(), f = x => +x.slice(0, 2) * 60 + +x.slice(3);
  return f(a) <= f(b) ? (m >= f(a) && m < f(b)) : (m >= f(a) || m < f(b));
}
let AC = null;
function chime() {
  if (Date.now() - S.lastSound < 8000) return; S.lastSound = Date.now();
  try {
    AC = AC || new (window.AudioContext || window.webkitAudioContext)(); const c = AC;
    [[1318.5, 0], [1760, .11]].forEach(([fr, t]) => { const o = c.createOscillator(), g = c.createGain(); o.type = 'sine'; o.frequency.value = fr; g.gain.setValueAtTime(0, c.currentTime + t); g.gain.linearRampToValueAtTime(.15, c.currentTime + t + .015); g.gain.exponentialRampToValueAtTime(.0001, c.currentTime + t + .32); o.connect(g); g.connect(c.destination); o.start(c.currentTime + t); o.stop(c.currentTime + t + .34); });
  } catch (e) { /* no audio device */ }
}
function notify(c, f) {
  if (c.mute || inDnd()) return;
  if (S.prefs.sound) { chime(); S.chimed = (S.chimed || 0) + 1; }
  const pv = S.prefs.preview, name = c.peer ? c.peer.name : '';
  S.sr = pv === 'hidden' ? 'You have a new message' : 'New message from ' + name;
  showToast(c, pv === 'hidden' ? 'New message' : name, pv === 'full' ? f.text : 'Sent you a message');
  const b = $('#ibcBtn'); if (b) { b.classList.remove('pulse'); void b.offsetWidth; b.classList.add('pulse'); }
}
function showToast(c, title, text) {
  const t = $('#ibcToast'); if (!t) return; S.toast = c.id;
  t.innerHTML = avatar(c.peer, 38, false) + '<span class="mid"><b>' + esc(title) + '</b><span class="tx">' + esc(text) + '</span></span><button class="x" type="button" data-a="toastx" aria-label="Dismiss">' + IC.x + '</button>';
  t.hidden = false; clearTimeout(S.toastT); S.toastT = setTimeout(hideToast, 9000);
}
function hideToast() { const t = $('#ibcToast'); if (t) t.hidden = true; S.toast = null; clearTimeout(S.toastT); }

/* ------------------------------------------------------------------ rendering */
function place() { const h = $('header.topbar') || $('header'); if (h) document.documentElement.style.setProperty('--hb', Math.round(h.getBoundingClientRect().bottom) + 'px'); }
function render() {
  if (!S.ready) return;
  const n = unreadTotal(), b = $('#ibcBadge');
  if (b) { b.hidden = !n; b.textContent = n > 9 ? '9+' : n; }
  const btn = $('#ibcBtn'); if (btn) { btn.classList.toggle('dnd', inDnd()); btn.setAttribute('aria-label', 'Chat' + (n ? ', ' + n + ' unread' : '')); }
  document.title = (n ? '(' + n + ') ' : '') + S.base;
  const sr = $('#ibcSr'); if (sr && S.sr) { sr.textContent = S.sr; S.sr = ''; }
  $('#ibc').dataset.view = S.view; $('#ibc').classList.toggle('x', S.x && innerWidth >= 760);
  renderList(); renderHead(); renderMsgs();
}
function lastPrev(c) { return c.last ? (c.last.from === (S.me && S.me.id) ? 'You: ' : '') + c.last.text.replace(/\s+/g, ' ') : 'No messages yet'; }
function hl(t, q) { t = esc(t); if (!q) return t; const w = q.trim().split(/\s+/).filter(Boolean).slice(-1)[0]; if (!w) return t; try { return t.replace(new RegExp('(' + w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'ig'), '<mark>$1</mark>'); } catch (e) { return t; } }
function renderList() {
  const q = S.q.trim().toLowerCase(), box = $('#ibcList'); if (!box) return;
  let L = sorted(); if (q) L = L.filter(c => c.peer && c.peer.name.toLowerCase().includes(q));
  const tot = unreadTotal();
  $('#ibcSnd').innerHTML = S.prefs.sound ? IC.vol : IC.mute; $('#ibcSnd').title = S.prefs.sound ? 'Message sound: on' : 'Message sound: off';
  $('#ibcDnd').classList.toggle('on', S.prefs.dnd); $('#ibcDnd').title = S.prefs.dnd ? 'Do Not Disturb: on' : 'Do Not Disturb: off';
  let h = '';
  if (S.note) h += '<div class="ibc-note">' + esc(S.note) + '</div>';
  const row = c => '<button class="ibc-li ' + (c.unread ? 'un' : '') + ' ' + (S.cur === c.id && S.x ? 'on' : '') + '" data-c="' + esc(c.id) + '">' + avatar(c.peer, 46) +
    '<span class="mid"><span class="r1"><span class="n">' + esc(c.peer && c.peer.name) + '</span><span class="t">' + (c.last ? ago(c.last.ts) : '') + '</span></span><span class="r2"><span class="pv">' +
    (S.typing[c.id] ? '<i style="color:var(--link,var(--blue));font-style:normal;font-weight:700">typing…</i>' : '<span class="tt">' + esc(lastPrev(c)) + '</span>') + '</span>' + (c.unread ? '<span class="ibc-up">' + c.unread + '</span>' : '') + (c.mute ? '<span style="color:var(--mut)">' + IC.belloff + '</span>' : '') + '</span></span></button>';
  if (!q && !S.newMode) {
    h += L.length ? L.map(row).join('') : '<div class="ibc-empty">' + IC.chat + '<b>No conversations yet</b><span>Press + to message a colleague.</span></div>';
  } else {
    if (L.length) h += '<div class="ibc-sec">Conversations</div>' + L.map(row).join('');
    const people = S.res.people;
    if (people.length) h += '<div class="ibc-sec">People</div>' + people.map(p => '<button class="ibc-li" data-p="' + esc(p.id) + '">' + avatar(p, 40) + '<span class="mid"><span class="r1"><span class="n">' + hl(p.name, q) + '</span></span><span class="r2"><span class="pv"><span class="tt">' + esc([p.desig, p.dept].filter(Boolean).join(' · ')) + '</span></span></span></span></button>').join('');
    if (q.length >= 2 && S.res.msgs.length) h += '<div class="ibc-sec">Messages</div>' + S.res.msgs.map(m => '<button class="ibc-li" data-c="' + esc(m.conv) + '" data-s="' + m.seq + '">' + avatar(m.peer, 40, false) + '<span class="mid"><span class="r1"><span class="n">' + esc(m.peer && m.peer.name) + '</span><span class="t">' + ago(m.ts) + '</span></span><span class="r2"><span class="pv"><span class="tt">' + hl(m.text.replace(/\s+/g, ' '), q) + '</span></span></span></span></button>').join('');
    if (!L.length && !people.length && !S.res.msgs.length) h += '<div class="ibc-empty">' + IC.search + '<b>No matches</b><span>Try another name or word.</span></div>';
  }
  box.innerHTML = h;
  $('#ibcFl').innerHTML = tot ? '<span class="ibc-ch on" style="cursor:default">' + tot + ' unread</span>' : '';
}
function renderHead() {
  const c = conv(S.cur), h = $('#ibcHd'); if (!h) return;
  if (!c) { h.innerHTML = ''; return; }
  const p = c.peer || {}, st = S.typing[c.id] ? '<span class="on">typing…</span>' : p.on ? '<span class="on">● Online</span>' : '<span>' + (p.seen ? 'Last seen ' + ago(p.seen) : 'Offline') + '</span>';
  h.innerHTML = '<button class="ibc-ib ibc-bk" data-a="back" aria-label="Back to messages">' + IC.back + '</button>' + avatar(p, 40) + '<div class="who"><b>' + esc(p.name) + '</b>' + st + '</div>' +
    '<button class="ibc-ib" data-a="mute" aria-label="' + (c.mute ? 'Unmute' : 'Mute') + ' this chat" title="' + (c.mute ? 'Unmute' : 'Mute') + '">' + (c.mute ? IC.belloff : IC.bell) + '</button>' +
    '<button class="ibc-ib" data-a="exp" aria-label="Expand">' + (S.x ? IC.shr : IC.exp) + '</button><button class="ibc-ib" data-a="close" aria-label="Close chat">' + IC.x + '</button>';
}
function renderMsgs() {
  const box = $('#ibcMsgs'), c = conv(S.cur); if (!box) return;
  if (!c) { box.innerHTML = '<div class="ibc-empty">' + IC.chat + '<b>Select a conversation</b><span>Your messages appear here.</span></div>'; $('#ibcComp').style.display = 'none'; $('#ibcTy').style.display = 'none'; return; }
  $('#ibcComp').style.display = ''; $('#ibcTy').style.display = '';
  const atBottom = box.scrollHeight - box.scrollTop - box.clientHeight < 80, p = c.peer || {};
  let h = c.more ? '<div style="text-align:center;padding:6px"><button class="ibc-bt gh" data-a="older" type="button">Load earlier messages</button></div>' : '';
  let prev = null, day = '';
  c.msgs.forEach((m, i) => {
    const nx = c.msgs[i + 1], mine = m.from === S.me.id, ts = m.ts || nowS(), dl = dayLabel(ts);
    if (dl !== day) { h += '<div class="ibc-ds">' + esc(dl) + '</div>'; day = dl; prev = null; }
    if (c.unreadFrom && m.seq === c.unreadFrom) h += '<div class="ibc-um">New messages</div>';
    const first = !prev || prev.from !== m.from || ts - prev.ts > 300, last = !nx || nx.from !== m.from || (nx.ts || nowS()) - ts > 300 || (c.unreadFrom && nx.seq === c.unreadFrom);
    const who = mine ? S.me : p;
    h += '<div class="ibc-m ' + (mine ? 'mine' : '') + ' ' + (first ? 'first' : '') + ' ' + (last ? 'last' : '') + '"><span class="ibc-ma">' + (last ? avatar(who, 28, false) : '') + '</span><div class="ibc-mb"><div class="ibc-mh"><b>' + esc(who.name) + '</b><time>' + fmtT(ts) + '</time></div><div class="ibc-mt">' + esc(m.text) + '</div><div class="ibc-mf"><span class="t">' + fmtT(ts) + '</span>' + (mine ? tick(c, m) : '') +
      (m.st === 'fail' ? '<button class="ibc-retry" data-a="retry" data-cid="' + esc(m.cid) + '" type="button">' + esc(m.err || 'Not sent') + ' - Retry</button>' : '') + '</div></div></div>';
    prev = { from: m.from, ts };
  });
  if (!c.msgs.length) h += '<div class="ibc-empty">' + IC.chat + '<b>Say hello</b><span>This is the start of your chat with ' + esc(p.name) + '.</span></div>';
  box.innerHTML = h;
  if (atBottom || S.stick) { box.scrollTop = box.scrollHeight; S.stick = false; }
  $('#ibcTy').innerHTML = S.typing[c.id] ? '<span class="ibc-dots"><i></i><i></i><i></i></span>' + esc((p.name || '').split(' ')[0]) + ' is typing' : '';
  $('#ibcSend').disabled = !$('#ibcTa').value.trim();
}

/* ------------------------------------------------------------------ actions */
function openPanel() { place(); S.open = true; $('#ibc').classList.add('open'); $('#ibcBtn').setAttribute('aria-expanded', 'true'); hideToast(); render(); if (S.view === 'thread' && conv(S.cur)) { markRead(conv(S.cur)); setTimeout(() => $('#ibcTa').focus(), 50); } }
function closePanel() { S.open = false; S.view = 'list'; S.q = ''; S.newMode = false; $('#ibcQ').value = ''; $('#ibc').classList.remove('open'); $('#ibcBtn').setAttribute('aria-expanded', 'false'); render(); }
function openConv(id, seq) {
  const c = conv(id); if (!c) return;
  S.cur = id; S.view = 'thread'; S.q = ''; S.newMode = false; $('#ibcQ').value = ''; S.res = { people: [], msgs: [], q: '' };
  c.unreadFrom = c.unread ? c.last_seq - c.unread + 1 : 0; S.stick = true;
  if (!S.open) openPanel(); else render();
  if (!c.loaded) tx({ t: 'history', conv: id });
  markRead(c); render();
  setTimeout(() => { const ta = $('#ibcTa'); if (ta) ta.focus(); }, 60);
  void seq;
}
function startWith(pid) {
  const ex = [...S.convs.values()].find(c => c.peer && c.peer.id === pid);
  if (ex) { openConv(ex.id); return; }
  S.pendingOpen = 'o' + pid; tx({ t: 'open', with: pid, ref: S.pendingOpen });
}
function sendNow() {
  const c = conv(S.cur), ta = $('#ibcTa'), text = ta.value.trim(); if (!c || !text) return;
  const m = { cid: uid(), from: S.me.id, text, ts: nowS(), seq: Infinity, st: 'pn' };
  addMsgLocal(c, m); ta.value = ''; ta.style.height = ''; S.stick = true;
  if (!tx({ t: 'send', conv: c.id, cid: m.cid, text })) { /* sent when the connection returns */ }
  render();
}
function addMsgLocal(c, m) { c.msgs.push(m); c.last = { from: m.from, text: m.text, ts: m.ts, seq: 0 }; }
let tySent = 0, qT = 0;
function onInput() {
  const ta = $('#ibcTa'); ta.style.height = 'auto'; ta.style.height = Math.min(ta.scrollHeight, 120) + 'px'; $('#ibcSend').disabled = !ta.value.trim();
  if (Date.now() - tySent > 2500 && ta.value.trim() && S.cur) { tySent = Date.now(); tx({ t: 'typing', conv: S.cur }); }
}
function onSearch() {
  S.q = $('#ibcQ').value; clearTimeout(qT);
  qT = setTimeout(() => {
    const q = S.q.trim(); S.pq = q;
    if (!q && !S.newMode) { S.res = { people: [], msgs: [], q: '' }; render(); return; }
    tx({ t: 'people', q, ref: 'p' + q });
    if (q.length >= 2) tx({ t: 'search', q: q.slice(0, 100) }); else S.res.msgs = [];
  }, 220);
  render();
}

function click(e) {
  const t = e.target.closest('[data-a],[data-c],[data-p],#ibcBtn,#ibcToast'); if (!t) return;
  if (t.id === 'ibcBtn') { S.open ? closePanel() : openPanel(); return; }
  if (t.id === 'ibcToast' && !e.target.closest('[data-a]')) { const id = S.toast; hideToast(); if (id) openConv(id); return; }
  const a = t.dataset.a;
  if (a === 'toastx') { hideToast(); return; }
  if (a === 'close') return closePanel();
  if (a === 'back') { S.view = 'list'; render(); return; }
  if (a === 'exp') { S.x = !S.x; if (S.x && !S.cur) { const f = sorted()[0]; if (f) { S.cur = f.id; S.view = 'thread'; if (!f.loaded) tx({ t: 'history', conv: f.id }); } } render(); return; }
  if (a === 'new') { S.view = 'list'; S.newMode = true; S.pq = ''; tx({ t: 'people', q: '', ref: 'p' }); $('#ibcQ').focus(); render(); return; }
  if (a === 'snd') { tx({ t: 'prefs', prefs: { sound: !S.prefs.sound } }); return; }
  if (a === 'dnd') { tx({ t: 'prefs', prefs: { dnd: !S.prefs.dnd } }); return; }
  if (a === 'mute') { const c = conv(S.cur); if (c) tx({ t: 'mute', conv: c.id, on: !c.mute }); return; }
  if (a === 'older') { const c = conv(S.cur); if (c) { const first = c.msgs.find(m => m.seq !== Infinity); S.older = true; tx({ t: 'history', conv: c.id, before: first ? first.seq : 0 }); } return; }
  if (a === 'retry') { const c = conv(S.cur), m = c && c.msgs.find(x => x.cid === t.dataset.cid); if (m) { m.st = 'pn'; tx({ t: 'send', conv: c.id, cid: m.cid, text: m.text }); render(); } return; }
  if (t.dataset.p) return startWith(t.dataset.p);
  if (t.dataset.c) return openConv(t.dataset.c, t.dataset.s);
}

/* ------------------------------------------------------------------ build the window */
function build() {
  const st = document.createElement('style'); st.id = 'ibcCss'; st.textContent = "/* ===== IntelliBI Chat \u2014 premium widget (all classes ibc- prefixed) ===== */ :root{--ibc-ease:cubic-bezier(.2,.8,.2,1)} .ibc,.ibc *{box-sizing:border-box} .ibc button{font:inherit;cursor:pointer} .ibc svg{width:18px;height:18px;flex:none} /* ---- window shell ---- */ .ibc{position:fixed;z-index:80;display:flex;flex-direction:column;color:var(--ink);font-size:13px;line-height:1.4;visibility:hidden;opacity:0;transform:translateY(-10px) scale(.985);transform-origin:top right; transition:opacity .2s var(--ibc-ease),transform .26s var(--ibc-ease),width .3s var(--ibc-ease),height .3s var(--ibc-ease),visibility 0s linear .26s;overflow:hidden} .ibc.open{visibility:visible;opacity:1;transform:none;transition-delay:0s} .ibc[data-v=aura]{top:calc(var(--hb,60px) + 8px);right:14px;width:404px;height:min(640px,calc(100vh - var(--hb,60px) - 24px));border-radius:22px; background:color-mix(in srgb,var(--card,#fff) 90%,transparent);-webkit-backdrop-filter:blur(22px) saturate(1.5);backdrop-filter:blur(22px) saturate(1.5); border:1px solid color-mix(in srgb,var(--line) 55%,transparent);box-shadow:0 30px 70px rgba(7,35,74,.24),0 2px 8px rgba(7,35,74,.08)} .ibc[data-v=aura]::before{content:\"\";position:absolute;inset:0 0 auto 0;height:150px;background:radial-gradient(120% 100% at 0% 0%,color-mix(in srgb,var(--blue) 17%,transparent),transparent 70%);pointer-events:none} .ibc.x[data-v=aura]{width:min(960px,calc(100vw - 28px));height:min(720px,calc(100vh - var(--hb,60px) - 24px))} .ibc-body{position:relative;flex:1;min-height:0;display:flex} .ibc-pl,.ibc-pr{position:absolute;top:0;bottom:0;display:flex;flex-direction:column;min-width:0;transition:transform .32s var(--ibc-ease),opacity .22s,left .3s var(--ibc-ease),width .3s var(--ibc-ease)} .ibc-pl{left:0;width:100%} .ibc-pr{left:0;width:100%;transform:translateX(100%);opacity:0;pointer-events:none;background:inherit} .ibc[data-view=thread] .ibc-pl{transform:translateX(-26%);opacity:0;pointer-events:none} .ibc[data-view=thread] .ibc-pr{transform:none;opacity:1;pointer-events:auto} .ibc.x .ibc-pl{width:322px;transform:none!important;opacity:1!important;pointer-events:auto!important;border-right:1px solid color-mix(in srgb,var(--line) 70%,transparent)} .ibc.x .ibc-pr{left:322px;width:calc(100% - 322px);transform:none;opacity:1;pointer-events:auto} .ibc.x .ibc-bk{display:none} /* ---- headers & icon buttons ---- */ .ibc-hd{position:relative;display:flex;align-items:center;gap:4px;padding:16px 10px 8px 18px} .ibc-hd h3{flex:1;margin:0;font-size:20px;font-weight:800;letter-spacing:-.3px;color:var(--navy)} .ibc-ib{width:32px;height:32px;border:0;border-radius:10px;background:transparent;color:var(--mut);display:inline-flex;align-items:center;justify-content:center;transition:background .15s,color .15s,transform .15s} .ibc-ib:hover{background:var(--tint);color:var(--link,var(--blue))} .ibc-ib:active{transform:scale(.92)} .ibc-ib:focus-visible,.ibc-li:focus-visible{outline:2px solid var(--blue);outline-offset:2px} .ibc-srch{position:relative;margin:4px 14px 8px;display:flex;align-items:center;gap:8px;height:40px;padding:0 12px;border-radius:13px;background:var(--field,var(--bg));border:1px solid transparent;color:var(--mut);transition:border-color .15s,box-shadow .15s} .ibc-srch:focus-within{border-color:var(--blue2,var(--blue));box-shadow:0 0 0 3px rgba(74,145,227,.16)} .ibc-srch input{flex:1;min-width:0;width:auto;border:0!important;background:none!important;box-shadow:none!important;padding:0!important;color:var(--ink);font:inherit;outline:0;height:100%} .ibc-fl{position:relative;display:flex;gap:6px;padding:0 14px 8px} .ibc-ch{height:28px;padding:0 13px;border-radius:999px;border:1px solid var(--line);background:transparent;color:var(--mut);font-weight:600;font-size:12.5px;transition:background .15s,color .15s,border-color .15s} .ibc-ch.on{background:var(--tint);color:var(--link,var(--blue));border-color:transparent} .ibc-ch:hover:not(.on){border-color:var(--blue2,var(--blue));color:var(--ink)} /* ---- list ---- */ .ibc-scr{position:relative;flex:1;overflow:auto;padding:2px 8px 10px;scrollbar-width:thin;scrollbar-color:var(--line) transparent} .ibc-li{display:flex;gap:12px;align-items:center;width:100%;text-align:left;padding:10px;border:0;border-radius:15px;background:transparent;color:inherit;transition:background .15s,transform .15s;animation:ibcUp .38s var(--ibc-ease) both;animation-delay:calc(var(--i,0)*28ms)} .ibc-li:hover{background:var(--tint)} .ibc-li.on{background:var(--tint)} .ibc-li .mid{flex:1;min-width:0} .ibc-li .r1{display:flex;gap:8px;align-items:baseline} .ibc-li .n{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:650;color:var(--navy)} .ibc-li .t{font-size:11.5px;color:var(--mut);white-space:nowrap} .ibc-li .r2{display:flex;gap:8px;align-items:center;margin-top:1px} .ibc-li .pv{flex:1;min-width:0;color:var(--mut);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;display:flex;gap:4px;align-items:center} .ibc-li .pv svg{width:15px;height:15px} .ibc-li .pv .tt{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap} .ibc-li.un .n{color:var(--ink);font-weight:800} .ibc-li.un .pv{color:var(--ink);font-weight:650} .ibc-li.un .t{color:var(--link,var(--blue));font-weight:700} .ibc-up{min-width:20px;height:20px;border-radius:999px;background:var(--blue);color:#fff;font-size:11px;font-weight:700;display:inline-flex;align-items:center;justify-content:center;padding:0 6px} .ibc-li.flash{animation:ibcFlash 1.4s ease} .ibc-empty{display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;gap:6px;flex:1;color:var(--mut);padding:30px} .ibc-empty svg{width:42px;height:42px;opacity:.5} .ibc-empty b{color:var(--navy);font-size:15px} /* ---- avatars ---- */ .ibc-av{position:relative;flex:none;width:var(--s,40px);height:var(--s,40px);border-radius:50%;display:inline-flex;align-items:center;justify-content:center;color:#fff;font-weight:700;font-size:calc(var(--s,40px)*.36);background:var(--blue);box-shadow:0 0 0 2px color-mix(in srgb,var(--card,#fff) 80%,transparent)} .ibc-av img{width:100%;height:100%;border-radius:50%;object-fit:cover;display:block} .ibc-av svg{width:52%;height:52%} .ibc-av .pr{position:absolute;right:-1px;bottom:-1px;width:28%;height:28%;min-width:9px;min-height:9px;border-radius:50%;border:2px solid var(--card,#fff);background:#9aa5b5} .ibc-av .pr.on{background:#1faa59} .ibc-av .pr.aw{background:#e3a008} /* ---- thread ---- */ .ibc-th-hd{display:flex;align-items:center;gap:10px;padding:12px 8px 10px 6px;border-bottom:1px solid color-mix(in srgb,var(--line) 70%,transparent);position:relative} .ibc.x .ibc-th-hd{padding-left:16px} .ibc-th-hd .who{flex:1;min-width:0} .ibc-th-hd .who b{display:block;color:var(--navy);font-size:14.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap} .ibc-th-hd .who span{display:flex;align-items:center;gap:5px;font-size:12px;color:var(--mut)} .ibc-th-hd .who span.on{color:#17874a} .ibc-msgs{flex:1;overflow:auto;padding:10px 0 6px;display:flex;flex-direction:column;gap:2px;scrollbar-width:thin;scrollbar-color:var(--line) transparent} .ibc-ds{align-self:center;font-size:11px;font-weight:700;color:var(--mut);background:var(--field,var(--bg));padding:3px 11px;border-radius:999px;margin:6px 0 8px} .ibc-um{display:flex;align-items:center;gap:10px;color:var(--link,var(--blue));font-size:11.5px;font-weight:700;margin:10px 16px 6px} .ibc-um::before,.ibc-um::after{content:\"\";flex:1;height:1px;background:color-mix(in srgb,var(--blue) 40%,transparent)} .ibc-m{display:flex;gap:8px;padding:1px 14px;align-items:flex-end} .ibc-m.mine{flex-direction:row-reverse} .ibc-m.new{animation:ibcMsg .34s var(--ibc-ease)} .ibc-m .ibc-ma{width:28px;flex:none} .ibc-m.mine .ibc-ma{display:none} .ibc-mb{max-width:80%;display:flex;flex-direction:column;min-width:0} .ibc-m.mine .ibc-mb{align-items:flex-end} .ibc-mh{display:none;align-items:baseline;gap:8px} .ibc-mh b{color:var(--navy);font-size:13px} .ibc-mh time{font-size:11px;color:var(--mut)} .ibc-mt{padding:8px 13px;border-radius:19px;background:var(--field,var(--bg));border:1px solid color-mix(in srgb,var(--line) 80%,transparent);word-wrap:break-word;overflow-wrap:anywhere} .ibc-m:not(.mine):not(.first) .ibc-mt{border-top-left-radius:6px} .ibc-m:not(.mine):not(.last) .ibc-mt{border-bottom-left-radius:6px} .ibc-m.mine:not(.first) .ibc-mt{border-top-right-radius:6px} .ibc-m.mine:not(.last) .ibc-mt{border-bottom-right-radius:6px} .ibc[data-v=aura] .ibc-m.mine .ibc-mt{background:linear-gradient(135deg,var(--blue),color-mix(in srgb,var(--blue) 66%,#6a4cff));color:#fff;border:0;box-shadow:0 3px 10px rgba(3,95,255,.22)} .ibc-mf{display:flex;gap:4px;align-items:center;font-size:11px;color:var(--mut);margin:2px 4px 0} .ibc-m:not(.last) .ibc-mf{display:none} .ibc-tk{display:inline-flex;color:var(--mut);transition:color .3s} .ibc-tk svg{width:15px;height:15px} .ibc-tk.rd{color:#2a7bff} /* attachments */ .ibc-fc{display:flex;gap:10px;align-items:center;padding:8px 10px;border-radius:12px;border:1px solid var(--line);background:var(--card,#fff);color:var(--ink);min-width:200px} .ibc-fc .ic{width:34px;height:34px;border-radius:9px;background:var(--tint);color:var(--link,var(--blue));display:flex;align-items:center;justify-content:center} .ibc-fc b{display:block;font-size:12.5px} .ibc-fc span{font-size:11.5px;color:var(--mut)} .ibc-typing{height:22px;padding:0 18px;display:flex;align-items:center;gap:7px;color:var(--mut);font-size:12px} .ibc-dots{display:inline-flex;gap:3px} .ibc-dots i{width:6px;height:6px;border-radius:50%;background:var(--mut);animation:ibcDot 1.1s infinite} .ibc-dots i:nth-child(2){animation-delay:.15s} .ibc-dots i:nth-child(3){animation-delay:.3s} .ibc-comp{display:flex;gap:8px;align-items:flex-end;padding:8px 12px 12px} .ibc-box{flex:1;display:flex;align-items:center;gap:2px;background:var(--field,var(--bg));border:1px solid var(--line);border-radius:23px;padding:3px 6px 3px 8px;transition:border-color .15s,box-shadow .15s} .ibc-box:focus-within{border-color:var(--blue2,var(--blue));box-shadow:0 0 0 3px rgba(74,145,227,.16)} .ibc-box textarea{flex:1;min-width:0;width:auto;resize:none;border:0!important;background:transparent!important;box-shadow:none!important;color:var(--ink);font:inherit;outline:0!important;height:34px;min-height:0;padding:7px 4px!important;line-height:20px;margin:0;border-radius:0!important} .ibc-send{width:40px;height:40px;border:0;border-radius:50%;background:linear-gradient(135deg,var(--blue),var(--blue2,var(--blue)));color:#fff;display:inline-flex;align-items:center;justify-content:center;box-shadow:0 5px 14px rgba(3,95,255,.32);transition:transform .15s,opacity .2s} .ibc-send:hover{transform:scale(1.07)} .ibc-send:disabled{opacity:.4;box-shadow:none;transform:none;cursor:default} /* ---- header chat button ---- */ .ibc-btn{margin-right:2px} .ibc-btn .nb{background:#e5252a;transition:transform .2s var(--ibc-ease)} .ibc-btn.pulse svg{animation:ibcring .9s ease 1} .ibc-btn.pulse .nb{animation:ibcPop .5s var(--ibc-ease)} .ibc-btn.dnd svg{opacity:.5} @keyframes ibcring{0%,100%{transform:rotate(0)}20%{transform:rotate(-14deg)}40%{transform:rotate(12deg)}60%{transform:rotate(-8deg)}80%{transform:rotate(5deg)}} @keyframes ibcPop{0%{transform:scale(.4)}60%{transform:scale(1.25)}100%{transform:scale(1)}} /* minimised bubble cluster,chat heads{display:inline-flex;align-items:center;gap:9px;max-width:100%;height:46px;padding:0 14px 0 8px;border-radius:999px;border:1px solid var(--line);color:var(--ink);font-weight:650; background:color-mix(in srgb,var(--card,#fff) 94%,transparent);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);box-shadow:0 12px 30px rgba(7,35,74,.2);transition:transform .2s var(--ibc-ease),box-shadow .2s} /* keyframes */ @keyframes ibcUp{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}} @keyframes ibcMsg{from{opacity:0;transform:translateY(8px) scale(.98)}to{opacity:1;transform:none}} @keyframes ibcCardIn{from{opacity:0;transform:translateX(34px) scale(.95)}to{opacity:1;transform:none}} @keyframes ibcOut{0%{opacity:1;transform:none;max-height:260px}55%{opacity:0;transform:translateX(34px) scale(.96)}100%{opacity:0;transform:translateX(34px);max-height:0;margin-top:-10px;padding-top:0;padding-bottom:0;border-width:0}} @keyframes ibcBar{from{transform:scaleX(1)}to{transform:scaleX(0)}} @keyframes ibcRing{0%{transform:scale(.9);opacity:.9}100%{transform:scale(1.5);opacity:0}} @keyframes ibcDot{0%,60%,100%{transform:translateY(0);opacity:.45}30%{transform:translateY(-4px);opacity:1}} @keyframes ibcFlash{0%,100%{background:transparent}30%{background:var(--tint)}} @keyframes ibcFade{to{opacity:0;transform:translateY(6px)}} @media (prefers-reduced-motion:reduce){.ibc,.ibc *,.ibc-nz,.ibc-nz *{animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important}} @media(max-width:560px){.ibc[data-v]{left:8px;right:8px;width:auto!important}.ibc-nz{left:8px;right:8px;width:auto}} .ibc-mt{white-space:pre-wrap;overflow-wrap:anywhere} .ibc-conn{margin:0 14px 6px;padding:6px 12px;border-radius:10px;background:color-mix(in srgb,#e5a50a 16%,transparent);color:var(--ink);font-size:12px;font-weight:600;display:none} .ibc-conn.on{display:block} .ibc-sec{padding:8px 12px 4px;font-size:11px;font-weight:800;text-transform:uppercase;letter-spacing:.5px;color:var(--mut)} .ibc-li mark,.ibc-pv mark{background:color-mix(in srgb,var(--blue) 22%,transparent);color:inherit;border-radius:3px} .ibc-tk.fail{color:#e5252a}.ibc-tk.fail svg{width:15px;height:15px} .ibc-retry{border:0;background:none;color:#e5252a;font-weight:700;font-size:12px;padding:0 4px;text-decoration:underline} .ibc-toast{position:fixed;right:18px;bottom:18px;z-index:79;width:310px;max-width:calc(100vw - 36px);display:flex;gap:11px;align-items:center;padding:11px 13px;border-radius:16px;text-align:left;cursor:pointer; border:1px solid var(--line);background:var(--card,#fff);color:var(--ink);box-shadow:0 18px 44px rgba(7,35,74,.24);animation:ibcCardIn .35s var(--ibc-ease)} .ibc-toast .mid{flex:1;min-width:0}.ibc-toast b{display:block;color:var(--navy);font-size:13px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap} .ibc-toast span.tx{display:block;color:var(--mut);font-size:12.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap} .ibc-toast .x{border:0;background:none;color:var(--mut);width:24px;height:24px;border-radius:8px} .ibc-toast[hidden]{display:none} .ibc-note{padding:18px 20px;color:var(--mut)} .ibc-bt{height:30px;padding:0 14px;border-radius:999px;border:1px solid var(--line);background:var(--card,#fff);color:var(--link,var(--blue));font-weight:650}.ibc-bt:hover{background:var(--tint)} @media(max-width:759px){.ibc [data-a=exp]{display:none}}"; document.head.appendChild(st);
  const ready = $(READY), bell = $('#bell'), anchor = bell || ready, btn = document.createElement('button');
  btn.className = 'bell ibc-btn'; btn.id = 'ibcBtn'; btn.type = 'button'; btn.title = 'Chat'; btn.setAttribute('aria-label', 'Chat'); btn.setAttribute('aria-haspopup', 'dialog'); btn.setAttribute('aria-expanded', 'false');
  btn.innerHTML = IC.chat.replace('<svg ', '<svg style="width:24px;height:24px" ') + '<span class="nb" id="ibcBadge" hidden>0</span>';
  if (anchor && anchor.parentNode) anchor.parentNode.insertBefore(btn, anchor); else document.body.appendChild(btn);
  const w = document.createElement('div');
  w.innerHTML = '<section class="ibc" id="ibc" data-v="aura" data-view="list" role="dialog" aria-label="Chat"><div class="ibc-body">' +
    '<div class="ibc-pl"><div class="ibc-hd"><h3>Messages</h3>' +
    '<button class="ibc-ib" id="ibcSnd" data-a="snd" aria-label="Message sound"></button><button class="ibc-ib" id="ibcDnd" data-a="dnd" aria-label="Do Not Disturb">' + IC.moon + '</button>' +
    '<button class="ibc-ib" data-a="new" title="New message" aria-label="New message">' + IC.plus + '</button><button class="ibc-ib" data-a="exp" title="Expand" aria-label="Expand">' + IC.exp + '</button><button class="ibc-ib" data-a="close" title="Close" aria-label="Close chat">' + IC.x + '</button></div>' +
    '<label class="ibc-srch">' + IC.search + '<input id="ibcQ" placeholder="Search people or messages" autocomplete="off" aria-label="Search people or messages"></label>' +
    '<div class="ibc-conn" id="ibcConn" role="status"></div><div class="ibc-fl" id="ibcFl"></div><div class="ibc-scr" id="ibcList"></div></div>' +
    '<div class="ibc-pr"><div class="ibc-th-hd" id="ibcHd"></div><div class="ibc-msgs" id="ibcMsgs"></div><div class="ibc-typing" id="ibcTy"></div>' +
    '<div class="ibc-comp" id="ibcComp"><div class="ibc-box"><textarea id="ibcTa" rows="1" maxlength="4000" placeholder="Write a message" aria-label="Write a message"></textarea></div><button class="ibc-send" id="ibcSend" aria-label="Send" disabled>' + IC.send + '</button></div></div>' +
    '</div></section><button class="ibc-toast" id="ibcToast" type="button" hidden></button><div id="ibcSr" aria-live="polite" style="position:absolute;left:-9999px;width:1px;height:1px;overflow:hidden"></div>';
  while (w.firstChild) document.body.appendChild(w.firstChild);
  document.addEventListener('click', click);
  $('#ibcQ').addEventListener('input', onSearch);
  $('#ibcTa').addEventListener('input', onInput);
  $('#ibcTa').addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); sendNow(); } });
  $('#ibcSend').addEventListener('click', sendNow);
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && S.open) closePanel(); });
  addEventListener('resize', () => { place(); render(); });
  const fc = () => { focusNow(); if (S.open && S.view === 'thread' && conv(S.cur) && document.hasFocus()) { markRead(conv(S.cur)); render(); } };
  addEventListener('focus', fc); addEventListener('blur', focusNow); document.addEventListener('visibilitychange', fc);
  S.ready = true; render();
}
function whenReady(cb) {
  const ok = () => { const e = $(READY); return e && !e.hidden; };
  if (ok()) return cb();
  const mo = new MutationObserver(() => { if (ok()) { mo.disconnect(); cb(); } });
  mo.observe(document.documentElement, { subtree: true, attributes: true, attributeFilter: ['hidden'], childList: true });
}
whenReady(async () => {
  try { S.cfg = await api('/config'); } catch (e) { return; }
  if (!S.cfg || !S.cfg.enabled) return;
  S.base = document.title; build(); connect();
});
})();
