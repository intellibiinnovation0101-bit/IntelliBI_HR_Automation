"""The shared application switcher for the header (proposal section 5). The same text is served by every application at
/sso/switcher.js (identical copies, see test_copies_are_identical) and by the identity service.

It turns the application name in the header (".brand .bnm") into the names of the applications the person may open:
horizontal for up to four applications, a drop-down below 900 px or beyond four. One application: nothing changes."""

CSS = r"""
.ibi-sw{display:inline-flex;align-items:stretch;align-self:stretch;margin-left:-4px;font-family:Inter,"Segoe UI",system-ui,Roboto,Arial,sans-serif}
.ibi-sw a,.ibi-sw .ibi-on{display:flex;align-items:center;padding:3px 13px 0;border-bottom:3px solid transparent;text-decoration:none;font-size:16px;font-weight:600;line-height:1;white-space:nowrap}
.ibi-sw a{color:#52627a}.ibi-sw a:hover,.ibi-sw a:focus-visible{color:#035fff;background:#f1f6ff;outline:none}
.ibi-sw .ibi-on{font-weight:700;border-bottom-color:#f45e1e}
.ibi-sw .ibi-on i,.ibi-dd-btn i,.ibi-dd-menu .ibi-on i{font-style:normal;color:#035fff}.ibi-sw .ibi-on b,.ibi-dd-btn b,.ibi-dd-menu .ibi-on b{font-weight:inherit;color:#f45e1e}
.ibi-dd{position:relative;display:inline-flex;align-items:center}
.ibi-dd-btn{display:flex;align-items:center;gap:8px;padding:6px 12px;border:1px solid #c5d0e0;border-radius:8px;background:#fff;font:inherit;font-family:Inter,"Segoe UI",system-ui,Roboto,Arial,sans-serif;font-size:16px;font-weight:700;cursor:pointer;color:#07234a}
.ibi-dd-btn:hover,.ibi-dd-btn[aria-expanded=true]{background:#eaf1ff}
.ibi-dd-menu{position:absolute;top:calc(100% + 6px);left:0;min-width:240px;background:#fff;border:1px solid #dfe5ee;border-radius:10px;box-shadow:0 8px 24px rgba(7,35,74,.16);overflow:hidden;z-index:2000}
.ibi-dd-menu[hidden]{display:none}
.ibi-dd-menu a,.ibi-dd-menu .ibi-on{display:flex;align-items:center;justify-content:space-between;height:44px;padding:0 14px;font-size:16px;font-weight:600;color:#52627a;text-decoration:none;border:0}
.ibi-dd-menu a:hover,.ibi-dd-menu a:focus-visible{background:#f1f6ff;color:#035fff;outline:none}
.ibi-dd-menu .ibi-on{background:#eaf1ff;font-weight:700}
.ibi-dd-note{padding:9px 14px;font-size:12px;color:#52627a;border-top:1px solid #dfe5ee}
.ibi-clock{display:inline-flex;align-items:center;gap:6px;margin-left:14px;padding:7px 0 7px 14px;border-left:1px solid #dfe5ee;align-self:center;font-family:Inter,"Segoe UI",system-ui,Roboto,Arial,sans-serif;font-size:16px;line-height:1;font-weight:600;color:#07234a;font-variant-numeric:tabular-nums;white-space:nowrap;cursor:default}
.ibi-clock svg{width:16px;height:16px;color:#035fff;flex:none}.ibi-ck-l{font-weight:500;color:#52627a}
@media (max-width:899px){.ibi-ck-l{display:none}}@media (max-width:520px){.ibi-clock{margin-left:8px;padding-left:8px}}
.topbar .brand img{flex:none;height:28px;width:auto}
@media (min-width:900px){.topbar .in{max-width:none!important;margin:0!important;padding-left:16px!important;padding-right:16px!important}}
"""

JS = r"""
(function(){
  if (window.__ibiSwitcher) return; window.__ibiSwitcher = true;
  function parts(n){var m=/^(.*)Intel$/.exec(n);return '<span class="ibi-nm">'+(m?'<i>'+esc(m[1])+'</i><b>Intel</b>':'<i>'+esc(n)+'</i>')+'</span>';}
  function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
  function link(a){return a.url.replace(/\/+$/,'')+'/sso/login?next=%2F';}
  function css(t){if(document.getElementById('ibi-sw-css'))return;var s=document.createElement('style');s.id='ibi-sw-css';s.textContent=t;document.head.appendChild(s);}
  function build(d, host){
    var apps=d.apps||[], active=d.active;
    if (apps.length<2) return;
    var narrow = window.matchMedia('(max-width: 899px)').matches || apps.length>4, el;
    if(!narrow){
      el=document.createElement('nav'); el.className='ibi-sw'; el.setAttribute('aria-label','IntelliBI applications');
      el.innerHTML=apps.map(function(a){return a.key===active?'<span class="ibi-on" aria-current="page">'+parts(a.name)+'</span>':'<a href="'+esc(link(a))+'">'+esc(a.name)+'</a>';}).join('');
    } else {
      var cur=apps.filter(function(a){return a.key===active;})[0]||apps[0];
      el=document.createElement('div'); el.className='ibi-dd';
      el.innerHTML='<button type="button" class="ibi-dd-btn" aria-haspopup="true" aria-expanded="false" aria-label="Switch application">'+parts(cur.name)+
        '<svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M3 5l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg></button>'+
        '<div class="ibi-dd-menu" role="menu" hidden>'+apps.map(function(a){return a.key===active?'<span class="ibi-on" role="menuitem" aria-current="page">'+parts(a.name)+'<span aria-hidden="true">&#10003;</span></span>':'<a role="menuitem" href="'+esc(link(a))+'">'+esc(a.name)+'</a>';}).join('')+
        '<div class="ibi-dd-note">Only applications you can open are listed</div></div>';
      var b=el.querySelector('button'), m=el.querySelector('.ibi-dd-menu');
      function close(){m.hidden=true;b.setAttribute('aria-expanded','false');}
      b.addEventListener('click',function(e){e.stopPropagation();var o=m.hidden;m.hidden=!o;b.setAttribute('aria-expanded',o?'true':'false');if(o){var f=m.querySelector('a');if(f)f.focus();}});
      document.addEventListener('click',close);
      el.addEventListener('keydown',function(e){if(e.key==='Escape'){close();b.focus();}
        if(e.key==='ArrowDown'||e.key==='ArrowUp'){var l=[].slice.call(m.querySelectorAll('a')),i=l.indexOf(document.activeElement);if(l.length){e.preventDefault();l[(i+(e.key==='ArrowDown'?1:-1)+l.length)%l.length].focus();}}});
    }
    host.parentNode.replaceChild(el, host);
    var br=el.closest('.brand'); if(br){br.style.alignSelf='stretch';br.style.alignItems='center';}
    // nothing is reachable by keyboard that is not also reachable by pointer; the brand lockup (logo, separator) stays as is
  }
  var CSSTEXT=%CSS%, cache=null, lastHost=null, busy=false, fails=0, nextTry=0, timer=null;
  function visible(h){return !!(h.getClientRects&&h.getClientRects().length);}
  function attempt(){
    var host=document.querySelector('.topbar .brand .bnm');
    if(!host||busy||!visible(host)) return;
    if(host===lastHost&&!fails) return;                       // already handled this header
    if(Date.now()<nextTry) return;
    lastHost=host;
    if(cache){css(CSSTEXT);build(cache,host);return;}
    busy=true;
    fetch('/sso/apps',{credentials:'same-origin'}).then(function(r){return r.ok?r.json():null;}).then(function(d){
      busy=false;
      if(!d){fails++;nextTry=Date.now()+Math.min(60000,3000*Math.pow(2,fails-1));clearTimeout(timer);timer=setTimeout(attempt,nextTry-Date.now()+50);return;}
      fails=0; cache=d; css(CSSTEXT);
      var h=document.querySelector('.topbar .brand .bnm'); if(h) build(d,h);
    }).catch(function(){busy=false;fails++;nextTry=Date.now()+Math.min(60000,3000*Math.pow(2,fails-1));});
  }
  // ---- working-day clock: time left and the logoff time, added after the application names at the left of the header (logo | applications | clock); nothing else in the header changes
  var CK={d:null,skew:0,el:null,tick:null,poll:null,busy:false,off:false,claiming:false,retry:0};
  function pad(n){return (n<10?'0':'')+n;}
  function hm(s){var d=new Date(s*1000);return pad(d.getHours())+':'+pad(d.getMinutes());}
  function left(){return Math.max(0,Math.floor((CK.d.logoff*1000-(Date.now()+CK.skew))/1000));}
  function paint(){
    if(!CK.el||!CK.d)return; var s=left(), t=pad(Math.floor(s/3600))+':'+pad(Math.floor(s%3600/60))+':'+pad(s%60), n=CK.el.firstChild.nextSibling;
    if(n.textContent!==t)n.textContent=t;
    if(CK.d.r&&s<=CK.d.rm*60)cards();
  }
  function stopTick(){if(CK.tick){clearInterval(CK.tick);CK.tick=null;}}
  function place(){
    if(!CK.d||!CK.d.enabled||CK.d.clock===0){if(CK.el&&CK.el.parentNode)CK.el.parentNode.removeChild(CK.el);return;}
    var host=document.querySelector('.topbar .brand'); if(!host||!visible(host))return;
    if(!CK.el){
      css(CSSTEXT); var e=document.createElement('span'); e.className='ibi-clock'; e.setAttribute('role','timer'); e.setAttribute('aria-label','Working time left today');
      e.innerHTML='<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><circle cx="8" cy="8" r="6.2"/><path d="M8 4.6V8l2.3 1.5"/></svg><span></span><span class="ibi-ck-l"></span>';
      CK.el=e;
    }
    CK.el.title=(CK.d.src==='punch'?'Punched in at ':'Signed in at ')+hm(CK.d.start); CK.el.lastChild.textContent='\u00B7 logoff '+hm(CK.d.logoff);
    if(CK.el.parentNode!==host||CK.el!==host.lastElementChild)host.appendChild(CK.el);
    paint(); if(!CK.tick&&!document.hidden)CK.tick=setInterval(paint,1000);
  }
  // the welcome and the reminder: asked for only when due and only by a visible tab; the text comes from the central service, the card's code is fetched on first use
  function cards(){
    var d=CK.d; if(!d||!d.enabled||document.hidden||CK.claiming||Date.now()<CK.retry)return;
    var k=d.w?'welcome':(d.r&&left()<=d.rm*60?'reminder':''); if(!k)return;
    CK.claiming=true;
    fetch('/sso/day/claim',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json','X-IBI':'1'},body:JSON.stringify({kind:k})})
      .then(function(r){return r.ok?r.json():null;}).then(function(j){
        CK.claiming=false; if(!j){CK.retry=Date.now()+30000;return;}
        if(k==='welcome')d.w=0; else d.r=0;
        if(j.card)withCards(function(){window.__ibiCards.show(j.card,k);});
      }).catch(function(){CK.claiming=false;CK.retry=Date.now()+30000;});
  }
  function withCards(cb){
    if(window.__ibiCards){cb();return;}
    var s=document.createElement('script'); s.src='/sso/cards.js'; s.onload=cb; document.head.appendChild(s);
  }
  // ---- a person working in another tab: one system notification, the tab title flashing, one repeat a minute before logoff; the card itself waits for the return
  var AL={t:[],fl:null,orig:'',done:{}};
  function mins(){return Math.max(1,Math.ceil(left()/60));}
  function flash(){
    if(AL.fl||!document.hidden)return; AL.orig=document.title; var on=1; document.title='\u25CF Workday ends in '+mins()+' min';
    AL.fl=setInterval(function(){on=!on;document.title=on?'\u25CF Workday ends in '+mins()+' min':AL.orig;},1500);
  }
  function unflash(){if(AL.fl){clearInterval(AL.fl);AL.fl=null;document.title=AL.orig;}}
  function notify(m){
    try{
      if(!window.Notification||Notification.permission!=='granted')return;
      var n=new Notification('Your workday ends in '+m+(m>1?' minutes':' minute'),{body:'Save your work.',tag:'ibi-workday'});
      n.onclick=function(){try{window.focus();n.close();}catch(x){}};
    }catch(x){}
  }
  function alertNow(stage){
    if(!CK.d||!CK.d.enabled||!CK.d.al||!document.hidden||AL.done[stage])return;
    fetch('/sso/day/claim',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json','X-IBI':'1'},body:JSON.stringify({kind:stage})})
      .then(function(r){return r.ok?r.json():null;}).then(function(j){
        if(!j)return; AL.done[stage]=1; if(!j.owed||!document.hidden)return;
        flash(); if(j.alert)notify(j.m||mins());
      }).catch(function(){});
  }
  function unarm(){for(var i=0;i<AL.t.length;i++)clearTimeout(AL.t[i]); AL.t=[]; unflash();}
  function arm(){
    for(var i=0;i<AL.t.length;i++)clearTimeout(AL.t[i]); AL.t=[];
    var d=CK.d; if(!document.hidden||!d||!d.enabled||!d.al||!d.r)return;
    [['alert1',d.rm*60],['alert2',60]].forEach(function(a){
      if(AL.done[a[0]])return;
      var ms=(d.logoff*1000-(Date.now()+CK.skew))-a[1]*1000; if(ms>2e9)return;
      AL.t.push(setTimeout(function(){alertNow(a[0]);},Math.max(0,ms)+Math.floor(Math.random()*2000)));
    });
  }
  // permission is asked once a day, right after the person presses a button on a card (a click is what browsers expect)
  document.addEventListener('click',function(e){
    try{
      if(!window.Notification||Notification.permission!=='default'||!CK.d||!CK.d.al)return;
      var t=e.target; if(!(t&&t.closest&&t.closest('.ibi-pop .row button')))return;
      var k='ibiNotifAsk',day=new Date().toDateString(); if(localStorage.getItem(k)===day)return; localStorage.setItem(k,day);
      Notification.requestPermission();
    }catch(x){}
  },true);
  function readDay(){
    if(CK.busy||CK.off||(document.hidden&&CK.d))return; CK.busy=true;
    fetch('/sso/day',{credentials:'same-origin',cache:'no-store'}).then(function(r){return r.ok?r.json():null;}).then(function(d){
      CK.busy=false; if(!d)return; CK.d=d; if(d.enabled)CK.skew=d.now*1000-Date.now(); place(); cards(); arm();
    }).catch(function(){CK.busy=false;});
  }
  function startClock(){
    readDay(); CK.poll=setInterval(readDay,60000+Math.floor(Math.random()*5000));
    document.addEventListener('visibilitychange',function(){if(document.hidden){stopTick();arm();}else{unarm();readDay();if(CK.d&&CK.d.enabled&&!CK.tick){paint();CK.tick=setInterval(paint,1000);}}});
  }
  // a one-page application draws or shows its header after sign-in, so the header is watched for rather than looked for once
  function start(){
    attempt(); startClock();
    var t=null; new MutationObserver(function(){if(t)return;t=setTimeout(function(){t=null;attempt();if(CK.d&&CK.d.enabled&&(!CK.el||!document.contains(CK.el)))place();},80);}).observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:['hidden','class']});
  }
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',start); else start();
})();
"""


