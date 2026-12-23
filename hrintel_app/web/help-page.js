/* HRIntel — the full manual on one page (/help), for reading end to end or printing. */
'use strict';
HLP.page=true;
document.getElementById("hpfoot").textContent=hcCopyright();
document.getElementById("hpprint").onclick=()=>window.print();
document.getElementById("hpapp").onclick=()=>{location.href="/";};
function hpGo(aid,sid){const el=document.getElementById(sid?"hc-"+sid:"hp-"+aid);if(el){el.scrollIntoView({block:"start"});
  if(sid){el.classList.remove("flash");void el.offsetWidth;el.classList.add("flash");}}
  document.getElementById("hcct").classList.add("hidden");}
/* in this page the search results drop down under the box; a result scrolls the manual to the topic */
hcShow=function(aid,sid){hpGo(aid,sid);};
hcHome=function(){document.getElementById("hcct").classList.add("hidden");};
const _hq=hcQuery;hcQuery=function(v){const d=document.getElementById("hcct");if(!String(v||"").trim()){d.classList.add("hidden");HLP.q="";HLP.res=[];return;}
  d.classList.remove("hidden");_hq(v);};
hcLoad().then(m=>{
  const toc=document.getElementById("hptoc"),main=document.getElementById("hpmain");
  toc.innerHTML=m.categories.map(c=>`<h3>${HC_ESC(c.title)}</h3>`+c.articles.map(a=>`<a href="#hp-${HC_ESC(a.id)}" data-ha="${HC_ESC(a.id)}">${HC_ESC(a.title)}</a>`).join("")).join("");
  main.innerHTML=`<div class="hp-cover"><h2>${HC_ESC(m.title)}</h2><p>${m.edition?"Edition "+HC_ESC(m.edition)+" · ":""}${m.articles} topics</p></div>`+
    m.categories.map(c=>`<h2 class="hp-cat" id="hp-cat-${HC_ESC(c.id)}">${HC_ESC(c.title)}</h2><p class="hp-cs">${HC_ESC(c.summary||"")}</p>`+
      c.articles.map(a=>`<article class="hc-art" id="hp-${HC_ESC(a.id)}"><h2>${HC_ESC(a.title)}</h2><div class="hc-badges">${hcBadges(a)}</div>${a.html}</article>`).join("")).join("")+
    `<div class="appfoot">${HC_ESC(hcCopyright())}</div>`;
  if(location.hash){const id=location.hash.slice(1);const a=HLP.byId[id]?id:HLP.secOf[id];if(a)setTimeout(()=>hpGo(a,HLP.byId[id]?null:id),50);}
}).catch(e=>{document.getElementById("hpmain").innerHTML=`<div class="hc-empty">${HC_ESC(e.message)}</div>`;});
const q=document.getElementById("hcq");
q.addEventListener("input",()=>{clearTimeout(HLP.timer);HLP.timer=setTimeout(()=>hcQuery(q.value),110);});
document.addEventListener("keydown",hcKeys);
document.addEventListener("click",e=>{const t=e.target.closest("a,button");
  if(t&&t.dataset.ha&&t.closest("#hptoc")){e.preventDefault();hpGo(t.dataset.ha,null);return;}
  if(t&&t.dataset.hl){e.preventDefault();const id=t.dataset.hl;hpGo(HLP.byId[id]?id:HLP.secOf[id],HLP.byId[id]?null:id);return;}
  if(t&&t.closest("#hcct")){hcClicks(e);return;}
  if(!e.target.closest(".hp-sb"))document.getElementById("hcct").classList.add("hidden");});
