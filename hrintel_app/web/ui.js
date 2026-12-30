/* HRIntel — shell: data from the server, router, navigation, shared components (the approved prototype's shell). */
'use strict';
const $ = (s,r=document) => r.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const J = o => esc(JSON.stringify(o));
const IC = {
 dash:'<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
 down:'<path d="m6 9 6 6 6-6"/>', lock:'<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>', user:'<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>', task:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M8 12l3 3 5-6"/>',
 users:'<circle cx="9" cy="8" r="3.5"/><path d="M2 20c0-3.5 3-5.5 7-5.5s7 2 7 5.5M16 4.5a3.5 3.5 0 010 7M18 14.8c2.4.6 4 2.3 4 5.2"/>',
 clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>', cal:'<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
 find:'<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.5-4.5"/>', inn:'<path d="M10 17l5-5-5-5M15 12H3M14 3h5a2 2 0 012 2v14a2 2 0 01-2 2h-5"/>',
 out:'<path d="M14 17l5-5-5-5M19 12H8M10 3H5a2 2 0 00-2 2v14a2 2 0 002 2h5"/>', pay:'<path d="M7 5h10M7 9h10M7 5c5 0 6 4 6 4s-1 4-6 4l7 7"/>',
 doc:'<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 12h6M9 16h6"/>', star:'<path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/>',
 chart:'<path d="M4 20V4M4 20h16M8 16v-5M12 16V8M16 16v-8"/>', rep:'<path d="M5 3h14v18H5z"/><path d="M9 8h6M9 12h6M9 16h3"/>',
 link:'<path d="M10 14a4 4 0 005.7 0l3-3a4 4 0 00-5.7-5.7l-1 1M14 10a4 4 0 00-5.7 0l-3 3a4 4 0 005.7 5.7l1-1"/>',
 gear:'<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1"/>',
 shield:'<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/>', chev:'<path d="M9 6l6 6-6 6"/>', bell:'<path d="M6 16V11a6 6 0 0112 0v5l2 2H4zM10 20a2 2 0 004 0"/>',
 tog:'<path d="M15 6l-6 6 6 6"/>', flag:'<path d="M5 21V4h11l-2 4 2 4H5"/>', back:'<path d="M15 6l-6 6 6 6"/>' };
const ic = (n,c='') => `<svg class="${c}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${IC[n]}</svg>`;

/* ---------- dates and numbers ---------- */
const MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'], DOW = ['Sun','Mon','Tue','Wed','Thu','Fri','Sat'];
const pad = n => String(n).padStart(2,'0');
const iso = d => d.getFullYear()+'-'+pad(d.getMonth()+1)+'-'+pad(d.getDate());
const pd = s => { const [a,b,c] = s.split('-').map(Number); return new Date(a,b-1,c); };
const fmtD = s => { if(!s) return '—'; const d = pd(s); return d.getDate()+' '+MON[d.getMonth()]+' '+d.getFullYear(); };
const fmtT = s => s ? fmtD(s.slice(0,10))+', '+tm(+s.slice(11,13)*60 + +s.slice(14,16)) : '—';
const dow = s => DOW[pd(s).getDay()];
const addD = (s,n) => { const d = pd(s); d.setDate(d.getDate()+n); return iso(d); };
const addM = (s,n) => { const d = pd(s), day = d.getDate(); d.setDate(1); d.setMonth(d.getMonth()+n); d.setDate(Math.min(day, new Date(d.getFullYear(), d.getMonth()+1, 0).getDate())); return iso(d); };
const weekStart = s => addD(s, -((pd(s).getDay()+6)%7));
const inr = n => n==null ? '—' : (n<0?'-':'')+'₹'+Math.abs(Math.round(n)).toLocaleString('en-IN');
const dur = m => Math.floor(m/60)+' h '+pad(Math.round(m%60))+' m';
const tm = m => { if(m==null) return '—'; const h = Math.floor(m/60), mi = pad(m%60); return D.cfg.time12 ? ((h%12)||12)+':'+mi+(h<12?' AM':' PM') : pad(h)+':'+mi; };
const tv = m => m==null ? '' : pad(Math.floor(m/60))+':'+pad(m%60);          // value of a time field

/* ---------- data: one snapshot, already limited by the server to what this person may see ---------- */
let D = null, TODAY = '', EMP = {}, ATT = {}, MONTH = {}, START = {}, DED = {};   // DED: the signed-in person's own deduction lines per month (29-Dec-2026)
function load(d){
  D = d; TODAY = d.today; EMP = {}; ATT = {}; MONTH = {}; DED = {};
  d.emp.forEach(e => { e.in = false; EMP[e.id] = e; }); d.scope.forEach(i => { if(EMP[i]) EMP[i].in = true; });
  d.data.forEach(addMonth);
}
function addMonth(m){ MONTH[m.m] = m.short; DED[m.m] = m.ded || null; m.att.forEach(r => { ATT[r.e+r.d] = r; }); }
let wanted = '';
function haveMonth(ym){                                    // older months are fetched when they are opened
  if(MONTH[ym] || !D.months.includes(ym)) return true;
  if(wanted !== ym){ wanted = ym; api('att?month='+ym).then(m => { addMonth(m); wanted = ''; render(); }).catch(e => { wanted = ''; toast(e.message, 'er'); }); }
  return false;
}
const loading = '<div class="card"><div class="skel" style="width:55%"></div><div class="skel" style="width:80%"></div><div class="skel" style="width:65%"></div></div>';
const E = id => EMP[id] || { id, name:id||'—', dept:'', desig:'', mgr:'', status:'' };
const isActive = e => e.status !== 'Relieved';
const reports = id => D.emp.filter(e => e.mgr===id && isActive(e));
const attOf = (id,d) => ATT[id+d];
const assess = (id,ym) => (MONTH[ym]||{})[id] || { rows:[], count:0, hrs:0, fine:0, waived:0, escalate:false };
const bal = id => D.bal[id] || { open:0, credited:0, availed:0, pending:0, lwp:0, avail:0 };
const RV = k => D.rv[k];
const ltName = c => (D.leaveTypes.find(t => t.code===c)||{name:c}).name;
const shiftAt = (code,d) => { const a = D.shifts.filter(s => s.code===code && /Active|Superseded|Retired/.test(s.status)); return a.filter(s => s.eff<=d && (!s.till || s.till>=d)).pop() || a[0] || { name:code, start:null, end:null }; };
const myShift = id => shiftAt(D.myShift[id]||'GEN', TODAY);
const probEnd = e => (D.probEnds||{})[e.id] || addD(addM(e.doj, RV('probMonths')), -1);
const tenure = e => { const a = pd(e.doj), b = pd(!isActive(e) && e.lwd ? e.lwd : TODAY), m = Math.max(0, (b.getFullYear()-a.getFullYear())*12 + b.getMonth()-a.getMonth() - (b.getDate()<a.getDate()?1:0)); return (m>=12 ? Math.floor(m/12)+' y ' : '')+(m%12)+' m'; };

