/* HRIntel — sign in, first login, password link, user menu, start-up. */
'use strict';
let INFO = {};
function closeWho(focus){ const m = $('#whomenu'); if(!m || m.hidden) return; m.hidden = true; $('#who').setAttribute('aria-expanded','false'); document.removeEventListener('click', whoOutside, true); if(focus) $('#who').focus(); }
function whoOutside(ev){ if(!ev.target.closest('.whow')) closeWho(); }
document.addEventListener('keydown', ev => { if(ev.key==='Escape' && !$('#whomenu').hidden){ ev.preventDefault(); closeWho(true); } });
const inp = (id, label, type='text', extra='') => field('f_'+id, label, `<input type="${type}" id="f_${id}" ${extra}>`, {req:1});
function box(title, msg, body, button){
  ['#nav','#who','#bell','#out','.topbar'].forEach(q => { $(q).hidden = true; }); closeWho(); $('#vas').innerHTML = ''; closeOv(); document.title = title+' · IntelliBI HRIntel';
  $('#main').innerHTML = `<div class="login"><div class="card"><div class="brand" role="img" aria-label="IntelliBI HRIntel"><img src="intellibi_logo.png" alt="IntelliBI"><span class="bsep"></span><span class="bnm"><span class="si"><span class="si-s">HR</span><span class="si-i">Intel</span></span></span></div><div><h2>${title}</h2><div class="sm mut">${msg}</div></div>${body ? `<form id="lf" novalidate>${body}<div class="note err" id="lerr" role="alert" hidden></div><button class="b" type="submit">${button}</button></form>` : ''}</div></div>`;
  const f = $('#lf input'); if(f) f.focus();
}
function onForm(path, extra={}){
  $('#lf').addEventListener('submit', async ev => { ev.preventDefault(); const b = $('#lf .b'), err = $('#lerr'), v = Object.assign({}, extra); b.disabled = true; err.hidden = true;
    document.querySelectorAll('#lf .ferr').forEach(x => { x.textContent = ''; }); document.querySelectorAll('#lf [id^="f_"]').forEach(x => { if('value' in x) v[x.id.slice(2)] = x.type==='password' ? x.value : x.value.trim(); });
    try { await api(path, v); history.replaceState(null, '', location.pathname); await open(); }
    catch(e){ const x = e.field && document.getElementById('f_'+e.field+'-e'); if(x) x.textContent = e.message; else { err.textContent = e.message; err.hidden = false; } b.disabled = false; } });
}
const pwFields = () => inp('new','New Password','password','autocomplete="new-password"') + inp('confirm','Repeat The Password','password','autocomplete="new-password"') + '<div class="xs mut">At least 8 characters, with a letter and a number.</div>';
function signIn(){ box('Sign In', 'Use your HRIntel login.', inp('email','E-Mail','email','autocomplete="username"') + inp('password','Password','password','autocomplete="current-password"') + '<div class="xs mut">No login or a forgotten password? Ask your HRIntel Super Admin for a one-time link.</div>', 'Sign In'); onForm('login'); ssoOffer(); }
// 23-Dec-2026: IntelliBI sign-in. Shadow: a button beside the normal form. Enforce: straight to IntelliBI (the Director's own login
// stays reachable at /?local only while break-glass is switched on).
async function ssoOffer(){
  try {
    const s = await (await fetch('/sso/status', { cache:'no-store' })).json();
    if(!s.enabled || !$('#lf')) return;
    if(s.mode === 'enforce' && !(s.break_glass && /[?&]local\b/.test(location.search))){ location.replace('/sso/login'); return; }
    $('#lf').insertAdjacentHTML('afterend', '<div style="margin-top:16px;padding-top:16px;border-top:1px solid var(--line,#dfe5ee)"><a class="b" id="ibisso" href="/sso/login" style="display:flex;align-items:center;justify-content:center;text-decoration:none;width:100%">Sign in with IntelliBI</a></div>');
  } catch(e){ /* the normal sign-in stays */ }
}
function firstRun(){
  if(!INFO.local) return box('HRIntel Is Not Set Up Yet', 'Open HRIntel on the computer where it runs to create the first login.');
  box('Create The First Login', 'This person becomes the Super Admin and can give logins to everyone else.', inp('name','Your Name','text','autocomplete="name"') + inp('desig','Designation') + inp('dept','Department') + inp('doj','Joining Date','date') + field('f_role','Also', `<select id="f_role">${opt('Director','Director')}${opt('HR Head','HR Head')}${opt('','Super Admin only')}</select>`) + inp('email','Login E-Mail','email','autocomplete="username"') + pwFields(), 'Create Login'); onForm('first-run'); }
