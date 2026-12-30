/* HRIntel — Help Centre (30-Dec-2026). The ? icon in the header opens a panel with the user manual. The manual comes from
   the server already limited to what the signed-in person's roles allow (hrintel/help.py); this file only shows and
   searches it. It is asked for once per person and role set (again after "Viewing As" changes the person). */
'use strict';
const HC = { data:null, key:'', q:'', art:'', err:'' };
const hcKey = () => D ? D.me+'|'+D.roles.join(',')+'|'+D.letters : '';
const hcX = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';
function hcClose(focus){ const p = $('#hcpanel'); if(!p || p.hidden) return; p.hidden = true; $('#helpbtn').setAttribute('aria-expanded','false'); document.removeEventListener('click', hcOutside, true); if(focus) $('#helpbtn').focus(); }
function hcOutside(ev){ if(!ev.target.closest('.hcw')) hcClose(); }
document.addEventListener('keydown', ev => { const p = $('#hcpanel'); if(ev.key==='Escape' && p && !p.hidden){ ev.preventDefault(); ev.stopPropagation(); if(HC.art){ HC.art = ''; hcBody(); } else hcClose(true); } }, true);
const hcAll = () => (HC.data ? HC.data.cats : []).flatMap(c => c.articles.map(a => ({ c:c.title, a })));
function hcIndex(){ const d = document.createElement('div'); hcAll().forEach(x => { d.innerHTML = x.a.html; x.a._t = (x.a.title+' '+x.c+' '+x.a.kw+' '+d.textContent).toLowerCase(); }); }
const hcRow = (a, cat) => `<button type="button" class="hc-a" data-act="hcOpen" data-arg="${J(a.id)}"><span>${esc(a.title)}</span>${cat ? `<small>${esc(cat)}</small>` : ''}</button>`;
function hcBody(){
  const b = $('#hcbody'); if(!b) return; const back = $('#hcback'), q = $('#hcq');
  const x = HC.art && hcAll().find(x => x.a.id===HC.art);
  back.hidden = !x; q.hidden = !!x;
  if(HC.err){ b.innerHTML = `<div class="hc-e">${esc(HC.err)}</div>`; return; }
  if(!HC.data){ b.innerHTML = '<div class="hc-e">Loading…</div>'; return; }
  if(x){ b.innerHTML = `<div class="hc-art"><div class="hc-ct">${esc(x.c)}</div><h3>${esc(x.a.title)}</h3>${x.a.html}${x.a.route && inMenu(x.a.route) && S.route!==x.a.route ? `<div class="hc-go"><button type="button" class="b s" data-act="hcGo" data-arg="${J(x.a.route)}">Open This Page</button></div>` : ''}</div>`; b.scrollTop = 0; return; }
  const words = HC.q.toLowerCase().split(/\s+/).filter(Boolean);
  if(words.length){ const hit = hcAll().filter(x => words.every(w => x.a._t.includes(w)));
    b.innerHTML = hit.length ? hit.map(x => hcRow(x.a, x.c)).join('') : '<div class="hc-e">No topic matches. Try another word.</div>'; return; }
  b.innerHTML = HC.data.cats.length ? HC.data.cats.map(c => `<div class="hc-ct">${esc(c.title)}</div>` + c.articles.map(a => hcRow(a)).join('')).join('') : '<div class="hc-e">No help topics are available for your role yet.</div>';
}
Object.assign(A, {
  async help(){
    const p = $('#hcpanel'); if(!p || !D) return; if(!p.hidden) return hcClose(true);
    if(typeof closeWho === 'function') closeWho();
    if(!p.firstChild){
      p.innerHTML = `<div class="hc-h"><button type="button" class="hc-x" id="hcback" data-act="hcBack" aria-label="Back to all topics" title="Back" hidden>${ic('back')}</button><b>Help Centre</b><button type="button" class="hc-x" data-act="hcClose" aria-label="Close Help Centre" title="Close">${hcX}</button></div>`
        + '<input class="hc-q" id="hcq" type="search" placeholder="Search help" aria-label="Search help" autocomplete="off"><div class="hc-b" id="hcbody"></div>';
      $('#hcq').addEventListener('input', ev => { HC.q = ev.target.value; hcBody(); });
    }
    p.hidden = false; $('#helpbtn').setAttribute('aria-expanded','true'); setTimeout(() => document.addEventListener('click', hcOutside, true));
    if(HC.key !== hcKey()){ HC.data = null; HC.art = ''; HC.q = ''; $('#hcq').value = ''; }
    HC.err = ''; hcBody(); if(!HC.art) $('#hcq').focus();
    if(!HC.data){ const k = hcKey();
      try { const d = await api('help'); if(k !== hcKey()) return; HC.data = d; HC.key = k; hcIndex(); }
      catch(e){ HC.err = e.message; }
      hcBody(); }
  },
  hcOpen(id){ if(hcAll().some(x => x.a.id===id)){ HC.art = id; hcBody(); const f = $('#hcback'); if(f) f.focus(); } },
  hcBack(){ HC.art = ''; hcBody(); const q = $('#hcq'); if(q) q.focus(); },
  hcClose(){ hcClose(true); },
  hcGo(r){ hcClose(); closeOv(); go(r); }
});