const S = { route:'', p:{}, hist:[], collapsed:false, open:{}, i:0, from:'', fromI:-1 };
const me = () => E(D.me);
const is = s => [...s].some(c => D.letters.includes(c));
const can = k => D.can[k];
const scope = () => D.emp.filter(e => e.in && isActive(e));
const inScope = id => !!EMP[id] && EMP[id].in;
const mainRole = () => (D.roleList.find(r => D.roles.includes(r[0]) && r[0] !== 'Employee') || ['Employee'])[0];

/* ---------- server ---------- */
async function api(path, body){
  let r; const o = body === undefined ? {} : { method:'POST', headers:{'Content-Type':'application/json','X-HRIntel':'1'}, body:JSON.stringify(body) };
  try { r = await fetch('/api/'+path, o); } catch(e){ throw new Error('HRIntel is not reachable. Check that it is running, then try again.'); }
  const j = await r.json().catch(() => ({ error:'HRIntel gave an unexpected answer. Try again.' }));
  if(r.status===401 && D){ D = null; signIn(); }
  if(!r.ok) throw Object.assign(new Error(j.error || 'The request was not accepted.'), { field:j.field, status:r.status });
  return j;
}
let BUSY = false;
async function send(action, data, o={}){                   // one action; the answer brings the new snapshot
  if(BUSY) return null; BUSY = true; document.querySelectorAll('#ov .mf .b').forEach(b => b.setAttribute('aria-busy','true'));
  document.querySelectorAll('#ov .ferr').forEach(x => { x.textContent = ''; }); document.querySelectorAll('#ov .bad').forEach(x => x.classList.remove('bad'));
  try {
    const r = await api('do/'+action, data); load(r.snap); if(!o.keep) closeOv(); if(D) render();
    if(r.message && !o.quiet) toast(r.message, 'ok'); if(o.then) o.then(r.data); return r.data;
  } catch(e){
    const f = e.field && $('#f_'+e.field), x = e.field && document.getElementById('f_'+e.field+'-e');
    if(x){ x.textContent = e.message; if(f){ f.classList.add('bad'); f.focus(); } } else toast(e.message, 'er'); return null;
  } finally { BUSY = false; document.querySelectorAll('#ov [aria-busy]').forEach(b => b.removeAttribute('aria-busy')); }
}
const form = () => { const v = {}; document.querySelectorAll('#ov [id^="f_"]').forEach(el => { if('value' in el) v[el.id.slice(2)] = el.type==='checkbox' ? el.checked : el.value.trim(); }); return v; };

/* ---------- navigation definition (menu visibility comes from the role; the route guard repeats the check) ---------- */
/* 29-Dec-2026 menu: short names (the group says whose or what it is, so a page under it does not repeat the word; the
   heading on the page keeps the full name). The Director has no My Workspace and opens on HR Overview. A manager
   without an organisation-wide role gets My Team in place of the module groups: every page they had stays, as a tab of
   its My Team entry. A page the server would answer with "Restricted" is left out of the menu. Routes, data and rights
   are unchanged. A group may carry a fifth item: whether it is shown at all. */