Object.assign(A, {
  userMenu(){ // the account menu under your name, as in SalesIntel
    const m = $('#whomenu'); if(!m.hidden) return closeWho(true); const u = me();
    m.innerHTML = `<div class="wm-h"><span class="av" aria-hidden="true">${ini(u.name)}</span><div><b>${esc(u.name)}</b><span>${esc(u.email||'')}</span><span>${esc(D.roles.join(', '))} · ${esc(D.me)}</span></div></div>`
      + `<button type="button" role="menuitem" data-act="myProfile">${ic('user')}<span>My Profile</span></button>`
      + (D.cfg.demo ? '' : `<button type="button" role="menuitem" data-act="pwForm">${ic('lock')}<span>Change Password</span></button>`);
    m.hidden = false; $('#who').setAttribute('aria-expanded','true'); setTimeout(() => document.addEventListener('click', whoOutside, true)); m.querySelector('button').focus(); },
  myProfile(){ closeWho(); closeOv(); if(inMenu('ws-profile')) go('ws-profile'); else go('emp-profile', { id:D.me }); },
  pwForm(){ closeWho(); ov('Change Password', `<div class="fg">${inp('old','Current Password','password','autocomplete="current-password"')}<div></div>${pwFields()}</div>`, btn('Change Password','pwSave')); },
  async pwSave(){ const v = {}; ['old','new','confirm'].forEach(k => { v[k] = $('#f_'+k).value; $('#f_'+k+'-e').textContent = ''; });
    try { const r = await api('change-password', v); closeOv(); toast(r.message, 'ok'); } catch(e){ const x = e.field && document.getElementById('f_'+e.field+'-e'); if(x) x.textContent = e.message; else toast(e.message, 'er'); } },
  async signOut(){ let out = {}; try { out = await api('logout', {}) || {}; } finally { D = null; S.hist = []; S.route = ''; S.i = 0; MASK = {}; try { sessionStorage.removeItem('hrintel.nav'); } catch(e){} location.hash = ''; }
    if(out.sso_logout){ location.href = out.sso_logout; return; }       // 23-Dec-2026: signed in through IntelliBI: one logout for every application
    signIn(); },
  async viewAs(role){ try { await api('demo/as', { role }); load(await api('snap')); S.hist = []; MASK = {}; closeOv(); go(inMenu(S.route) ? S.route : firstRoute(), {}, {replace:true}); toast('Viewing as '+INFO.personas.find(p => p[0]===role)[1]); } catch(e){ toast(e.message, 'er'); } }
});
async function open(){
  load(await api('snap')); MASK = {};
  if(D.cfg.demo){ $('#tag').className = 'tag'; $('#tag').textContent = 'Sample Data'; const cur = { 'IBI-0001':'D','IBI-0002':'H','IBI-0004':'F','IBI-0006':'M','IBI-0008':'E','IBI-0018':'S' }[D.me];
    $('#vas').innerHTML = `<label class="vas" for="roleSel">Viewing As <select id="roleSel" data-ch="viewAs">${INFO.personas.map(p => opt(p[0], p[1], cur)).join('')}</select></label>`; }
  navStart();
}
(async () => {
  try {
    INFO = await api('start'); const m = /^#setup=(.+)$/.exec(location.hash);
    if(INFO.demo && !INFO.signedIn) await api('demo/as', { role:'D' });
    if(m && !INFO.demo){ box('Set Your Password', 'This link works once.', pwFields(), 'Set Password'); onForm('set-password', { code:m[1] }); }
    else if(INFO.signedIn || INFO.demo) await open(); else if(INFO.firstRun) firstRun(); else signIn();
  } catch(e){ $('#main').innerHTML = `<div class="card empty"><b>HRIntel Could Not Start</b>${esc(e.message)}<br><br><button class="b" data-act="restart">Try Again</button></div>`; }
})();
A.restart = () => location.reload();
// 29-Dec-2026: the IntelliBI logo at the top left opens Home (the first page of the person's own menu), as in every IntelliBI application
A.home = () => { if(!D) return; closeWho(); closeOv(); go(firstRoute()); };
document.addEventListener('keydown', ev => { if(ev.key==='Enter' && ev.target.matches && ev.target.matches('[data-act="home"]')){ ev.preventDefault(); A.home(); } });
setInterval(async () => {                                  // new punches and requests appear without a reload, never under an open form
  if(!D || BUSY || document.hidden || $('#ov').classList.contains('on') || /INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName)) return;
  try { const d = await api('snap'); if(D && !BUSY && !$('#ov').classList.contains('on')){ load(d); render(); } } catch(e){ /* the next action reports it */ }
}, 180000);
