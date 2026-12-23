"""The shared application switcher for the header (proposal section 5). The same text is served by every application at
/sso/switcher.js (identical copies, see test_copies_are_identical) and by the identity service.

It turns the application name in the header (".brand .bnm") into the names of the applications the person may open:
horizontal for up to four applications, a drop-down below 900 px or beyond four. One application: nothing changes."""

CSS = r"""
.ibi-sw{display:inline-flex;align-items:stretch;align-self:stretch;margin-left:-4px;font-family:inherit}
.ibi-sw a,.ibi-sw .ibi-on{display:flex;align-items:center;padding:3px 13px 0;border-bottom:3px solid transparent;text-decoration:none;font-size:16px;font-weight:600;line-height:1;white-space:nowrap}
.ibi-sw a{color:#52627a}.ibi-sw a:hover,.ibi-sw a:focus-visible{color:#035fff;background:#f1f6ff;outline:none}
.ibi-sw .ibi-on{font-size:17px;font-weight:700;border-bottom-color:#f45e1e;letter-spacing:-.2px}
.ibi-sw .ibi-on i,.ibi-dd-btn i,.ibi-dd-menu .ibi-on i{font-style:normal;color:#035fff}.ibi-sw .ibi-on b,.ibi-dd-btn b,.ibi-dd-menu .ibi-on b{font-weight:inherit;color:#f45e1e}
.ibi-dd{position:relative;display:inline-flex;align-items:center}
.ibi-dd-btn{display:flex;align-items:center;gap:8px;padding:6px 12px;border:1px solid #c5d0e0;border-radius:8px;background:#fff;font:inherit;font-size:17px;font-weight:700;cursor:pointer;color:#07234a}
.ibi-dd-btn:hover,.ibi-dd-btn[aria-expanded=true]{background:#eaf1ff}
.ibi-dd-menu{position:absolute;top:calc(100% + 6px);left:0;min-width:240px;background:#fff;border:1px solid #dfe5ee;border-radius:10px;box-shadow:0 8px 24px rgba(7,35,74,.16);overflow:hidden;z-index:2000}
.ibi-dd-menu[hidden]{display:none}
.ibi-dd-menu a,.ibi-dd-menu .ibi-on{display:flex;align-items:center;justify-content:space-between;height:44px;padding:0 14px;font-size:16px;font-weight:600;color:#52627a;text-decoration:none;border:0}
.ibi-dd-menu a:hover,.ibi-dd-menu a:focus-visible{background:#f1f6ff;color:#035fff;outline:none}
.ibi-dd-menu .ibi-on{background:#eaf1ff;font-weight:700}
.ibi-dd-note{padding:9px 14px;font-size:12px;color:#52627a;border-top:1px solid #dfe5ee}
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
  // a one-page application draws or shows its header after sign-in, so the header is watched for rather than looked for once
  function start(){
    attempt();
    var t=null; new MutationObserver(function(){if(t)return;t=setTimeout(function(){t=null;attempt();},80);}).observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:['hidden','class']});
  }
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',start); else start();
})();
"""


def script() -> str:
    import json
    return JS.replace("%CSS%", json.dumps(CSS.strip()))
