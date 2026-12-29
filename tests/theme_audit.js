() => {
  const parse = s => { const m = s.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return {r:p[0], g:p[1], b:p[2], a:p.length > 3 ? p[3] : 1}; };
  const lum = c => { const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }; return .2126 * f(c.r) + .7152 * f(c.g) + .0722 * f(c.b); };
  const cr = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
  const over = (top, bot) => ({r: top.r * top.a + bot.r * (1 - top.a), g: top.g * top.a + bot.g * (1 - top.a), b: top.b * top.a + bot.b * (1 - top.a), a: 1});
  const root = parse(getComputedStyle(document.documentElement).backgroundColor), body = parse(getComputedStyle(document.body).backgroundColor);
  let page = {r:255,g:255,b:255,a:1}; if (body && body.a > 0) page = over(body, page); if (root && root.a > 0) page = over(root, page);
  function bgs(el) {            // list of possible backgrounds (several only for gradients)
    let stack = [];
    for (let e = el; e && e.nodeType === 1; e = e.parentElement) {
      const cs = getComputedStyle(e), c = parse(cs.backgroundColor);
      const img = cs.backgroundImage;
      if (img && img !== 'none' && /gradient/.test(img)) {
        const stops = (img.match(/rgba?\([^)]+\)/g) || []).map(parse).filter(x => x && x.a > .5);
        if (stops.length) return stack.length ? stack : stops.map(s => over(s, page));
      }
      if (c && c.a > 0) { stack.push(c); if (c.a >= .99) break; }
    }
    let base = page; for (let i = stack.length - 1; i >= 0; i--) base = over(stack[i], base);
    return [base];
  }
  const out = [], seen = new Set(); let n = 0;
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) {
    const t = w.currentNode, txt = t.textContent.trim(); if (!txt) continue;
    const el = t.parentElement; if (!el) continue;
    const cs = getComputedStyle(el); if (cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity === 0) continue;
    const r = el.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;
    if (el.closest('script,style,noscript,option')) continue;
    let hid = false; for (let e = el; e; e = e.parentElement) { const s = getComputedStyle(e); if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity === 0) { hid = true; break; } } if (hid) continue;
    let fg = parse(cs.color); if (!fg) continue;
    const B = bgs(el); const worst = Math.min(...B.map(b => { const f = fg.a < 1 ? over(fg, b) : fg; return cr(f, b); }));
    n++;
    const size = parseFloat(cs.fontSize), bold = +cs.fontWeight >= 700, large = size >= 24 || (size >= 18.66 && bold);
    const need = large ? 3 : 4.5;
    if (worst < need - .01) {
      const key = (el.className || el.tagName) + '|' + cs.color + '|' + Math.round(worst * 10);
      if (seen.has(key)) continue; seen.add(key);
      out.push({txt: txt.slice(0, 40), cls: String(el.className).slice(0, 50), tag: el.tagName, cr: Math.round(worst * 100) / 100, need, fg: cs.color, bg: B.map(b => `rgb(${Math.round(b.r)},${Math.round(b.g)},${Math.round(b.b)})`).join('/')});
    }
  }
  return {checked: n, fails: out};
}