CARDS_CSS = r"""
.ibi-pop{position:fixed;top:66px;right:16px;z-index:2147483000;width:340px;max-width:calc(100vw - 24px);border-radius:18px;overflow:hidden;background:#fff;color:#07234a;font-family:inherit;box-shadow:0 14px 40px rgba(7,35,74,.26),0 2px 6px rgba(7,35,74,.12);animation:ibi-in .45s ease both}
.ibi-pop.ibi-out{animation:ibi-outa .35s ease both}
@keyframes ibi-in{from{opacity:0;transform:translateY(-14px)}
to{opacity:1;transform:none}
}
@keyframes ibi-outa{from{opacity:1}
to{opacity:0;transform:translateY(-10px)}
}
.ibi-pop .art{height:92px;position:relative;overflow:hidden;background:linear-gradient(135deg,var(--g1),var(--g2));display:grid;place-items:center}
.ibi-pop .art::after{content:"";position:absolute;inset:0;pointer-events:none}
.ibi-pop.tod-m .art::after{background:linear-gradient(180deg,rgba(255,196,110,.30),transparent)}
.ibi-pop.tod-e .art::after{background:linear-gradient(180deg,rgba(20,40,110,.24),transparent)}
.ibi-pop .mk{position:absolute;left:14px;top:10px;font-size:12px;font-weight:800;color:var(--accT);letter-spacing:-.2px;z-index:3}
.ibi-pop .mk b{color:#f45e1e}
.ibi-pop svg.ic{width:56px;height:56px;position:relative;z-index:2;color:var(--acc)}
.ibi-pop .bd{padding:14px 18px 16px;background:linear-gradient(180deg,#fff,var(--bg0))}
.ibi-pop .hi{font-size:12px;font-weight:700;color:var(--accT);letter-spacing:.3px;margin:0 0 2px}
.ibi-pop h3{font-size:21px;font-weight:700;line-height:1.2;margin:0 0 8px;color:#07234a}
.ibi-pop p{margin:0 0 8px;font-size:13.5px;line-height:1.5;color:#26354d}
.ibi-pop blockquote{margin:10px 0 12px;padding:10px 12px;background:var(--bg0);border-radius:10px;font-size:13px;color:#26354d}
.ibi-pop blockquote q{font-style:italic;quotes:none;display:block}
.ibi-pop blockquote cite{display:block;margin-top:4px;font-size:12px;font-style:normal;font-weight:700;color:var(--accT)}
.ibi-pop .row{display:flex;gap:8px}
.ibi-pop .row button{flex:1;font-weight:700;font-size:13.5px;font-family:inherit;padding:10px 12px;border-radius:10px;cursor:pointer;min-height:42px}
.ibi-pop .ack{background:#035fff;color:#fff;border:1px solid #035fff}
.ibi-pop .off{background:#fff;color:#07234a;border:1px solid #bac4d4}
.ibi-pop button:focus-visible{outline:3px solid #f45e1e;outline-offset:2px}
.ibi-pop .d{position:absolute;display:block;pointer-events:none;z-index:1;width:8px;height:8px;border-radius:50%;background:rgba(255,255,255,.75);animation:ibi-rise 5s ease-in infinite}
.ibi-pop.th-rain .d{width:2px;height:14px;border-radius:2px;background:#07234a;opacity:.6;animation:ibi-fall 1.5s linear infinite}
.ibi-pop.th-friday .d{width:7px;height:7px;border-radius:2px;animation:ibi-fall 3.2s ease-in infinite}
.ibi-pop.th-festive .d{width:7px;height:7px;background:#fff3c4;animation:ibi-twink 2s ease-in-out infinite}
.ibi-pop .ic{animation:ibi-float 3.4s ease-in-out infinite}
.th-monday{--bg0:#fff2ea;--g1:#ffe6d6;--g2:#ffbe8e;--acc:#f45e1e;--accT:#b33a08}
.th-wednesday{--bg0:#e6f6fa;--g1:#d2eef5;--g2:#8fd3e4;--acc:#0085a6;--accT:#006a84}
.th-friday{--bg0:#eef4ff;--g1:#d3e3ff;--g2:#84b3ff;--acc:#035fff;--accT:#0346b8}
.th-rain{--bg0:#edf1f8;--g1:#cbd8ec;--g2:#8ea7cc;--acc:#07234a;--accT:#07234a}
.th-festive{--bg0:#fff3e0;--g1:#ffe0a8;--g2:#ffa347;--acc:#391387;--accT:#391387}
.th-wellness{--bg0:#e8f7f0;--g1:#d3f0e3;--g2:#8fd8b8;--acc:#0b8a5b;--accT:#07663f}
.th-gratitude{--bg0:#fff0f6;--g1:#ffddea;--g2:#f7a9c6;--acc:#d81b6a;--accT:#a8124f}
.th-growth{--bg0:#f3eefe;--g1:#e4d9fb;--g2:#b9a2ee;--acc:#5b2bb5;--accT:#4a1f98}
.th-birthday{--bg0:#fff0f6;--g1:#ffd6e8;--g2:#ff9ec4;--acc:#fa2378;--accT:#a8124f}
.th-anniversary{--bg0:#eef4ff;--g1:#d9e6ff;--g2:#9cc0ff;--acc:#035fff;--accT:#0346b8}
.ibi-pop.th-birthday .d,.ibi-pop.th-anniversary .d{width:7px;height:7px;background:#fff3c4;animation:ibi-twink 2s ease-in-out infinite}
.ibi-pop .cs{margin:2px 0 10px;padding:8px 10px;border:1px dashed var(--acc);border-radius:10px;font-size:12.5px;line-height:1.45;color:#26354d}
.ibi-pop .cs b{display:flex;gap:6px;align-items:center;font-size:10.5px;letter-spacing:.7px;text-transform:uppercase;color:var(--accT);margin-bottom:2px}
.ibi-pop .cs svg{width:14px;height:14px;flex:none}
.ibi-pop .cd{position:absolute;left:0;bottom:0;height:3px;min-height:0;width:100%;padding:0;border:0;border-radius:0;display:block;background:var(--acc);transform-origin:left;animation:ibi-cdw 45s linear forwards;opacity:.8}
.ibi-pop:hover .cd,.ibi-pop:focus-within .cd{animation-play-state:paused}
@keyframes ibi-cdw{to{transform:scaleX(0)}
}
@keyframes ibi-float{0%,100%{transform:translateY(0)}
50%{transform:translateY(-5px)}
}
@keyframes ibi-rise{from{transform:translateY(80px);opacity:0}
30%{opacity:.8}
to{transform:translateY(-10px);opacity:0}
}
@keyframes ibi-fall{from{transform:translateY(-20px);opacity:0}
15%{opacity:1}
to{transform:translateY(110px);opacity:.9}
}
@keyframes ibi-twink{0%,100%{opacity:.2;transform:scale(.6)}
50%{opacity:1;transform:scale(1)}
}
@media (prefers-reduced-motion: reduce){.ibi-pop,.ibi-pop .ic,.ibi-pop .d,.ibi-pop .cd{animation:none!important}
.ibi-pop .cd{display:none}
}
.ibi-pop .qm{display:block;background:none;border:0;padding:8px 0 0;font:inherit;font-size:12px;color:inherit;opacity:.7;text-decoration:underline;cursor:pointer}
.ibi-pop .qm:disabled{opacity:.5;cursor:default}
"""