const ADMIN = () => is('DHF'), TEAMV = () => is('M') && !is('DHF'), paySee = () => can('pay') || can('payPrep');
const NAV = [
 ['ws','My Workspace','user',[['ws-home','Home','E'],['ws-profile','Profile','E'],['ws-att','Attendance','E'],['ws-leave','Leave','E'],['ws-pay','Salary & Payslips','E'],['ws-docs','Documents','E'],['ws-perf','Performance','E'],['ws-req','Requests','E'],['ws-resign','Resignation','E'],['lv-hol','Holidays','E',() => !ADMIN()],['ws-pol','Policies','E'],['ws-iv','Interviews & Sessions','E',() => D.ivs.some(i => i.by_id===D.me) || D.sess.some(s => s.by_id===D.me)]], () => !is('D')],
 ['dash','Dashboards','dash',[['dash-hr','HR Overview','DHFM'],['dash-att','Attendance Overview','DHFM'],['mi-dir','Executive Summary','D'],['mi-hr','HR Analytics','DH']]],
 ['tasks','Tasks','task',[['tasks','To Do','E'],['tasks-appr','Approvals','DHFMS']]],
 ['emp','Employees','users',[['emp-master','Directory','DHFM'],['emp-profiles','Profiles','DHFM'],['emp-org','Org Chart','DHFM']]],
 ['att','Attendance','clock',[['att-daily','Daily','DHFM'],['att-monthly','Monthly','DHFM'],['att-cal','Calendar','DHFM'],['att-reg','Regularization','DHFM']]],
 ['lv','Leave','cal',[['lv-apps','Applications','DHFM'],['lv-bal','Balances','DHFM'],['lv-hist','History','DHFM'],['lv-hol','Holidays','E',() => ADMIN()]]],
 ['ta','Recruitment','find',[['ta-req','Requisitions','DHM'],['ta-cand','Candidates','DHM'],['ta-iv','Interviews','DHM'],['ta-offer','Offers','DH',() => can('pay')]]],
 ['onb','Onboarding','inn',[['onb-join','New Joiners','DHFMS'],['onb-docs','Verification','DH'],['onb-ind','Induction','DH'],['onb-kt','Knowledge Transfer','DHM']]],
 ['off','Offboarding','out',[['off-res','Resignations','DHM'],['off-exit','Exit Formalities','DHSFM'],['off-fnf','Final Settlement','DHF',paySee]]],
 ['pay','Payroll','pay',[['pay-run','Payroll Run','DHF',() => !!D.pay],['pay-inc','Incentives','DHF',paySee],['pay-slip','Payslips','DHF',() => !!D.pay],['pay-tax','Tax','DHF',() => !!D.pay]]],
 ['doc','Documents','doc',[['doc-gen','Generate','DHF'],['doc-repo','Repository','DHF']]],
 ['pf','Performance','star',[['pf-q','Quarterly Reviews','DHM'],['pf-a','Annual Reviews','DHM'],['pf-fb','Feedback','DHM'],['pf-pip','Improvement Plans','DHM']]],
 ['rep','Reports','rep',[['rep','Reports','DHFM']]],
 ['ql','Quick Links','link',[['ql','Quick Links','DHMS']]],
 ['cfg','Settings','gear',[['cfg-pol','Policies','DHFS'],['cfg-rules','Rules','DHFS'],['cfg-tpl','Templates','DHS'],['cfg-wf','Workflows','DHS']]],
 ['adm','Admin','shield',[['adm-users','Users','S'],['adm-access','Roles & Access','SD'],['adm-audit','Audit Log','SDH',() => can('audit')],['adm-notif','Notifications','DH',() => can('notices')],['adm-integ','Integrations','SD']]]
];
/* My Team: entry, its pages (the first one opens; the rest are tabs on the page), and for Exits whether there is one. */
const TEAM = [['Overview',['dash-hr','emp-master','emp-profiles','emp-org','rep','ql']],['Attendance',['att-daily','att-monthly','att-cal','att-reg','dash-att']],['Leave',['lv-apps','lv-bal','lv-hist']],['Performance',['pf-q','pf-a','pf-fb','pf-pip']],
 ['Exits',['off-res','off-exit'],() => D.res.some(r => r.e!==D.me)],['Hiring',['ta-req','ta-cand','ta-iv']],['Joiners',['onb-join','onb-kt']]];
const TEAMG = ['dash','emp','att','lv','ta','onb','off','pf','rep','ql'], TEAML = { 'dash-hr':'Overview' };
const TITLE = { 'mi-dir':'Executive Summary', 'onb-kt':'Knowledge Transfer', 'pf-pip':'Improvement Plans', 'pay-run':'Payroll Run', 'pay-slip':'Payslips', 'ws-leave':'My Leave' };   // headings that follow a renamed page
const V = {};                                             // route registry, filled by the screens files
const seen = c => is(c[2]) && (!c[3] || c[3]());            // role, and for a few pages whether there is anything to show
const gseen = g => !g[4] || g[4]();
const routeInfo = r => { let f = null; for(const g of NAV) for(const c of g[3]) if(c[0]===r){ if(D && gseen(g) && seen(c)) return { g, c }; f = f || { g, c }; } return f; };   // a page listed twice: the place this person sees
const teamItems = () => TEAM.filter(t => !t[2] || t[2]()).map(t => { const tabs = t[1].map(r => { const o = routeInfo(r); return o && seen(o.c) ? [r, TEAML[r] || o.c[1]] : null; }).filter(Boolean); return tabs.length ? [tabs[0][0], t[0], tabs] : null; }).filter(Boolean);
function menu(){                                           // the groups this person sees: [key, name, icon, [[route, name, tabs?]]]
  const out = [], team = TEAMV();
  for(const g of NAV){ if(!gseen(g)) continue;
    if(team && TEAMG.includes(g[0])){ if(g[0]==='dash'){ const it = teamItems(); if(it.length) out.push(['team','My Team','users',it]); } continue; }
    const kids = g[3].filter(seen); if(kids.length) out.push([g[0], g[1], g[2], kids.map(c => [c[0], c[1]])]); }
  return out; }
const hasR = (c, r) => c[0]===r || (c[2]||[]).some(t => t[0]===r);
const menuAt = r => { for(const g of menu()) for(const c of g[3]) if(hasR(c, r)) return { g, c }; return null; };
const inMenu = r => !!menuAt(r);

/* 29-Dec-2026: one rule for every parent menu. A parent is open or closed because the person (or a navigation) said so:
   S.open[key] is true or false, and only a group nobody has touched yet follows the page (open when it holds the
   current page). Before, the group of the current page was always drawn open, so a click on it could never close it,
   and a click on another parent also opened its first page. Now a click only opens or closes; the page stays. */
