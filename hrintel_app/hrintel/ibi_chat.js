/* IntelliBI Chat - the one window every portal loads (/ibi/chat.js). Byte-identical in every portal; no portal-specific code.
   It does nothing until the portal says chat is on for this person (GET <api>/config). Classes are all prefixed ibc-.
   data-csrf: the header name the portal wants on its POSTs. data-ready: the element that appears once the person is signed in.
   data-live: an element that is visible while the person is in a live session (pop-ups then hide all details and stay quiet). data-anchor: the header element the chat button goes in front of (default #bell). data-btn: the portal's own header-button class (default bell). */
(function () {
'use strict';
if (window.__ibiChat) return;
window.__ibiChat = 1;
const SC = document.currentScript, D = (SC && SC.dataset) || {};
const CSRF = D.csrf || 'x-ibi', READY = D.ready || '#who', API = D.api || '/api/chat', ANCHOR = D.anchor || '#bell', BTN = D.btn || 'bell', LIVE = D.live || '';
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
  min: sv('<path d="M6 14l6 6 6-6"/><path d="M12 20V4"/>'),
  chd: sv('<path d="m6 9 6 6 6-6"/>', 2.2),
  chr: sv('<path d="m9 6 6 6-6 6"/>', 2.2),
  chu: sv('<path d="m18 15-6-6-6 6"/>', 2.2),
  ok: sv('<path d="m5 12 4 4 10-10"/>', 2.4),
  gear: sv('<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>'),
  grp: sv('<path d="M17 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9.5" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8"/>'),
  mega: sv('<path d="m3 11 18-5v12L3 14z"/><path d="M11.6 16.8a3 3 0 1 1-5.8-1.6"/>'),
  bld: sv('<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M9 7h.01M15 7h.01M9 11h.01M15 11h.01M9 15h.01M15 15h.01"/>'),
  pin: sv('<path d="M12 17v5M9 3h6l-1 6 3 3v2H7v-2l3-3z"/>'),
  more: sv('<circle cx="12" cy="5" r="1.2"/><circle cx="12" cy="12" r="1.2"/><circle cx="12" cy="19" r="1.2"/>', 2.6),
  edit: sv('<path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>'),
  trash: sv('<path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14M10 11v6M14 11v6"/>'),
  info: sv('<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>', 2.2),
  clip: sv('<path d="m21.4 11.1-9.2 9.2a6 6 0 0 1-8.5-8.5l9.2-9.2a4 4 0 0 1 5.7 5.7l-9.2 9.2a2 2 0 0 1-2.8-2.8l8.5-8.5"/>'),
  file: sv('<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>'),
  dl: sv('<path d="M12 3v12m0 0 4-4m-4 4-4-4M5 21h14"/>', 2.2),
  shield: sv('<path d="M12 3 5 6v6c0 4.5 3 8 7 9 4-1 7-4.5 7-9V6z"/><path d="m9 12 2 2 4-4"/>'),
  belloff: sv('<path d="M6 8a6 6 0 0 1 9-5.2M18 8c0 4 1 6.5 2 8M3 17s3-2 3-9M10.3 21a1.94 1.94 0 0 0 3.4 0M2 2l20 20"/>')
};
const freshS = () => ({
  cfg: null, ws: null, up: false, stopped: false, delay: 1000, me: null, convs: new Map(), prefs: { sound: true, dnd: false, dnd_from: '', dnd_to: '', preview: 'full', badge_only: false },
  N: {}, dis: {}, pics: new Map(), picAsk: new Set(), settle: 25, live: false, qr: null, qrText: '', exp: false, rendered: new Set(), nzHover: false, setOpen: false, picErr: '', picBusy: false,
  open: false, x: false, view: 'list', cur: null, q: '', newMode: false, res: { people: [], msgs: [], q: '' }, typing: {}, pq: '', timers: {}, lastSound: 0, base: document.title, toast: null, toastT: 0, sr: '', people: {}, limits: { edit_s: 900, delete_s: 86400, group_max: 50, pin_max: 5 }, ng: null, info: false, menu: 0, edit: 0, delc: 0, pinsOpen: false, addq: '', addRes: [], mn: null, tnote: '', files: { on: false, max: 0, scan: false }, comp: { year: 0, authority: false, approver: false, pending: 0 }, exp: { mine: [], pending: [] }, cnote: '', xready: null, cSel: [], cRes: [], cq: '', compOpen: false, cpBuilt: false, ups: {}, noticeView: false
});
let S = freshS();
const uid = () => (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random().toString(16).slice(2)).slice(0, 40);
const nowS = () => Math.floor(Date.now() / 1000);
async function api(path, body) {
  const r = await fetch(API + path, { method: body ? 'POST' : 'GET', credentials: 'same-origin', headers: Object.assign({ 'content-type': 'application/json' }, body ? { [CSRF]: '1' } : {}), body: body ? JSON.stringify(body) : undefined });
  if (!r.ok) throw new Error(String(r.status));
  return r.json();
}
const hue = id => { let h = 0; for (const c of String(id)) h = (h * 31 + c.charCodeAt(0)) % 360; return h; };
const ini = n => String(n || '?').split(/\s+/).filter(Boolean).map(w => w[0]).slice(0, 2).join('').toUpperCase();
const oodate = u => { if (!u) return ''; const d = new Date(u + 'T00:00:00'); return isNaN(d) ? '' : d.toLocaleDateString(undefined, { weekday: 'short' }) + ' ' + d.getDate() + ' ' + d.toLocaleDateString(undefined, { month: 'short' }); };
const oolabel = p => p && p.ooo ? 'Out of office' + (p.ooo.until ? ' until ' + oodate(p.ooo.until) : '') : '';
function avatar(p, s, pr) {
  p = p || { id: '', name: '?' };
  if (p.group) { const bg = p.kind === 'announce' ? 'linear-gradient(135deg,#e5832b,#c2410c)' : p.kind === 'dept' ? 'linear-gradient(135deg,#0f766e,#115e59)' : 'hsl(' + hue(p.id) + ' 52% 36%)'; return '<span class="ibc-av grp" style="--s:' + s + 'px;background:' + bg + '">' + (p.kind === 'announce' ? IC.mega : p.kind === 'dept' ? IC.bld : IC.grp) + '</span>'; }
  const pc = p.pic ? S.pics.get(p.id) : null, img = pc && pc.ts === p.pic;
  return '<span class="ibc-av" style="--s:' + s + 'px;background:hsl(' + hue(p.id) + ' 52% 36%)">' + (img ? '<img alt="" src="' + esc(pc.url) + '">' : esc(ini(p.name))) + (pr === false ? '' : '<i class="pr ' + (p.ooo ? 'ooo' : p.on ? 'on' : 'off') + '"' + (p.ooo ? ' title="' + esc(oolabel(p)) + '"' : '') + '></i>') + '</span>';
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
const reg = p => { if (p && p.id) { const cur = S.people[p.id] = Object.assign(S.people[p.id] || {}, p); if (p.name && !p.ooo) delete cur.ooo; } };
const who = id => (S.me && id === S.me.id) ? S.me : (S.people[id] || { id, name: 'Colleague' });
const isGrp = c => !!c && !!c.kind && c.kind !== 'dm';
const fname = n => String(n || '').split(/\s+/)[0];
function mkConv(o) {
  (o.members || []).forEach(reg);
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
  if (real.length) { const l = real[real.length - 1]; c.last = { from: l.from, text: l.deleted ? '' : l.text, ts: l.ts, seq: l.seq, deleted: !!l.deleted, sys: !!l.sys, file: l.file && !l.deleted ? l.file.name : '' }; c.last_seq = Math.max(c.last_seq, l.seq); }
}
function tick(c, m) {
  if (m.st === 'pn') return '<span class="ibc-tk" title="Sending">' + IC.clk + '</span>';
  if (m.st === 'fail') return '<span class="ibc-tk fail" title="Not sent">' + IC.bad + '</span>';
  if (c.kind === 'dept' || c.kind === 'announce') return '';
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
  S.stopped = true; clearInterval(S.timers.settle); clearInterval(S.timers.avoid); clearInterval(S.timers.ping); clearInterval(S.timers.renew); clearTimeout(S.timers.re);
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
      S.up = true; S.delay = 1000; S.me = f.me; S.prefs = Object.assign(S.prefs, f.prefs || {}); S.dis = f.dismissed || {}; S.settle = f.settle || 25; S.limits = Object.assign(S.limits, f.limits || {}); S.files = f.files || S.files; S.comp = f.compliance || S.comp; setConn('up');
      const ids = new Set();
      (f.convs || []).forEach(c => { ids.add(c.id); const o = mkConv(c); if (c.last && !o.msgs.length) { /* list preview only */ } });
      S.convs.forEach((c, id) => { if (!ids.has(id) && c.msgs.every(m => m.st !== 'pn')) S.convs.delete(id); });
      clearInterval(S.timers.ping); S.timers.ping = setInterval(() => tx({ t: 'ping' }), 25000);
      clearInterval(S.timers.renew); S.timers.renew = setInterval(renew, 15 * 60000);
      focusNow();
      S.convs.forEach(c => {                 // catch up on what was missed, then send what could not be sent
        if (c.loaded) tx({ t: 'since', conv: c.id, after: c.msgs.reduce((a, m) => (m.seq !== Infinity ? Math.max(a, m.seq) : a), 0) });
        c.msgs.filter(m => (m.st === 'pn' || m.st === 'fail') && !m.nofile && !(m.file && !m.fid)).forEach(m => { m.st = 'pn'; tx({ t: 'send', conv: c.id, cid: m.cid, text: m.text, mentions: m.mentions, file: m.fid || '' }); });
      });
      if (S.cur && S.open && conv(S.cur)) markRead(conv(S.cur));
      S.convs.forEach(c => { if (c.unread > 0 && !S.N[c.id]) S.N[c.id] = { state: 'bubble', at: Date.now() }; });   // unread from before this page: a small bubble, never a loud card
      render(); break;
    }
    case 'pong': case 'renewed': break;
    case 'filetoken': if (f.kind === 'up') startUpload(f.ref, f.token); else startDownload(f.id, f.token); break;
    case 'exports': S.exp = { mine: f.mine || [], pending: f.pending || [] }; S.comp.year = f.year != null ? f.year : S.comp.year; S.comp.pending = S.exp.pending.length; if (f.note) { S.cnote = f.note; S.cSel = []; S.cRes = []; S.cpReset = true; } render(); break;
    case 'exportpending': S.comp.pending = f.count; if (S.compOpen) tx({ t: 'export_list' }); render(); break;
    case 'export_ready': S.xready = f; renderComp(); break;
    case 'conv': { if (f.conv) { mkConv(f.conv); render(); } break; }
    case 'convgone': { S.convs.delete(f.conv); delete S.N[f.conv]; if (S.cur === f.conv) { S.cur = null; S.view = 'list'; S.info = false; } render(); break; }
    case 'edited': { const c = conv(f.conv); if (c) { const m = c.msgs.find(x => x.seq === f.seq); if (m) { m.text = f.text; m.edited = f.edited; } if (c.last && c.last.seq === f.seq) c.last.text = f.text; (c.pins || []).forEach(q => { if (q.seq === f.seq) q.text = f.text; }); render(); } break; }
    case 'deleted': { const c = conv(f.conv); if (c) { const m = c.msgs.find(x => x.seq === f.seq); if (m) { m.deleted = true; m.text = ''; } if (c.last && c.last.seq === f.seq) { c.last.deleted = true; c.last.text = ''; } c.pins = (c.pins || []).filter(q => q.seq !== f.seq); if (S.edit === f.seq) S.edit = 0; render(); } break; }
    case 'pins': { const c = conv(f.conv); if (c) { c.pins = f.pins || []; render(); } break; }
    case 'msg': incoming(f); break;
    case 'ack': { const c = conv(f.conv); if (c) { const m = c.msgs.find(x => x.cid === f.cid); if (m) { m.seq = f.seq; m.id = f.id; m.ts = f.ts; m.st = ''; } c.last_seq = Math.max(c.last_seq, f.seq); c.read_seq = Math.max(c.read_seq, f.seq); addMsg(c, m || { cid: f.cid, seq: f.seq, ts: f.ts, from: S.me.id, text: '' }); render(); } break; }
    case 'receipt': { const c = conv(f.conv); if (c) { if (f.kind === 'read') { c.peer_read = Math.max(c.peer_read, f.seq); c.peer_delivered = Math.max(c.peer_delivered, f.seq); } else c.peer_delivered = Math.max(c.peer_delivered, f.seq); render(); } break; }
    case 'readsync': { const c = conv(f.conv); if (c) { c.read_seq = Math.max(c.read_seq, f.seq); const was = c.unread; c.unread = f.unread; if (!c.unread && S.N[c.id]) { delete S.N[c.id]; if (was > 0) { S.sync = Date.now() + 3000; S.syncTxt = 'Read in another window'; setTimeout(renderZone, 3100); } } render(); } break; }
    case 'typing': { const c = conv(f.conv); if (c) { clearTimeout(S.typing[c.id]); S.typing[c.id] = setTimeout(() => { delete S.typing[c.id]; render(); }, 4000); render(); } break; }
    case 'presence': { S.convs.forEach(c => { if (c.peer && c.peer.id === f.emp) { c.peer.on = f.on; c.peer.seen = f.seen; } }); if (S.people[f.emp]) { S.people[f.emp].on = f.on; S.people[f.emp].seen = f.seen; } render(); break; }
    case 'opened': { if (f.conv) { const c = mkConv(f.conv); if (S.pendingOpen === f.ref) { S.pendingOpen = null; openConv(c.id); } else render(); } break; }
    case 'history': { const c = conv(f.conv); if (c) { const box = $('#ibcMsgs'), h0 = box ? box.scrollHeight : 0, keep = S.older; Object.keys(f.people || {}).forEach(id => reg(f.people[id])); (f.msgs || []).forEach(m => addMsg(c, m)); c.more = !!f.more; c.loaded = true; S.older = false; render(); if (keep && box) { const b2 = $('#ibcMsgs'); b2.scrollTop = b2.scrollHeight - h0; } } break; }
    case 'since': { const c = conv(f.conv); if (c) { Object.keys(f.people || {}).forEach(id => reg(f.people[id])); (f.msgs || []).forEach(m => addMsg(c, m)); if (S.open && S.cur === c.id) markRead(c); render(); } break; }
    case 'results': if (f.q === S.q.trim().slice(0, 100)) { S.res.msgs = f.items || []; render(); } break;
    case 'people': if (f.ref === 'pc' + S.cq && S.compOpen) { S.cRes = f.items || []; renderComp(); } else if (f.ref === 'p' + S.pq) { S.res.people = f.items || []; render(); } else if (f.ref === 'pa' + S.addq) { S.addRes = f.items || []; renderInfo(); } break;
    case 'prefs': S.prefs = Object.assign(S.prefs, f.prefs); render(); break;
    case 'ooo': {
      const set = o => { if (f.ooo) o.ooo = f.ooo; else delete o.ooo; };
      S.convs.forEach(c => { if (c.peer && c.peer.id === f.emp) set(c.peer); (c.members || []).forEach(m => { if (m.id === f.emp) set(m); }); });
      if (S.people[f.emp]) set(S.people[f.emp]);
      if (S.me && S.me.id === f.emp) { set(S.me); S.ood = null; S.ooErr = ''; }
      render(); break;
    }
    case 'dismissed': { S.dis[f.conv] = Math.max(S.dis[f.conv] || 0, f.seq || 0); renderZone(); break; }
    case 'pics': { Object.keys(f.items || {}).forEach(id => S.pics.set(id, f.items[id])); render(); break; }
    case 'avatar': {
      if (S.me && f.emp === S.me.id) { S.me.pic = f.pic; S.picBusy = false; S.picErr = ''; if (!f.pic) S.pics.delete(f.emp); }
      S.convs.forEach(c => { if (c.peer && c.peer.id === f.emp) c.peer.pic = f.pic; });
      if (!f.pic) S.pics.delete(f.emp);
      render(); break;
    }
    case 'muted': { const c = conv(f.conv); if (c) { c.mute = !!f.on; render(); } break; }
    case 'error': {
      if (/^export_/.test(f.ref || '')) { S.cnote = f.text || 'That did not work.'; renderComp(); return; }
      if (f.ref === 'ooo') { S.ooErr = f.text || 'That did not work.'; render(); return; }
      if (f.ref === 'av') { S.picBusy = false; S.picErr = f.text || 'That picture could not be used.'; }
      if (f.cid) { S.convs.forEach(c => c.msgs.forEach(m => { if (m.cid === f.cid && m.st === 'pn') { m.st = 'fail'; m.err = f.text; } })); }
      else if (f.text) { if (S.view === 'thread' || S.info) { S.tnote = f.text; clearTimeout(S.timers.tn); S.timers.tn = setTimeout(() => { S.tnote = ''; render(); }, 6000); } else S.note = f.text; }
      render(); break;
    }
    case 'bye': if (f.why === 'auth' || f.why === 'not-eligible' || f.why === 'signed-out') { S.ws && S.ws.close(); setTimeout(async () => { try { const t = await api('/ticket', {}); if (t && t.ok) { S.stopped = false; connect(); } else stop(t && t.why); } catch (e) { later(); } }, 1500); } break;
    default: break;
  }
}
function incoming(f) {
  let c = conv(f.conv);
  reg(f.card);
  if (!c) c = mkConv({ id: f.conv, peer: Object.assign({ on: true }, f.card || { id: f.from, name: f.from }), last_seq: 0 });
  const dup = c.msgs.some(m => m.seq === f.seq);
  addMsg(c, { seq: f.seq, id: f.id, cid: f.cid, from: f.from, text: f.text, ts: f.ts, file: f.file, sys: !!f.sys, edited: f.edited || 0, deleted: !!f.deleted, mentions: f.mentions || [] });
  if (f.from === S.me.id) { c.read_seq = Math.max(c.read_seq, f.seq); render(); return; }
  if (dup) return;
  if (f.sys) { if (S.open && S.cur === c.id) markRead(c); render(); return; }
  clearTimeout(S.typing[c.id]); delete S.typing[c.id];
  const looking = S.open && S.cur === c.id && S.view === 'thread' && document.hasFocus() && !document.hidden;
  if (looking) markRead(c); else c.unread = (c.unread || 0) + 1;
  if (!looking) notify(c, f);
  else if (f.mentioned) { /* already looking at it */ }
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
  if ((c.mute && !f.mentioned) || inDnd()) return;
  const pv = priv(), name = c.peer ? c.peer.name : '';
  if (f.present && S.prefs.sound && !S.live) { chime(); S.chimed = (S.chimed || 0) + 1; }
  S.sr = pv === 'hidden' ? 'You have a new message' : (f.mentioned ? 'You were mentioned in ' : 'New message from ') + name;
  S.N[c.id] = { state: 'card', at: Date.now(), mention: !!f.mentioned };         // a new message brings the pop-up back, even after it was dismissed (the server only remembers up to the dismissed message)
  const b = $('#ibcBtn'); if (b) { b.classList.remove('pulse'); void b.offsetWidth; b.classList.add('pulse'); }
}
const priv = () => (S.live ? 'hidden' : (S.prefs.preview || 'full'));