CARDS_JS = r"""

(function(){
if(window.__ibiCards)return;
var SRC=(document.currentScript&&document.currentScript.src||'/sso/cards.js').split('?')[0];
var ICONS={"monday":"<circle cx=\"32\" cy=\"38\" r=\"11\" fill=\"currentColor\" opacity=\".9\"/><path d=\"M8 50h48M32 12v9M14 22l6 6M50 22l-6 6M8 38h8M48 38h8\" stroke=\"currentColor\" stroke-width=\"3.5\" stroke-linecap=\"round\" fill=\"none\"/>","wednesday":"<path d=\"M4 52l18-30 10 16 8-12 20 26z\" fill=\"currentColor\" opacity=\".9\"/><circle cx=\"46\" cy=\"14\" r=\"5\" fill=\"currentColor\" opacity=\".6\"/>","friday":"<path d=\"M32 6l7 16 17 2-13 12 4 17-15-9-15 9 4-17L8 24l17-2z\" fill=\"currentColor\" opacity=\".92\"/>","rain":"<path d=\"M8 32a24 24 0 0148 0z\" fill=\"currentColor\" opacity=\".92\"/><path d=\"M32 32v18a5 5 0 01-10 0\" stroke=\"currentColor\" stroke-width=\"3.5\" stroke-linecap=\"round\" fill=\"none\"/>","festive":"<path d=\"M10 38c0 10 10 16 22 16s22-6 22-16z\" fill=\"currentColor\" opacity=\".92\"/><path d=\"M32 8c6 7 7 14 0 22-7-8-6-15 0-22z\" fill=\"#F45E1E\"/><path d=\"M32 30v8\" stroke=\"currentColor\" stroke-width=\"3\" stroke-linecap=\"round\"/>","wellness":"<path d=\"M12 50C8 26 26 10 54 8c2 28-12 46-36 44z\" fill=\"currentColor\" opacity=\".92\"/><path d=\"M12 50C24 38 34 28 46 18\" stroke=\"#fff\" stroke-width=\"2.5\" stroke-linecap=\"round\" fill=\"none\" opacity=\".8\"/>","gratitude":"<path d=\"M32 54C10 38 6 26 12 17c6-8 16-5 20 3 4-8 14-11 20-3 6 9 2 21-20 37z\" fill=\"currentColor\" opacity=\".92\"/>","birthday":"<rect x=\"12\" y=\"32\" width=\"40\" height=\"20\" rx=\"4\" fill=\"currentColor\" opacity=\".92\"/><path d=\"M12 41c6 5 10 5 14 0s10-5 14 0 8 5 12 0\" stroke=\"#fff\" stroke-width=\"3\" fill=\"none\" opacity=\".85\"/><path d=\"M32 32V22M22 32V25M42 32V25\" stroke=\"currentColor\" stroke-width=\"3.5\" stroke-linecap=\"round\"/><path d=\"M32 8c3 4 3 8 0 11-3-3-3-7 0-11zM22 13c2 3 2 6 0 8-2-2-2-5 0-8zM42 13c2 3 2 6 0 8-2-2-2-5 0-8z\" fill=\"#F45E1E\"/>","anniversary":"<circle cx=\"32\" cy=\"26\" r=\"17\" fill=\"currentColor\" opacity=\".92\"/><path d=\"M22 40l-6 18 16-8 16 8-6-18\" fill=\"currentColor\" opacity=\".7\"/><path d=\"M32 16l3.2 6.4 7 1-5.1 5 1.2 7-6.3-3.3-6.3 3.3 1.2-7-5.1-5 7-1z\" fill=\"#fff\"/>","growth":"<path d=\"M32 56V30\" stroke=\"currentColor\" stroke-width=\"4\" stroke-linecap=\"round\"/><path d=\"M32 34C16 34 10 24 10 14c14 0 22 6 22 20z\" fill=\"currentColor\" opacity=\".92\"/><path d=\"M32 28c0-12 8-18 22-18 0 12-8 18-22 18z\" fill=\"currentColor\" opacity=\".7\"/>"};
var CSSTEXT=%CSS%;
var RI={book:'<path d="M4 5h7a3 3 0 013 3v11a2 2 0 00-2-2H4zM20 5h-7a3 3 0 00-3 3v11a2 2 0 012-2h8z" fill="currentColor"/>',atom:'<circle cx="12" cy="12" r="2.2" fill="currentColor"/><g fill="none" stroke="currentColor" stroke-width="1.6"><ellipse cx="12" cy="12" rx="10" ry="4"/><ellipse cx="12" cy="12" rx="10" ry="4" transform="rotate(60 12 12)"/><ellipse cx="12" cy="12" rx="10" ry="4" transform="rotate(120 12 12)"/></g>',flag:'<path d="M5 3v18" stroke="currentColor" stroke-width="2" stroke-linecap="round"/><path d="M6 4h12l-3 4 3 4H6z" fill="currentColor"/>'};
function remIcon(t){return /scien|physic|nobel|astronom|invent|vaccin|dna|genetic|electric|comput|space|telephone|web|antibiotic|relativity|evolution|penicillin|telescope|wheat|polio|periodic|radio/i.test(t)?'atom':/country|freedom|constitution|martyr|republic|independence|national|shaheed|youth|diwas|maharaj/i.test(t)?'flag':'book';}
var MQ=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)'), SVGNS='http://www.w3.org/2000/svg';
function el(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x!==undefined)e.textContent=x;return e;}
function css(){if(document.getElementById('ibi-cd-css'))return;var s=document.createElement('style');s.id='ibi-cd-css';s.textContent=CSSTEXT;document.head.appendChild(s);}
function svgOf(inner,cls){var s=document.createElementNS(SVGNS,'svg');if(cls)s.setAttribute('class',cls);s.setAttribute('viewBox',cls?'0 0 64 64':'0 0 24 24');s.setAttribute('aria-hidden','true');s.innerHTML=inner;return s;}
var SPK_ON='<path d="M4 9v6h4l5 4V5L8 9z" fill="currentColor"/><path d="M16 8a5 5 0 010 8M18.5 5.5a9 9 0 010 13" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round"/>';
var SPK_OFF='<path d="M4 9v6h4l5 4V5L8 9z" fill="currentColor"/><path d="M16 9l5 6M21 9l-5 6" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round"/>';
/* ---- the celebration part (confetti, fireworks, sound, festival looks) is a second small file, fetched only on a day that needs it ---- */
function need(c){return !!(c.fx||c.rib||c.mot||(c.look&&!ICONS[c.look]));}
function load(cb){
if(window.__ibiFx)return cb(window.__ibiFx);
var done=false,s=document.createElement('script'),t;
function fin(x){if(done)return;done=true;clearTimeout(t);cb(x||null);}
s.src=SRC+'?fx=1'; s.onload=function(){fin(window.__ibiFx);}; s.onerror=function(){fin(null);}; t=setTimeout(fin,4000);   // if it cannot be had, the card is simply shown without the celebration
document.head.appendChild(s);
}
function show(c,kind){if(kind==='welcome'&&need(c))load(function(X){draw(c,kind,X);});else draw(c,kind,null);}
function draw(c,kind,X){
css(); if(X)X.css(); var old=document.getElementById('ibi-card-'+kind); if(old&&old._end)old._end(); if(old&&old.parentNode)old.parentNode.removeChild(old);
function IC(k){return ICONS[k]||(X&&X.icons[k])||'';}
var welcome=kind==='welcome', th=ICONS[c.theme]?c.theme:'growth', look=(welcome&&c.look&&IC(c.look))?c.look:th;
var cele=!!(X&&welcome&&c.fx&&c.tone!=='quiet'&&!(MQ&&MQ.matches)), pop=el('div','ibi-pop th-'+look+(cele?' cele':'')+(welcome?' tod-m':' tod-e')); pop.id='ibi-card-'+kind; pop.setAttribute('role','dialog'); pop.setAttribute('tabindex','-1');
pop.setAttribute('aria-label',welcome?'Start of day welcome':'Logoff reminder'); if(c.pal){var Q=c.pal;pop.style.cssText='--g1:'+Q[0]+';--g2:'+Q[1]+';--acc:'+Q[2]+';--accT:'+Q[3]+';--bg0:'+Q[4];} if(c.dk)pop.className+=' dk'; if(c.tone)pop.className+=' tn-'+c.tone;
var art=el('div','art'), mk0=el('span','mk','Intelli'); mk0.appendChild(el('b','','BI')); art.appendChild(mk0);
for(var i=0;i<7;i++){var d=el('span','d'); d.style.left=(8+i*13)+'%'; d.style.top=(th==='rain'||th==='friday')?'0':'60%'; d.style.animationDelay='-'+((i*0.9)%3).toFixed(1)+'s'; art.appendChild(d);}
if(X&&welcome)X.deco(art,c,cele);
art.appendChild(svgOf(c.ic||IC(look),'ic'));
var bd=el('div','bd'); bd.appendChild(el('p','hi',c.hi)); bd.appendChild(el('h3','',c.head)); bd.appendChild(el('p','',c.l1)); bd.appendChild(el('p','',c.l2));
function strip(t,x,ic){if(!x)return;var s1=el('div','cs'),b=el('b','');if(ic)b.appendChild(svgOf(RI[ic]));b.appendChild(document.createTextNode(t)); s1.appendChild(b); s1.appendChild(document.createTextNode(x)); bd.appendChild(s1);}
strip('On this day',c.day,c.day?remIcon(c.day):''); strip('Celebrating today',c.cel); strip(c.meanT||'About today',c.mean); strip('Also today',c.also);
if(c.quote){var bq=el('blockquote'); bq.appendChild(el('q','','\u201C'+c.quote+'\u201D')); bq.appendChild(el('cite','',c.by)); bd.appendChild(bq);}
var row=el('div','row'), ack=el('button','ack',welcome?'Start my day':'Acknowledge'); ack.type='button'; row.appendChild(ack);
var H=null, tmo=[], closed=false;
function end(){closed=true;if(H)H.end();tmo.forEach(clearTimeout);}
pop._end=end;
function close(){if(closed)return;end();pop.className+=' ibi-out'; setTimeout(function(){if(pop.parentNode)pop.parentNode.removeChild(pop);},380);}
ack.addEventListener('click',close);
if(!welcome){var off=el('button','off','Log Off'); off.type='button'; off.addEventListener('click',function(){location.href='/sso/logout';}); row.appendChild(off);}   // never automatic: only this button logs off
bd.appendChild(row);
if(welcome&&(c.qo||c.qm)){var ql=el('button','qm',c.qm?'Festival cards are off for you. Turn them on':'Prefer a quiet day? Turn festival cards off for me'); ql.type='button';
ql.addEventListener('click',function(){ql.disabled=true;fetch('/sso/day/quiet',{method:'POST',credentials:'same-origin',headers:{'content-type':'application/json','x-ibi':'1'},body:JSON.stringify({on:!c.qm})}).then(function(r){if(!r.ok)throw 0;ql.textContent=c.qm?'Done. Festival cards will show again.':'Done. Festival cards are off for you.';}).catch(function(){ql.disabled=false;});});
bd.appendChild(ql);}
pop.appendChild(art); pop.appendChild(bd);
var cd=null; if(welcome){cd=el('div','cd'); pop.appendChild(cd);}
(window.__stage||document.body).appendChild(pop);
pop.addEventListener('keydown',function(e){if(e.key==='Escape')close();});
if(welcome){                               // the welcome tidies itself away when the thin line runs out (hover or keyboard focus pauses it); the reminder stays until it is answered
cd.addEventListener('animationend',close);
tmo.push(setTimeout(close,MQ&&MQ.matches?45000:180000));
}
if(X&&cele)H=X.run(c,{art:art,bd:bd,closed:function(){return closed;}});   // the card is painted first; confetti and then sound follow in later frames
}
window.__ibiCards={show:show,el:el,svg:svgOf};
})();
"""