const navCur = () => REC(S.route) ? navOrigin() : S.route;
const grpAct = g => g[3].some(c => hasR(c, navCur())) || (S.route==='emp-profile' && g[0]==='emp');
const grpOpen = g => S.open[g[0]] != null ? !!S.open[g[0]] : grpAct(g);
const navRail = () => S.collapsed || matchMedia('(max-width:860px)').matches;   // icons only: the submenus are not on screen
function buildNav(){
  const n = $('#nav'); n.classList.toggle('collapsed', S.collapsed);
  let h = `<div class="nav-in"><button class="navi tog" data-act="navToggle" title="Collapse or expand the menu">${ic('tog')}<span class="lbl">Collapse Menu</span></button>`;
  {
    const open = taskList().filter(t => !t.done).length;
    h += '<ul>' + menu().map(g => { const kids = g[3], cur = navCur(), act = grpAct(g), open = grpOpen(g);
      return `<li class="grp ${open?'open':''}"><button class="navi ${act?'active':''}" data-act="grp" data-arg="${J(g[0])}" aria-expanded="${open}" title="${esc(g[1])}">${ic(g[2])}<span class="lbl">${g[1]}</span>${g[0]==='tasks'&&open?`<span class="nb">${open}</span>`:''}${ic('chev','chev')}</button>
        <ul class="sub">${kids.map(c => `<li><a class="sn ${hasR(c, cur)?'active':''}" data-go="${c[0]}">${c[1]}</a></li>`).join('')}</ul></li>`; }).join('') + '</ul>';
  }
  n.innerHTML = h + '</div>';
  const u = me(), open = taskList().filter(t => !t.done).length; n.hidden = $('#who').hidden = $('#bell').hidden = $('.topbar').hidden = false;
  $('#who').innerHTML = `<span class="av" aria-hidden="true">${ini(u.name)}</span><span class="nm">${esc(u.name)}</span>${ic('down','chev')}`; $('#who').title = (u.email ? u.email+' · ' : '')+mainRole()+' · My account';
  $('#out').hidden = !!D.cfg.demo;
  $('#bellc').innerHTML = open ? `<span class="nb">${open}</span>` : '';
}
const ini = n => esc(n.split(/\s+/).map(x => x[0]).slice(0,2).join('').toUpperCase());
const firstRoute = () => { const m = menu(); return m.length ? m[0][3][0][0] : 'ws-home'; };   // the Director: HR Overview; everyone else: Home

/* ---------- 29-Dec-2026 navigation: one browser-history entry per SCREEN ----------
   A screen is a menu page, or a record page (the employee profile) of one record. Tabs, dates, months and filters of
   the same screen replace its entry, so Back (the button and the browser's) returns to the screen you came from in one
   step, with its scroll position; tables keep their own search, filters and sort (T). The address carries the record
   and tab (#emp-profile/IBI-0004/att), so a refresh, Back / Forward and a saved address reopen the same screen through
   the same role and scope checks. The last screen is kept for this browser tab's session (the portal switcher returns
   to it). Access rules, data and saving are unchanged. */