/* ------------------------------------------------------------------ pop-up: a card on arrival, a small bubble after the settle time, never closes by itself */
const lastIn = c => {
  const me = S.me && S.me.id;
  if (c.last && c.last.from !== me && !c.last.sys && !c.last.deleted) return c.last;
  for (let i = c.msgs.length - 1; i >= 0; i--) if (c.msgs[i].from !== me && c.msgs[i].seq !== Infinity && !c.msgs[i].sys && !c.msgs[i].deleted) return c.msgs[i];
  return c.last || { text: '', ts: nowS() };
};
const clip = t => { t = String(t || '').replace(/\s+/g, ' ').trim(); return t.length > 140 ? t.slice(0, 137) + '…' : t; };
function groups() {
  if (S.prefs.badge_only || inDnd()) return [];
  const out = [];
  S.convs.forEach(c => { const n = S.N[c.id]; if (n && n.state !== 'hidden' && c.unread > 0 && (!c.mute || n.mention) && c.last_seq > (S.dis[c.id] || 0)) out.push({ c, n }); });
  return out.sort((a, b) => b.n.at - a.n.at);
}
const pName = c => priv() === 'hidden' ? 'IntelliBI Chat' : esc(c.peer ? c.peer.name : '');
const pAv = (c, s, pr) => priv() === 'hidden' ? '<span class="ibc-av" style="--s:' + s + 'px;background:var(--navy-bg,var(--navy))">' + IC.chat + '</span>' : avatar(c.peer, s, pr);
function pPrev(c) { const p = priv(); return p === 'full' ? (isGrp(c) && lastIn(c).from ? esc(fname(who(lastIn(c).from).name)) + ': ' : '') + esc(clip(lastIn(c).text || (lastIn(c).file ? 'Sent a file' + (typeof lastIn(c).file === 'string' ? ': ' + lastIn(c).file : lastIn(c).file.name ? ': ' + lastIn(c).file.name : '') : ''))) : p === 'sender' ? 'Sent you a message' : 'You have a new message'; }
const k = (key, cls) => { const fresh = !S.rendered.has(key); S.rendered.add(key); return fresh ? cls + ' in' : cls; };
function cardHtml(gs) {
  const top = gs[0], c = top.c, tot = gs.reduce((a, g) => a + g.c.unread, 0), multi = gs.length > 1, first = x => esc(((x.peer && x.peer.name) || '').split(' ')[0]);
  const names = gs.slice(1).map(g => priv() === 'hidden' ? '' : first(g.c)).filter(Boolean).join(', ');
  const elapsed = Math.max(0, (Date.now() - top.n.at) / 1000).toFixed(1);
  return '<div class="ibc-deck ' + (multi ? 'multi' : '') + ' ' + (gs.length > 2 ? 'm3' : '') + '"><div class="' + k('card:' + c.id + ':' + tot, 'ibc-card') + '" data-z="open:' + esc(c.id) + '" role="status" aria-live="polite" tabindex="0" aria-label="New message from ' + esc(priv() === 'hidden' ? 'a colleague' : (c.peer && c.peer.name)) + '">' +
    '<div class="r1"><span class="ibc-avw">' + pAv(c, 46, true) + (c.unread > 1 ? '<b class="ibc-cnt">' + c.unread + '</b>' : '') + '</span><div class="tx"><div class="nm"><b>' + pName(c) + '</b><span>· ' + ago(lastIn(c).ts) + '</span></div><div class="pv">' + pPrev(c) + '</div></div></div>' +
    '<div class="cl"><button type="button" data-z="min" aria-label="Minimise to a small bubble" title="Minimise">' + IC.min + '</button><button type="button" data-z="dismiss" aria-label="Dismiss (the unread badge stays)" title="Dismiss. The unread badge stays.">' + IC.x + '</button></div>' +
    (multi ? '<button type="button" class="ibc-more" data-z="list"><span>+' + (gs.length - 1) + ' more' + (names ? ': ' + names : '') + ' · ' + tot + ' unread</span>' + IC.chd + '</button>' : '') +
    (S.qr === c.id ? '<div class="ibc-qr"><input id="qrIn" data-z="stop" maxlength="4000" placeholder="Reply to ' + esc(priv() === 'hidden' ? 'message' : ((c.peer && c.peer.name) || '').split(' ')[0]) + '…" value="' + esc(S.qrText) + '" aria-label="Quick reply"><button type="button" class="ibc-send" data-z="sendqr:' + esc(c.id) + '" aria-label="Send reply">' + IC.send + '</button></div>'
      : '<div class="ibc-acts"><button type="button" class="ibc-bt pri" data-z="open:' + esc(c.id) + '">Open chat</button><button type="button" class="ibc-bt" data-z="reply:' + esc(c.id) + '">Reply</button><button type="button" class="ibc-bt gh" data-z="read:' + esc(c.id) + '">Mark as read</button></div>') +
    '<i class="ibc-bar" style="animation-delay:-' + elapsed + 's"></i></div></div>';
}
function listCardHtml(gs) {
  const tot = gs.reduce((a, g) => a + g.c.unread, 0);
  return '<div class="' + k('lst', 'ibc-card lst') + '" role="status" aria-live="polite"><div class="lh"><b>' + tot + ' unread · ' + gs.length + ' conversation' + (gs.length > 1 ? 's' : '') + '</b><button type="button" class="ibc-bt gh" data-z="readall">Mark all read</button><button type="button" class="ibc-ib" data-z="list" aria-label="Collapse">' + IC.chd + '</button></div>' +
    '<div class="lr">' + gs.map(g => '<div class="ibc-lrow" data-z="open:' + esc(g.c.id) + '" tabindex="0">' + pAv(g.c, 36, false) + '<span class="mid"><b>' + pName(g.c) + (g.c.unread > 1 ? '<span class="ibc-up">' + g.c.unread + '</span>' : '') + '</b><span class="p">' + pPrev(g.c) + '</span></span>' +
      '<button type="button" class="ibc-ib" data-z="read:' + esc(g.c.id) + '" aria-label="Mark as read" title="Mark as read">' + IC.ok + '</button><button type="button" class="ibc-ib" data-z="dismiss1:' + esc(g.c.id) + '" aria-label="Dismiss" title="Dismiss">' + IC.x + '</button></div>').join('') + '</div></div>';
}
function clusterHtml(gs) {
  const tot = gs.reduce((a, g) => a + g.c.unread, 0);
  const lbl = priv() === 'hidden' ? tot + ' new message' + (tot > 1 ? 's' : '') : gs.length === 1 ? esc(gs[0].c.peer && gs[0].c.peer.name) + (tot > 1 ? ' · ' + tot + ' messages' : '') : gs.length + ' conversations · ' + tot + ' unread';
  return '<button type="button" class="' + k('cl:' + gs.length + ':' + tot, 'ibc-cl') + '" data-z="expandb" aria-label="Show ' + tot + ' unread message' + (tot > 1 ? 's' : '') + '"><span class="ibc-avs">' + gs.slice(0, 3).map(g => pAv(g.c, 30, false)).join('') + '</span><span class="lbl">' + lbl + '</span><span class="ibc-up">' + tot + '</span>' + IC.chu + '</button>';
}
function renderZone() {
  const nz = $('#ibcNz'); if (!nz || !S.ready) return;
  nz.classList.toggle('hide', S.open); nz.style.setProperty('--ibc-settle', S.settle + 's');
  const vis = groups(), out = [];                          // DOM order is bottom to top (the zone is column-reverse)
  if (S.live && vis.length) { const tot = vis.reduce((a, g) => a + g.c.unread, 0); out.push('<button type="button" class="' + k('qt:' + tot, 'ibc-cl quiet') + '" data-z="openlist"><i></i>' + tot + ' unread message' + (tot > 1 ? 's' : '') + ' · quiet during live counselling</button>'); }
  else if (vis.length) {
    const cards = vis.filter(g => g.n.state === 'card'), bubs = vis.filter(g => g.n.state === 'bubble');
    if (bubs.length) out.push(clusterHtml(bubs));
    if (cards.length) out.push(S.exp && cards.length > 1 ? listCardHtml(cards) : cardHtml(cards));
  }
  if (S.sync && S.sync > Date.now()) out.push('<span class="ibc-sync" role="status">' + IC.ok + esc(S.syncTxt) + '</span>');
  const html = out.join(''); if (nz._h === html) return; nz._h = html; nz.innerHTML = html;
  S.rendered.forEach(x => { if (!html.includes(x.slice(0, 12))) S.rendered.delete(x); });
  const qi = $('#qrIn'); if (qi && S.qr) { qi.focus(); qi.setSelectionRange(qi.value.length, qi.value.length); }
}
function leave(fn) { const nz = $('#ibcNz'), els = nz ? [...nz.children].filter(e => !e.classList.contains('ibc-sync')) : []; if (!els.length || matchMedia('(prefers-reduced-motion:reduce)').matches) { fn(); return; } els.forEach(e => e.classList.add('out')); setTimeout(fn, 290); }
function dismissConv(id) { const c = conv(id); if (!c) return; S.dis[id] = Math.max(S.dis[id] || 0, c.last_seq); if (S.N[id]) S.N[id].state = 'hidden'; tx({ t: 'dismiss', conv: id, seq: c.last_seq }); }
function zoneAct(z, e) {
  const i = z.indexOf(':'), a = i < 0 ? z : z.slice(0, i), id = i < 0 ? '' : z.slice(i + 1);
  if (a === 'stop') return;
  if (a === 'open') { openConv(id); }
  else if (a === 'read') { e && e.stopPropagation(); leave(() => { const c = conv(id); if (c) markRead(c); delete S.N[id]; render(); }); }
  else if (a === 'readall') { leave(() => { groups().forEach(g => { markRead(g.c); delete S.N[g.c.id]; }); render(); }); }
  else if (a === 'dismiss' || a === 'dismiss1') { leave(() => { (a === 'dismiss1' ? [id] : groups().map(g => g.c.id)).forEach(dismissConv); S.qr = null; renderZone(); }); }
  else if (a === 'min') { leave(() => { Object.keys(S.N).forEach(x => { if (S.N[x].state === 'card') S.N[x].state = 'bubble'; }); S.exp = false; S.qr = null; renderZone(); }); }
  else if (a === 'expandb') { Object.keys(S.N).forEach(x => { if (S.N[x].state === 'bubble') { S.N[x].state = 'card'; S.N[x].at = Date.now(); } }); renderZone(); }
  else if (a === 'list') { S.exp = !S.exp; renderZone(); }
  else if (a === 'reply') { e && e.stopPropagation(); S.qr = id; S.qrText = ''; if (S.N[id]) S.N[id].at = Date.now(); renderZone(); }
  else if (a === 'sendqr') {
    e && e.stopPropagation(); const c = conv(id), t = (($('#qrIn') || {}).value || '').trim(); if (!c || !t) return;
    const m = { cid: uid(), from: S.me.id, text: t, ts: nowS(), seq: Infinity, st: 'pn' }; addMsgLocal(c, m);
    if (!tx({ t: 'send', conv: c.id, cid: m.cid, text: t })) { m.st = 'fail'; }
    S.qr = null; S.qrText = '';
    leave(() => { markRead(c); delete S.N[id]; S.sync = Date.now() + 3000; S.syncTxt = 'Reply sent'; setTimeout(renderZone, 3100); render(); });
  }
  else if (a === 'openlist') { openPanel(); }
}
/* a card shrinks to a bubble after the settle time (paused while the pointer is on it or a reply is being typed) */
function settleTick() {
  let ch = false; const lim = S.settle * 1000;
  Object.keys(S.N).forEach(id => { const n = S.N[id]; if (n.state !== 'card') return; if (S.nzHover || S.qr === id) { n.at += 1000; return; } if (Date.now() - n.at > lim) { n.state = 'bubble'; ch = true; } });
  if (ch) { S.exp = false; renderZone(); }
}
/* keep clear of page buttons, forms and other pop-ups: elements a portal tags ibc-avoid push the zone up */
let lastAv = -1;
function avoid() {
  const nz = $('#ibcNz'); if (!nz) return; let h = 18; const vh = innerHeight, vw = innerWidth;
  document.querySelectorAll('.ibc-avoid').forEach(el => { if (getComputedStyle(el).display === 'none') return; const r = el.getBoundingClientRect(); if (r.width && r.right > vw - 380 && r.top < vh && r.bottom > vh * .35) h = Math.max(h, Math.round(vh - r.top + 10)); });
  if (h !== lastAv) { lastAv = h; nz.style.bottom = h + 'px'; }
}
function liveCheck() { const on = !!LIVE && !!$(LIVE) && !!($(LIVE).offsetParent || $(LIVE).getClientRects().length); if (on !== S.live) { S.live = on; if (S.ready) render(); } }

/* ------------------------------------------------------------------ profile picture and personal settings */
function needPics() {
  const want = []; const add = p => { if (p && p.pic && !(S.pics.get(p.id) && S.pics.get(p.id).ts === p.pic) && !S.picAsk.has(p.id + ':' + p.pic)) { S.picAsk.add(p.id + ':' + p.pic); want.push(p.id); } };
  add(S.me); S.convs.forEach(c => add(c.peer)); S.res.people.forEach(add);
  if (want.length) tx({ t: 'pics', ids: want.slice(0, 30) });
}
function oopanel() {
  const m = S.me || {}, o = m.ooo, manual = !!(o && o.src === 'manual');
  const d = S.ood || (S.ood = { on: manual, until: manual ? (o.until || '') : '', note: manual ? (o.note || '') : '' });
  const today = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  return '<h4>Out of office</h4>' +
    (o && o.src === 'auto' && !manual ? '<div class="hint">HR shows you as out of office because you are on leave and have not punched in. It clears when you punch in.</div>' : '') +
    '<div class="r"><span class="l"><label for="ibcOoOn">Show me as out of office</label>' + tip('Everyone sees a purple dot and "Out of office" next to your name. They can still message you.') + '</span><input type="checkbox" class="sw" id="ibcOoOn"' + (d.on ? ' checked' : '') + '></div>' +
    (d.on ? '<div class="oo"><label for="ibcOoU">Until</label><input type="date" id="ibcOoU" min="' + today + '" value="' + esc(d.until) + '" title="Last day away (optional)"><span class="brk"></span>' +
      '<input id="ibcOoN" class="oon" maxlength="80" placeholder="Short note, e.g. Back on Monday" aria-label="Out of office note" value="' + esc(d.note) + '">' +
      '<button type="button" class="ibc-bt pri" data-a="oosave">Save</button></div>' : '') +
    (S.ooErr ? '<div class="err" role="alert">' + esc(S.ooErr) + '</div>' : '');
}
/* 30-Dec-2026: Settings is its own compact view (title + back in the window header, no search box): one line per setting,
   switches, and the explanations behind an info icon (hover, keyboard focus or tap) with their wording unchanged. Every
   setting, id and stored value is as before; the yearly compliance count stays on screen. */