CARDS_FX_CSS = r"""
.th-gold{--bg0:#fff8e6;--g1:#ffeaa6;--g2:#f2c14e;--acc:#8a5a00;--accT:#7a4e00}
.th-tri{--bg0:#f4fbf3;--g1:#ffe2c2;--g2:#b9e4b0;--acc:#07234a;--accT:#0b5a1f}
.th-diwali{--bg0:#fff3e0;--g1:#ffe0a8;--g2:#ffa347;--acc:#391387;--accT:#391387}
.th-holi{--bg0:#fdf1fb;--g1:#ffd3ec;--g2:#a9c8ff;--acc:#c0178a;--accT:#8e0f66}
.th-eid{--bg0:#eaf7f2;--g1:#cdeee0;--g2:#7fcfb0;--acc:#0b6b4b;--accT:#075239}
.th-xmas{--bg0:#fff1f1;--g1:#ffd2d2;--g2:#9fd9a6;--acc:#b3202b;--accT:#8f1620}
.th-kite{--bg0:#fff7e8;--g1:#d3e8ff;--g2:#ffd27a;--acc:#e05a00;--accT:#a84300}
.th-lotus{--bg0:#fff0f6;--g1:#ffe0ee;--g2:#ffb74d;--acc:#c2185b;--accT:#8f1244}
.th-onam{--bg0:#fffbe6;--g1:#fff2a8;--g2:#ffb347;--acc:#c24a00;--accT:#8f3500}
.th-rakhi{--bg0:#fff1f3;--g1:#ffd9df;--g2:#f7a1b0;--acc:#d81b4a;--accT:#a8123a}
.th-women{--bg0:#f6efff;--g1:#e6d6ff;--g2:#c9a7ff;--acc:#6a1fc2;--accT:#52179a}
.ibi-pop.th-gold .d,.ibi-pop.th-tri .d,.ibi-pop.th-diwali .d,.ibi-pop.th-holi .d,.ibi-pop.th-eid .d,.ibi-pop.th-xmas .d,.ibi-pop.th-kite .d,.ibi-pop.th-lotus .d,.ibi-pop.th-onam .d,.ibi-pop.th-rakhi .d,.ibi-pop.th-women .d{width:7px;height:7px;background:#fff3c4;animation:ibi-twink 2s ease-in-out infinite}
.ibi-pop .rib{position:absolute;right:-30px;top:12px;width:120px;text-align:center;transform:rotate(38deg);z-index:4;font-size:10px;font-weight:800;letter-spacing:.8px;color:#5a3a00;padding:3px 0;background:linear-gradient(90deg,#e7b43c,#fff0a8,#e7b43c);overflow:hidden}
.ibi-pop .spk{position:absolute;right:10px;bottom:8px;z-index:5;width:30px;height:30px;border-radius:50%;border:0;background:rgba(255,255,255,.75);color:var(--accT);cursor:pointer;display:grid;place-items:center;padding:0}
.ibi-pop .spk svg{width:17px;height:17px}
.ibi-pop .hint{margin:-6px 0 8px;font-size:11.5px;color:var(--accT);text-align:center;font-weight:600}
.ibi-fxl{position:fixed;inset:0;overflow:hidden;pointer-events:none;z-index:2147483001}
.ibi-fxl i{position:absolute;display:block;will-change:transform,opacity}
.ibi-cf{width:8px;height:13px;border-radius:2px;opacity:0;box-shadow:var(--o1,0 0) var(--c2,transparent),var(--o2,0 0) var(--c3,transparent);animation:ibi-shot var(--t,2.8s) var(--dl,0s) cubic-bezier(.1,.6,.3,1) forwards}
@keyframes ibi-shot{0%{opacity:0;transform:translate3d(0,0,0) rotate(0)}
5%{opacity:1}
38%{transform:translate3d(calc(var(--dx)*.75),var(--up),0) rotate(calc(var(--rt)*.4));animation-timing-function:ease-in}
100%{opacity:0;transform:translate3d(var(--dx),var(--dn),0) rotate(var(--rt))}
}
.ibi-bl{width:34px;height:42px;border-radius:50% 50% 48% 48%;bottom:-70px;opacity:0;animation:ibi-up 4.4s var(--dl) ease-in forwards}
.ibi-bl::after{content:"";position:absolute;left:50%;top:100%;width:1px;height:34px;background:rgba(7,35,74,.35)}
.ibi-bl::before{content:"";position:absolute;left:24%;top:16%;width:22%;height:26%;border-radius:50%;background:rgba(255,255,255,.55)}
.ibi-ht{bottom:-30px;font-size:20px;line-height:1;opacity:0;animation:ibi-up 4s var(--dl) ease-in forwards}
@keyframes ibi-up{0%{opacity:0;transform:translate(0,0)}
8%{opacity:1}
25%{transform:translate(16px,-28vh)}
50%{transform:translate(-16px,-56vh)}
75%{transform:translate(14px,-84vh);opacity:1}
100%{opacity:0;transform:translate(0,-112vh)}
}
.ibi-fw{width:150px;height:150px;margin:-75px 0 0 -75px;opacity:0;animation:ibi-fwx 1.5s var(--dl) ease-out forwards}
.ibi-fw::before{content:"";position:absolute;inset:44%;border-radius:50%;background:#fff;box-shadow:0 0 14px 6px var(--c)}
.ibi-fw::after{content:"";position:absolute;inset:0;border-radius:50%;background:repeating-conic-gradient(var(--c) 0 4deg,transparent 4deg 15deg,var(--c2) 15deg 19deg,transparent 19deg 30deg);-webkit-mask-image:radial-gradient(circle,transparent 0 16%,#000 24% 62%,transparent 100%);mask-image:radial-gradient(circle,transparent 0 16%,#000 24% 62%,transparent 100%)}
@keyframes ibi-fwx{0%{opacity:1;transform:scale(.12)}
15%{opacity:1}
100%{opacity:0;transform:scale(1.15)}
}
.ibi-pw{width:150px;height:150px;margin:-75px 0 0 -75px;border-radius:50%;background:radial-gradient(circle,var(--c) 0%,transparent 68%);opacity:0;animation:ibi-powd 1.9s var(--dl) ease-out forwards}
@keyframes ibi-powd{0%{opacity:0;transform:scale(.2)}
15%{opacity:.9}
100%{opacity:0;transform:scale(2.8)}
}
.ibi-fl{opacity:0;animation:ibi-drop var(--t,3.4s) var(--dl,0s) ease-in forwards}
@keyframes ibi-drop{0%{opacity:0;transform:translate3d(0,-20px,0) rotate(0)}
10%{opacity:1}
100%{opacity:0;transform:translate3d(var(--dx),108vh,0) rotate(var(--rt))}
}
.ibi-sn{width:7px;height:7px;border-radius:50%;background:#fff;box-shadow:16px 30px #fff,-20px 54px #fff}
.ibi-pt{width:10px;height:6px;border-radius:50% 50% 50% 50%/60% 60% 40% 40%;box-shadow:var(--o1,0 0) var(--c2,transparent),var(--o2,0 0) var(--c3,transparent)}
.ibi-st{width:13px;height:13px;background:var(--c,#f2a900);clip-path:polygon(50% 0,62% 38%,100% 50%,62% 62%,50% 100%,38% 62%,0 50%,38% 38%);opacity:0;animation:ibi-tw 1.5s var(--dl) ease-in-out 2}
@keyframes ibi-tw{0%,100%{opacity:0;transform:scale(.2) rotate(0)}
50%{opacity:1;transform:scale(1.15) rotate(40deg)}
}
.ibi-kt{left:-30px;width:24px;height:28px;background:var(--c);clip-path:polygon(50% 0,100% 45%,50% 100%,0 45%);opacity:0;animation:ibi-kite 3.8s var(--dl) ease-in-out forwards}
@keyframes ibi-kite{0%{opacity:0;transform:translate(0,0) rotate(-12deg)}
10%{opacity:1}
50%{transform:translate(30vw,-40px) rotate(10deg)}
100%{opacity:0;transform:translate(62vw,10px) rotate(-8deg)}
}
.ibi-pop.cele{animation:ibi-popin .75s cubic-bezier(.2,1.35,.3,1) both}
@keyframes ibi-popin{0%{opacity:0;transform:translateY(-10px) scale(.55) rotate(-3deg)}
100%{opacity:1;transform:none}
}
.ibi-pop.cele.ibi-out{animation:ibi-outa .35s ease both}
.ibi-pop.cele .art{height:132px}
.ibi-pop.cele .art::before{content:"";position:absolute;top:0;bottom:0;left:-60px;width:60px;background:linear-gradient(90deg,transparent,rgba(255,255,255,.7),transparent);z-index:3;animation:ibi-shine 2.6s .9s ease-in-out 2}
@keyframes ibi-shine{to{transform:translateX(480px)}
}
.ibi-pop.cele svg.ic{width:86px;height:86px;animation:ibi-bnc 2.2s ease-in-out 4;filter:drop-shadow(0 6px 8px rgba(7,35,74,.2))}
@keyframes ibi-bnc{0%,100%{transform:translateY(0) scale(1)}
45%{transform:translateY(-8px) scale(1.07)}
}
.ibi-pop .ring{position:absolute;width:130px;height:130px;border-radius:50%;background:radial-gradient(circle,rgba(255,255,255,.9),rgba(255,255,255,0) 66%);animation:ibi-pls 2s ease-in-out 5;z-index:1}
@keyframes ibi-pls{0%,100%{transform:scale(.85);opacity:.7}
50%{transform:scale(1.15);opacity:1}
}
.ibi-pop .sp{position:absolute;width:14px;height:14px;background:#fff;clip-path:polygon(50% 0,62% 38%,100% 50%,62% 62%,50% 100%,38% 62%,0 50%,38% 38%);animation:ibi-tw 1.8s ease-in-out 5;z-index:2}
.ibi-pop.cele h3{background:linear-gradient(100deg,#07234a 38%,var(--acc) 50%,#07234a 62%);background-size:260% 100%;background-position:100% 0;-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;animation:ibi-shn 2.2s .7s ease-out 1 forwards}
@keyframes ibi-shn{to{background-position:0 0}
}
.ibi-pop.cele::after{content:"";position:absolute;inset:0;border-radius:18px;border:3px solid var(--acc);opacity:0;pointer-events:none;z-index:8;animation:ibi-ringp 1.3s .55s ease-out 2}
@keyframes ibi-ringp{0%{opacity:.85;transform:scale(.93)}
100%{opacity:0;transform:scale(1)}
}
@media (forced-colors:active){.ibi-pop.cele h3{-webkit-text-fill-color:currentColor;background:none}
}
@media (prefers-reduced-motion: reduce){.ibi-pop .ring,.ibi-pop .sp,.ibi-pop.cele::after,.ibi-pop.cele .art::before,.ibi-pop.cele h3{animation:none!important}
.ibi-pop.cele h3{background:none;-webkit-text-fill-color:currentColor}
.ibi-fxl{display:none}
}
"""