const REC = r => !!V[r] && !routeInfo(r);
const pKeep = p => { const q = Object.assign({}, p); delete q.open; return q; };
const hashOf = (r,p) => r + (REC(r) && p.id ? '/'+encodeURIComponent(p.id)+(p.tab ? '/'+encodeURIComponent(p.tab) : '') : '');
function hashRead(){ const p = {}; let a = []; try { a = location.hash.slice(1).split('/').map(decodeURIComponent); } catch(e){} if(a[1]) p.id = a[1]; if(a[2]) p.tab = a[2]; return { r:a[0]||'', p }; }
const navState = () => ({ hr:1, i:S.i, r:S.route, p:pKeep(S.p), from:S.from, fromI:S.fromI, s:$('#main').scrollTop });
const navKeep = () => { try { if(D && S.route) history.replaceState(navState(), ''); } catch(e){} };
const navLast = () => { try { sessionStorage.setItem('hrintel.nav', JSON.stringify({ u:D.me, r:S.route, p:pKeep(S.p) })); } catch(e){} };
function navOrigin(){ const v = V[S.route] || {}; for(const r of [S.from, v.home]){ const o = routeInfo(r); if(o && seen(o.c)) return r; } return ''; }
function go(r, p={}, o={}){
  if(!V[r]) r = firstRoute();
  const same = S.route===r && (!REC(r) || String(p.id||'')===String(S.p.id||''));   // a tab, date, month or filter of this screen
  const push = !!S.route && !o.replace && !same;
  if(push){ navKeep(); if(REC(r) && !REC(S.route)){ S.from = S.route; S.fromI = S.i; } S.i++; }
  if(!REC(r)){ S.from = ''; S.fromI = -1; }
  S.route = r; S.p = p; const ri = menuAt(r); if(ri && !same) S.open[ri.g[0]] = true;
  render(); $('#main').scrollTop = 0;
  try { history[push ? 'pushState' : 'replaceState'](navState(), '', '#'+hashOf(r, p)); } catch(e){ if(location.hash.slice(1) !== r) location.hash = r; }
  navLast();
}
function navStart(){                                         // after sign-in or a refresh: the same screen again
  const st = history.state, h = hashRead(); let last = null; try { last = JSON.parse(sessionStorage.getItem('hrintel.nav') || 'null'); } catch(e){}
  S.route = ''; S.i = 0; S.from = ''; S.fromI = -1; const ok = r => V[r] && (REC(r) || inMenu(r));
  if(st && st.hr && ok(st.r) && st.r===h.r){ S.i = st.i||0; go(st.r, st.p||{}, {replace:true}); S.from = REC(st.r) ? st.from||'' : ''; S.fromI = st.fromI ?? -1; render(); $('#main').scrollTop = st.s||0; navKeep(); }
  else if(ok(h.r)) go(h.r, h.p, {replace:true});
  else if(!location.hash && last && last.u===D.me && ok(last.r)) go(last.r, last.p||{}, {replace:true});
  else go(firstRoute(), {}, {replace:true});
}
let NAV_SILENT = 0;
addEventListener('popstate', ev => { const st = ev.state;
  if(NAV_SILENT > 0){ NAV_SILENT--; return; }
  if(!D || !st || !st.hr || !V[st.r]) return;
  if($('#ov').classList.contains('on') && st.i !== S.i){ NAV_SILENT++; history.go(S.i - st.i); ovClose(); return; }   // Back closes the open window first
  const was = S.route; S.route = st.r; S.p = st.p||{}; S.i = st.i||0; S.from = st.from||''; S.fromI = st.fromI ?? -1; const ri = menuAt(S.route); if(ri && was !== S.route) S.open[ri.g[0]] = true;
  render(); $('#main').scrollTop = st.s||0; navLast(); });
{ let t = 0; $('#main').addEventListener('scroll', () => { clearTimeout(t); t = setTimeout(navKeep, 250); }, { passive:true }); }
function render(){
  buildNav(); const v = V[S.route], m = $('#main'), ri = routeInfo(S.route);
  const allowed = v.roles ? is(v.roles) : ri ? is(ri.c[2]) : true;
  const mi = menuAt(S.route), team = !!mi && mi.g[0]==='team';
  const title = team && S.route==='dash-hr' ? 'Team Overview' : TITLE[S.route] || (typeof v.t === 'function' ? v.t(S.p) : v.t);
  /* 29-Dec-2026: the line above the heading shows the PARENTS only (the heading names the page). A menu page: its
     module, as a label. A record page: module › the list it was opened from, both as links. */
  let crumb = ri ? esc(mi ? mi.g[1] : ri.g[1]) : esc(v.g||'');
  if(!ri){ let o = routeInfo(navOrigin()); const om = o && menuAt(o.c[0]); if(om && om.g[0]==='team') o = { g:['team','My Team','',[]], c:[o.c[0], TEAML[o.c[0]] || o.c[1]] };
    if(o){ const first = o.g[3].find(seen), lst = S.from===o.c[0] && S.fromI >= 0 && S.fromI < S.i ? `data-act="crumbBack"` : `data-go="${o.c[0]}"`;
    crumb = (first && first[0]!==o.c[0] ? `<a data-go="${first[0]}">${o.g[1]}</a>` : esc(o.g[1])) + ' › ' + `<a ${lst}>${o.c[1]}</a>`; } }
  const back = S.i > 0 ? `<button class="b sec s" data-act="back">${ic('back')}Back</button>` : '';
  let body;
  if(!allowed) body = `<div class="card empty"><b>Access Restricted</b>Your role does not include this page.<br><br><button class="b" data-go="${firstRoute()}">Go To My Home Page</button></div>`;
  else { try { body = v.r(S.p); } catch(e){ console.error(e); body = `<div class="card empty"><b>This page could not be loaded</b>${esc(e.message)}<br><br><button class="b" data-act="reload">Try Again</button></div>`; } }
  const sib = team ? mi.c[2] : ri && gseen(ri.g) ? ri.g[3].filter(seen) : [];
  const subnav = sib.length > 1 ? `<div class="subnav${team?' team':''}">${sib.map(c => `<a class="${c[0]===S.route?'on':''}" data-go="${c[0]}">${c[1]}</a>`).join('')}</div>` : '';
  m.innerHTML = `<div>${subnav}<div class="hd"><div><div class="bc">${crumb}</div><h2>${esc(title)}</h2></div><div class="ha">${allowed && v.act ? v.act(S.p) : ''}${back}</div></div>${v.d && allowed ? `<p class="desc">${v.d}</p>`:''}${body}</div>`;
  document.title = title + ' · IntelliBI HRIntel';
  if(allowed && S.p.open && v.open){ const id = S.p.open; S.p = Object.assign({}, S.p); delete S.p.open; v.open(id); }
}
/* ---------- small components ---------- */
const PILL = [[/^(approved|active|present|published|signed|accepted|verified|completed|connected|joined|settled|paid|ready|done|on time|selected|offboarding completed|successfully completed)/i,'grn'],
 [/^(pending|draft|due|feedback pending|in progress|under review|probation|notice|test mode|scheduled for|awaiting|requested|waived|late|calculated|generated|submitted|extended|exit formalities|on hold|to be calculated)/i,'amb'],
 [/^(rejected|absent|overdue|declined|cancelled|expired|action needed|missing|error|unsuccessful|fine|formal warning|performance concern|high|discrepancy|possible duplicate)/i,'red'],
 [/^(upcoming|scheduled|sent|offer|interview|shortlisted|screening|application|background|rescheduled|on leave|medium|hourly|appreciation|positive)/i,'blu'],
 [/^(half|early|returned|cancellation|improvement|coaching|restricted)/i,'org'],[/^(holiday|employee response)/i,'teal']];