const tip = t => '<button type="button" class="ibc-i" data-tip="' + esc(t) + '" aria-label="' + esc(t) + '">' + IC.info + '</button>';
function panelSet() {
  const pv = S.prefs.preview || 'full', me = S.me || {}, sw = (id, on) => '<input type="checkbox" class="sw" id="' + id + '"' + (on ? ' checked' : '') + '>';
  return '<div class="ibc-set"><div class="me">' + avatar(me, 44, false) + '<div class="nm"><b>' + esc(me.name || '') + '</b><span>' + esc(me.desig || '') + '</span></div>' +
    '<button type="button" class="ibc-lk" data-a="pick">' + (me.pic ? 'Change picture' : 'Add picture') + '</button>' + (me.pic ? '<button type="button" class="ibc-lk" data-a="nopic">Remove</button>' : '') +
    tip('A small square picture. Only people you chat with see it; it is kept with the chat, not in HR records.') +
    '<input type="file" id="ibcFile" accept="image/png,image/jpeg,image/webp" hidden></div>' + (S.picBusy ? '<span class="hint">Saving…</span>' : '') + (S.picErr ? '<div class="err" role="alert">' + esc(S.picErr) + '</div>' : '') +
    '<h4>Notifications</h4><label class="r"><span class="l">Do Not Disturb</span>' + sw('ibcDN', S.prefs.dnd) + '</label>' +
    '<label class="r"><span class="l">Message sound</span>' + sw('ibcSD', S.prefs.sound) + '</label>' +
    '<label class="r"><span class="l">Badge only, no pop-ups</span>' + sw('ibcBO', S.prefs.badge_only) + '</label>' +
    '<div class="r"><span class="l"><label for="ibcPV">Pop-up preview</label>' + tip('During live counselling, details are always hidden and pop-ups stay quiet.') + '</span><select id="ibcPV"><option value="full"' + (pv === 'full' ? ' selected' : '') + '>Sender and message</option><option value="sender"' + (pv === 'sender' ? ' selected' : '') + '>Sender only</option><option value="hidden"' + (pv === 'hidden' ? ' selected' : '') + '>Hide all details</option></select></div>' +
    oopanel() +
    '<h4>Privacy</h4><div class="r"><span class="l">Compliance access' + tip('Private messages opened for compliance this year. Each needs a Director, a written reason, and is logged.') + '</span><b class="cnt">' + (S.comp.year || 0) + ' time' + (S.comp.year === 1 ? '' : 's') + ' this year</b></div>' +
    '<button type="button" class="r nav" data-a="noticev"><span class="l">Chat notice</span>' + IC.chr + '</button>' +
    (S.comp.approver ? '<button type="button" class="r nav" data-a="comp"><span class="l">Compliance exports' + (S.comp.pending ? ' (' + S.comp.pending + ' waiting)' : '') + '</span>' + IC.chr + '</button>' : '') + '</div>';
}
const NOTICE = '<h3>' + IC.shield + 'Before you start</h3><p>IntelliBI chat is for work. Your messages are private to the people in the conversation; nobody reads them inside the product.</p>' +
  '<p>Messages and files are kept for <b>3 years</b> and then removed automatically.</p>' +
  '<p>When you <b>delete a message for everyone</b>, or <b>edit</b> one, the old text disappears from every screen but stays hidden in protected storage for the same 3 years.</p>' +
  '<p>It can be read only through a <b>compliance export</b>. That needs a Director, a written reason, and a second approver when the Director is in the conversation. Every export is logged, and the yearly count is shown in your chat settings.</p>' +
  '<p>Files are scanned for viruses before they are sent. The Internal Communication Policy (HRIntel, Company Policies) applies to all chat.</p>';
function renderNotice() {
  const el = $('#ibcNotice'); if (!el) return; const need = !!S.up && !S.prefs.notice, show = need || S.noticeView; el.hidden = !show;
  if (show) el.innerHTML = '<div class="nb">' + NOTICE + (need ? '<button type="button" class="ibc-bt pri" data-a="notice">I understand and agree</button>' : '<button type="button" class="ibc-bt pri" data-a="noticex">Close</button>') + '</div>';
}
const cpDate = (v, end) => { if (!v) return 0; const d = new Date(v + 'T' + (end ? '23:59:59' : '00:00:00')); return Math.floor(d.getTime() / 1000) || 0; };
function sendExport() {
  if (!S.cSel.length) { S.cnote = 'Choose a person first (two people for the private chat between them).'; renderComp(); return; }
  tx({ t: 'export_request', kind: S.cSel.length === 2 ? 'pair' : 'person', value: S.cSel.join(','), from: cpDate($('#ibcCf').value), to: cpDate($('#ibcCt').value, true), reason: $('#ibcCr').value });
}
const stLabel = r => ({ pending: 'Waiting for a second approver', approved: 'Approved. Ready to prepare until ' + new Date((r.expires || 0) * 1000).toLocaleDateString(), prepared: 'Prepared', denied: 'Declined' + (r.note ? ': ' + r.note : ''), expired: 'Approval expired' }[r.status] || r.status);
function renderComp() {
  const el = $('#ibcCp'), lst = $('#ibcList'); if (!el) return;
  el.hidden = !S.compOpen; if (lst) lst.style.display = S.compOpen ? 'none' : ''; if (!S.compOpen) return;
  if (!S.cpBuilt) {
    S.cpBuilt = true;
    el.innerHTML = '<div class="cph"><button type="button" class="ibc-ib" data-a="compx" aria-label="Back">' + IC.back + '</button><b>Compliance exports</b></div><div class="cpb">' +
      '<p class="hint r">Exports need a written reason and are logged.' + tip('Private conversations are never read inside chat. An export needs a written reason, is logged, and is counted in the yearly total every employee can see. If you are in the conversation, another Director must approve.') + '</p>' +
      '<div class="cn" id="ibcCpNote" role="status"></div><div id="ibcCpPend"></div>' +
      (S.comp.authority ? '<div class="ibc-sec">New request</div><input id="ibcCq" placeholder="Search for a person" autocomplete="off" aria-label="Search for a person"><div id="ibcCres"></div><div class="chips" id="ibcCsel"></div>' +
        '<div class="dr"><label>From <input type="date" id="ibcCf"></label><label>To <input type="date" id="ibcCt"></label></div>' +
        '<textarea id="ibcCr" rows="3" maxlength="900" placeholder="Reason (at least 20 characters)" aria-label="Reason"></textarea><button type="button" class="ibc-bt pri" data-a="cpsend">Send request</button>' : '') +
      '<div class="ibc-sec">Requests</div><div id="ibcCmine"></div></div>';
    $('#ibcCq') && $('#ibcCq').addEventListener('input', e => { S.cq = e.target.value.trim(); clearTimeout(S.timers.cq); S.timers.cq = setTimeout(() => { if (S.cq) tx({ t: 'people', q: S.cq, ref: 'pc' + S.cq }); else { S.cRes = []; renderComp(); } }, 200); });
  }
  if (S.cpReset) { S.cpReset = false; ['ibcCq', 'ibcCf', 'ibcCt', 'ibcCr'].forEach(i => { const e = $('#' + i); if (e) e.value = ''; }); S.cq = ''; }
  $('#ibcCpNote').textContent = S.cnote || '';
  const rowx = r => '<div class="exr"><b>' + esc(r.scope_name) + '</b><span>' + esc(r.requester_name) + ' · ' + new Date(r.created * 1000).toLocaleDateString() + '</span><i>' + esc(r.reason) + '</i>';
  $('#ibcCpPend').innerHTML = S.exp.pending.length ? '<div class="ibc-sec">Waiting for your decision</div>' + S.exp.pending.map(r => rowx(r) + '<div class="acts"><button type="button" class="ibc-bt" data-a="exdec" data-id="' + esc(r.id) + '" data-ok="0">Decline</button><button type="button" class="ibc-bt pri" data-a="exdec" data-id="' + esc(r.id) + '" data-ok="1">Approve</button></div></div>').join('') : '';
  const cr = $('#ibcCres'); if (cr) cr.innerHTML = S.cq ? S.cRes.filter(x => !S.cSel.includes(x.id)).slice(0, 6).map(x => '<button type="button" class="ibc-li" data-a="cppick" data-id="' + esc(x.id) + '">' + avatar(x, 32, false) + '<span class="mid"><span class="r1"><span class="n">' + esc(x.name) + '</span></span><span class="r2"><span class="pv"><span class="tt">' + esc([x.desig, x.dept].filter(Boolean).join(' · ')) + '</span></span></span></span></button>').join('') : '';
  const cs = $('#ibcCsel'); if (cs) cs.innerHTML = S.cSel.map(id => '<span class="chip">' + esc(who(id).name) + '<button type="button" data-a="cprm" data-id="' + esc(id) + '" aria-label="Remove">' + IC.x + '</button></span>').join('') || '<span class="hint">One person: all their chats. Two people: their private chat.</span>';
  const x = S.xready;
  $('#ibcCmine').innerHTML = (x ? '<div class="xr"><b>Export ready</b><p>Download it now. This passphrase is shown only once and is not stored anywhere.</p><code id="ibcXp">' + esc(x.passphrase) + '</code><div class="acts"><button type="button" class="ibc-bt" data-a="excopy">Copy passphrase</button><a class="ibc-bt pri" href="' + esc(httpBase() + '/exports/' + encodeURIComponent(x.id) + '?t=' + encodeURIComponent(x.token)) + '">Download file</a><button type="button" class="ibc-bt gh" data-a="exdone">Done</button></div></div>' : '') +
    (S.exp.mine.length ? S.exp.mine.map(r => rowx(r) + '<span class="st">' + esc(stLabel(r)) + '</span>' + (r.status === 'approved' ? '<div class="acts"><button type="button" class="ibc-bt pri" data-a="exprep" data-id="' + esc(r.id) + '">Prepare download</button></div>' : '') + '</div>').join('') : '<div class="hint">No requests yet.</div>');
}
function pickPicture(file) {
  if (!file) return; S.picErr = '';
  if (!/^image\/(png|jpeg|webp)$/.test(file.type) || file.size > 6e6) { S.picErr = 'Choose a PNG, JPEG or WebP picture.'; render(); return; }
  const url = URL.createObjectURL(file), img = new Image();
  img.onload = () => {
    URL.revokeObjectURL(url);
    const n = 160, cv = document.createElement('canvas'); cv.width = cv.height = n; const g = cv.getContext('2d'), m = Math.min(img.width, img.height);
    g.drawImage(img, (img.width - m) / 2, (img.height - m) / 2, m, m, 0, 0, n, n);
    const data = cv.toDataURL('image/jpeg', .85); S.picBusy = true;
    if (!tx({ t: 'avatar', data, ref: 'av' })) { S.picBusy = false; S.picErr = 'You are offline. Try again when chat is connected.'; }
    render();
  };
  img.onerror = () => { URL.revokeObjectURL(url); S.picErr = 'That picture could not be read.'; render(); };
  img.src = url;
}

