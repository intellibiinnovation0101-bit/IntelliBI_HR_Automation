/* HRIntel — Help Centre: the manual from /api/help, searched in the browser. The same design as in SalesIntel and OperationsIntel.
   It is a layer above the current screen: the screen below is not touched, and the Help Centre reopens where it was left. */
'use strict';
function hcCopyright(){return "\u00a9 "+new Date().getFullYear()+" IntelliBI. All rights reserved.";}
const HLP={data:null,loading:null,shown:false,ix:null,byId:{},secOf:{},order:[],cur:null,last:null,q:"",sel:-1,res:[],open:false,
          page:false,prevFocus:null,timer:0};
const HC_ESC=s=>String(s==null?"":s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const HC_ICONS={
  q:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9.6"/><path d="M9.55 9.35a2.55 2.55 0 0 1 4.96.85c0 1.7-2.51 2.24-2.51 3.75"/><circle cx="12" cy="17.05" r="1.05" fill="currentColor" stroke="none"/></svg>',
  search:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
  chev:'<svg class="hc-chev" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg>',
  rocket:'<path d="M4.5 16.5c-1.5 1.3-2 5-2 5s3.7-.5 5-2c.7-.8.7-2.1-.1-2.9a2.2 2.2 0 0 0-2.9-.1z"/><path d="m12 15-3-3a22 22 0 0 1 2-3.9A12.9 12.9 0 0 1 22 2c0 2.7-.8 7.5-6 11a22.4 22.4 0 0 1-4 2z"/><path d="M9 12H4s.6-3 2-4c1.6-1.1 5 0 5 0"/><path d="M12 15v5s3-.6 4-2c1.1-1.6 0-5 0-5"/>',
  home:'<path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V21h14V9.5"/><path d="M10 21v-6h4v6"/>',
  door:'<path d="M13 4h3a2 2 0 0 1 2 2v14"/><path d="M2 20h3M13 20h9"/><path d="M10 12v.01"/><path d="M13 4.6v16.2a1 1 0 0 1-1.2 1L5 20V5.6a2 2 0 0 1 1.5-1.9l4-1A2 2 0 0 1 13 4.6z"/>',
  people:'<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8"/>',
  hire:'<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M19 8v6M22 11h-6"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  leaf:'<path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 2 4.2 2 8 0 5.5-4.8 10-10 10z"/><path d="M2 21c0-3 1.9-5.4 5.1-6"/>',
  doc:'<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h5"/>',
  gear:'<path d="M4 6h10M18 6h2M4 12h2M10 12h10M4 18h8M16 18h4"/><circle cx="16" cy="6" r="2"/><circle cx="8" cy="12" r="2"/><circle cx="14" cy="18" r="2"/>',
  shield:'<path d="M12 2 4 5v6c0 5 3.4 9.3 8 11 4.6-1.7 8-6 8-11V5z"/><path d="m9 12 2 2 4-4"/>',
  task:'<rect x="8" y="2" width="8" height="4" rx="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><path d="m9 14 2 2 4-4"/>',
  bell:'<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.9 1.9 0 0 0 3.4 0"/>',
  faq:'<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/><path d="M9.5 8.5a2.5 2.5 0 0 1 4.8 1c0 1.5-2.3 2-2.3 2"/><path d="M12 14h.01"/>',
  help:'<circle cx="12" cy="12" r="10"/><path d="M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3"/><path d="M12 17h.01"/>',
  book:'<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>',
  chart:'<path d="M3 3v18h18"/><path d="M7 16v-4M12 16V8M17 16v-7"/>',
  calendar:'<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/><path d="m9 16 2 2 4-4"/>',
  wallet:'<path d="M20 7V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h13a2 2 0 0 0 2-2v-2"/><path d="M14 9h7v6h-7a3 3 0 0 1 0-6z"/><path d="M17 12h.01"/>',
  perf:'<path d="M3 17 9 11l4 4 8-8"/><path d="M15 7h6v6"/>',
  spark:'<path d="M12 3v4M12 17v4M3 12h4M17 12h4M5.6 5.6l2.8 2.8M15.6 15.6l2.8 2.8M18.4 5.6l-2.8 2.8M8.4 15.6l-2.8 2.8"/>'};
/* "What's new" — an article whose settings line has new: YYYY-MM-DD is marked New for HC_NEW_DAYS days */
const HC_NEW_DAYS=45;
function hcIsNew(a){if(!a||!a.new)return false;const d=(Date.now()-Date.parse(a.new+"T00:00:00"))/864e5;return d>=-1&&d<=HC_NEW_DAYS;}
function hcDate(s){const m=/^(\d{4})-(\d{2})-(\d{2})$/.exec(s||"");if(!m)return s||"";
  return m[3]+"-"+["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"][+m[2]-1]+"-"+m[1];}
function hcNewList(){const out=[];(HLP.data&&HLP.data.categories||[]).forEach(c=>c.articles.forEach(a=>{if(hcIsNew(a)&&a.id!=="whats-new")out.push({a,c});}));
  return out.sort((x,y)=>hcApplies(y.a)-hcApplies(x.a)||y.a.new.localeCompare(x.a.new)||x.a.title.localeCompare(y.a.title));}
function hcIcon(n){return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+(HC_ICONS[n]||HC_ICONS.book)+'</svg>';}

/* ---- search: normalise, light stemming (prefix match), a few synonyms; AND first, then closest matches ---- */
const HC_STOP=new Set(("a an the to of in on for and or is are be do does did i my me we you your how what when where why which "+
  "who can could should would will with by it its this that from at as please get gets about into there their them "+
  "it's i'm am was were has have had any some").split(" "));
const HC_SYN=[["attend","punch","biometr"],["leave","holiday","vacat","absence"],["salary","payslip","pay","payroll","wage"],["slip","payslip"],
  ["correct","regulariz","forgot","missing"],["resign","notice","exit","quit"],["wfh","home"],["shortfall","late","fine","deduct"],
  ["candidat","applicant","recruit","hire","hiring"],["approv","accept","decid"],["reject","declin","refus"],["notif","bell","alert"],
  ["login","signin","password"],["logout","signout"],["edit","updat","chang","modif"],["search","find","lookup"],["download","pdf","export"],
  ["bonus","incentiv"],["tax","tds","form16"],["roster","schedul","shift"],["document","letter"],["review","evaluat","apprais"],["center","centre"]];
function hcNorm(s){return String(s||"").toLowerCase().replace(/[’']/g,"").replace(/\b(sign|log)[\s-]+(in|out|off)\b/g,"$1$2")
  .replace(/\bform[\s-]+16\b/g,"form16").replace(/\bpay[\s-]+slip/g,"payslip").replace(/\bwork from home\b/g,"wfh").replace(/\be[\s-]+mail/g,"email").replace(/%/g," percent ").replace(/[^a-z0-9\s]/g," ");}
function hcStem(w){const m=w.match(/^(.{4,}?)(ations|ation|ings|ing|ers|er|ed|es|e|s)$/);return m?m[1]:w;}
function hcWords(s){return hcNorm(s).split(/\s+/).filter(Boolean);}
function hcTerms(q){const out=[];hcWords(q).forEach(w=>{if(HC_STOP.has(w)&&hcWords(q).length>1)return;const st=hcStem(w);
  if(out.some(t=>t.st===st))return;const syn=HC_SYN.find(g=>g.some(x=>st.startsWith(x)||x.startsWith(st)&&st.length>=4));
  out.push({w,st,alts:syn?[...new Set([st,...syn])]:[st]});});return out;}
function hcBuildIndex(m){
  const ix=[];HLP.byId={};HLP.secOf={};HLP.order=[];
  m.categories.forEach(c=>c.articles.forEach(a=>{
    HLP.byId[a.id]={a,c};HLP.order.push(a.id);
    const kw=(a.keywords||[]).join(" ");
    const mk=(title,body,sec)=>({aid:a.id,sid:sec?sec.id:null,title,ctitle:c.title,atitle:a.title,body,
      wt:new Set(hcWords(title)),wk:new Set(hcWords(kw)),wp:new Set(hcWords(a.title+" "+c.title)),wb:new Set(hcWords(body)),
      nt:hcNorm(title),nb:hcNorm(body)});
    ix.push(mk(a.title,a.intro||"",null));
    (a.sections||[]).forEach(s=>{HLP.secOf[s.id]=a.id;ix.push(mk(s.title,s.text||"",s));});
  }));
  return ix;}
function hcHas(set,alts){for(const w of set){for(const a of alts){if(w.startsWith(a)&&!(a==="late"&&w!==a))return true;}}return false;}
function hcSearch(q){
  const terms=hcTerms(q);if(!terms.length||!HLP.ix)return {terms,list:[],close:false};
  const nq=hcNorm(q).trim();
  const score=e=>{let s=0,hit=0;terms.forEach(t=>{let b=0;
      if(hcHas(e.wt,t.alts))b=Math.max(b,12);if(hcHas(e.wk,t.alts))b=Math.max(b,8);if(hcHas(e.wp,t.alts))b=Math.max(b,4);
      if(hcHas(e.wb,t.alts))b=Math.max(b,2);if(b)hit++;s+=b;});
    if(nq.length>3&&e.nt.includes(nq))s+=20; else if(nq.length>3&&e.nb.includes(nq))s+=8;
    if(!hcApplies(HLP.byId[e.aid].a))s-=6;                       // topics of the reader's own role first
    if(!e.sid)s+=1;return {s,hit};};
  let list=HLP.ix.map(e=>({e,...score(e)}));
  let full=list.filter(r=>r.hit===terms.length),close=false;
  if(!full.length){close=true;const need=Math.max(1,Math.ceil(terms.length/2));full=list.filter(r=>r.hit>=need);}
  full.sort((x,y)=>y.s-x.s||x.e.title.length-y.e.title.length);
  return {terms,list:full.slice(0,15),close};}
function hcSnippet(e,terms){
  const body=e.body||"";if(!body)return "";const low=body.toLowerCase();let at=-1;
  for(const t of terms){for(const a of t.alts){const i=low.search(new RegExp("\\b"+a.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")));if(i>=0&&(at<0||i<at))at=i;}}
  const st=Math.max(0,(at<0?0:at)-60),txt=(st>0?"…":"")+body.slice(st,st+190)+(body.length>st+190?"…":"");
  return hcMark(txt,terms);}
function hcMark(txt,terms){let h=HC_ESC(txt);const alts=[...new Set(terms.flatMap(t=>t.alts))].filter(a=>a.length>=3)
  .sort((a,b)=>b.length-a.length).map(a=>a.replace(/[.*+?^${}()|[\]\\]/g,"\\$&"));
  if(!alts.length)return h;return h.replace(new RegExp("\\b("+alts.join("|")+")[a-z]*","gi"),"<mark>$&</mark>");}

/* ---- data ---- */
function hcLoad(){
  if(HLP.data)return Promise.resolve(HLP.data);
  if(!HLP.loading)HLP.loading=fetch("/api/help",{credentials:"same-origin"}).then(async r=>{
      if(r.status===401){if(HLP.page)location.href="/";throw new Error("Please sign in again.");}
      const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.error||("Help Centre unavailable ("+r.status+")"));
      HLP.data=j;HLP.ix=hcBuildIndex(j);return j;})
    .catch(e=>{HLP.loading=null;throw e;});
  return HLP.loading;}
/* the roles of the person who is signed in, as the letters of access.py (the same as in the menu) */
const HC_LETTER={manager:"M",hr:"H",finance:"F",director:"D",admin:"S"};
function hcApplies(a){const mine=HLP.page?(HLP.data&&HLP.data.letters||""):(D?D.letters:"");
  return a.roles.some(r=>r==="all"||mine.includes(HC_LETTER[r]));}
function hcBadges(a){const rs=a.roles||["all"];
  let h=rs.map((r,i)=>`<span class="hc-badge r-${HC_ESC(r)}">${HC_ESC((a.role_labels||[])[i]||r)}</span>`).join("");
  if(!rs.includes("all")&&hcApplies(a))h+=`<span class="hc-badge you">Applies to you</span>`;
  if(hcIsNew(a))h+=`<span class="hc-badge new">New · ${HC_ESC(hcDate(a.new))}</span>`;return h;}

/* ---- the overlay (main page) ---- */
function hcShell(){
  let ov=document.getElementById("hcov");if(ov)return ov;
  ov=document.createElement("div");ov.id="hcov";ov.className="hc-ov hidden";
  ov.setAttribute("role","dialog");ov.setAttribute("aria-modal","true");ov.setAttribute("aria-labelledby","hctitle");
  ov.innerHTML=`<div class="hc-pn">
    <div class="hc-hd"><span class="hc-mk">${HC_ICONS.q}</span><h2 id="hctitle" class="on-dark">IntelliBI <span class="si"><span class="si-s">HR</span><span class="si-i">Intel</span></span> – Help Centre</h2>
      <span class="hc-sp"></span><a class="hc-full" id="hcfull" href="/help" target="_blank" rel="noopener" title="The whole manual on one page (opens a new tab)">↗<span> Open full manual</span></a>
      <button class="hc-x" id="hcx" aria-label="Close Help Centre" title="Close (Esc)">×</button></div>
    <div class="hc-sb">${HC_ICONS.search}<input id="hcq" type="search" autocomplete="off" spellcheck="false"
      placeholder="Search features, functionalities or how-to guides..." aria-label="Search the Help Centre" aria-controls="hcct"></div>
    <div class="hc-bd" id="hcbd"><nav class="hc-nav" id="hcnav" aria-label="Help topics"></nav>
      <div class="hc-ct" id="hcct" tabindex="-1" aria-live="polite"><div class="hc-load">Loading the Help Centre…</div></div></div>
    <div class="hc-ft"><span id="hccopy">${hcCopyright()}</span><span class="hc-ed" id="hced"></span></div></div>`;
  document.body.appendChild(ov);
  /* a click outside keeps it open, as every popup of IntelliBI does */
  ov.addEventListener("mousedown",e=>{if(e.target===ov){e.preventDefault();ov.classList.remove("nudge");void ov.offsetWidth;ov.classList.add("nudge");}});
  ov.querySelector("#hcx").onclick=hcClose;
  ov.addEventListener("keydown",hcKeys);
  const q=ov.querySelector("#hcq");
  q.addEventListener("input",()=>{clearTimeout(HLP.timer);HLP.timer=setTimeout(()=>hcQuery(q.value),110);});
  ov.addEventListener("click",hcClicks);
  return ov;}
function hcOpen(target){
  const ov=hcShell();HLP.open=true;HLP.prevFocus=document.activeElement;
  ov.classList.remove("hidden");document.documentElement.style.overflow="hidden";
  const b=document.getElementById("helpbtn");if(b)b.setAttribute("aria-expanded","true");
  const q=ov.querySelector("#hcq");setTimeout(()=>q.focus(),0);
  hcLoad().then(()=>{hcRenderNav();ov.querySelector("#hced").textContent=HLP.data.edition?"Manual edition "+HLP.data.edition:"";
      /* reopened: the Help Centre is exactly where it was left (same topic, same scroll position) */
      if(target)hcGo(target);else if(!HLP.shown){HLP.shown=true;hcHome();}})
    .catch(e=>{ov.querySelector("#hcct").innerHTML=`<div class="hc-empty">${HC_ESC(e.message)}</div>`;});}
function hcClose(){
  const ov=document.getElementById("hcov");if(!ov||ov.classList.contains("hidden"))return;
  ov.classList.add("hidden");HLP.open=false;document.documentElement.style.overflow="";
  const b=document.getElementById("helpbtn");if(b){b.setAttribute("aria-expanded","false");}
  const f=HLP.prevFocus&&document.contains(HLP.prevFocus)?HLP.prevFocus:b;if(f&&f.focus)f.focus();}
function hcKeys(e){
  if(e.key==="Escape"){e.stopPropagation();const q=document.getElementById("hcq");
    if(q&&document.activeElement===q&&q.value){q.value="";hcQuery("");return;}
    const bd=document.getElementById("hcbd");if(bd&&bd.classList.contains("navopen")){bd.classList.remove("navopen");return;}
    if(!HLP.page)hcClose();return;}
  if(e.target&&e.target.id==="hcq"&&(e.key==="ArrowDown"||e.key==="ArrowUp"||e.key==="Enter")){
    if(e.target.value!==HLP.q){clearTimeout(HLP.timer);hcQuery(e.target.value);}     /* typed faster than the search ran */
    if(!HLP.res.length)return;
    e.preventDefault();
    if(e.key==="Enter"){const r=HLP.res[Math.max(0,HLP.sel)];if(r)hcShow(r.e.aid,r.e.sid,true);return;}
    HLP.sel=Math.max(0,Math.min(HLP.res.length-1,HLP.sel+(e.key==="ArrowDown"?1:-1)));
    document.querySelectorAll("#hcct [data-hr]").forEach((b,i)=>{b.classList.toggle("sel",i===HLP.sel);if(i===HLP.sel)b.scrollIntoView({block:"nearest"});});
    return;}
  if(e.key==="Tab"&&!HLP.page){const ov=document.getElementById("hcov");const f=[...ov.querySelectorAll("button,a[href],input")]
      .filter(x=>x.offsetParent!==null);if(!f.length)return;const a=f[0],z=f[f.length-1];
    if(e.shiftKey&&document.activeElement===a){e.preventDefault();z.focus();}
    else if(!e.shiftKey&&document.activeElement===z){e.preventDefault();a.focus();}}}
function hcClicks(e){
  const t=e.target.closest("button,a");if(!t)return;
  if(t.dataset.hl){e.preventDefault();hcGo(t.dataset.hl);return;}
  if(t.dataset.ha){hcShow(t.dataset.ha,t.dataset.hs||null,true);return;}
  if(t.dataset.hr!=null){const r=HLP.res[+t.dataset.hr];if(r)hcShow(r.e.aid,r.e.sid,true);return;}
  if(t.dataset.hc){const g=t.closest(".hc-grp");if(g){g.classList.toggle("open");t.setAttribute("aria-expanded",g.classList.contains("open"));}
    if(!t.closest(".hc-nav"))hcCategory(t.dataset.hc);return;}
  if(t.dataset.hsec){hcScrollTo(t.dataset.hsec);return;}
  if(t.id==="hchome"){hcHome();return;}
  if(t.id==="hcres"){const q=document.getElementById("hcq");hcQuery(q?q.value:HLP.q);return;}
  if(t.id==="hcnavtog"){document.getElementById("hcbd").classList.toggle("navopen");return;}}
function hcGo(id){if(HLP.byId[id])hcShow(id,null,true);else if(HLP.secOf[id])hcShow(HLP.secOf[id],id,true);}
function hcRenderNav(){
  const nav=document.getElementById("hcnav");if(!nav||nav.dataset.done)return;nav.dataset.done="1";
  nav.innerHTML=HLP.data.categories.map((c,i)=>`<div class="hc-grp${i===0?" open":""}" data-cat="${HC_ESC(c.id)}">
      <button class="hc-cat" data-hc="${HC_ESC(c.id)}" aria-expanded="${i===0}">${hcIcon(c.icon)}<span>${HC_ESC(c.title)}</span>${HC_ICONS.chev}</button>
      <ul>${c.articles.map(a=>`<li><button data-ha="${HC_ESC(a.id)}">${HC_ESC(a.title)}${hcIsNew(a)?'<span class="hc-new">New</span>':''}</button></li>`).join("")}</ul></div>`).join("");}
function hcMarkNav(aid){
  document.querySelectorAll("#hcnav [data-ha]").forEach(b=>{const on=b.dataset.ha===aid;b.classList.toggle("on",on);
    if(on){b.setAttribute("aria-current","true");const g=b.closest(".hc-grp");if(g&&!g.classList.contains("open")){g.classList.add("open");}
      b.scrollIntoView({block:"nearest"});}else b.removeAttribute("aria-current");});}
function hcCt(){return document.getElementById("hcct");}
function hcHome(){
  HLP.cur=null;HLP.q="";const q=document.getElementById("hcq");if(q)q.value="";hcMarkNav(null);
  const faq=HLP.byId["faq"],wn=hcNewList().slice(0,8);
  hcCt().innerHTML=`<div class="hc-home"><h2>How can we help?</h2>
    <p>Search above, or choose a topic. Everything about IntelliBI HRIntel, from your first sign-in to every task and report.</p>
    ${wn.length?`<div class="hc-wn"><h3>${hcIcon("spark")}What's new${HLP.byId["whats-new"]?`<button class="hc-wnall" data-ha="whats-new">All changes →</button>`:""}</h3><ul>${wn.map(x=>`<li><button data-ha="${HC_ESC(x.a.id)}">
      <time>${HC_ESC(hcDate(x.a.new).slice(0,6))}</time><span><b>${HC_ESC(x.a.title)}</b><small>${HC_ESC(x.c.title)}</small></span></button></li>`).join("")}</ul></div>`:""}
    <div class="hc-cards">${HLP.data.categories.map(c=>`<button class="hc-card" data-hc="${HC_ESC(c.id)}"><span class="hc-ci">${hcIcon(c.icon)}</span>
      <b>${HC_ESC(c.title)}</b><span>${HC_ESC(c.summary||"")}</span><em>${c.articles.length} topic${c.articles.length===1?"":"s"}</em></button>`).join("")}</div>
    ${faq?`<div class="hc-pop"><h3>Popular questions</h3><ul>${(faq.a.sections||[]).slice(0,8).map(s=>
      `<li><button data-ha="faq" data-hs="${HC_ESC(s.id)}">${HC_ESC(s.title)}</button></li>`).join("")}</ul></div>`:""}</div>`;
  hcCt().scrollTop=0;}
function hcCategory(cid){
  const c=HLP.data.categories.find(x=>x.id===cid);if(!c)return;HLP.cur=null;hcMarkNav(null);
  hcCt().innerHTML=`<div class="hc-home"><div class="hc-crumb"><button id="hchome">Help Centre</button></div><h2>${HC_ESC(c.title)}</h2><p>${HC_ESC(c.summary||"")}</p>
    <div class="hc-res"><ol>${c.articles.map(a=>`<li><button data-ha="${HC_ESC(a.id)}"><div class="hc-rt">${HC_ESC(a.title)}${hcIsNew(a)?'<span class="hc-new">New</span>':''}</div>
      <div class="hc-rs">${HC_ESC((a.intro||a.text||"").slice(0,170))}${(a.intro||a.text||"").length>170?"…":""}</div></button></li>`).join("")}</ol></div></div>`;
  hcCt().scrollTop=0;}
function hcQuery(v){
  HLP.q=v||"";HLP.sel=-1;
  if(!HLP.data)return;
  if(!HLP.q.trim()){HLP.res=[];if(HLP.cur)hcShow(HLP.cur.aid,HLP.cur.sid,false);else hcHome();return;}
  const r=hcSearch(HLP.q);HLP.res=r.list;
  const ct=hcCt();
  if(!r.list.length){ct.innerHTML=`<div class="hc-res"><h3>No results for “${HC_ESC(HLP.q)}”</h3>
    <div class="hc-empty">Try fewer or different words, for example “apply for leave”, “missing punch”, “salary slip” or “roster”.</div></div>`;return;}
  ct.innerHTML=`<div class="hc-res"><h3>${r.close?"Closest matches for":"Results for"} “${HC_ESC(HLP.q)}” · ${r.list.length}</h3><ol>${r.list.map((x,i)=>{
      const e=x.e,path=e.sid?`${e.ctitle} › ${e.atitle}`:e.ctitle;
      return `<li><button data-hr="${i}"><div class="hc-rt">${hcMark(e.title,r.terms)}</div><div class="hc-rp">${HC_ESC(path)}</div>
        <div class="hc-rs">${hcSnippet(e,r.terms)}</div></button></li>`;}).join("")}</ol></div>`;
  ct.scrollTop=0;}
function hcShow(aid,sid,fromUser){
  const hit=HLP.byId[aid];if(!hit)return;const a=hit.a,c=hit.c;
  HLP.cur={aid,sid};const fromSearch=fromUser&&HLP.q.trim()!=="";
  const i=HLP.order.indexOf(aid),prev=HLP.byId[HLP.order[i-1]],next=HLP.byId[HLP.order[i+1]];
  const secs=a.sections||[];
  hcCt().innerHTML=`<div class="hc-crumb"><button id="hchome">Help Centre</button> › <button data-hc="${HC_ESC(c.id)}">${HC_ESC(c.title)}</button>
      ${fromSearch?` · <button id="hcres">← Back to results</button>`:""}</div>
    <button class="sec hc-navtog" id="hcnavtog">☰ Topics</button>
    <article class="hc-art" data-article="${HC_ESC(a.id)}"><h2>${HC_ESC(a.title)}</h2>
      <div class="hc-badges">${hcBadges(a)}</div>
      ${hcApplies(a)?"":`<div class="hc-avail">This feature is available to: ${HC_ESC((a.role_labels||[]).join(", "))}. Reading about it does not change what you can do.</div>`}
      ${secs.length>2?`<div class="hc-toc" aria-label="On this page">${secs.map(s=>`<button data-hsec="${HC_ESC(s.id)}">${HC_ESC(s.title)}</button>`).join("")}</div>`:""}
      ${a.html}</article>
    <div class="hc-pager">${prev?`<button data-ha="${HC_ESC(prev.a.id)}"><small>← Previous</small>${HC_ESC(prev.a.title)}</button>`:"<span></span>"}
      ${next?`<button data-ha="${HC_ESC(next.a.id)}"><small>Next →</small>${HC_ESC(next.a.title)}</button>`:""}</div>`;
  if(!fromSearch&&fromUser){HLP.q="";const q=document.getElementById("hcq");if(q)q.value="";}
  hcMarkNav(aid);const bd=document.getElementById("hcbd");if(bd)bd.classList.remove("navopen");
  if(sid)hcScrollTo(sid);else hcCt().scrollTop=0;}
function hcScrollTo(sid){const el=document.getElementById("hc-"+sid);const ct=hcCt();if(!el||!ct)return;
  ct.style.scrollBehavior="auto";ct.scrollTop=el.offsetTop-ct.offsetTop-6;ct.style.scrollBehavior="";
  el.classList.remove("flash");void el.offsetWidth;el.classList.add("flash");if(HLP.cur)HLP.cur.sid=sid;}
document.addEventListener("click",e=>{const b=e.target.closest&&e.target.closest("#helpbtn");if(b){e.preventDefault();
  if(HLP.open)hcClose();else hcOpen();}});
window.addEventListener("hashchange",()=>{if(HLP.page)return;
  if(location.hash==="#help"){if(D){history.replaceState(null,"","#"+S.route);hcOpen();}}
  else if(HLP.open)hcClose();});