const pill = (t, c) => { if(t==null || t==='') return '—'; if(!c){ c = 'gry'; for(const [re,k] of PILL) if(re.test(t)){ c = k; break; } } return `<span class="pill p-${c}">${esc(t)}</span>`; };
const lnk = (t, r, p={}) => `<a class="lk" data-go="${r}" data-p="${J(p)}">${esc(t)}</a>`;
const EN = id => !id ? '—' : inScope(id) ? lnk(E(id).name, 'emp-profile', { id }) : esc(E(id).name);
const btn = (t, act, arg, cls='') => `<button class="b ${cls}" data-act="${act}" data-arg="${J(arg ?? null)}">${t}</button>`;
const kpis = (a, cls='') => `<div class="kg ${cls}">` + a.map(k => `<${k.go||k.act?'button':'div'} class="k c-${k.c||'blu'} ${k.on?'on':''}" ${k.go?`data-go="${k.go}" data-p="${J(k.p||{})}"`:''} ${k.act?`data-act="${k.act}" data-arg="${J(k.arg ?? null)}"`:''}><span class="l">${k.l}</span><span class="v">${k.v}</span>${k.s?`<span class="s">${k.s}</span>`:''}</${k.go||k.act?'button':'div'}>`).join('') + '</div>';
const kv = a => '<div class="kv">' + a.filter(Boolean).map(x => `<div><div class="kl">${x[0]}</div><div class="kvv">${x[1] ?? '—'}</div></div>`).join('') + '</div>';
const card = (title, body, right='') => `<div class="card">${title ? `<div class="ct">${title}${right?`<span class="r">${right}</span>`:''}</div>`:''}${body}</div>`;
const steps = (list, cur) => '<div class="steps">' + list.map((s,i) => `<span class="stp ${i<cur?'dn':i===cur?'cu':''}"><i>${i<cur?'✓':i+1}</i>${s}</span>`).join('') + '</div>';
const flow = a => '<div class="flow">' + a.map(s => { const [t,d,c] = s.split('|'); return `<div class="fs ${c||''}"><b>${t}</b><span>${d||''}</span></div>`; }).join('') + '</div>';
const tabs = (list, cur, extra={}) => '<div class="tabs">' + list.map(t => `<button class="${t[0]===cur?'on':''}" data-go="${S.route}" data-p="${J(Object.assign({}, S.p, extra, { tab:t[0] }))}">${t[1]}</button>`).join('') + '</div>';
const hbar = (items, max) => { max = max || Math.max(1, ...items.map(i => i.v)); return '<div class="hb">' + items.map(i => `<div class="hbr" ${i.go?`data-go="${i.go}" data-p="${J(i.p||{})}"`:''}><span class="bl">${esc(i.l)}</span><span class="bt"><i style="width:${i.v>0?Math.max(2,Math.round(i.v/max*100)):0}%;${i.c?`background:${i.c}`:''}"></i></span><span class="bv">${i.t ?? i.v}</span></div>`).join('') + '</div>'; };
function vcol(items, o={}){                                 // column chart; every column is clickable
  const W = o.w || 560, H = o.w ? 190 : 170, pl = 30, pb = 22, pt = 12, max = Math.max(1, ...items.map(i => i.v)), top = Math.ceil(max/ (o.step||2)) * (o.step||2), bw = (W-pl-8)/items.length;
  const y = v => pt + (H-pt-pb) * (1 - v/top);
  let g = ''; for(let t=0; t<=top; t+=top/2) g += `<line x1="${pl}" x2="${W-4}" y1="${y(t)}" y2="${y(t)}" stroke="var(--kl-e6ebf3,#e6ebf3)"/><text x="${pl-6}" y="${y(t)+4}" text-anchor="end">${o.fmt?o.fmt(t):t}</text>`;
  return `<svg class="ch" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(o.label||'Chart')}">${g}` + items.map((i,k) => `<g class="col" ${i.go?`data-go="${i.go}" data-p="${J(i.p||{})}"`:''}><rect x="${pl+k*bw+bw*.18}" y="${y(i.v)}" width="${bw*.64}" height="${Math.max(0,H-pb-y(i.v))}" rx="3" fill="${i.c||'var(--kf-035fff,#035fff)'}"><title>${esc(i.l)}: ${o.fmt?o.fmt(i.v):i.v}</title></rect><text x="${pl+k*bw+bw/2}" y="${H-6}" text-anchor="middle">${esc(i.s||i.l)}</text></g>`).join('') + '</svg>';
}
function line(pts, o={}){
  const W = o.w || 560, H = o.w ? 190 : 160, pl = 48, pb = 22, pt = 12, vals = pts.map(p => p.v), mx = o.max ?? Math.max(...vals), mn = o.min ?? Math.min(...vals), sp = (mx-mn)||1;
  const x = i => pl + (W-pl-30) * i/(pts.length-1), y = v => pt + (H-pt-pb) * (1 - (v-mn)/sp), path = pts.map((p,i) => (i?'L':'M')+x(i).toFixed(1)+' '+y(p.v).toFixed(1)).join(' ');
  return `<svg class="ch" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(o.label||'Trend')}"><line x1="${pl}" x2="${W-4}" y1="${y(mn)}" y2="${y(mn)}" stroke="var(--kl-e6ebf3,#e6ebf3)"/><line x1="${pl}" x2="${W-4}" y1="${y(mx)}" y2="${y(mx)}" stroke="var(--kl-e6ebf3,#e6ebf3)"/>
   <text x="${pl-6}" y="${y(mx)+4}" text-anchor="end">${o.fmt?o.fmt(mx):mx}</text><text x="${pl-6}" y="${y(mn)+4}" text-anchor="end">${o.fmt?o.fmt(mn):mn}</text>
   <path d="${path} L${x(pts.length-1)} ${H-pb} L${x(0)} ${H-pb} Z" fill="rgba(3,95,255,.08)"/><path d="${path}" fill="none" stroke="var(--kl-035fff,#035fff)" stroke-width="2"/>
   ${pts.map((p,i) => `<g class="col" ${p.go?`data-go="${p.go}" data-p="${J(p.p||{})}"`:''}><circle cx="${x(i)}" cy="${y(p.v)}" r="${i===pts.length-1?4.5:3}" fill="${i===pts.length-1?'var(--kf-f45e1e,#f45e1e)':'var(--kf-035fff,#035fff)'}"><title>${esc(p.l)}: ${o.fmt?o.fmt(p.v):p.v}</title></circle><text x="${x(i)}" y="${H-6}" text-anchor="middle">${esc(p.l)}</text></g>`).join('')}</svg>`;
}