CARDS_FX_JS = r"""

(function(){
if(window.__ibiFx||!window.__ibiCards)return;
var K=window.__ibiCards, el=K.el, svgOf=K.svg;
var ICONS={"tri":"<rect x=\"8\" y=\"12\" width=\"48\" height=\"13\" fill=\"#FF9933\"/><rect x=\"8\" y=\"25\" width=\"48\" height=\"13\" fill=\"#fff\" stroke=\"#c9d3e3\"/><rect x=\"8\" y=\"38\" width=\"48\" height=\"13\" fill=\"#138808\"/><circle cx=\"32\" cy=\"31.5\" r=\"5.2\" fill=\"none\" stroke=\"#000080\" stroke-width=\"1.4\"/><path d=\"M32 26.3v10.4M26.8 31.5h10.4M28.3 27.8l7.4 7.4M35.7 27.8l-7.4 7.4\" stroke=\"#000080\" stroke-width=\"1\"/><path d=\"M8 12v46\" stroke=\"#52627a\" stroke-width=\"3\" stroke-linecap=\"round\"/>","holi":"<circle cx=\"24\" cy=\"26\" r=\"13\" fill=\"#fa2378\" opacity=\".9\"/><circle cx=\"42\" cy=\"22\" r=\"11\" fill=\"#035fff\" opacity=\".85\"/><circle cx=\"36\" cy=\"40\" r=\"13\" fill=\"#f45e1e\" opacity=\".88\"/><circle cx=\"18\" cy=\"44\" r=\"8\" fill=\"#0085a6\" opacity=\".9\"/><circle cx=\"50\" cy=\"42\" r=\"7\" fill=\"#391387\" opacity=\".85\"/><circle cx=\"30\" cy=\"12\" r=\"4\" fill=\"#f2a900\"/>","eid":"<path d=\"M40 8a24 24 0 1 0 0 48 19 19 0 1 1 0-48z\" fill=\"currentColor\" opacity=\".92\"/><path d=\"M46 20l2.6 5.2 5.8.8-4.2 4 1 5.7-5.2-2.7-5.2 2.7 1-5.7-4.2-4 5.8-.8z\" fill=\"#f2a900\"/>","xmas":"<path d=\"M32 6l16 20H38l12 16H14l12-16H16z\" fill=\"#1f8a4c\"/><path d=\"M32 6l16 20H38l12 16H14l12-16H16z\" fill=\"none\"/><rect x=\"29\" y=\"42\" width=\"6\" height=\"10\" fill=\"#7a4a21\"/><path d=\"M32 2l1.8 3.6 4 .6-2.9 2.8.7 4-3.6-1.9-3.6 1.9.7-4-2.9-2.8 4-.6z\" fill=\"#f2a900\"/><circle cx=\"26\" cy=\"34\" r=\"2.2\" fill=\"#b3202b\"/><circle cx=\"38\" cy=\"30\" r=\"2.2\" fill=\"#f2a900\"/><circle cx=\"32\" cy=\"22\" r=\"2\" fill=\"#b3202b\"/>","kite":"<path d=\"M30 6l16 18-16 22L14 24z\" fill=\"currentColor\" opacity=\".92\"/><path d=\"M30 6v40M14 24h32\" stroke=\"#fff\" stroke-width=\"2\" opacity=\".8\"/><path d=\"M30 46c-2 6 4 8 2 14\" stroke=\"#52627a\" stroke-width=\"2\" fill=\"none\" stroke-linecap=\"round\"/><circle cx=\"52\" cy=\"14\" r=\"7\" fill=\"#f2a900\"/>","lotus":"<ellipse cx=\"32\" cy=\"34\" rx=\"7\" ry=\"18\" fill=\"currentColor\" opacity=\".95\"/><ellipse cx=\"32\" cy=\"34\" rx=\"7\" ry=\"18\" transform=\"rotate(-38 32 50)\" fill=\"currentColor\" opacity=\".72\"/><ellipse cx=\"32\" cy=\"34\" rx=\"7\" ry=\"18\" transform=\"rotate(38 32 50)\" fill=\"currentColor\" opacity=\".72\"/><ellipse cx=\"32\" cy=\"34\" rx=\"6\" ry=\"16\" transform=\"rotate(-72 32 52)\" fill=\"currentColor\" opacity=\".5\"/><ellipse cx=\"32\" cy=\"34\" rx=\"6\" ry=\"16\" transform=\"rotate(72 32 52)\" fill=\"currentColor\" opacity=\".5\"/><path d=\"M12 54h40\" stroke=\"#1f8a4c\" stroke-width=\"4\" stroke-linecap=\"round\"/>","onam":"<circle cx=\"32\" cy=\"32\" r=\"26\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"3\" opacity=\".5\"/><g fill=\"currentColor\"><circle cx=\"32\" cy=\"10\" r=\"4\"/><circle cx=\"48\" cy=\"16\" r=\"4\"/><circle cx=\"54\" cy=\"32\" r=\"4\"/><circle cx=\"48\" cy=\"48\" r=\"4\"/><circle cx=\"32\" cy=\"54\" r=\"4\"/><circle cx=\"16\" cy=\"48\" r=\"4\"/><circle cx=\"10\" cy=\"32\" r=\"4\"/><circle cx=\"16\" cy=\"16\" r=\"4\"/></g><g fill=\"#f2a900\"><circle cx=\"32\" cy=\"20\" r=\"3\"/><circle cx=\"43\" cy=\"32\" r=\"3\"/><circle cx=\"32\" cy=\"44\" r=\"3\"/><circle cx=\"21\" cy=\"32\" r=\"3\"/></g><circle cx=\"32\" cy=\"32\" r=\"5\" fill=\"#b3202b\"/>","rakhi":"<circle cx=\"32\" cy=\"34\" r=\"16\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"5\" opacity=\".9\"/><g fill=\"#f2a900\"><circle cx=\"32\" cy=\"18\" r=\"3.5\"/><circle cx=\"48\" cy=\"34\" r=\"3.5\"/><circle cx=\"32\" cy=\"50\" r=\"3.5\"/><circle cx=\"16\" cy=\"34\" r=\"3.5\"/></g><path d=\"M32 18c-8-10-18-4-12 2 4 4 12 0 12-2zM32 18c8-10 18-4 12 2-4 4-12 0-12-2z\" fill=\"currentColor\"/>","women":"<g fill=\"currentColor\" opacity=\".9\"><ellipse cx=\"32\" cy=\"16\" rx=\"8\" ry=\"11\"/><ellipse cx=\"32\" cy=\"48\" rx=\"8\" ry=\"11\"/><ellipse cx=\"16\" cy=\"32\" rx=\"11\" ry=\"8\"/><ellipse cx=\"48\" cy=\"32\" rx=\"11\" ry=\"8\"/></g><circle cx=\"32\" cy=\"32\" r=\"7\" fill=\"#f2a900\"/>","diwali":"<path d=\"M10 38c0 10 10 16 22 16s22-6 22-16z\" fill=\"currentColor\" opacity=\".92\"/><path d=\"M32 8c6 7 7 14 0 22-7-8-6-15 0-22z\" fill=\"#F45E1E\"/><path d=\"M32 30v8\" stroke=\"currentColor\" stroke-width=\"3\" stroke-linecap=\"round\"/>","gold":"<circle cx=\"32\" cy=\"26\" r=\"17\" fill=\"currentColor\" opacity=\".92\"/><path d=\"M22 40l-6 18 16-8 16 8-6-18\" fill=\"currentColor\" opacity=\".7\"/><path d=\"M32 16l3.2 6.4 7 1-5.1 5 1.2 7-6.3-3.3-6.3 3.3 1.2-7-5.1-5 7-1z\" fill=\"#fff\"/>"};
var CSSTEXT=%FXCSS%;
function css(){if(document.getElementById('ibi-fx-css'))return;var s=document.createElement('style');s.id='ibi-fx-css';s.textContent=CSSTEXT;document.head.appendChild(s);}
var PAL=['#fa2378','#035fff','#f45e1e','#0085a6','#391387','#f2a900'];
var PRO={party:{c:14,rain:5,bal:4,st:3,pal:PAL,snd:'party'},tri:{c:8,rain:3,fw:2,st:3,pal:['#FF9933','#ffffff','#138808','#000080'],snd:'fire'},
diwali:{c:5,rain:3,fw:3,st:4,pal:['#f2a900','#ffcf4d','#f45e1e','#fa2378'],snd:'fire'},gold:{c:12,rain:4,fw:2,st:4,pal:['#e7b43c','#fff0a8','#f2a900','#fa2378'],snd:'fire'},
eid:{c:6,rain:3,fw:2,st:5,pal:['#0b6b4b','#f2a900','#ffffff','#7fcfb0'],snd:'fire'},xmas:{c:7,rain:2,snow:7,st:3,pal:['#b3202b','#1f8a4c','#f2a900','#ffffff'],snd:'party'},
holi:{c:9,pw:5,rain:2,pal:PAL,snd:'party'},kite:{c:6,kite:5,rain:3,st:2,pal:['#e05a00','#035fff','#fa2378','#f2a900'],snd:'party'},
petal:{c:4,petal:10,st:3,pal:['#fa2378','#f45e1e','#f2a900','#c9a7ff'],snd:'soft'},heart:{c:6,heart:6,rain:3,st:2,pal:['#d81b4a','#fa2378','#f7a1b0','#f2a900'],snd:'party'}};
function R(a,b){return a+Math.random()*(b-a);}
function mk(L,cls,css){var e=document.createElement('i');e.className=cls;for(var k in css){if(k.charAt(0)==='-')e.style.setProperty(k,css[k]);else e.style[k]=css[k];}L.appendChild(e);return e;}
function tri(col,i){return {'--o1':R(-22,22)+'px '+R(8,30)+'px','--c2':col(i+2),'--o2':R(-22,22)+'px '+R(-30,-8)+'px','--c3':col(i+4)};}   // two more pieces ride on each element as shadows: three pieces for one element
function mx(a,b){for(var k in b)a[k]=b[k];return a;}
function burst(fx){
var P=(typeof fx==='object')?fx:(PRO[fx]||PRO.party), L=el('div','ibi-fxl'), pal=P.pal, i, j, k=1;
if((navigator.hardwareConcurrency||4)<=2||(navigator.deviceMemory||4)<=2)k=.5;       // gentler on small machines
function N(n){return Math.max(n?1:0,Math.round((n||0)*k));}
function col(x){return pal[x%pal.length];}
for(i=0;i<N(P.c);i++){var lf=i%2===0;mk(L,'ibi-cf',mx({left:lf?'0':'auto',right:lf?'auto':'0',bottom:'0',background:col(i),'--dx':(lf?1:-1)*R(120,430)+'px','--up':-R(300,600)+'px','--dn':R(-20,60)+'px','--rt':R(360,900)+'deg','--t':R(2.3,3.2)+'s','--dl':R(0,.35)+'s'},tri(col,i)));}
for(i=0;i<N(P.rain);i++)mk(L,'ibi-cf ibi-fl',mx({left:R(3,97)+'%',top:'0',background:col(i+1),'--dx':R(-70,70)+'px','--rt':R(300,800)+'deg','--t':R(2.6,3.6)+'s','--dl':R(.2,1.4)+'s'},tri(col,i+1)));
for(i=0;i<N(P.bal);i++)mk(L,'ibi-bl',{left:R(6,90)+'%',background:col(i),'--dl':R(.1,1.2)+'s'});
for(i=0;i<N(P.st);i++)mk(L,'ibi-st',{left:R(5,95)+'%',top:R(8,70)+'%','--c':i%2?'#f2a900':'#ffffff','--dl':R(.3,2.2)+'s'});
for(i=0;i<N(P.snow);i++)mk(L,'ibi-fl ibi-sn',{left:R(3,97)+'%',top:'0','--dx':R(-40,40)+'px','--rt':'0deg','--t':R(3,4.2)+'s','--dl':R(0,1.8)+'s'});
for(i=0;i<N(P.petal);i++)mk(L,'ibi-fl ibi-pt',mx({left:R(3,97)+'%',top:'0',background:col(i),'--dx':R(-90,90)+'px','--rt':R(200,700)+'deg','--t':R(3,4.4)+'s','--dl':R(0,1.8)+'s'},tri(col,i)));
for(i=0;i<N(P.heart);i++){var h=mk(L,'ibi-ht',{left:R(6,92)+'%',color:col(i),'--dl':R(.1,1.6)+'s'});h.textContent='\u2665';}
for(i=0;i<N(P.kite);i++)mk(L,'ibi-kt',{top:R(8,55)+'%','--c':col(i),'--dl':R(0,1.3)+'s'});
for(i=0;i<N(P.pw);i++)mk(L,'ibi-pw',{left:R(12,88)+'%',top:R(18,70)+'%','--c':col(i),'--dl':(i*.3)+'s'});
for(i=0;i<(P.fw||0);i++)mk(L,'ibi-fw',{left:R(15,80)+'%',top:R(12,45)+'%','--c':col(i),'--c2':col(i+2),'--dl':(.5+i*.6)+'s'});    // one element each: the rays are drawn by the stylesheet
for(i=0;i<N(P.leaf);i++)mk(L,'ibi-fl ibi-lf',mx({left:R(3,97)+'%',top:'0',background:col(i),'--dx':R(-90,90)+'px','--rt':R(200,700)+'deg','--t':R(3,4.4)+'s','--dl':R(0,1.8)+'s'},tri(col,i)));
    for(i=0;i<N(P.mari);i++)mk(L,'ibi-fl ibi-mg',mx({left:R(3,97)+'%',top:'0',background:col(i),'--dx':R(-60,60)+'px','--rt':R(100,400)+'deg','--t':R(2.8,4)+'s','--dl':R(0,1.6)+'s'},tri(col,i+1)));
    for(i=0;i<N(P.coin);i++)mk(L,'ibi-fl ibi-cn',mx({left:R(3,97)+'%',top:'0',background:col(i),'--dx':R(-50,50)+'px','--rt':R(0,90)+'deg','--t':R(2.6,3.6)+'s','--dl':R(0,1.6)+'s'},tri(col,i)));
    for(i=0;i<N(P.fly);i++)mk(L,'ibi-ff',{left:R(8,92)+'%',top:R(20,85)+'%','--c':col(i),'--dl':R(0,2.4)+'s'});
    for(i=0;i<N(P.lan);i++)mk(L,'ibi-ln',{left:R(6,92)+'%','--c':col(i),'--dl':R(.1,1.2)+'s'});
    for(i=0;i<N(P.bub);i++)mk(L,'ibi-bb',{left:R(5,94)+'%','--s':R(14,34)+'px','--dl':R(.1,1.8)+'s'});
    document.body.appendChild(L);
return setTimeout(function(){if(L.parentNode)L.parentNode.removeChild(L);},6000)&&L;
}
/* ---- the sound: made by the browser, no audio file. Two cracker pops, a short fanfare, then sparkles or a firework crackle ---- */
function nz(ctx,sec){var n=Math.floor(ctx.sampleRate*sec),b=ctx.createBuffer(1,n,ctx.sampleRate),d=b.getChannelData(0);for(var i=0;i<n;i++)d[i]=(Math.random()*2-1)*(1-i/n);return b;}
function pop(ctx,out,t,pan,hp){var s=ctx.createBufferSource();s.buffer=nz(ctx,.22);var f=ctx.createBiquadFilter();f.type='bandpass';f.frequency.value=hp||1900;f.Q.value=.7;
var g=ctx.createGain();g.gain.setValueAtTime(.9,t);g.gain.exponentialRampToValueAtTime(.001,t+.2);var p=ctx.createStereoPanner?ctx.createStereoPanner():null;if(p)p.pan.value=pan;
s.connect(f);f.connect(g);g.connect(p||out);if(p)p.connect(out);s.start(t);
var o=ctx.createOscillator(),og=ctx.createGain();o.frequency.setValueAtTime(190,t);o.frequency.exponentialRampToValueAtTime(48,t+.14);og.gain.setValueAtTime(.8,t);og.gain.exponentialRampToValueAtTime(.001,t+.16);o.connect(og);og.connect(out);o.start(t);o.stop(t+.18);}
function note(ctx,out,f,t,dur,vol,type){var o=ctx.createOscillator(),g=ctx.createGain(),lp=ctx.createBiquadFilter();o.type=type||'triangle';o.frequency.value=f;lp.type='lowpass';lp.frequency.value=3200;
g.gain.setValueAtTime(.0001,t);g.gain.exponentialRampToValueAtTime(vol,t+.03);g.gain.exponentialRampToValueAtTime(.0001,t+dur);o.connect(lp);lp.connect(g);g.connect(out);o.start(t);o.stop(t+dur+.05);}
function fizz(ctx,out,t){var s=ctx.createBufferSource();s.buffer=nz(ctx,.9);var f=ctx.createBiquadFilter();f.type='bandpass';f.Q.value=2;f.frequency.setValueAtTime(500,t);f.frequency.exponentialRampToValueAtTime(5200,t+.45);
var g=ctx.createGain();g.gain.setValueAtTime(.0001,t);g.gain.exponentialRampToValueAtTime(.35,t+.2);g.gain.exponentialRampToValueAtTime(.001,t+.6);s.connect(f);f.connect(g);g.connect(out);s.start(t);}
function crackle(ctx,out,t){for(var i=0;i<9;i++){var s=ctx.createBufferSource();s.buffer=nz(ctx,.05);var g=ctx.createGain();g.gain.value=R(.15,.35);var f=ctx.createBiquadFilter();f.type='highpass';f.frequency.value=2500;s.connect(f);f.connect(g);g.connect(out);s.start(t+i*R(.04,.09)+.03);}}
function bell(ctx,out,t,f0,vol){[1,2.76,5.4,8.93].forEach(function(r,i){var o=ctx.createOscillator(),g=ctx.createGain();o.type='sine';o.frequency.value=f0*r;g.gain.setValueAtTime(.0001,t);g.gain.exponentialRampToValueAtTime(vol/(i+1),t+.01);g.gain.exponentialRampToValueAtTime(.0001,t+2.4/(1+i*.6));o.connect(g);g.connect(out);o.start(t);o.stop(t+2.5);});}
  function thump(ctx,out,t,f0,vol){var o=ctx.createOscillator(),g=ctx.createGain();o.frequency.setValueAtTime(f0*1.9,t);o.frequency.exponentialRampToValueAtTime(f0*.5,t+.16);g.gain.setValueAtTime(vol,t);g.gain.exponentialRampToValueAtTime(.001,t+.22);o.connect(g);g.connect(out);o.start(t);o.stop(t+.25);}
  function tick(ctx,out,t,hz,vol,pan){var s=ctx.createBufferSource();s.buffer=nz(ctx,.05);var fl=ctx.createBiquadFilter();fl.type='bandpass';fl.frequency.value=hz;fl.Q.value=1.2;var g=ctx.createGain();g.gain.setValueAtTime(vol,t);g.gain.exponentialRampToValueAtTime(.001,t+.05);var p=ctx.createStereoPanner?ctx.createStereoPanner():null;if(p)p.pan.value=pan||0;s.connect(fl);fl.connect(g);g.connect(p||out);if(p)p.connect(out);s.start(t);}
  function crash(ctx,out,t){var s=ctx.createBufferSource();s.buffer=nz(ctx,.9);var fl=ctx.createBiquadFilter();fl.type='highpass';fl.frequency.value=5000;var g=ctx.createGain();g.gain.setValueAtTime(.35,t);g.gain.exponentialRampToValueAtTime(.001,t+.8);s.connect(fl);fl.connect(g);g.connect(out);s.start(t);}
  function flute(ctx,out,f0,t,dur){var o=ctx.createOscillator(),g=ctx.createGain(),lf=ctx.createOscillator(),lg=ctx.createGain();o.type='sine';o.frequency.value=f0;lf.frequency.value=5.5;lg.gain.value=f0*.012;lf.connect(lg);lg.connect(o.frequency);g.gain.setValueAtTime(.0001,t);g.gain.exponentialRampToValueAtTime(.2,t+.08);g.gain.exponentialRampToValueAtTime(.0001,t+dur+.25);o.connect(g);g.connect(out);o.start(t);lf.start(t);o.stop(t+dur+.3);lf.stop(t+dur+.3);
    var s=ctx.createBufferSource();s.buffer=nz(ctx,dur);var bp=ctx.createBiquadFilter();bp.type='bandpass';bp.frequency.value=f0*2;var bg=ctx.createGain();bg.gain.value=.03;s.connect(bp);bp.connect(bg);bg.connect(out);s.start(t);}
  function play(snd,level,blocked){
var AC=window.AudioContext||window.webkitAudioContext;if(!AC)return;
try{var ctx=new AC();if(ctx.resume)ctx.resume();
var t=ctx.currentTime+.05,comp=ctx.createDynamicsCompressor(),m=ctx.createGain();m.gain.value=level||.32;m.connect(comp);comp.connect(ctx.destination);
var C5=523.25,E5=659.25,G5=783.99,C6=1046.5;
if(snd==='soft'){note(ctx,m,C5,t,.9,.14);note(ctx,m,E5,t+.14,.9,.14);note(ctx,m,G5,t+.28,1,.14);note(ctx,m,C6,t+.42,1.3,.14);pop(ctx,m,t,-.5,2600);}
else if(snd==='bell'){bell(ctx,m,t,330,.5);bell(ctx,m,t+.9,392,.38);bell(ctx,m,t+1.8,494,.3);note(ctx,m,165,t,3,.05,'sine');}
        else if(snd==='bowl'){note(ctx,m,196,t,3.6,.22,'sine');note(ctx,m,199,t,3.6,.22,'sine');note(ctx,m,392,t+.02,3,.06,'sine');}
        else if(snd==='chime'||snd==='jingle'){var SC=snd==='jingle'?[1568,1760,2093,2349,2637]:[587.3,659.3,784,880,1174.7],NN=snd==='jingle'?14:9,SP=snd==='jingle'?.09:.24;for(var q=0;q<NN;q++){note(ctx,m,SC[Math.floor(R(0,SC.length))],t+q*SP,snd==='jingle'?.5:1.3,snd==='jingle'?.07:.1,'sine');}if(snd==='jingle')bell(ctx,m,t,880,.18);}
        else if(snd==='flute'){[392,440,523,587,523,440,392,330].forEach(function(f0,q){flute(ctx,m,f0,t+q*.38,.5);});}
        else if(snd==='dhol'){var pat=[0,.17,.34,.68,.85,1.02,1.36,1.53,1.7];pat.forEach(function(d,q){thump(ctx,m,t+d,q%3===2?150:95,q%3===2?.5:.9);tick(ctx,m,t+d+.085,3200,.35);});thump(ctx,m,t+1.9,70,1);crash(ctx,m,t+1.9);}
        else if(snd==='click'){for(var q=0;q<14;q++){tick(ctx,m,t+q*.125,2400+(q%2)*900,.5,q%2?.6:-.6);if(q%4===0)note(ctx,m,880,t+q*.125,.18,.05,'triangle');}note(ctx,m,1318.5,t+1.8,.9,.08,'sine');}
        else if(snd==='march'){for(var q=0;q<18;q++){tick(ctx,m,t+q*(.09-q*.0022),1800,.45);}[C5,G5,C6].forEach(function(f0,q){note(ctx,m,f0,t+1.05+q*.16,.45,.15,'triangle');});[C5,E5,G5,C6].forEach(function(f0){note(ctx,m,f0,t+1.55,1.3,.1,'triangle');});thump(ctx,m,t+1.55,70,.9);}
        else{pop(ctx,m,t,-.7);pop(ctx,m,t+.1,.7);[C5,E5,G5,C6].forEach(function(f,i){note(ctx,m,f,t+.2+i*.11,.55,.16);});
[C5,E5,G5,C6].forEach(function(f){note(ctx,m,f,t+.68,1.2,.1);});note(ctx,m,C6*2,t+.68,1,.05,'sine');
if(snd==='fire'){fizz(ctx,m,t+.45);pop(ctx,m,t+.95,-.3,1400);crackle(ctx,m,t+.95);fizz(ctx,m,t+1.15);pop(ctx,m,t+1.65,.4,1400);crackle(ctx,m,t+1.65);}
else{for(var i=0;i<8;i++)note(ctx,m,R(2093,4186),t+.9+i*.11,.25,.035,'sine');}}
setTimeout(function(){if(ctx.state!=='running'){try{ctx.close();}catch(e){}if(blocked)blocked();}},500);        // the browser refused: the caller shows "tap anywhere"
setTimeout(function(){try{ctx.close();}catch(e){}},5200);
}catch(e){if(blocked)blocked();}
}
function muted(){try{return localStorage.getItem('ibi.cards.sound')==='off';}catch(e){return false;}}
function setMuted(v){try{localStorage.setItem('ibi.cards.sound',v?'off':'on');}catch(e){}}
var SPK_ON='<path d="M4 9v6h4l5 4V5L8 9z" fill="currentColor"/><path d="M16 8a5 5 0 010 8M18.5 5.5a9 9 0 010 13" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round"/>';
var SPK_OFF='<path d="M4 9v6h4l5 4V5L8 9z" fill="currentColor"/><path d="M16 9l5 6M21 9l-5 6" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round"/>';
function MOT(k,a,b){
    var s,w=40,h=22;
    function U(x){return 'url("data:image/svg+xml,'+encodeURIComponent(x)+'")';}
    var H='<svg xmlns="http://www.w3.org/2000/svg" width="40" height="22" viewBox="0 0 40 22">';
    if(k==='bunt')s=H+'<path d="M0 1h40" stroke="'+a+'" stroke-width="1.5"/><path d="M2 1l9 16 9-16z" fill="'+a+'"/><path d="M22 1l9 16 9-16z" fill="'+b+'"/></svg>';
    else if(k==='dots'){w=h=18;s='<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18"><circle cx="4" cy="4" r="2.4" fill="'+a+'"/><circle cx="13" cy="13" r="2.4" fill="'+b+'"/></svg>';}
    else if(k==='diam'){w=h=24;s='<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24"><path d="M12 2l10 10-10 10L2 12z" fill="none" stroke="'+a+'" stroke-width="1.6"/><path d="M12 8l4 4-4 4-4-4z" fill="'+b+'"/></svg>';}
    else if(k==='wave'){w=48;h=20;s='<svg xmlns="http://www.w3.org/2000/svg" width="48" height="20"><path d="M0 10q12-12 24 0t24 0" fill="none" stroke="'+a+'" stroke-width="2.4"/><path d="M0 17q12-10 24 0t24 0" fill="none" stroke="'+b+'" stroke-width="2"/></svg>';}
    else if(k==='leaf'){w=h=28;s='<svg xmlns="http://www.w3.org/2000/svg" width="28" height="28"><path d="M4 22C4 10 12 4 24 4c0 12-6 20-20 18z" fill="'+b+'"/><path d="M5 21L17 11" stroke="'+a+'" stroke-width="1.4" fill="none"/></svg>';}
    else if(k==='star'){w=h=30;s='<svg xmlns="http://www.w3.org/2000/svg" width="30" height="30"><path d="M8 3l1.4 3.600 3.600 1.400-3.600 1.400L8 13l-1.400-3.600L3 8l3.600-1.400z" fill="'+a+'"/><circle cx="22" cy="21" r="1.600" fill="'+b+'"/><circle cx="14" cy="26" r="1" fill="'+a+'"/></svg>';}
    else if(k==='grid'){w=h=22;s='<svg xmlns="http://www.w3.org/2000/svg" width="22" height="22"><path d="M0 .5h22M.5 0v22" stroke="'+b+'" stroke-width="1"/><circle cx="11" cy="11" r="1.4" fill="'+a+'"/></svg>';}
    if(s)return {bg:U(s)+' 0 0/'+w+'px '+h+'px repeat',tw:w,cls:k};
    if(k==='rays')return {bg:'repeating-conic-gradient(from 0deg at 50% 118%,'+a+' 0 5deg,transparent 5deg 14deg)',tw:0,cls:'rays'};
    if(k==='stripe')return {bg:'linear-gradient('+a+',transparent) bottom/100% 0 no-repeat,linear-gradient(to bottom,transparent 82%,'+a+' 82% 88%,#fff 88% 94%,'+b+' 94%)',tw:0,cls:'stripe'};
    if(k==='glow')return {bg:'radial-gradient(circle at 50% 42%,'+a+' 0,transparent 62%)',tw:0,cls:'glow'};
    return null;
  }
  function deco(art,c,cele){
    if(c.mono){art.appendChild(el('span','mono',c.mono));}
    if(c.mot){var m=MOT(c.mot[0],c.mot[1],c.mot[2]);if(m){var sp=el('span','mot mo-'+m.cls);sp.style.background=m.bg;if(m.tw){sp.style.setProperty('--tw',m.tw+'px');}art.appendChild(sp);}}
if(cele){art.appendChild(el('span','ring'));[[22,34,0],[76,28,.5],[30,74,1],[68,70,1.4]].forEach(function(p){var s=el('span','sp');s.style.left=p[0]+'%';s.style.top=p[1]+'%';s.style.animationDelay=p[2]+'s';art.appendChild(s);});}
if(c.rib)art.appendChild(el('span','rib',c.rib));
}
function run(c,o){
var art=o.art, bd=o.bd, fxl=null, offs=[], tmo=[], dead=false, snd=c.snd?(typeof c.fx==='object'?c.fx.snd:(PRO[c.fx]||PRO.party).snd):'';
function gone(){return dead||o.closed();}
if(snd){                                   // the mute button (remembered) is shown only when the Director has switched sound on
var spk=el('button','spk'); spk.type='button'; spk.title='Celebration sound';
function paint(){var on=!muted();spk.setAttribute('aria-pressed',on);spk.setAttribute('aria-label',on?'Celebration sound on. Press to mute':'Celebration sound muted. Press to turn on');spk.innerHTML='';spk.appendChild(svgOf(on?SPK_ON:SPK_OFF));}
paint(); spk.addEventListener('click',function(){setMuted(!muted());paint();if(!muted())play(snd,c.snd);}); art.appendChild(spk);
}
function sound(){
if(gone())return;
if(snd&&!muted())play(snd,c.snd,function(){               // blocked by the browser: invite one tap, and play on the first click or key press
if(gone()||muted())return; var h=el('div','hint','\uD83D\uDD0A Tap anywhere to hear the celebration'); bd.insertBefore(h,bd.firstChild);
function once(){offs.forEach(function(f){f();});offs=[];if(h.parentNode)h.parentNode.removeChild(h);if(!muted())play(snd,c.snd);}
['pointerdown','keydown'].forEach(function(ev){document.addEventListener(ev,once,true);offs.push(function(){document.removeEventListener(ev,once,true);});});
});
}
function go(){tmo.push(setTimeout(function(){if(gone())return;fxl=burst(c.fx);tmo.push(setTimeout(sound,90));},80));}
if(document.hidden){var vis=function(){if(!document.hidden){document.removeEventListener('visibilitychange',vis);go();}};document.addEventListener('visibilitychange',vis);offs.push(function(){document.removeEventListener('visibilitychange',vis);});}   // a background tab gets no celebration until it is shown
else go();
return {end:function(){dead=true;offs.forEach(function(f){f();});tmo.forEach(clearTimeout);if(fxl&&fxl.parentNode)fxl.parentNode.removeChild(fxl);}};
}
window.__ibiFx={icons:ICONS,css:css,deco:deco,run:run};
})();
"""


def script() -> str:
    import json
    return JS.replace("%CSS%", json.dumps(CSS.strip()))


def cards_script(fx: bool = False) -> str:
    """The welcome / reminder card code, fetched by the page only when a card is actually due.

    The plain card is small. The celebration part (confetti, fireworks, sound, festival colours) is a second file,
    asked for with ?fx=1 by the card code itself, and only on a day that has something to celebrate.
    """
    import json
    import re

    def squeeze(css: str) -> str:
        return re.sub(r"\n\s*", "", css.strip())                  # one rule per line in the source; sent without the line breaks

    def thin(js: str) -> str:
        return re.sub(r"\n[ \t]+", "\n", js)                      # indentation only: line breaks stay because some lines end in a comment
    if fx:
        return thin(CARDS_FX_JS).replace("%FXCSS%", json.dumps(squeeze(CARDS_FX_CSS)))
    return thin(CARDS_JS).replace("%CSS%", json.dumps(squeeze(CARDS_CSS)))