/* ------------------------------------------------------------------ rendering */
function place() { const h = $('header.topbar') || $('header') || $('.topbar'); if (h) document.documentElement.style.setProperty('--hb', Math.round(h.getBoundingClientRect().bottom) + 'px'); }
function render() {
  if (!S.ready) return;
  const n = unreadTotal(), b = $('#ibcBadge');
  if (b) { b.hidden = !n; b.textContent = n > 9 ? '9+' : n; }
  const btn = $('#ibcBtn'); if (btn) { btn.classList.toggle('dnd', inDnd()); btn.setAttribute('aria-label', 'Chat' + (n ? ', ' + n + ' unread' : '')); }
  document.title = (n ? '(' + n + ') ' : '') + S.base;
  const sr = $('#ibcSr'); if (sr && S.sr) { sr.textContent = S.sr; S.sr = ''; }
  $('#ibc').dataset.view = S.view; $('#ibc').classList.toggle('x', S.x && innerWidth >= 760); $('#ibc').classList.toggle('th', !!conv(S.cur));
  renderList(); renderHead(); renderMsgs(); renderZone(); needPics(); renderNotice(); renderComp();
}
function lastPrev(c) {
  const l = c.last; if (!l) return 'No messages yet';
  if (l.sys) return l.text.replace(/\s+/g, ' ');
  const body = l.deleted ? 'This message was deleted' : l.file ? 'Attachment: ' + l.file + (l.text ? ' - ' + l.text.replace(/\s+/g, ' ') : '') : l.text.replace(/\s+/g, ' ');
  const pre = l.from === (S.me && S.me.id) ? 'You: ' : (isGrp(c) && l.from ? fname(who(l.from).name) + ': ' : '');
  return pre + body;
}
function hl(t, q) { t = esc(t); if (!q) return t; const w = q.trim().split(/\s+/).filter(Boolean).slice(-1)[0]; if (!w) return t; try { return t.replace(new RegExp('(' + w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'ig'), '<mark>$1</mark>'); } catch (e) { return t; } }
function renderList() {
  const q = S.q.trim().toLowerCase(), box = $('#ibcList'); if (!box) return;
  let L = sorted(); if (q) L = L.filter(c => c.peer && c.peer.name.toLowerCase().includes(q));
  const tot = unreadTotal();
  const tog = (q, on) => { const e = $(q); e.classList.toggle('on', !!on); e.classList.toggle('off', !on); e.setAttribute('aria-pressed', on ? 'true' : 'false'); };   // 30-Dec-2026: on = enabled colour, off = muted
  $('#ibcSnd').innerHTML = S.prefs.sound ? IC.vol : IC.mute; $('#ibcSnd').title = S.prefs.sound ? 'Message sound: on' : 'Message sound: off'; tog('#ibcSnd', S.prefs.sound);
  tog('#ibcDnd', S.prefs.dnd); $('#ibcDnd').title = S.prefs.dnd ? 'Do Not Disturb: on' : 'Do Not Disturb: off';
  $('#ibcSet').classList.toggle('on', S.setOpen); $('#ibcPl').classList.toggle('set', S.setOpen && !S.compOpen); $('#ibcTtl').textContent = S.setOpen && !S.compOpen ? 'Settings' : 'Messages';
  if (S.setOpen) { const ae = document.activeElement; if (ae && (ae.id === 'ibcOoN' || ae.id === 'ibcOoU') && box.contains(ae)) return; const top = box.scrollTop; box.innerHTML = panelSet(); box.scrollTop = top; $('#ibcFl').innerHTML = ''; return; }
  renderNg();
  let h = '';
  if (S.note) h += '<div class="ibc-note">' + esc(S.note) + '</div>';
  const row = c => '<button class="ibc-li ' + (c.unread ? 'un' : '') + ' ' + (S.cur === c.id && S.x ? 'on' : '') + '" data-c="' + esc(c.id) + '">' + avatar(c.peer, 46) +
    '<span class="mid"><span class="r1"><span class="n">' + esc(c.peer && c.peer.name) + '</span><span class="t">' + (c.last ? ago(c.last.ts) : '') + '</span></span><span class="r2"><span class="pv">' +
    (S.typing[c.id] ? '<i style="color:var(--link,var(--blue));font-style:normal;font-weight:700">typing…</i>' : '<span class="tt">' + esc(lastPrev(c)) + '</span>') + '</span>' + (c.unread ? '<span class="ibc-up">' + c.unread + '</span>' : '') + (c.mute ? '<span style="color:var(--mut)">' + IC.belloff + '</span>' : '') + '</span></span></button>';
  if (!q && !S.newMode) {
    h += L.length ? L.map(row).join('') : '<div class="ibc-empty">' + IC.chat + '<b>No conversations yet</b><span>Press + to message a colleague.</span></div>';
  } else {
    if (S.newMode && !q && !S.ng) h += '<button class="ibc-li" data-a="ng"><span class="ibc-av grp" style="--s:46px;background:linear-gradient(135deg,var(--blue),var(--blue2,var(--blue)))">' + IC.grp + '</span><span class="mid"><span class="r1"><span class="n">New group</span></span><span class="r2"><span class="pv"><span class="tt">Chat with several colleagues at once</span></span></span></span></button>';
    if (!S.ng && L.length) h += '<div class="ibc-sec">Conversations</div>' + L.map(row).join('');
    const people = S.res.people;
    if (people.length) h += '<div class="ibc-sec">People</div>' + people.map(p => '<button class="ibc-li ' + (S.ng && S.ng.sel.includes(p.id) ? 'sel' : '') + '" data-p="' + esc(p.id) + '">' + avatar(p, 40) + '<span class="mid"><span class="r1"><span class="n">' + hl(p.name, q) + '</span></span><span class="r2"><span class="pv"><span class="tt">' + esc([p.desig, p.dept].filter(Boolean).join(' · ')) + '</span></span></span></span></button>').join('');
    if (!S.ng && q.length >= 2 && S.res.msgs.length) h += '<div class="ibc-sec">Messages</div>' + S.res.msgs.map(m => '<button class="ibc-li" data-c="' + esc(m.conv) + '" data-s="' + m.seq + '">' + avatar(m.peer, 40, false) + '<span class="mid"><span class="r1"><span class="n">' + esc(m.peer && m.peer.name) + '</span><span class="t">' + ago(m.ts) + '</span></span><span class="r2"><span class="pv"><span class="tt">' + (m.by ? esc(fname(m.by)) + ': ' : '') + hl(m.text.replace(/\s+/g, ' '), q) + '</span></span></span></span></button>').join('');
    if ((S.ng || !L.length) && !people.length && !S.res.msgs.length) h += '<div class="ibc-empty">' + IC.search + '<b>No matches</b><span>Try another name or word.</span></div>';
  }
  box.innerHTML = h;
  $('#ibcFl').innerHTML = tot ? '<span class="ibc-ch on" style="cursor:default">' + tot + ' unread</span>' : '';
}
function renderHead() {
  const c = conv(S.cur), h = $('#ibcHd'); if (!h) return;
  if (!c) { h.innerHTML = ''; return; }
  const p = c.peer || {}, g = isGrp(c), n = p.count || 0;
  const st = g ? '<span>' + (c.kind === 'announce' ? 'Company announcements · ' + n + ' people' : c.kind === 'dept' ? 'Department group · ' + n + ' people' : n + ' members') + '</span>'
    : S.typing[c.id] ? '<span class="on">typing…</span>' : p.ooo ? '<span class="oo">● ' + esc(oolabel(p)) + '</span>' : p.on ? '<span class="on">● Online</span>' : '<span>' + (p.seen ? 'Last seen ' + ago(p.seen) : 'Offline') + '</span>';
  h.innerHTML = '<button class="ibc-ib ibc-bk" data-a="back" aria-label="Back to messages">' + IC.back + '</button>' + avatar(p, 40) + '<div class="who"><b>' + esc(p.name) + '</b>' + st + '</div>' +
    (g ? '<button class="ibc-ib" data-a="info" aria-label="Group info" title="Group info">' + IC.info + '</button>' : '') +
    '<button class="ibc-ib' + (c.mute ? ' off' : '') + '" data-a="mute" aria-label="' + (c.mute ? 'Unmute' : 'Mute') + ' this chat" title="' + (c.mute ? 'Unmute' : 'Mute') + '">' + (c.mute ? IC.belloff : IC.bell) + '</button>' +
    '<button class="ibc-ib" data-a="exp" aria-label="Expand">' + (S.x ? IC.shr : IC.exp) + '</button><button class="ibc-ib" data-a="close" aria-label="Close chat">' + IC.x + '</button>';
}
const fmtSize = n => n >= 1048576 ? (n / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB';
function fileCard(m) {
  const f = m.file; if (!f) return '';
  const up = m.st === 'pn' && !m.fid && m.seq === Infinity;
  return '<div class="ibc-fc"><span class="ic">' + IC.file + '</span><span class="tx"><b>' + esc(f.name) + '</b><span>' + fmtSize(f.size) + (up ? ' · Uploading ' + (m.up || 0) + '%' : '') + '</span></span>' +
    (!up && m.seq !== Infinity && f.id ? '<button type="button" class="ibc-ib" data-a="dl" data-fid="' + esc(f.id) + '" title="Download" aria-label="Download ' + esc(f.name) + '">' + IC.dl + '</button>' : '') + '</div>';
}
const httpBase = () => String((S.cfg && S.cfg.ws) || '').replace(/^ws/, 'http').replace(/\/ws\/?$/, '');
let upT = 0;
function pickFile(file) {
  const c = conv(S.cur); if (!file || !c || c.can_post === false || !S.files.on) return;
  if (file.size > S.files.max) { S.tnote = 'Files can be at most ' + Math.floor(S.files.max / 1048576) + ' MB.'; clearTimeout(S.timers.tn); S.timers.tn = setTimeout(() => { S.tnote = ''; render(); }, 6000); render(); return; }
  const ta = $('#ibcTa'), text = ta.value.trim();
  const m = { cid: uid(), from: S.me.id, text, ts: nowS(), seq: Infinity, st: 'pn', file: { name: file.name, size: file.size }, up: 0 };
  ta.value = ''; ta.style.height = ''; addMsgLocal(c, m); S.stick = true; S.ups[m.cid] = { file, conv: c.id };
  if (!tx({ t: 'filetoken', kind: 'up', ref: m.cid })) { m.st = 'fail'; m.nofile = 1; m.err = 'Not connected'; delete S.ups[m.cid]; }
  render();
}
function failUp(m, cid, text) { m.st = 'fail'; m.nofile = 1; m.err = text; delete S.ups[cid]; render(); }
function startUpload(cid, token) {
  const u = S.ups[cid]; if (!u) return; const c = conv(u.conv), m = c && c.msgs.find(x => x.cid === cid); if (!m) return;
  const x = new XMLHttpRequest(); x.open('POST', httpBase() + '/files');
  x.setRequestHeader('x-chat-token', token); x.setRequestHeader('x-conv', u.conv); x.setRequestHeader('x-file-name', encodeURIComponent(u.file.name));
  x.upload.onprogress = e => { if (e.lengthComputable) { m.up = Math.round(e.loaded * 100 / e.total); if (Date.now() - upT > 250) { upT = Date.now(); renderMsgs(); } } };
  x.onload = () => {
    let j = {}; try { j = JSON.parse(x.responseText); } catch (e) { /* not JSON */ }
    if (x.status === 200 && j.ok) { m.file = j.file; m.fid = j.file.id; delete S.ups[cid]; if (!tx({ t: 'send', conv: u.conv, cid, text: m.text, file: m.fid })) { /* sent when the connection returns */ } render(); }
    else failUp(m, cid, j.text || 'The file could not be sent.');
  };
  x.onerror = () => failUp(m, cid, 'The file could not be sent. Check the connection and try again.');
  x.send(u.file);
}
function startDownload(id, token) {
  const a = document.createElement('a'); a.href = httpBase() + '/files/' + encodeURIComponent(id) + '?t=' + encodeURIComponent(token); a.rel = 'noopener'; a.style.display = 'none';
  document.body.appendChild(a); a.click(); setTimeout(() => a.remove(), 1000);
}
function fmtMsg(m) {
  let t = esc(m.text);
  (m.mentions || []).forEach(id => { const n = who(id).name; if (!n || n === 'Colleague') return; const tag = '@' + esc(n); t = t.split(tag).join('<span class="ibc-mn' + (S.me && id === S.me.id ? ' me' : '') + '">' + tag + '</span>'); });
  return t + (m.edited ? ' <span class="ibc-ed">(edited)</span>' : '');
}
function pinsHtml(c) {
  const ps = c.pins || []; if (!ps.length) return '';
  const top = ps[ps.length - 1], row = q => '<div class="pr"><button type="button" class="go" data-a="gopin" data-s="' + q.seq + '"><b>' + esc(fname(who(q.from).name)) + '</b> ' + esc(clip(q.text)) + '</button>' + (c.kind === 'dm' || c.can_pin ? '<button type="button" class="ibc-ib" data-a="pin" data-s="' + q.seq + '" data-on="0" aria-label="Unpin" title="Unpin">' + IC.x + '</button>' : '') + '</div>';
  return '<div class="ibc-pins ' + (S.pinsOpen ? 'open' : '') + '"><button type="button" class="hd" data-a="pinst" aria-expanded="' + !!S.pinsOpen + '">' + IC.pin + '<span>' + (ps.length > 1 ? ps.length + ' pinned messages' : 'Pinned message') + '</span>' + (S.pinsOpen ? IC.chu : IC.chd) + '</button>' + (S.pinsOpen ? ps.slice().reverse().map(row).join('') : row(top)) + '</div>';
}
function renderMsgs() {
  const box = $('#ibcMsgs'), c = conv(S.cur); if (!box) return;
  if (!c) { box.innerHTML = '<div class="ibc-empty">' + IC.chat + '<b>Select a conversation</b><span>Your messages appear here.</span></div>'; $('#ibcComp').style.display = 'none'; $('#ibcRo').style.display = 'none'; $('#ibcTy').style.display = 'none'; return; }
  const ro = c.can_post === false;
  const ab = $('#ibcAttBtn'); if (ab) { ab.hidden = !S.files.on; ab.title = 'Attach a file (up to ' + Math.floor((S.files.max || 0) / 1048576) + ' MB)'; }
  $('#ibcComp').style.display = ro ? 'none' : ''; $('#ibcRo').style.display = ro ? '' : 'none'; $('#ibcRo').textContent = c.kind === 'announce' ? 'Only HR and Directors can post announcements.' : 'You can read this conversation but not post in it.'; $('#ibcTy').style.display = '';
  const ae = document.activeElement, hadEd = !!ae && ae.id === 'ibcEd', edPos = hadEd ? ae.selectionStart : 0;
  const atBottom = box.scrollHeight - box.scrollTop - box.clientHeight < 80, p = c.peer || {};
  let h = (S.tnote ? '<div class="ibc-tn" role="alert">' + esc(S.tnote) + '</div>' : '') + (!isGrp(c) && p.ooo ? '<div class="ibc-oon" role="status"><i></i><span>' + esc(fname(p.name)) + ' is out of office' + (p.ooo.until ? ' until ' + esc(oodate(p.ooo.until)) : '') + (p.ooo.note ? ': “' + esc(p.ooo.note) + '”' : '') + '. You can still send a message.</span></div>' : '') + pinsHtml(c) + (c.more ? '<div style="text-align:center;padding:6px"><button class="ibc-bt gh" data-a="older" type="button">Load earlier messages</button></div>' : '');
  let prev = null, day = '';
  c.msgs.forEach((m, i) => {
    const nx = c.msgs[i + 1], mine = m.from === S.me.id, ts = m.ts || nowS(), dl = dayLabel(ts);
    if (dl !== day) { h += '<div class="ibc-ds">' + esc(dl) + '</div>'; day = dl; prev = null; }
    if (c.unreadFrom && m.seq === c.unreadFrom) h += '<div class="ibc-um">New messages</div>';
    if (m.sys) { h += '<div class="ibc-sys">' + esc(m.text) + '</div>'; prev = null; return; }
    const first = !prev || prev.from !== m.from || ts - prev.ts > 300, last = !nx || nx.sys || nx.from !== m.from || (nx.ts || nowS()) - ts > 300 || (c.unreadFrom && nx.seq === c.unreadFrom);
    const wp = mine ? S.me : (isGrp(c) ? who(m.from) : p);
    const ok = m.seq !== Infinity && !m.st && !m.deleted, age = nowS() - ts, canEdit = mine && ok && !!m.text && age < S.limits.edit_s, canDel = mine && ok && age < S.limits.delete_s;
    const canPin = ok && (c.kind === 'dm' || c.can_pin), pinned = (c.pins || []).some(q => q.seq === m.seq);
    const body = m.deleted ? '<div class="ibc-mt del">' + IC.trash + '<span>This message was deleted</span></div>'
      : S.edit === m.seq ? '<div class="ibc-eb"><textarea id="ibcEd" maxlength="4000" aria-label="Edit message">' + esc(S.editText) + '</textarea><div class="acts"><button type="button" class="ibc-bt gh" data-a="edcancel">Cancel</button><button type="button" class="ibc-bt pri" data-a="edsave" data-s="' + m.seq + '">Save</button></div></div>'
      : '<div class="ibc-mt">' + (m.text ? fmtMsg(m) : '') + fileCard(m) + '</div>';
    const mbtn = (canEdit || canDel || canPin) && S.edit !== m.seq ? '<button type="button" class="ibc-mb2" data-a="mm" data-s="' + m.seq + '" aria-label="Message options" title="Options">' + IC.more + '</button>' : '';
    const menu = S.menu === m.seq ? '<div class="ibc-mnu">' + (S.delc === m.seq ? '<span>Delete for everyone?</span><button type="button" class="ibc-bt pri" data-a="deldo" data-s="' + m.seq + '">Delete</button><button type="button" class="ibc-bt gh" data-a="mm0">Cancel</button>'
      : (canEdit ? '<button type="button" class="ibc-bt" data-a="edit" data-s="' + m.seq + '">' + IC.edit + 'Edit</button>' : '') + (canDel ? '<button type="button" class="ibc-bt" data-a="del" data-s="' + m.seq + '">' + IC.trash + 'Delete</button>' : '') +
        (canPin ? '<button type="button" class="ibc-bt" data-a="pin" data-s="' + m.seq + '" data-on="' + (pinned ? 0 : 1) + '">' + IC.pin + (pinned ? 'Unpin' : 'Pin') + '</button>' : '') + '<button type="button" class="ibc-bt gh" data-a="mm0">Close</button>') + '</div>' : '';
    h += '<div class="ibc-m ' + (mine ? 'mine' : '') + ' ' + (first ? 'first' : '') + ' ' + (last ? 'last' : '') + (isGrp(c) ? ' grp' : '') + (m.deleted ? ' gone' : '') + '" data-seq="' + (m.seq === Infinity ? '' : m.seq) + '"><span class="ibc-ma">' + (last ? avatar(wp, 28, false) : '') + '</span><div class="ibc-mb"><div class="ibc-mh"><b>' + esc(wp.name) + '</b><time>' + fmtT(ts) + '</time></div><div class="ibc-mr">' + body + mbtn + '</div>' + menu + '<div class="ibc-mf"><span class="t">' + fmtT(ts) + '</span>' + (mine && !m.deleted ? tick(c, m) : '') +
      (m.st === 'fail' ? '<button class="ibc-retry" data-a="retry" data-cid="' + esc(m.cid) + '" type="button">' + esc(m.err || 'Not sent') + (m.nofile ? ' - Remove' : ' - Retry') + '</button>' : '') + '</div></div></div>';
    prev = { from: m.from, ts };
  });
  if (!c.msgs.length) h += c.kind === 'announce' ? '<div class="ibc-empty">' + IC.mega + '<b>No announcements yet</b><span>Company announcements appear here.</span></div>' : '<div class="ibc-empty">' + IC.chat + '<b>Say hello</b><span>This is the start of ' + (isGrp(c) ? 'the group ' : 'your chat with ') + esc(p.name) + '.</span></div>';
  box.innerHTML = h;
  if (hadEd) { const e = $('#ibcEd'); if (e) { e.focus(); e.setSelectionRange(edPos, edPos); } }
  else if (S.edit && S.editFocus) { const e = $('#ibcEd'); if (e) { S.editFocus = false; e.focus(); e.setSelectionRange(e.value.length, e.value.length); } }
  if (atBottom || S.stick) { box.scrollTop = box.scrollHeight; S.stick = false; }
  renderInfo();
  $('#ibcTy').innerHTML = !isGrp(c) && S.typing[c.id] ? '<span class="ibc-dots"><i></i><i></i><i></i></span>' + esc((p.name || '').split(' ')[0]) + ' is typing' : '';
  $('#ibcSend').disabled = !$('#ibcTa').value.trim();
}

/* ------------------------------------------------------------------ actions */
function openPanel() { place(); S.open = true; $('#ibc').classList.add('open'); $('#ibcBtn').setAttribute('aria-expanded', 'true'); render(); if (S.view === 'thread' && conv(S.cur)) { markRead(conv(S.cur)); setTimeout(() => $('#ibcTa').focus(), 50); } }
function closePanel() { S.open = false; S.setOpen = false; S.compOpen = false; S.noticeView = false; S.ng = null; S.info = false; S.menu = 0; S.edit = 0; S.view = 'list'; S.q = ''; S.newMode = false; $('#ibcQ').value = ''; $('#ibc').classList.remove('open'); $('#ibcBtn').setAttribute('aria-expanded', 'false'); render(); }
function openConv(id, seq) {
  const c = conv(id); if (!c) return;
  S.cur = id; S.view = 'thread'; S.q = ''; S.newMode = false; S.ng = null; S.info = false; S.menu = 0; S.edit = 0; S.delc = 0; S.pinsOpen = false; S.lvc = false; mnHide(); $('#ibcQ').value = ''; S.res = { people: [], msgs: [], q: '' };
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
  const c = conv(S.cur), ta = $('#ibcTa'), text = ta.value.trim(); if (!c || !text || c.can_post === false) return;
  const mentions = c.kind === 'group' ? (c.members || []).filter(x => x.id !== S.me.id && text.includes('@' + x.name)).map(x => x.id) : [];
  const m = { cid: uid(), from: S.me.id, text, ts: nowS(), seq: Infinity, st: 'pn', mentions };
  addMsgLocal(c, m); ta.value = ''; ta.style.height = ''; S.stick = true; mnHide();
  if (!tx({ t: 'send', conv: c.id, cid: m.cid, text, mentions })) { /* sent when the connection returns */ }
  render();
}
function renderNg() {
  const el = $('#ibcNg'); if (!el) return; el.hidden = !S.ng; if (!S.ng) return;
  $('#ibcGC').innerHTML = S.ng.sel.map(id => '<span class="chip">' + esc((S.ng.names[id] || (S.people[id] || {}).name || id)) + '<button type="button" data-a="ngrm" data-id="' + esc(id) + '" aria-label="Remove">' + IC.x + '</button></span>').join('') || '<span class="hint">Search for colleagues below and tap to add them (up to ' + (S.limits.group_max - 1) + ').</span>';
  $('#ibcGGo').disabled = !(S.ng.name.trim() && S.ng.sel.length);
}
function ngToggle(id) {
  const n = S.ng, i = n.sel.indexOf(id); if (i >= 0) n.sel.splice(i, 1); else if (n.sel.length < S.limits.group_max - 1) { n.sel.push(id); const p = S.res.people.find(x => x.id === id); if (p) { n.names[id] = p.name; reg(p); } }
  render();
}
function renderInfo() {
  const el = $('#ibcInfo'), c = conv(S.cur); if (!el) return;
  if (!S.info || !c || !isGrp(c)) { el.hidden = true; el.dataset.conv = ''; return; }
  el.hidden = false; const adm = c.kind === 'group' && c.role === 'admin', p = c.peer || {};
  if (el.dataset.conv !== c.id) {
    el.dataset.conv = c.id;
    el.innerHTML = '<div class="ih"><b id="ibcIT"></b><button type="button" class="ibc-ib" data-a="info" aria-label="Close">' + IC.x + '</button></div>' +
      (c.kind === 'group' ? '' : '<p class="hint">' + (c.kind === 'announce' ? 'Everyone with chat access can read this. Only HR and Directors can post.' : 'This group follows your department in the company directory. People join and leave it automatically.') + '</p>') +
      (adm ? '<div class="rn"><input id="ibcRn" maxlength="60" aria-label="Group name" value="' + esc(p.name) + '"><button type="button" class="ibc-bt" data-a="rnsave">Rename</button></div>' : '') +
      (c.kind === 'group' ? '<div class="ibc-sec">Members</div><div id="ibcIm"></div>' : '') +
      (adm ? '<div class="ibc-sec">Add people</div><input id="ibcAq" class="aq" placeholder="Search by name" aria-label="Search people to add" autocomplete="off"><div id="ibcAr"></div>' : '') +
      (c.kind === 'group' ? '<div class="lv" id="ibcLv"></div>' : '');
  }
  $('#ibcIT').textContent = p.name + ' · ' + (p.count || 0) + ' people';
  const im = $('#ibcIm');
  if (im) im.innerHTML = (c.members || []).map(m => {
    const me = S.me && m.id === S.me.id;
    return '<div class="mrow">' + avatar(m, 34) + '<span class="mid"><b>' + esc(m.name) + (me ? ' (you)' : '') + '</b><span>' + esc([m.desig, m.dept].filter(Boolean).join(' · ')) + '</span></span>' + (m.role === 'admin' ? '<span class="rl">Admin</span>' : '') +
      (adm && !me ? '<button type="button" class="ibc-ib" data-a="' + (m.role === 'admin' ? 'rmadm' : 'mkadm') + '" data-id="' + esc(m.id) + '" title="' + (m.role === 'admin' ? 'Remove as admin' : 'Make admin') + '" aria-label="' + (m.role === 'admin' ? 'Remove as admin' : 'Make admin') + '">' + IC.chk + '</button><button type="button" class="ibc-ib" data-a="rmmem" data-id="' + esc(m.id) + '" title="Remove from group" aria-label="Remove from group">' + IC.x + '</button>' : '') + '</div>';
  }).join('');
  const ar = $('#ibcAr'), have = new Set((c.members || []).map(m => m.id));
  if (ar) ar.innerHTML = S.addRes.filter(x => !have.has(x.id)).slice(0, 8).map(x => '<button type="button" class="mrow add" data-a="addmem" data-id="' + esc(x.id) + '">' + avatar(x, 30, false) + '<span class="mid"><b>' + esc(x.name) + '</b><span>' + esc([x.desig, x.dept].filter(Boolean).join(' · ')) + '</span></span>' + IC.plus + '</button>').join('');
  const lv = $('#ibcLv'); if (lv) lv.innerHTML = S.lvc ? '<span>Leave this group?</span><button type="button" class="ibc-bt pri" data-a="leavedo">Leave</button><button type="button" class="ibc-bt gh" data-a="leavex">Cancel</button>' : '<button type="button" class="ibc-bt" data-a="leave">Leave group</button>';
}
function addMsgLocal(c, m) { c.msgs.push(m); c.last = { from: m.from, text: m.text, ts: m.ts, seq: 0 }; }
let tySent = 0, qT = 0;
function mnHide() { S.mn = null; const e = $('#ibcMn'); if (e) { e.hidden = true; e.innerHTML = ''; } }
function mnCheck() {
  const c = conv(S.cur), ta = $('#ibcTa'); if (!c || c.kind !== 'group' || !ta) return mnHide();
  const pos = ta.selectionStart, mt = /(^|\s)@([^\s@]{0,30})$/.exec(ta.value.slice(0, pos)); if (!mt) return mnHide();
  const q = mt[2].toLowerCase(), list = (c.members || []).filter(x => x.id !== S.me.id && (!q || x.name.toLowerCase().split(/\s+/).some(w => w.startsWith(q)))).slice(0, 6);
  if (!list.length) return mnHide();
  S.mn = { list, idx: Math.min(S.mn ? S.mn.idx : 0, list.length - 1), at: pos - mt[2].length - 1, pos };
  const e = $('#ibcMn'); e.hidden = false; e.innerHTML = list.map((x, i) => '<button type="button" class="' + (i === S.mn.idx ? 'on' : '') + '" data-a="mnpick" data-i="' + i + '" tabindex="-1">' + avatar(x, 24, false) + '<span>' + esc(x.name) + '</span><i>' + esc(x.desig || '') + '</i></button>').join('');
}
function mnPick(i) {
  const ta = $('#ibcTa'), m = S.mn && S.mn.list[i]; if (!m) return;
  ta.value = ta.value.slice(0, S.mn.at) + '@' + m.name + ' ' + ta.value.slice(S.mn.pos); const p = S.mn.at + m.name.length + 2; ta.setSelectionRange(p, p); mnHide(); ta.focus(); onInput();
}
function onInput() {
  const ta = $('#ibcTa'); ta.style.height = 'auto'; ta.style.height = Math.min(ta.scrollHeight, 120) + 'px'; $('#ibcSend').disabled = !ta.value.trim();
  mnCheck();
  if (!isGrp(conv(S.cur)) && Date.now() - tySent > 2500 && ta.value.trim() && S.cur) { tySent = Date.now(); tx({ t: 'typing', conv: S.cur }); }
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
  if (!S.ready) return;
  const t = e.target.closest('[data-a],[data-c],[data-p],#ibcBtn'); if (!t) return;
  if (t.id === 'ibcBtn') { S.open ? closePanel() : openPanel(); return; }
  const a = t.dataset.a;
  if (a === 'set') { S.setOpen = !S.setOpen; S.picErr = ''; render(); return; }
  if (a === 'setx') { S.setOpen = false; S.picErr = ''; render(); return; }
  if (a === 'pick') { const f = $('#ibcFile'); if (f) f.click(); return; }
  if (a === 'nopic') { tx({ t: 'avatar', clear: true, ref: 'av' }); return; }
  const sq = +t.dataset.s || 0, id = t.dataset.id || '';
  if (a === 'ng') { S.ng = { name: '', sel: [], names: {} }; S.newMode = true; render(); $('#ibcGN').value = ''; $('#ibcGN').focus(); return; }
  if (a === 'ngx') { S.ng = null; S.newMode = false; render(); return; }
  if (a === 'ngrm') { if (S.ng) { S.ng.sel = S.ng.sel.filter(x => x !== id); render(); } return; }
  if (a === 'nggo') { if (S.ng && S.ng.name.trim() && S.ng.sel.length) { S.pendingOpen = 'g' + uid(); tx({ t: 'group_create', name: S.ng.name.trim(), members: S.ng.sel, ref: S.pendingOpen }); S.ng = null; S.newMode = false; S.q = ''; $('#ibcQ').value = ''; render(); } return; }
  if (a === 'info') { S.info = !S.info; S.addq = ''; S.addRes = []; S.lvc = false; const e = $('#ibcInfo'); if (e) e.dataset.conv = ''; render(); return; }
  if (a === 'rnsave') { const v = ($('#ibcRn').value || '').trim(); if (v && S.cur) tx({ t: 'group_rename', conv: S.cur, name: v }); return; }
  if (a === 'addmem') { tx({ t: 'group_add', conv: S.cur, emps: [id] }); S.addq = ''; S.addRes = []; const q = $('#ibcAq'); if (q) { q.value = ''; q.focus(); } renderInfo(); return; }
  if (a === 'rmmem') { tx({ t: 'group_remove', conv: S.cur, emp: id }); return; }
  if (a === 'mkadm' || a === 'rmadm') { tx({ t: 'group_admin', conv: S.cur, emp: id, on: a === 'mkadm' }); return; }
  if (a === 'leave') { S.lvc = true; renderInfo(); return; }
  if (a === 'leavex') { S.lvc = false; renderInfo(); return; }
  if (a === 'leavedo') { S.lvc = false; tx({ t: 'group_leave', conv: S.cur }); return; }
  if (a === 'mm') { S.menu = S.menu === sq ? 0 : sq; S.delc = 0; render(); return; }
  if (a === 'mm0') { S.menu = 0; S.delc = 0; render(); return; }
  if (a === 'edit') { const c = conv(S.cur), m = c && c.msgs.find(x => x.seq === sq); if (m) { S.edit = sq; S.editText = m.text; S.editFocus = true; S.menu = 0; render(); } return; }
  if (a === 'edcancel') { S.edit = 0; render(); return; }
  if (a === 'edsave') { const c = conv(S.cur), m = c && c.msgs.find(x => x.seq === sq), v = (S.editText || '').trim(); if (m && v && v !== m.text) tx({ t: 'edit', conv: c.id, seq: sq, text: v }); S.edit = 0; render(); return; }
  if (a === 'del') { S.delc = sq; render(); return; }
  if (a === 'deldo') { tx({ t: 'delete', conv: S.cur, seq: sq }); S.menu = 0; S.delc = 0; render(); return; }
  if (a === 'pin') { tx({ t: 'pin', conv: S.cur, seq: sq, on: t.dataset.on === '1' }); S.menu = 0; render(); return; }
  if (a === 'pinst') { S.pinsOpen = !S.pinsOpen; render(); return; }
  if (a === 'gopin') { const e = $('#ibcMsgs [data-seq="' + sq + '"]'); if (e) { e.scrollIntoView({ block: 'center', behavior: 'smooth' }); e.classList.add('flash'); setTimeout(() => e.classList.remove('flash'), 1600); } return; }
  if (a === 'mnpick') { mnPick(+t.dataset.i); return; }
  if (a === 'attach') { const i = $('#ibcAtt'); if (i) i.click(); return; }
  if (a === 'dl') { tx({ t: 'filetoken', kind: 'get', id: t.dataset.fid }); return; }
  if (a === 'notice') { S.prefs.notice = S.prefs.notice || 1; S.noticeView = false; tx({ t: 'prefs', prefs: { notice: true } }); render(); return; }
  if (a === 'oosave') { const d = S.ood || {}; S.ooErr = ''; tx({ t: 'ooo', on: true, until: d.until || '', note: d.note || '', ref: 'ooo' }); return; }
  if (a === 'noticev') { S.noticeView = true; render(); return; }
  if (a === 'noticex') { S.noticeView = false; render(); return; }
  if (a === 'comp') { S.compOpen = true; S.setOpen = false; S.cpBuilt = false; S.cnote = ''; S.xready = null; tx({ t: 'export_list' }); render(); return; }
  if (a === 'compx') { S.compOpen = false; S.setOpen = true; render(); return; }
  if (a === 'cppick') { const p = S.cRes.find(x => x.id === id); if (p && S.cSel.length < 2 && !S.cSel.includes(id)) { S.cSel.push(id); reg(p); } renderComp(); return; }
  if (a === 'cprm') { S.cSel = S.cSel.filter(x => x !== id); renderComp(); return; }
  if (a === 'cpsend') { sendExport(); return; }
  if (a === 'exdec') { tx({ t: 'export_decide', id, ok: t.dataset.ok === '1', note: '' }); return; }
  if (a === 'exprep') { S.xready = null; tx({ t: 'export_prepare', id }); return; }
  if (a === 'excopy') { try { navigator.clipboard.writeText(S.xready.passphrase); S.cnote = 'Passphrase copied.'; } catch (e) { S.cnote = 'Select the passphrase and copy it.'; } renderComp(); return; }
  if (a === 'exdone') { S.xready = null; renderComp(); return; }
  if (a === 'close') return closePanel();
  if (a === 'back') { S.view = 'list'; render(); return; }
  if (a === 'exp') { S.x = !S.x; if (S.x && !S.cur) { const f = sorted()[0]; if (f) { S.cur = f.id; S.view = 'thread'; if (!f.loaded) tx({ t: 'history', conv: f.id }); } } render(); return; }
  if (a === 'new') { S.view = 'list'; S.newMode = true; S.pq = ''; tx({ t: 'people', q: '', ref: 'p' }); $('#ibcQ').focus(); render(); return; }
  if (a === 'snd') { tx({ t: 'prefs', prefs: { sound: !S.prefs.sound } }); return; }
  if (a === 'dnd') { tx({ t: 'prefs', prefs: { dnd: !S.prefs.dnd } }); return; }
  if (a === 'mute') { const c = conv(S.cur); if (c) tx({ t: 'mute', conv: c.id, on: !c.mute }); return; }
  if (a === 'older') { const c = conv(S.cur); if (c) { const first = c.msgs.find(m => m.seq !== Infinity); S.older = true; tx({ t: 'history', conv: c.id, before: first ? first.seq : 0 }); } return; }
  if (a === 'retry') { const c = conv(S.cur), m = c && c.msgs.find(x => x.cid === t.dataset.cid); if (m && m.nofile) { c.msgs = c.msgs.filter(x => x !== m); render(); } else if (m) { m.st = 'pn'; tx({ t: 'send', conv: c.id, cid: m.cid, text: m.text, mentions: m.mentions, file: m.fid || '' }); render(); } return; }
  if (t.dataset.p) { if (S.ng) return ngToggle(t.dataset.p); return startWith(t.dataset.p); }
  if (t.dataset.c) return openConv(t.dataset.c, t.dataset.s);
}

/* ------------------------------------------------------------------ build the window */
let wired = false;
function build() {
  const st = document.createElement('style'); st.id = 'ibcCss'; st.textContent = "/* ===== IntelliBI Chat \u2014 premium widget (all classes ibc- prefixed) ===== */ :root{--ibc-ease:cubic-bezier(.2,.8,.2,1)} .ibc,.ibc *{box-sizing:border-box} .ibc button{font:inherit;cursor:pointer} .ibc svg{width:18px;height:18px;flex:none} /* ---- window shell ---- */ .ibc{position:fixed;z-index:80;display:flex;flex-direction:column;color:var(--ink);font-size:13px;line-height:1.4;visibility:hidden;opacity:0;transform:translateY(-10px) scale(.985);transform-origin:top right; transition:opacity .2s var(--ibc-ease),transform .26s var(--ibc-ease),width .3s var(--ibc-ease),height .3s var(--ibc-ease),visibility 0s linear .26s;overflow:hidden} .ibc.open{visibility:visible;opacity:1;transform:none;transition-delay:0s} .ibc[data-v=aura]{top:calc(var(--hb,60px) + 8px);right:14px;width:404px;height:min(640px,calc(100vh - var(--hb,60px) - 24px));border-radius:22px; background:color-mix(in srgb,var(--card,#fff) 90%,transparent);-webkit-backdrop-filter:blur(22px) saturate(1.5);backdrop-filter:blur(22px) saturate(1.5); border:1px solid color-mix(in srgb,var(--line) 55%,transparent);box-shadow:0 30px 70px rgba(7,35,74,.24),0 2px 8px rgba(7,35,74,.08)} .ibc[data-v=aura]::before{content:\"\";position:absolute;inset:0 0 auto 0;height:150px;background:radial-gradient(120% 100% at 0% 0%,color-mix(in srgb,var(--blue) 17%,transparent),transparent 70%);pointer-events:none} .ibc.x[data-v=aura]{width:min(960px,calc(100vw - 28px));height:min(720px,calc(100vh - var(--hb,60px) - 24px))} .ibc-body{position:relative;flex:1;min-height:0;display:flex} .ibc-pl,.ibc-pr{position:absolute;top:0;bottom:0;display:flex;flex-direction:column;min-width:0;transition:transform .32s var(--ibc-ease),opacity .22s,left .3s var(--ibc-ease),width .3s var(--ibc-ease)} .ibc-pl{left:0;width:100%} .ibc-pr{left:0;width:100%;transform:translateX(100%);opacity:0;pointer-events:none;background:inherit} .ibc[data-view=thread] .ibc-pl{transform:translateX(-26%);opacity:0;pointer-events:none} .ibc[data-view=thread] .ibc-pr{transform:none;opacity:1;pointer-events:auto} .ibc.x .ibc-pl{width:322px;transform:none!important;opacity:1!important;pointer-events:auto!important;border-right:1px solid color-mix(in srgb,var(--line) 70%,transparent)} .ibc.x .ibc-pr{left:322px;width:calc(100% - 322px);transform:none;opacity:1;pointer-events:auto} .ibc.x .ibc-bk{display:none} /* ---- headers & icon buttons ---- */ .ibc-hd{position:relative;display:flex;align-items:center;gap:4px;padding:16px 10px 8px 18px} .ibc-hd h3{flex:1;margin:0;font-size:20px;font-weight:800;letter-spacing:-.3px;color:var(--navy)} .ibc-ib{width:32px;height:32px;border:0;border-radius:10px;background:transparent;color:var(--mut);display:inline-flex;align-items:center;justify-content:center;transition:background .15s,color .15s,transform .15s} .ibc-ib:hover{background:var(--tint);color:var(--link,var(--blue))} .ibc-ib:active{transform:scale(.92)} .ibc-ib:focus-visible,.ibc-li:focus-visible{outline:2px solid var(--blue);outline-offset:2px} .ibc-srch{position:relative;margin:4px 14px 8px;display:flex;align-items:center;gap:8px;height:40px;padding:0 12px;border-radius:13px;background:var(--field,var(--bg));border:1px solid transparent;color:var(--mut);transition:border-color .15s,box-shadow .15s} .ibc-srch:focus-within{border-color:var(--blue2,var(--blue));box-shadow:0 0 0 3px rgba(74,145,227,.16)} .ibc-srch input{flex:1;min-width:0;width:auto;border:0!important;background:none!important;box-shadow:none!important;padding:0!important;color:var(--ink);font:inherit;outline:0;height:100%} .ibc-fl{position:relative;display:flex;gap:6px;padding:0 14px 8px} .ibc-ch{height:28px;padding:0 13px;border-radius:999px;border:1px solid var(--line);background:transparent;color:var(--mut);font-weight:600;font-size:12.5px;transition:background .15s,color .15s,border-color .15s} .ibc-ch.on{background:var(--tint);color:var(--link,var(--blue));border-color:transparent} .ibc-ch:hover:not(.on){border-color:var(--blue2,var(--blue));color:var(--ink)} /* ---- list ---- */ .ibc-scr{position:relative;flex:1;overflow:auto;padding:2px 8px 10px;scrollbar-width:thin;scrollbar-color:var(--line) transparent} .ibc-li{display:flex;gap:12px;align-items:center;width:100%;text-align:left;padding:10px;border:0;border-radius:15px;background:transparent;color:inherit;transition:background .15s,transform .15s;animation:ibcUp .38s var(--ibc-ease) both;animation-delay:calc(var(--i,0)*28ms)} .ibc-li:hover{background:var(--tint)} .ibc-li.on{background:var(--tint)} .ibc-li .mid{flex:1;min-width:0} .ibc-li .r1{display:flex;gap:8px;align-items:baseline} .ibc-li .n{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:650;color:var(--navy)} .ibc-li .t{font-size:11.5px;color:var(--mut);white-space:nowrap} .ibc-li .r2{display:flex;gap:8px;align-items:center;margin-top:1px} .ibc-li .pv{flex:1;min-width:0;color:var(--mut);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;display:flex;gap:4px;align-items:center} .ibc-li .pv svg{width:15px;height:15px} .ibc-li .pv .tt{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap} .ibc-li.un .n{color:var(--ink);font-weight:800} .ibc-li.un .pv{color:var(--ink);font-weight:650} .ibc-li.un .t{color:var(--link,var(--blue));font-weight:700} .ibc-up{min-width:20px;height:20px;border-radius:999px;background:var(--blue);color:#fff;font-size:11px;font-weight:700;display:inline-flex;align-items:center;justify-content:center;padding:0 6px} .ibc-li.flash{animation:ibcFlash 1.4s ease} .ibc-empty{display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;gap:6px;flex:1;color:var(--mut);padding:30px} .ibc-empty svg{width:42px;height:42px;opacity:.5} .ibc-empty b{color:var(--navy);font-size:15px} /* ---- avatars ---- */ .ibc-av{position:relative;flex:none;width:var(--s,40px);height:var(--s,40px);border-radius:50%;display:inline-flex;align-items:center;justify-content:center;color:#fff;font-weight:700;font-size:calc(var(--s,40px)*.36);background:var(--blue);box-shadow:0 0 0 2px color-mix(in srgb,var(--card,#fff) 80%,transparent)} .ibc-av img{width:100%;height:100%;border-radius:50%;object-fit:cover;display:block} .ibc-av svg{width:52%;height:52%} .ibc-av .pr{position:absolute;right:-1px;bottom:-1px;width:28%;height:28%;min-width:9px;min-height:9px;border-radius:50%;border:2px solid var(--card,#fff);background:#9aa5b5} .ibc-av .pr.on{background:#1faa59} .ibc-av .pr.aw{background:#e3a008} .ibc-av .pr.ooo{background:#7c3aed} /* ---- thread ---- */ .ibc-th-hd{display:flex;align-items:center;gap:10px;padding:12px 8px 10px 6px;border-bottom:1px solid color-mix(in srgb,var(--line) 70%,transparent);position:relative} .ibc.x .ibc-th-hd{padding-left:16px} .ibc-th-hd .who{flex:1;min-width:0} .ibc-th-hd .who b{display:block;color:var(--navy);font-size:14.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap} .ibc-th-hd .who span{display:flex;align-items:center;gap:5px;font-size:12px;color:var(--mut)} .ibc-th-hd .who span.on{color:#17874a} .ibc-msgs{flex:1;overflow:auto;padding:10px 0 6px;display:flex;flex-direction:column;gap:2px;scrollbar-width:thin;scrollbar-color:var(--line) transparent} .ibc-ds{align-self:center;font-size:11px;font-weight:700;color:var(--mut);background:var(--field,var(--bg));padding:3px 11px;border-radius:999px;margin:6px 0 8px} .ibc-um{display:flex;align-items:center;gap:10px;color:var(--link,var(--blue));font-size:11.5px;font-weight:700;margin:10px 16px 6px} .ibc-um::before,.ibc-um::after{content:\"\";flex:1;height:1px;background:color-mix(in srgb,var(--blue) 40%,transparent)} .ibc-m{display:flex;gap:8px;padding:1px 14px;align-items:flex-end} .ibc-m.mine{flex-direction:row-reverse} .ibc-m.new{animation:ibcMsg .34s var(--ibc-ease)} .ibc-m .ibc-ma{width:28px;flex:none} .ibc-m.mine .ibc-ma{display:none} .ibc-mb{max-width:80%;display:flex;flex-direction:column;min-width:0} .ibc-m.mine .ibc-mb{align-items:flex-end} .ibc-mh{display:none;align-items:baseline;gap:8px} .ibc-mh b{color:var(--navy);font-size:13px} .ibc-mh time{font-size:11px;color:var(--mut)} .ibc-mt{padding:8px 13px;border-radius:19px;background:var(--field,var(--bg));border:1px solid color-mix(in srgb,var(--line) 80%,transparent);word-wrap:break-word;overflow-wrap:anywhere} .ibc-m:not(.mine):not(.first) .ibc-mt{border-top-left-radius:6px} .ibc-m:not(.mine):not(.last) .ibc-mt{border-bottom-left-radius:6px} .ibc-m.mine:not(.first) .ibc-mt{border-top-right-radius:6px} .ibc-m.mine:not(.last) .ibc-mt{border-bottom-right-radius:6px} .ibc[data-v=aura] .ibc-m.mine .ibc-mt{background:linear-gradient(135deg,var(--blue),color-mix(in srgb,var(--blue) 66%,#6a4cff));color:#fff;border:0;box-shadow:0 3px 10px rgba(3,95,255,.22)} .ibc-mf{display:flex;gap:4px;align-items:center;font-size:11px;color:var(--mut);margin:2px 4px 0} .ibc-m:not(.last) .ibc-mf{display:none} .ibc-tk{display:inline-flex;color:var(--mut);transition:color .3s} .ibc-tk svg{width:15px;height:15px} .ibc-tk.rd{color:#2a7bff} /* attachments */ .ibc-fc{display:flex;gap:10px;align-items:center;padding:8px 10px;border-radius:12px;border:1px solid var(--line);background:var(--card,#fff);color:var(--ink);min-width:200px} .ibc-fc .ic{width:34px;height:34px;border-radius:9px;background:var(--tint);color:var(--link,var(--blue));display:flex;align-items:center;justify-content:center} .ibc-fc b{display:block;font-size:12.5px} .ibc-fc span{font-size:11.5px;color:var(--mut)} .ibc-typing{height:22px;padding:0 18px;display:flex;align-items:center;gap:7px;color:var(--mut);font-size:12px} .ibc-dots{display:inline-flex;gap:3px} .ibc-dots i{width:6px;height:6px;border-radius:50%;background:var(--mut);animation:ibcDot 1.1s infinite} .ibc-dots i:nth-child(2){animation-delay:.15s} .ibc-dots i:nth-child(3){animation-delay:.3s} .ibc-comp{display:flex;gap:8px;align-items:flex-end;padding:8px 12px 12px} .ibc-box{flex:1;display:flex;align-items:center;gap:2px;background:var(--field,var(--bg));border:1px solid var(--line);border-radius:23px;padding:3px 6px 3px 8px;transition:border-color .15s,box-shadow .15s} .ibc-box:focus-within{border-color:var(--blue2,var(--blue));box-shadow:0 0 0 3px rgba(74,145,227,.16)} .ibc-box textarea{flex:1;min-width:0;width:auto;resize:none;border:0!important;background:transparent!important;box-shadow:none!important;color:var(--ink);font:inherit;outline:0!important;height:34px;min-height:0;padding:7px 4px!important;line-height:20px;margin:0;border-radius:0!important} .ibc-send{width:40px;height:40px;border:0;border-radius:50%;background:linear-gradient(135deg,var(--blue),var(--blue2,var(--blue)));color:#fff;display:inline-flex;align-items:center;justify-content:center;box-shadow:0 5px 14px rgba(3,95,255,.32);transition:transform .15s,opacity .2s} .ibc-send:hover{transform:scale(1.07)} .ibc-send:disabled{opacity:.4;box-shadow:none;transform:none;cursor:default} /* ---- header chat button ---- */ .ibc-btn{margin-right:2px;position:relative} :where(.ibc-btn) svg{width:23px;height:23px} .ibc-btn .ibc-nb{position:absolute;top:0;right:-2px;min-width:19px;height:19px;padding:0 5px;box-sizing:border-box;border-radius:999px;background:#e5252a;color:#fff;font-size:10.5px;font-weight:700;line-height:15px;text-align:center;border:2px solid var(--card,#fff);font-variant-numeric:tabular-nums;transition:transform .2s var(--ibc-ease)} .ibc-btn .ibc-nb[hidden]{display:none} .ibc-btn.pulse svg{animation:ibcring .9s ease 1} .ibc-btn.pulse .ibc-nb{animation:ibcPop .5s var(--ibc-ease)} .ibc-btn.dnd svg{opacity:.5} @keyframes ibcring{0%,100%{transform:rotate(0)}20%{transform:rotate(-14deg)}40%{transform:rotate(12deg)}60%{transform:rotate(-8deg)}80%{transform:rotate(5deg)}} @keyframes ibcPop{0%{transform:scale(.4)}60%{transform:scale(1.25)}100%{transform:scale(1)}} /* minimised bubble cluster,chat heads{display:inline-flex;align-items:center;gap:9px;max-width:100%;height:46px;padding:0 14px 0 8px;border-radius:999px;border:1px solid var(--line);color:var(--ink);font-weight:650; background:color-mix(in srgb,var(--card,#fff) 94%,transparent);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);box-shadow:0 12px 30px rgba(7,35,74,.2);transition:transform .2s var(--ibc-ease),box-shadow .2s} /* keyframes */ @keyframes ibcUp{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}} @keyframes ibcMsg{from{opacity:0;transform:translateY(8px) scale(.98)}to{opacity:1;transform:none}} @keyframes ibcCardIn{from{opacity:0;transform:translateX(34px) scale(.95)}to{opacity:1;transform:none}} @keyframes ibcOut{0%{opacity:1;transform:none;max-height:260px}55%{opacity:0;transform:translateX(34px) scale(.96)}100%{opacity:0;transform:translateX(34px);max-height:0;margin-top:-10px;padding-top:0;padding-bottom:0;border-width:0}} @keyframes ibcBar{from{transform:scaleX(1)}to{transform:scaleX(0)}} @keyframes ibcRing{0%{transform:scale(.9);opacity:.9}100%{transform:scale(1.5);opacity:0}} @keyframes ibcDot{0%,60%,100%{transform:translateY(0);opacity:.45}30%{transform:translateY(-4px);opacity:1}} @keyframes ibcFlash{0%,100%{background:transparent}30%{background:var(--tint)}} @keyframes ibcFade{to{opacity:0;transform:translateY(6px)}} @media (prefers-reduced-motion:reduce){.ibc,.ibc *,.ibc-nz,.ibc-nz *{animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important}} @media(max-width:560px){.ibc[data-v]{left:8px;right:8px;width:auto!important}.ibc-nz{left:8px;right:8px;width:auto}} .ibc-mt{white-space:pre-wrap;overflow-wrap:anywhere} .ibc-conn{margin:0 14px 6px;padding:6px 12px;border-radius:10px;background:color-mix(in srgb,#e5a50a 16%,transparent);color:var(--ink);font-size:12px;font-weight:600;display:none} .ibc-conn.on{display:block} .ibc-sec{padding:8px 12px 4px;font-size:11px;font-weight:800;text-transform:uppercase;letter-spacing:.5px;color:var(--mut)} .ibc-li mark,.ibc-pv mark{background:color-mix(in srgb,var(--blue) 22%,transparent);color:inherit;border-radius:3px} .ibc-tk.fail{color:#e5252a}.ibc-tk.fail svg{width:15px;height:15px} .ibc-retry{border:0;background:none;color:#e5252a;font-weight:700;font-size:12px;padding:0 4px;text-decoration:underline} border:1px solid var(--line);background:var(--card,#fff);color:var(--ink);box-shadow:0 18px 44px rgba(7,35,74,.24);animation:ibcCardIn .35s var(--ibc-ease)} .ibc-note{padding:18px 20px;color:var(--mut)} .ibc-bt{height:30px;padding:0 14px;border-radius:999px;border:1px solid var(--line);background:var(--card,#fff);color:var(--link,var(--blue));font-weight:650}.ibc-bt:hover{background:var(--tint)} @media(max-width:759px){.ibc [data-a=exp]{display:none}} /* ---- notification zone (hybrid pop-up) ---- */ .ibc-nz{position:fixed;right:18px;bottom:18px;z-index:85;width:364px;display:flex;flex-direction:column-reverse;align-items:flex-end;gap:10px;pointer-events:none;transition:bottom .4s var(--ibc-ease),opacity .22s,transform .3s var(--ibc-ease)} .ibc-nz>*{pointer-events:auto} .ibc-nz.hide{opacity:0;transform:translateY(10px);pointer-events:none}.ibc-nz.hide>*{pointer-events:none} .ibc-card{position:relative;width:100%;display:flex;flex-direction:column;gap:9px;padding:13px 14px 12px 17px;border-radius:18px;color:var(--ink); background:color-mix(in srgb,var(--card,#fff) 94%,transparent);-webkit-backdrop-filter:blur(16px) saturate(1.4);backdrop-filter:blur(16px) saturate(1.4); border:1px solid var(--line);box-shadow:0 18px 44px rgba(7,35,74,.22),0 2px 6px rgba(7,35,74,.08);overflow:hidden;cursor:pointer;transition:transform .2s var(--ibc-ease),box-shadow .2s} .ibc-card:hover{transform:translateY(-2px);box-shadow:0 22px 50px rgba(7,35,74,.26),0 2px 6px rgba(7,35,74,.08)} .ibc-card::before{content:\"\";position:absolute;left:0;top:0;bottom:0;width:5px;background:linear-gradient(var(--blue),var(--blue2,var(--blue)))} .ibc-nz[data-v=slate] .ibc-card{border-radius:10px;backdrop-filter:none;background:var(--card,#fff)} .ibc-nz[data-v=drawer] .ibc-card{border-radius:14px} .ibc-card.in{animation:ibcCardIn .5s var(--ibc-ease) both} .ibc-card.out,.ibc-cl.out,.ibc-head.out,.ibc-strip.out{animation:ibcOut .3s var(--ibc-ease) forwards;pointer-events:none} .ibc-card .r1{display:flex;gap:12px;align-items:flex-start} .ibc-avw{position:relative;flex:none} .ibc-cnt{position:absolute;top:-5px;right:-6px;min-width:19px;height:19px;border-radius:999px;background:#e5252a;color:#fff;font-size:10.5px;font-weight:800;border:2px solid var(--card,#fff);display:inline-flex;align-items:center;justify-content:center;padding:0 4px} .ibc-card .tx{flex:1;min-width:0;padding-right:40px} .ibc-card .nm{display:flex;gap:6px;align-items:baseline}.ibc-card .nm b{color:var(--navy);font-size:14px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.ibc-card .nm span{font-size:11.5px;color:var(--mut)} .ibc-card .pv{color:var(--ink);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;margin-top:1px} .ibc-card .cl{position:absolute;top:7px;right:7px;display:flex;gap:0} .ibc-card .cl button{width:26px;height:26px;border:0;border-radius:8px;background:transparent;color:var(--mut);display:inline-flex;align-items:center;justify-content:center} .ibc-card .cl button:hover{background:var(--tint);color:var(--ink)}.ibc-card .cl svg{width:15px;height:15px} .ibc-acts{display:flex;gap:6px;align-items:center} .ibc-more{display:flex;align-items:center;gap:6px;border:0;background:var(--tint);color:var(--link,var(--blue));font-weight:650;font-size:12px;padding:6px 10px;border-radius:9px;text-align:left} .ibc-more span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.ibc-more svg{width:14px;height:14px} .ibc-qr{display:flex;gap:6px;align-items:center} .ibc-qr input{flex:1;min-width:0;width:auto;height:34px;border-radius:17px;border:1px solid var(--line);background:var(--field,var(--bg));color:var(--ink);padding:0 13px;font:inherit;outline:0} .ibc-qr input:focus{border-color:var(--blue2,var(--blue));box-shadow:0 0 0 3px rgba(74,145,227,.16)} .ibc-qr .ibc-send{width:34px;height:34px}.ibc-qr .ibc-send svg{width:16px;height:16px} .ibc-bar{position:absolute;left:0;right:0;bottom:0;height:2px;background:linear-gradient(90deg,var(--blue),transparent);transform-origin:left;animation:ibcBar var(--ibc-settle,25s) linear forwards;opacity:.7} .ibc-nz:hover .ibc-bar{animation-play-state:paused} .ibc-deck{position:relative;width:100%} .ibc-deck.multi{margin-bottom:12px} .ibc-deck.multi::before,.ibc-deck.m3::after{content:\"\";position:absolute;left:12px;right:12px;bottom:-6px;height:28px;border-radius:0 0 16px 16px;background:var(--card,#fff);border:1px solid var(--line);box-shadow:0 8px 18px rgba(7,35,74,.1);z-index:-1} .ibc-deck.m3::after{left:24px;right:24px;bottom:-12px;z-index:-2;opacity:.85} .ibc-card.lst{cursor:default;padding:12px 8px 8px 14px;gap:6px} .ibc-card .lh{display:flex;align-items:center;gap:8px;padding-right:2px}.ibc-card .lh b{flex:1;color:var(--navy);font-size:13.5px} .ibc-card .lr{max-height:300px;overflow:auto;display:flex;flex-direction:column;gap:2px;scrollbar-width:thin} .ibc-lrow{display:flex;gap:10px;align-items:center;padding:7px 6px;border-radius:12px;cursor:pointer;transition:background .15s} .ibc-lrow:hover{background:var(--tint)}.ibc-lrow .mid{flex:1;min-width:0} .ibc-lrow .mid b{display:flex;gap:6px;align-items:center;color:var(--navy);font-size:13px}.ibc-lrow .mid span.p{display:block;color:var(--mut);font-size:12.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis} .ibc-lrow .ibc-ib{width:28px;height:28px} /* minimised bubble cluster, chat heads, slim strip */ .ibc-cl{display:inline-flex;align-items:center;gap:9px;max-width:100%;height:46px;padding:0 14px 0 8px;border-radius:999px;border:1px solid var(--line);color:var(--ink);font-weight:650; background:color-mix(in srgb,var(--card,#fff) 94%,transparent);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);box-shadow:0 12px 30px rgba(7,35,74,.2);transition:transform .2s var(--ibc-ease),box-shadow .2s} .ibc-cl:hover{transform:translateY(-2px)} .ibc-cl.in,.ibc-head.in,.ibc-strip.in{animation:ibcCardIn .45s var(--ibc-ease) both} .ibc-cl .ibc-up{background:#e5252a} .ibc-cl .lbl{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:13px} .ibc-cl svg{width:15px;height:15px;color:var(--mut)} .ibc-cl.quiet{height:38px;padding:0 14px;font-size:12.5px;color:var(--mut)}.ibc-cl.quiet i{width:9px;height:9px;border-radius:50%;background:var(--blue)} .ibc-avs{display:inline-flex}.ibc-avs .ibc-av+.ibc-av{margin-left:-10px} .ibc-heads{display:flex;flex-direction:column;align-items:flex-end;gap:10px} .ibc-head{position:relative;border:0;background:none;padding:0;border-radius:50%;filter:drop-shadow(0 8px 14px rgba(7,35,74,.28));transition:transform .2s var(--ibc-ease)} .ibc-head:hover{transform:scale(1.07)} .ibc-head.ring::after{content:\"\";position:absolute;inset:-4px;border-radius:50%;border:2px solid var(--blue);animation:ibcRing 1.5s ease-out 2} .ibc-head .tip{position:absolute;right:62px;top:50%;transform:translateY(-50%) translateX(6px);opacity:0;pointer-events:none;width:230px;text-align:left;background:var(--card,#fff);border:1px solid var(--line);border-radius:12px;padding:8px 11px;box-shadow:0 12px 30px rgba(7,35,74,.22);transition:opacity .18s,transform .2s var(--ibc-ease);color:var(--ink)} .ibc-head .tip b{display:block;color:var(--navy);font-size:13px}.ibc-head .tip span{display:block;color:var(--mut);font-size:12.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis} .ibc-head:hover .tip,.ibc-head:focus-visible .tip{opacity:1;transform:translateY(-50%)} .ibc-head.more{width:44px;height:44px;border-radius:50%;background:var(--navy-bg,var(--navy));color:#fff;font-weight:800;font-size:13px;display:inline-flex;align-items:center;justify-content:center} .ibc-strip{display:flex;align-items:center;gap:10px;width:100%;height:50px;padding:0 6px 0 8px;border-radius:999px;border:1px solid var(--line);background:color-mix(in srgb,var(--card,#fff) 95%,transparent);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);box-shadow:0 12px 30px rgba(7,35,74,.2);cursor:pointer} .ibc-strip .tx{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:12.5px;color:var(--mut)}.ibc-strip .tx b{color:var(--navy);margin-right:6px} .ibc-strip .ibc-up{background:#e5252a} .ibc-strip .ibc-ib{width:30px;height:30px;border-radius:50%} .ibc-sync{display:inline-flex;align-items:center;gap:8px;height:36px;padding:0 14px 0 10px;border-radius:999px;background:var(--navy-bg,var(--navy));color:#fff;font-size:12.5px;font-weight:600;box-shadow:0 10px 24px rgba(7,35,74,.3);animation:ibcCardIn .4s var(--ibc-ease) both,ibcFade .4s 2.6s forwards} .ibc-sync svg{width:16px;height:16px;color:#5fe3a1} .ibc-nz,.ibc-nz *{box-sizing:border-box}.ibc-nz{font-size:13px;line-height:1.4;color:var(--ink)} .ibc-nz button{font:inherit;cursor:pointer}.ibc-nz svg{width:18px;height:18px;flex:none} .ibc-nz button:focus-visible{outline:2px solid var(--blue);outline-offset:2px} .ibc-bt.pri{background:var(--blue);color:#fff;border-color:transparent}.ibc-bt.pri:hover{filter:brightness(1.08);background:var(--blue)} .ibc-bt.gh{border-color:transparent;background:transparent;color:var(--mut)}.ibc-bt.gh:hover{background:var(--tint);color:var(--ink)} .ibc-nz .ibc-bt{height:30px;padding:0 13px;border-radius:9px;font-size:12.5px;color:var(--ink)}.ibc-nz .ibc-bt.pri{color:#fff}.ibc-nz .ibc-bt.gh{color:var(--mut)} .ibc-nz .ibc-send{border:0;border-radius:50%;background:var(--blue);color:#fff;display:inline-flex;align-items:center;justify-content:center} .ibc-nz .ibc-ib{width:30px;height:30px;border:0;border-radius:10px;background:transparent;color:var(--mut);display:inline-flex;align-items:center;justify-content:center}.ibc-nz .ibc-ib:hover{background:var(--tint)} @media (prefers-reduced-motion:reduce){.ibc-nz,.ibc-nz *{animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important}} @media(max-width:560px){.ibc-nz{left:8px;right:8px;width:auto}} /* settings panel and picture */ .ibc-set{padding:2px 14px 12px;display:flex;flex-direction:column;overflow:visible} .ibc-set h4{margin:12px 0 2px;color:var(--mut);font-size:11px;font-weight:800;text-transform:uppercase;letter-spacing:.5px} .ibc-set .r{position:relative;display:flex;align-items:center;gap:8px;min-height:38px;color:var(--ink);font-weight:400;border-bottom:1px solid color-mix(in srgb,var(--line) 60%,transparent)} .ibc-set .r .l{flex:1 0 auto;min-width:0;display:flex;align-items:center;gap:6px;white-space:nowrap} .ibc-set button.r.nav{width:100%;padding:0;border-width:0 0 1px;border-radius:0;background:none;font:inherit;text-align:left;cursor:pointer}.ibc-set button.r.nav:last-child{border-bottom-width:0} .ibc-set button.r.nav>svg{width:16px;height:16px;color:var(--mut);flex:none}.ibc-set button.r.nav:hover{color:var(--link,var(--blue))}.ibc-set button.r.nav:focus-visible{outline:2px solid var(--blue);outline-offset:2px} .ibc-set select{height:32px;flex:0 1 172px;min-width:0;border-radius:9px;border:1px solid var(--line);background:var(--field,var(--bg));color:var(--ink);padding:0 8px;font:inherit} .ibc-set .me{position:relative;display:flex;align-items:center;gap:10px;padding:4px 0 6px}.ibc-set .me .nm{flex:1;min-width:0}.ibc-set .me .nm b{display:block;color:var(--navy);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.ibc-set .me .nm span{color:var(--mut);font-size:12px} .ibc-set .hint{color:var(--mut);font-size:12px;padding:4px 0}.ibc-set .err{color:#c0262d;font-size:12px;padding:4px 0} .ibc-set .cnt{color:var(--navy);font-size:12.5px;white-space:nowrap} .ibc-lk{border:0;background:none;color:var(--link,var(--blue));font:inherit;font-size:12.5px;font-weight:600;padding:4px 6px;border-radius:7px;cursor:pointer;white-space:nowrap}.ibc-lk:hover{background:var(--tint)} .ibc-set .sw{-webkit-appearance:none;appearance:none;position:relative;flex:none;width:36px;height:20px;margin:0;border:0;border-radius:999px;background:color-mix(in srgb,var(--mut) 45%,var(--card,#fff));cursor:pointer;transition:background .15s} .ibc-set .sw::after{content:\"\";position:absolute;top:2px;left:2px;width:16px;height:16px;border-radius:50%;background:#fff;box-shadow:0 1px 2px rgba(0,0,0,.3);transition:transform .15s} .ibc-set .sw:checked{background:var(--blue)}.ibc-set .sw:checked::after{transform:translateX(16px)}.ibc-set .sw:focus-visible{outline:2px solid var(--blue);outline-offset:2px} .ibc-set .oo{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px;padding:6px 0 8px;border-bottom:1px solid color-mix(in srgb,var(--line) 60%,transparent)} .ibc-set .oo label{color:var(--mut);font-size:12px}.ibc-set .oo input[type=date]{flex:1;min-width:0}.ibc-set .oo .brk{flex-basis:100%;height:0}.ibc-set .oo input.oon{flex:1;min-width:0;width:auto}.ibc-set .oo .ibc-bt{height:34px;padding:0 16px} .ibc-i{flex:none;width:18px;height:18px;padding:0;border:0;border-radius:50%;background:none;color:var(--mut);display:inline-flex;align-items:center;justify-content:center;cursor:help} .ibc-i svg{width:15px;height:15px}.ibc-i:hover,.ibc-i:focus-visible{color:var(--link,var(--blue));outline:0} .ibc-i::after{content:attr(data-tip);position:absolute;left:0;right:0;top:calc(100% - 3px);z-index:9;padding:7px 10px;border-radius:9px;background:var(--navy-bg,var(--navy));color:#fff;font-size:11.5px;font-weight:500;line-height:1.4;text-align:left;text-transform:none;letter-spacing:0;white-space:normal;box-shadow:0 8px 20px rgba(7,35,74,.22);opacity:0;visibility:hidden;pointer-events:none;transition:opacity .12s} .ibc-i:hover::after,.ibc-i:focus::after{opacity:1;visibility:visible} /* settings view: its own title and back arrow; the list-only controls step aside */ .ibc-sbk{display:none}.ibc-pl.set .ibc-sbk{display:inline-flex;margin-left:-8px} .ibc-pl.set .ibc-srch,.ibc-pl.set #ibcSnd,.ibc-pl.set #ibcDnd,.ibc-pl.set [data-a=new],.ibc-pl.set .ibc-fl{display:none} /* toggle icons: enabled = brand tint, disabled = muted (sound, Do Not Disturb, settings open, muted chat) */ .ibc-ib.on{background:var(--tint);color:var(--link,var(--blue))} .ibc-ib.off{color:color-mix(in srgb,var(--mut) 62%,transparent)}.ibc-ib.off:hover{color:var(--link,var(--blue))} /* expanded view: the thread side already has Expand and Close, so the list side does not repeat (and clip) them */ .ibc.x.th .ibc-hd [data-a=exp],.ibc.x.th .ibc-hd [data-a=close]{display:none} .ibc-th-hd .who b{font-weight:700}.ibc-th-hd .who span{font-weight:400} /* Phase 3: groups, announcements, edit/delete, pins, mentions */ .ibc-av.grp svg{width:50%;height:50%} .ibc-sys{align-self:center;max-width:86%;text-align:center;font-size:11.5px;color:var(--mut);background:var(--field,var(--bg));border-radius:999px;padding:3px 12px;margin:6px 0} .ibc-m.grp:not(.mine).first .ibc-mh{display:flex}.ibc-m.grp:not(.mine).first .ibc-mh time{display:none} .ibc-mr{display:flex;align-items:center;gap:4px;min-width:0}.ibc-m.mine .ibc-mr{flex-direction:row-reverse} .ibc-mr .ibc-mt{min-width:0} .ibc-mb2{flex:none;width:24px;height:24px;border:0;border-radius:8px;background:transparent;color:var(--mut);display:inline-flex;align-items:center;justify-content:center;opacity:0;transition:opacity .15s} .ibc-mb2 svg{width:16px;height:16px}.ibc-m:hover .ibc-mb2,.ibc-mb2:focus-visible{opacity:1}.ibc-mb2:hover{background:var(--tint)} @media(hover:none){.ibc-mb2{opacity:.7}} .ibc-mt.del{display:flex;align-items:center;gap:6px;font-style:italic;color:var(--mut)!important;background:transparent!important;border:1px dashed var(--line)!important;box-shadow:none!important} .ibc-mt.del svg{width:14px;height:14px;flex:none} .ibc-ed{font-size:10.5px;opacity:.72;white-space:nowrap} .ibc-mn{font-weight:700;color:var(--link,var(--blue));background:color-mix(in srgb,var(--blue) 12%,transparent);border-radius:5px;padding:0 3px} .ibc-mn.me{background:color-mix(in srgb,#e5a50a 32%,transparent);color:inherit} .ibc[data-v=aura] .ibc-m.mine .ibc-mn{color:#fff;background:rgba(255,255,255,.22)} .ibc-mnu{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin:4px 0 2px;font-size:12px;color:var(--mut)} .ibc-mnu .ibc-bt{height:28px;padding:0 11px;display:inline-flex;align-items:center;gap:5px;font-size:12px}.ibc-mnu .ibc-bt svg{width:14px;height:14px} .ibc-mnu .ibc-bt.pri{background:var(--blue);color:#fff;border-color:transparent} .ibc-eb{display:flex;flex-direction:column;gap:6px;min-width:220px;width:100%} .ibc-eb textarea{width:100%;min-height:64px;resize:vertical;border:1px solid var(--blue2,var(--blue));border-radius:14px;background:var(--field,var(--bg));color:var(--ink);font:inherit;padding:8px 11px;outline:0;box-sizing:border-box} .ibc-eb .acts{display:flex;gap:6px;justify-content:flex-end} .ibc-eb .ibc-bt{height:28px;padding:0 12px;font-size:12px}.ibc-eb .ibc-bt.pri{background:var(--blue);color:#fff;border-color:transparent} .ibc-m.flash .ibc-mt{animation:ibcFlash 1.5s ease}@keyframes ibcFlash{0%,60%{box-shadow:0 0 0 3px color-mix(in srgb,var(--blue) 45%,transparent)}100%{box-shadow:none}} .ibc-pins{position:sticky;top:-10px;z-index:2;margin:-10px 0 6px;background:color-mix(in srgb,var(--card,#fff) 94%,transparent);backdrop-filter:blur(6px);border-bottom:1px solid var(--line);font-size:12px} .ibc-pins .hd{display:flex;align-items:center;gap:7px;width:100%;border:0;background:none;color:var(--link,var(--blue));font-weight:700;font-size:11.5px;padding:6px 14px 2px;text-align:left} .ibc-pins .hd span{flex:1}.ibc-pins svg{width:13px;height:13px;flex:none} .ibc-pins .pr{display:flex;align-items:center;gap:4px;padding:0 8px 5px 14px} .ibc-pins .go{flex:1;min-width:0;border:0;background:none;color:var(--ink);text-align:left;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;padding:2px 0;cursor:pointer} .ibc-pins .go b{color:var(--navy)} .ibc-pins .ibc-ib{width:24px;height:24px} .ibc-tn{position:sticky;top:0;z-index:3;margin:0 12px 6px;padding:7px 12px;border-radius:10px;background:color-mix(in srgb,#e5252a 12%,var(--card,#fff));color:var(--ink);border:1px solid color-mix(in srgb,#e5252a 40%,transparent);font-size:12px;font-weight:600} .ibc-ro{padding:12px 16px 14px;text-align:center;color:var(--mut);font-size:12.5px;border-top:1px solid var(--line)} .ibc-comp{position:relative} .ibc-mnl{position:absolute;left:12px;right:60px;bottom:100%;margin-bottom:4px;background:var(--card,#fff);border:1px solid var(--line);border-radius:14px;box-shadow:0 12px 30px rgba(7,35,74,.2);overflow:hidden;z-index:6} .ibc-mnl[hidden]{display:none} .ibc-mnl button{display:flex;align-items:center;gap:9px;width:100%;border:0;background:none;color:var(--ink);padding:7px 12px;text-align:left;font:inherit;cursor:pointer} .ibc-mnl button.on,.ibc-mnl button:hover{background:var(--tint)} .ibc-mnl button span{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-weight:600}.ibc-mnl button i{font-style:normal;font-size:11.5px;color:var(--mut)} .ibc-ng{padding:6px 14px 8px;display:flex;flex-direction:column;gap:8px;border-bottom:1px solid var(--line)} .ibc-ng[hidden]{display:none} .ibc-ng input{height:36px;border-radius:10px;border:1px solid var(--line);background:var(--field,var(--bg));color:var(--ink);padding:0 11px;font:inherit;box-sizing:border-box;width:100%} .ibc-ng .chips{display:flex;flex-wrap:wrap;gap:6px;min-height:26px} .ibc-ng .chip{display:inline-flex;align-items:center;gap:4px;background:var(--tint);color:var(--ink);border-radius:999px;padding:3px 4px 3px 11px;font-size:12px;font-weight:600} .ibc-ng .chip button{border:0;background:none;color:var(--mut);display:inline-flex;padding:2px;cursor:pointer}.ibc-ng .chip svg{width:12px;height:12px} .ibc-ng .hint{color:var(--mut);font-size:12px} .ibc-ng .acts{display:flex;gap:8px;justify-content:flex-end} .ibc-ng .ibc-bt.pri{background:var(--blue);color:#fff;border-color:transparent}.ibc-ng .ibc-bt:disabled{opacity:.45;cursor:default} .ibc-li.sel{background:color-mix(in srgb,var(--blue) 12%,transparent)} .ibc-info{position:absolute;left:0;right:0;top:64px;bottom:0;z-index:5;background:var(--card,#fff);overflow:auto;padding:10px 14px 16px;display:flex;flex-direction:column;gap:8px} .ibc-info[hidden]{display:none} .ibc-info .ih{display:flex;align-items:center;gap:8px}.ibc-info .ih b{flex:1;color:var(--navy);font-size:14px} .ibc-info .hint{color:var(--mut);font-size:12.5px;margin:0} .ibc-info .rn{display:flex;gap:8px}.ibc-info input{flex:1;height:34px;border-radius:10px;border:1px solid var(--line);background:var(--field,var(--bg));color:var(--ink);padding:0 11px;font:inherit;box-sizing:border-box;min-width:0} .ibc-info .aq{width:100%;flex:none} .ibc-info .mrow{display:flex;align-items:center;gap:10px;padding:6px 2px;border:0;background:none;width:100%;text-align:left;color:var(--ink);font:inherit} .ibc-info .mrow.add{cursor:pointer;border-radius:10px}.ibc-info .mrow.add:hover{background:var(--tint)} .ibc-info .mrow .mid{flex:1;min-width:0;display:flex;flex-direction:column}.ibc-info .mrow .mid b{font-size:13px;color:var(--navy)}.ibc-info .mrow .mid span{font-size:12px;color:var(--mut);white-space:nowrap;overflow:hidden;text-overflow:ellipsis} .ibc-info .rl{font-size:10.5px;font-weight:800;color:var(--link,var(--blue));background:color-mix(in srgb,var(--blue) 12%,transparent);border-radius:999px;padding:2px 8px} .ibc-info .lv{display:flex;align-items:center;gap:8px;margin-top:8px;color:var(--mut)} .ibc-info .ibc-bt{height:30px;padding:0 13px}.ibc-info .ibc-bt.pri{background:var(--blue);color:#fff;border-color:transparent} .ibc-info svg{width:16px;height:16px} /* Phase 4: attachments, first-use notice, compliance exports */ .ibc-fc{margin-top:2px;max-width:100%;box-sizing:border-box} .ibc-mt .ibc-fc + *{margin-top:4px}.ibc-mt > .ibc-fc:not(:first-child){margin-top:6px} .ibc-fc .tx{flex:1;min-width:0}.ibc-fc .tx b{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:240px;color:var(--navy)} .ibc-fc .ic svg{width:18px;height:18px}.ibc-fc .ibc-ib{width:32px;height:32px;border:0;border-radius:50%;background:var(--tint);color:var(--link,var(--blue));display:inline-flex;align-items:center;justify-content:center;cursor:pointer} .ibc-fc .ibc-ib svg{width:16px;height:16px} .ibc-box .ibc-ib#ibcAttBtn{flex:none;width:30px;height:30px;border:0;border-radius:50%;background:transparent;color:var(--mut);display:inline-flex;align-items:center;justify-content:center;cursor:pointer} .ibc-box .ibc-ib#ibcAttBtn[hidden]{display:none}.ibc-box .ibc-ib#ibcAttBtn:hover{background:var(--tint);color:var(--link,var(--blue))}.ibc-box .ibc-ib#ibcAttBtn svg{width:18px;height:18px} .ibc-notice{position:absolute;inset:0;z-index:30;background:color-mix(in srgb,var(--card,#fff) 96%,transparent);backdrop-filter:blur(6px);display:flex;align-items:center;justify-content:center;padding:18px;overflow:auto} .ibc-notice[hidden]{display:none} .ibc-notice .nb{max-width:420px;display:flex;flex-direction:column;gap:6px;color:var(--ink);font-size:13px} .ibc-notice h3{margin:0 0 4px;display:flex;align-items:center;gap:9px;color:var(--navy);font-size:17px}.ibc-notice h3 svg{width:22px;height:22px;color:var(--link,var(--blue))} .ibc-notice p{margin:0 0 4px;line-height:1.5}.ibc-notice .ibc-bt{align-self:flex-start;margin-top:8px;height:36px;padding:0 18px}.ibc-notice .ibc-bt.pri{background:var(--blue);color:#fff;border-color:transparent} .ibc-cp{position:absolute;inset:60px 0 0 0;background:var(--card,#fff);z-index:6;overflow:auto;display:flex;flex-direction:column} .ibc-cp[hidden]{display:none} .ibc-cp .cph{display:flex;align-items:center;gap:8px;padding:6px 10px}.ibc-cp .cph b{color:var(--navy);font-size:14px} .ibc-cp .cpb{padding:4px 14px 18px;display:flex;flex-direction:column;gap:8px} .ibc-cp .hint{color:var(--mut);font-size:12px;margin:0}.ibc-cp .hint.r{position:relative;display:flex;align-items:center;gap:6px}.ibc-cp .ibc-sec{padding-left:0;padding-right:0}.ibc-cp .cn{color:var(--link,var(--blue));font-size:12.5px;font-weight:600;min-height:0} .ibc-cp input,.ibc-cp textarea{border-radius:10px;border:1px solid var(--line);background:var(--field,var(--bg));color:var(--ink);padding:7px 10px;font:inherit;box-sizing:border-box;width:100%} .ibc-cp .dr{display:flex;gap:10px}.ibc-cp .dr label{flex:1;font-size:12px;color:var(--mut);display:flex;flex-direction:column;gap:3px} .ibc-cp .ibc-bt{height:32px;padding:0 14px;align-self:flex-start;display:inline-flex;align-items:center;text-decoration:none}.ibc-cp .ibc-bt.pri{background:var(--blue);color:#fff;border-color:transparent} .ibc-cp .chips{display:flex;flex-wrap:wrap;gap:6px}.ibc-cp .chip{display:inline-flex;align-items:center;gap:4px;background:var(--tint);border-radius:999px;padding:3px 4px 3px 11px;font-size:12px;font-weight:600} .ibc-cp .chip button{border:0;background:none;color:var(--mut);display:inline-flex;padding:2px;cursor:pointer}.ibc-cp .chip svg{width:12px;height:12px} .ibc-cp .exr{border:1px solid var(--line);border-radius:12px;padding:9px 12px;display:flex;flex-direction:column;gap:2px;font-size:12.5px} .ibc-cp .exr b{color:var(--navy)}.ibc-cp .exr span{color:var(--mut)}.ibc-cp .exr i{font-style:normal;color:var(--ink)}.ibc-cp .exr .st{color:var(--link,var(--blue));font-weight:700} .ibc-cp .exr .acts,.ibc-cp .xr .acts{display:flex;gap:8px;margin-top:6px;flex-wrap:wrap} .ibc-cp .xr{border:1px solid color-mix(in srgb,#1faa59 50%,transparent);background:color-mix(in srgb,#1faa59 8%,var(--card,#fff));border-radius:12px;padding:10px 12px} .ibc-cp .xr p{margin:4px 0;font-size:12.5px}.ibc-cp .xr code{display:block;font-size:15px;font-weight:700;letter-spacing:.5px;padding:8px;background:var(--card,#fff);border-radius:8px;user-select:all;word-break:break-all} .ibc-cp .ibc-li{display:flex;width:100%;gap:10px;align-items:center;text-align:left} .ibc-cp .cph{position:sticky;top:0;z-index:2;background:var(--card,#fff);border-bottom:1px solid var(--line)} .ibc-th-hd .who span.oo,.ibc-hd .who span.oo,#ibcHd .who span.oo{color:#7c3aed;font-weight:600;white-space:nowrap} .ibc-oon{display:flex;align-items:flex-start;gap:8px;margin:2px 12px 8px;padding:7px 12px;border-radius:10px;background:color-mix(in srgb,#7c3aed 10%,var(--card,#fff));border:1px solid color-mix(in srgb,#7c3aed 32%,transparent);color:var(--ink);font-size:12.5px;line-height:1.35} .ibc-oon i{flex:none;width:9px;height:9px;border-radius:50%;background:#7c3aed;margin-top:4px} .ibc-set input.oon,.ibc-set input[type=date]{height:34px;border-radius:10px;border:1px solid var(--line);background:var(--field,var(--bg));color:var(--ink);padding:0 11px;font:inherit;box-sizing:border-box;min-width:0}"; document.head.appendChild(st);
  const ready = $(READY), bell = $(ANCHOR), anchor = bell || ready, btn = document.createElement('button');
  btn.className = BTN + ' ibc-btn'; btn.id = 'ibcBtn'; btn.type = 'button'; btn.title = 'Chat'; btn.setAttribute('aria-label', 'Chat'); btn.setAttribute('aria-haspopup', 'dialog'); btn.setAttribute('aria-expanded', 'false');
  btn.innerHTML = IC.chat + '<span class="ibc-nb" id="ibcBadge" hidden>0</span>';
  if (anchor && anchor.parentNode) anchor.parentNode.insertBefore(btn, anchor); else document.body.appendChild(btn);
  const w = document.createElement('div');
  w.innerHTML = '<section class="ibc" id="ibc" data-v="aura" data-view="list" role="dialog" aria-label="Chat"><div class="ibc-body">' +
    '<div class="ibc-pl" id="ibcPl"><div class="ibc-hd"><button class="ibc-ib ibc-sbk" data-a="setx" title="Back to messages" aria-label="Back to messages">' + IC.back + '</button><h3 id="ibcTtl">Messages</h3>' +
    '<button class="ibc-ib" id="ibcSnd" data-a="snd" aria-label="Message sound"></button><button class="ibc-ib" id="ibcDnd" data-a="dnd" aria-label="Do Not Disturb">' + IC.moon + '</button>' +
    '<button class="ibc-ib" id="ibcSet" data-a="set" title="Settings" aria-label="Chat settings">' + IC.gear + '</button><button class="ibc-ib" data-a="new" title="New message" aria-label="New message">' + IC.plus + '</button><button class="ibc-ib" data-a="exp" title="Expand" aria-label="Expand">' + IC.exp + '</button><button class="ibc-ib" data-a="close" title="Close" aria-label="Close chat">' + IC.x + '</button></div>' +
    '<label class="ibc-srch">' + IC.search + '<input id="ibcQ" placeholder="Search people or messages" autocomplete="off" aria-label="Search people or messages"></label>' +
    '<div class="ibc-ng" id="ibcNg" hidden><input id="ibcGN" maxlength="60" placeholder="Group name" aria-label="Group name" autocomplete="off"><div class="chips" id="ibcGC"></div><div class="acts"><button type="button" class="ibc-bt gh" data-a="ngx">Cancel</button><button type="button" class="ibc-bt pri" data-a="nggo" id="ibcGGo" disabled>Create group</button></div></div><div class="ibc-conn" id="ibcConn" role="status"></div><div class="ibc-fl" id="ibcFl"></div><div class="ibc-scr" id="ibcList"></div><div class="ibc-cp" id="ibcCp" hidden></div></div>' +
    '<div class="ibc-pr"><div class="ibc-th-hd" id="ibcHd"></div><div class="ibc-msgs" id="ibcMsgs"></div><div class="ibc-typing" id="ibcTy"></div>' +
    '<div class="ibc-comp" id="ibcComp"><div class="ibc-box"><button type="button" class="ibc-ib" id="ibcAttBtn" data-a="attach" aria-label="Attach a file" title="Attach a file" hidden>' + IC.clip + '</button><input type="file" id="ibcAtt" hidden accept=".pdf,.png,.jpg,.jpeg,.gif,.webp,.txt,.csv,.docx,.xlsx,.pptx,.doc,.xls,.ppt,.zip"><textarea id="ibcTa" rows="1" maxlength="4000" placeholder="Write a message" aria-label="Write a message"></textarea></div><button class="ibc-send" id="ibcSend" aria-label="Send" disabled>' + IC.send + '</button><div class="ibc-mnl" id="ibcMn" hidden></div></div><div class="ibc-ro" id="ibcRo" style="display:none"></div>' +
    '<div class="ibc-info" id="ibcInfo" hidden></div></div>' +
    '<div class="ibc-notice" id="ibcNotice" hidden></div></div></section><div class="ibc-nz " id="ibcNz" data-v="aura"></div><div id="ibcSr" aria-live="polite" style="position:absolute;left:-9999px;width:1px;height:1px;overflow:hidden"></div>';
  while (w.firstChild) document.body.appendChild(w.firstChild);
  if (!wired) document.addEventListener('click', click);
  $('#ibcQ').addEventListener('input', onSearch);
  $('#ibcTa').addEventListener('input', onInput);
  $('#ibcTa').addEventListener('keydown', e => {
    if (S.mn) {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); S.mn.idx = (S.mn.idx + (e.key === 'ArrowDown' ? 1 : S.mn.list.length - 1)) % S.mn.list.length; mnCheck(); return; }
      if (e.key === 'Enter' || e.key === 'Tab') { e.preventDefault(); mnPick(S.mn.idx); return; }
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); mnHide(); return; }
    }
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); sendNow(); }
  });
  $('#ibcMsgs').addEventListener('input', e => { if (e.target.id === 'ibcEd') S.editText = e.target.value; });
  $('#ibcMsgs').addEventListener('keydown', e => { if (e.target.id === 'ibcEd') { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); const b = $('[data-a=edsave]'); if (b) b.click(); } else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); S.edit = 0; render(); } } });
  $('#ibcGN').addEventListener('input', e => { if (S.ng) { S.ng.name = e.target.value; renderNg(); } });
  $('#ibcInfo').addEventListener('input', e => { if (e.target.id === 'ibcAq') { S.addq = e.target.value.trim(); clearTimeout(S.timers.aq); S.timers.aq = setTimeout(() => tx({ t: 'people', q: S.addq, ref: 'pa' + S.addq }), 200); } });
  $('#ibcSend').addEventListener('click', sendNow);
  $('#ibcAtt').addEventListener('change', e => { pickFile(e.target.files && e.target.files[0]); e.target.value = ''; });
  $('#ibcTa').addEventListener('paste', e => { const f = e.clipboardData && e.clipboardData.files && e.clipboardData.files[0]; if (f) { e.preventDefault(); pickFile(f); } });
  const prp = $('.ibc-pr'); prp.addEventListener('dragover', e => { if (e.dataTransfer && [...e.dataTransfer.types].includes('Files')) e.preventDefault(); });
  prp.addEventListener('drop', e => { const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]; if (f) { e.preventDefault(); pickFile(f); } });
  const nz = $('#ibcNz');
  nz.addEventListener('click', e => { const b = e.target.closest('[data-z]'); if (!b) return; e.stopPropagation(); zoneAct(b.dataset.z, e); });
  nz.addEventListener('keydown', e => {
    if (e.key === 'Enter' && e.target.id === 'qrIn') { const b = $('#ibcNz [data-z^=sendqr]'); if (b) zoneAct(b.dataset.z, e); }
    else if (e.key === 'Enter' && e.target.dataset && e.target.dataset.z && e.target.tagName !== 'BUTTON') zoneAct(e.target.dataset.z, e);
    else if (e.key === 'Escape') { if (S.qr) { S.qr = null; renderZone(); } else zoneAct('dismiss', e); }
  });
  nz.addEventListener('input', e => { if (e.target.id === 'qrIn') S.qrText = e.target.value; });
  nz.addEventListener('mouseenter', () => { S.nzHover = true; }); nz.addEventListener('mouseleave', () => { S.nzHover = false; });
  $('#ibcList').addEventListener('input', e => { if (e.target.id === 'ibcOoN') S.ood = Object.assign(S.ood || {}, { note: e.target.value }); });
  $('#ibcList').addEventListener('change', e => {
    const t = e.target;
    if (t.id === 'ibcBO') tx({ t: 'prefs', prefs: { badge_only: t.checked } });
    else if (t.id === 'ibcPV') tx({ t: 'prefs', prefs: { preview: t.value } });
    else if (t.id === 'ibcSD') tx({ t: 'prefs', prefs: { sound: t.checked } });
    else if (t.id === 'ibcDN') tx({ t: 'prefs', prefs: { dnd: t.checked } });
    else if (t.id === 'ibcOoOn') { if (t.checked) { S.ood = Object.assign(S.ood || {}, { on: true }); S.ooErr = ''; render(); } else { S.ood = null; S.ooErr = ''; tx({ t: 'ooo', on: false, ref: 'ooo' }); if (!(S.me && S.me.ooo && S.me.ooo.src === 'manual')) render(); } }
    else if (t.id === 'ibcOoU') { S.ood = Object.assign(S.ood || {}, { until: t.value }); }
    else if (t.id === 'ibcFile') { pickPicture(t.files && t.files[0]); t.value = ''; }
  });
  S.timers.settle = setInterval(settleTick, 1000); S.timers.avoid = setInterval(avoid, 400);
  if (!wired) { document.addEventListener('keydown', e => { if (e.key !== 'Escape' || !S.open) return; if (S.mn) { mnHide(); return; } if (S.edit) { S.edit = 0; render(); return; } if (S.info) { S.info = false; render(); return; } if (S.ng) { S.ng = null; S.newMode = false; render(); return; } closePanel(); }); addEventListener('resize', () => { if (S.ready) { place(); render(); } }); }
  const fc = () => { focusNow(); if (S.open && S.view === 'thread' && conv(S.cur) && document.hasFocus()) { markRead(conv(S.cur)); render(); } };
  if (!wired) { addEventListener('focus', () => { if (S.ready) fc(); }); addEventListener('blur', () => { if (S.ready) focusNow(); }); document.addEventListener('visibilitychange', () => { if (S.ready) fc(); }); }
  wired = true;
  S.ready = true; render();
}
/* ------------------------------------------------------------------ lifecycle: start at sign-in, shut down at sign-out (portals switch screens without reloading) */
const isReady = () => { const e = $(READY); return !!e && !e.hidden && !!(e.offsetParent || e.getClientRects().length); };
function teardown() {
  const base = S.base;
  S.stopped = true; clearInterval(S.timers.ping); clearInterval(S.timers.renew); clearTimeout(S.timers.re);
  if (S.ws) { const w = S.ws; S.ws = null; w.onclose = null; try { w.close(); } catch (e) { /* closing */ } }
  ['ibcBtn', 'ibc', 'ibcNz', 'ibcSr', 'ibcCss'].forEach(id => { const e = document.getElementById(id); if (e) e.remove(); });
  S = freshS(); if (base) document.title = base;
}
let live = false, kickT = 0;
async function sync() {
  const ok = isReady();
  if (ok && !live) {
    live = true;
    try { S.cfg = await api('/config'); } catch (e) { return; }
    if (!S.cfg || !S.cfg.enabled) return;
    if (!isReady()) { live = false; return; }
    S.base = document.title; build(); connect();
  } else if (!ok && live) {
    live = false; teardown();
  }
}
const kick = () => { clearTimeout(kickT); kickT = setTimeout(() => { sync(); if (live && S.ready) liveCheck(); }, 250); };
new MutationObserver(kick).observe(document.documentElement, { subtree: true, attributes: true, attributeFilter: ['hidden', 'class', 'style'], childList: true });
kick();
})();