/* ---------- table: search, filters, sortable sticky headers, drill-down presets, horizontal scroll ---------- */
const T = {};
function tbl(id, cols, rows, o={}){
  const prev = T[id]; T[id] = { cols, rows, o, q: prev && prev.key===S.route ? prev.q : '', s: prev && prev.key===S.route ? prev.s : null, f: Object.assign({}, prev && prev.key===S.route ? prev.f : {}, o.preset||{}), key:S.route };
  return `<div id="t-${id}">${tblHtml(id)}</div>`;
}
const cellV = (c,r) => c.v ? c.v(r) : (c.f ? String(c.f(r)).replace(/<[^>]+>/g,'') : r[c.k]);
function tblRows(id){
  const t = T[id], q = t.q.trim().toLowerCase(); let rows = t.rows.filter(r => {
    for(const k in t.f){ if(t.f[k]==='' || t.f[k]==null) continue; const c = t.cols.find(c => c.k===k); const val = c ? cellV(c,r) : r[k]; if(String(val) !== String(t.f[k])) return false; }
    return !q || t.cols.some(c => String(cellV(c,r) ?? '').toLowerCase().includes(q)); });
  if(t.s){ const c = t.cols.find(c => c.k===t.s.k), d = t.s.d; rows = rows.slice().sort((a,b) => { const x = cellV(c,a), y = cellV(c,b); return (typeof x==='number' && typeof y==='number' ? x-y : String(x ?? '').localeCompare(String(y ?? ''), 'en', {numeric:true})) * d; }); }
  return rows;
}
function tblBody(id){
  const t = T[id], rows = tblRows(id);
  if(!rows.length) return `<tr><td colspan="${t.cols.length}"><div class="empty"><b>${t.rows.length ? 'No Matching Records' : (t.o.empty || 'Nothing To Show')}</b>${t.rows.length ? 'Change the search or clear the filters.' : (t.o.emptySub || '')}</div></td></tr>`;
  return rows.map(r => { const k = t.o.row ? t.o.row(r) : null;
    const attr = k ? (k.go ? `class="rk" data-go="${k.go}" data-p="${J(k.p||{})}"` : `class="rk" data-act="${k.act}" data-arg="${J(k.arg ?? null)}"`) : '';
    return `<tr ${attr}>` + t.cols.map(c => { const h = String(c.f ? c.f(r) : esc(r[c.k] ?? '—')); const short = !c.nw && !/<(button|input|select|textarea|br)/.test(h) && h.replace(/<[^>]*>/g, '').trim().length <= 24; return `<td class="${c.num?'num':''} ${c.nw||short?'nw':''}">${h}</td>`; }).join('') + '</tr>'; }).join('');
}
function tblHtml(id){
  const t = T[id], o = t.o, n = tblRows(id).length;
  const fl = (o.filters||[]).map(k => { const c = t.cols.find(c => c.k===k); const vals = [...new Set(t.rows.map(r => cellV(c,r)))].filter(v => v!=null && v!=='').sort();
    return `<select aria-label="Filter by ${esc(c.t)}" data-tf="${id}" data-k="${k}" id="f-${id}-${k}"><option value="">${esc(c.t)}: All</option>${vals.map(v => `<option ${String(t.f[k])===String(v)?'selected':''}>${esc(v)}</option>`).join('')}</select>`; }).join('');
  const chips = Object.keys(t.f).filter(k => t.f[k]!=='' && t.f[k]!=null && !(o.filters||[]).includes(k)).map(k => `<span class="chip">${esc((t.cols.find(c=>c.k===k)||{t:k}).t)}: ${esc(t.f[k])}<button data-act="tblClear" data-arg="${J([id,k])}" aria-label="Clear filter">×</button></span>`).join('');
  const bar = o.bare ? '' : `<div class="tb">${o.search===false?'':`<input type="search" id="q-${id}" data-tq="${id}" placeholder="Search" value="${esc(t.q)}" aria-label="Search this table">`}${fl}${chips}<span class="cnt" id="c-${id}">${n} of ${t.rows.length}</span>${o.export===false||!can('export')?'':`<button class="b sec s" data-act="export" data-arg="${J(id)}">Export</button>`}</div>`;
  return bar + `<div class="tw ${o.cls||''}"><table><thead><tr>${t.cols.map(c => `<th class="so ${c.num?'num':''}" data-act="tblSort" data-arg="${J([id,c.k])}">${c.t}${t.s && t.s.k===c.k ? `<span class="ar">${t.s.d>0?'▲':'▼'}</span>`:''}</th>`).join('')}</tr></thead><tbody id="b-${id}">${tblBody(id)}</tbody></table></div>`;
}
const tblRefresh = id => { $('#b-'+id).innerHTML = tblBody(id); const c = $('#c-'+id); if(c) c.textContent = tblRows(id).length + ' of ' + T[id].rows.length; };

/* ---------- overlay, confirmation, toast ---------- */
function ov(title, body, foot='', cls='modal', sub=''){
  delete $('#ov').dataset.ask;
  $('#ov').innerHTML = `<div class="ovb" data-act="closeOv"></div><div class="${cls}" role="dialog" aria-modal="true" aria-label="${esc(title)}"><div class="mh"><div><h3>${title}</h3>${sub?`<div class="msub">${sub}</div>`:''}</div><button class="x" data-act="closeOv" aria-label="Close">×</button></div><div class="mb">${body}</div><div class="mf">${foot}<button class="b cls" data-act="closeOv">Close</button></div></div>`;
  $('#ov').classList.add('on'); OVD = false; const f = $('#ov .mb input:not([readonly]), #ov .mb select, #ov .mb textarea') || $('#ov .x'); if(f) f.focus();
}
const closeOv = () => { $('#ov').classList.remove('on'); $('#ov').innerHTML = ''; OVD = false; };
/* 29-Dec-2026: a window with typed or changed values is not discarded silently — Close, Escape, a click outside, a
   link or Back first ask inside the same window (nothing is asked when nothing was changed) */
let OVD = false, OVTHEN = null;
function ovClose(then){ if(!$('#ov').classList.contains('on')){ if(then) then(); return; }
  if(!OVD || $('#ov').dataset.ask){ closeOv(); if(then) then(); return; }
  OVTHEN = then || null; if($('#ovg')) return; const mf = $('#ov .mf'); if(!mf){ closeOv(); if(then) then(); return; }
  mf.insertAdjacentHTML('afterbegin', `<div class="ovg" id="ovg" role="alert"><span>Discard your changes?</span><button class="b sec s" data-act="ovStay">Keep Editing</button><button class="b s" data-act="ovDiscard">Discard Changes</button></div>`); $('#ovg button').focus(); }
document.addEventListener('input', ev => { const el = ev.target; if(el.closest && el.closest('#ov .mb') && el.type!=='search' && !el.dataset.tq && !el.dataset.tf) OVD = true; });
document.addEventListener('change', ev => { const el = ev.target; if(el.closest && el.closest('#ov .mb') && el.type!=='search' && !el.dataset.tq && !el.dataset.tf) OVD = true; });
addEventListener('beforeunload', ev => { if(OVD && !$('#ov').dataset.ask && $('#ov').classList.contains('on')){ ev.preventDefault(); ev.returnValue = ''; } });
let ASK = null;
function ask(title, msg, okLabel, cb, o={}){
  ASK = { cb, o };
  ov(title, `<div>${msg}</div>${o.reason ? `<div class="f"><label for="askReason">${o.reasonLabel||'Reason'} <em>*</em></label><textarea id="askReason" placeholder="Required. Recorded in the audit log."></textarea><div class="ferr" id="askErr"></div></div>`:''}${o.extra||''}`, `<button class="b sec" data-act="closeOv">${o.cancel||'Keep As It Is'}</button><button class="b ${o.cls||''}" data-act="askOk">${okLabel}</button>`);
  $('#ov').dataset.ask = '1';
}
function toast(msg, kind=''){ const t = document.createElement('div'); t.className = 'tst '+kind; t.textContent = msg; $('#toast').appendChild(t); setTimeout(() => t.remove(), 3400); }
const opt = (v,t,cur) => `<option value="${esc(v)}" ${String(v)===String(cur)?'selected':''}>${esc(t)}</option>`;
const val = id => { const e = document.getElementById(id); return e ? e.value.trim() : ''; };
const field = (id, label, html, o={}) => `<div class="f ${o.full?'full':''}"><label for="${id}">${label}${o.req?' <em>*</em>':''}</label>${html}${o.hint?`<div class="hint">${o.hint}</div>`:''}<div class="ferr" id="${id}-e"></div></div>`;
const sel = (id, opts, cur='') => `<select id="${id}">${opts.map(o => `<option ${o===cur?'selected':''}>${esc(o)}</option>`).join('')}</select>`;
/* ---------- actions ---------- */
const A = {
  closeOv(){ ovClose(); }, ovStay(){ const g = $('#ovg'); if(g) g.remove(); OVTHEN = null; }, ovDiscard(){ const t = OVTHEN; OVTHEN = null; closeOv(); if(t) t(); },
  back(){ if(S.i > 0) history.back(); }, crumbBack(){ if(S.fromI >= 0 && S.fromI < S.i) history.go(S.fromI - S.i); },
  reload(){ render(); }, navToggle(){ S.collapsed = !S.collapsed; buildNav(); },
  grp(k){ const g = menu().find(g => g[0]===k); if(!g) return;
    if(navRail()){                                           // icons only: a click shows the group (the wide menu opens; on a phone its first page, as before)
      if(S.collapsed){ S.collapsed = false; S.open[k] = true; buildNav(); } else if(!grpAct(g)) go(g[3][0][0]);
    } else { S.open[k] = !grpOpen(g); buildNav(); }          // open or close; the page on screen stays as it is
    const b = [...document.querySelectorAll('#nav [data-act="grp"]')].find(b => b.dataset.arg===JSON.stringify(k)); if(b) b.focus({ preventScroll:true }); },
  tblSort([id,k]){ const t = T[id]; t.s = t.s && t.s.k===k ? (t.s.d>0 ? {k,d:-1} : null) : {k,d:1}; $('#t-'+id).innerHTML = tblHtml(id); },
  tblClear([id,k]){ delete T[id].f[k]; if(S.p.f) delete S.p.f[k]; $('#t-'+id).innerHTML = tblHtml(id); },
  export(id){                                              // what the table shows now, as CSV for Excel
    const t = T[id], rows = tblRows(id), box = document.createElement('div'), cols = t.cols.filter(c => c.k!=='a');
    const text = (c,r) => { if(c.num && c.v) return c.v(r); if(!c.f) return r[c.k] ?? ''; box.innerHTML = c.f(r); return box.textContent.trim(); };
    const safe = v => { v = String(v ?? ''); if(/^[=+\-@\t\r]/.test(v) && isNaN(v)) v = "'"+v; return '"'+v.replace(/"/g,'""')+'"'; };   // a cell is never read as a formula
    const csv = '\uFEFF' + [cols.map(c => safe(c.t))].concat(rows.map(r => cols.map(c => safe(text(c,r))))).map(r => r.join(',')).join('\r\n');
    const a = document.createElement('a'), page = document.title.split(' · ')[0]; a.href = URL.createObjectURL(new Blob([csv], { type:'text/csv' })); a.download = `HRIntel ${page} ${TODAY}.csv`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
    send('export.log', { page, rows:rows.length }, { keep:1 }); },
  askOk(){ if(!ASK) return; let reason = ''; if(ASK.o.reason){ reason = val('askReason'); if(!reason){ $('#askErr').textContent = 'Enter a reason to continue.'; return; } } const cb = ASK.cb, extra = form(); ASK = null; closeOv(); cb(reason, extra); }
};
document.addEventListener('click', ev => {
  const el = ev.target.closest('[data-act],[data-go]'); if(!el) return;
  if(el.dataset.act){ if(el.tagName==='A') ev.preventDefault(); const f = A[el.dataset.act]; if(f) f(el.dataset.arg ? JSON.parse(el.dataset.arg) : undefined, el); return; }
  ev.preventDefault(); const r = el.dataset.go, p = el.dataset.p ? JSON.parse(el.dataset.p) : {}; ovClose(() => go(r, p));
});
document.addEventListener('input', ev => { const el = ev.target; if(el.dataset.tq){ T[el.dataset.tq].q = el.value; tblRefresh(el.dataset.tq); } });
document.addEventListener('change', ev => { const el = ev.target;
  if(el.dataset.tf){ T[el.dataset.tf].f[el.dataset.k] = el.value; tblRefresh(el.dataset.tf); }
  else if(el.dataset.ch && A[el.dataset.ch]) A[el.dataset.ch](el.value, el); });
document.addEventListener('keydown', ev => { if(ev.key==='Escape' && $('#ov').classList.contains('on')) ovClose(); });
addEventListener('hashchange', () => { if(history.state && history.state.hr) return; const h = hashRead();   // an address typed or pasted by hand
  if(D && V[h.r]){ S.i++; S.route = ''; go(h.r, h.p, {replace:true}); } });
