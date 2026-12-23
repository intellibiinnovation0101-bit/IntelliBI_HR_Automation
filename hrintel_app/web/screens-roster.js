/* HRIntel — weekly roster for employees on a flexible schedule (Daily Attendance › Roster, My Attendance › My Schedule). */
'use strict';
const ROFF = 'OFF';
const rost = () => D.rost || { start:TODAY, plan:{}, flex:{}, weeks:[], canPlan:false };
const planAt = (id, d) => { const R = rost(), row = R.plan[id]; if(!row) return null; const i = Math.round((pd(d) - pd(R.start)) / 864e5); return i >= 0 && i < row.length ? row[i] : null; };
const isFlex = id => !!rost().flex[id];
const reqWeek = (id, d) => { if(!isFlex(id)) return RV('hoursPerWeek'); const ws = weekStart(d); let n = 0;
  for(let i = 0; i < 7; i++){ const c = planAt(id, addD(ws,i)); if(c == null) return RV('hoursPerWeek'); if(c && c !== ROFF) n++; } return n * RV('hoursPerDay'); };
const offOn = (id, d) => { const c = planAt(id, d); return c != null && c !== '' ? c === ROFF : (myShift(id).off||'6').split(',').includes(String((pd(d).getDay()+6)%7)); };
const rWeekName = ws => `${pd(ws).getDate()} ${MON[pd(ws).getMonth()]} – ${fmtD(addD(ws,6))}`;
const rCell = (code, d, x={}) => { if(code == null || code === '') return '<span class="rc na">—</span>';
  if(code === ROFF) return `<span class="rc wo ${x.cls||''}"><b>Weekly Off</b>${D.hol[d]?`<span>${esc(D.hol[d])}</span>`:''}${x.flag||''}</span>`;
  const s = shiftAt(code, d); return `<span class="rc ${D.hol[d]?'ho':'sh'+(['ES','GEN','LS'].indexOf(code)+1)} ${x.cls||''}"><b>${esc(D.hol[d] ? 'Holiday' : s.name)}</b><span>${D.hol[d] ? esc(D.hol[d]) : tm(s.start)+' – '+tm(s.end)}</span>${x.flag||''}</span>`; };
const rKind = f => (f.t ? 'Flexible timing' : 'Fixed timing') + ' · ' + (f.o ? 'flexible weekly off' : 'fixed weekly off');
const rOpts = (f, cur, d) => { const sh = D.shifts.filter(s => s.status==='Active'), off = (f.off||'6').split(',').includes(String((pd(d).getDay()+6)%7));
  if(!f.o) return [[off ? ROFF : (f.t ? cur : f.code), off ? 'Weekly Off' : '']].concat(off || !f.t ? [] : sh.map(s => [s.code, s.name]));
  return (f.t ? sh.map(s => [s.code, s.name]) : [[f.code, shiftAt(f.code, d).name]]).concat([[ROFF, 'Weekly Off']]); };
const leaveOn = (id, d) => D.leaves.find(l => l.e===id && /Approved|Requested/.test(l.status) && l.d1<=d && l.d2>=d);
const pendingOn = (id, d) => rost().weeks.find(w => w.status==='Pending Approval' && w.days[id] && w.days[id][d] != null && w.days[id][d] !== planAt(id, d));

function rosterGrid(ws, ids, o={}){
  const days = [0,1,2,3,4,5,6].map(i => addD(ws,i)), R = rost(), code = (id,d) => o.edit && o.edit[id] ? o.edit[id][days.indexOf(d)] : o.ver ? (o.ver[id]||{})[d] ?? planAt(id,d) : planAt(id,d);
  const work = d => ids.filter(id => { const c = code(id,d); return c && c !== ROFF && !leaveOn(id,d); }).length;
  const row = id => { const f = R.flex[id] || {}, c = days.map(d => code(id,d)), wd = c.filter(x => x && x!==ROFF).length;
    return `<tr><td><a class="lk" data-act="rostHist" data-arg="${J(id)}">${esc(E(id).name)}</a><div class="xs mut">${esc(E(id).desig)}${f.code?' · '+rKind(f):''}</div></td>` + days.map((d,i) => {
      if(o.edit && o.edit[id]){ const ops = rOpts(f, c[i], d); return `<td><select class="rsel" data-e="${esc(id)}" data-i="${i}" aria-label="${esc(E(id).name)} ${dow(d)}" ${ops.length<2?'disabled':''}>${ops.map(p => opt(p[0], p[1] || shiftAt(p[0], d).name, c[i])).join('')}</select></td>`; }
      const a = attOf(id, d), lv = leaveOn(id, d), pend = !o.ver && pendingOn(id, d);
      const flag = (a && a.st==='Weekly Off' && a.raw && a.raw.length ? '<i class="rf" title="Punches on a planned weekly off: move the off day or regularize">Worked</i>' : '') + (lv ? `<i class="rf lv" title="${esc(ltName(lv.type))}">Leave</i>` : '') + (pend ? '<i class="rf pd" title="A change waits for approval">Pending</i>' : '');
      return `<td>${rCell(c[i], d, { flag, cls: o.ver && (o.ver[id]||{})[d] != null && o.ver[id][d] !== planAt(id,d) ? 'ch' : '' })}</td>`; }).join('') +
      `<td class="num"><b>${wd}</b></td><td class="num">${wd * RV('hoursPerDay')} h</td></tr>`; };
  return `<div class="tw"><table class="rg"><thead><tr><th>Employee</th>${days.map(d => `<th>${dow(d)}<br>${pd(d).getDate()} ${MON[pd(d).getMonth()]}</th>`).join('')}<th>Working<br>Days</th><th>Required<br>Hours</th></tr></thead><tbody>${ids.map(row).join('')}</tbody>
    <tfoot><tr><td>People at work</td>${days.map(d => `<td>${work(d)}</td>`).join('')}<td></td><td></td></tr></tfoot></table></div>`;
}
const rLegend = () => `<div class="lg">${D.shifts.filter(s => s.status==='Active').map(s => `<span><i class="sw sh${['ES','GEN','LS'].indexOf(s.code)+1}"></i>${esc(s.name)} ${tm(s.start)} – ${tm(s.end)}</span>`).join('')}<span><i class="sw wo"></i>Weekly Off</span><span><i class="sw ho"></i>Holiday</span></div>`;
let REDIT = null;
function rosterTab(p){
  const R = rost(), ws = p.w || weekStart(TODAY), ids = Object.keys(R.flex).filter(inScope).sort((a,b) => E(a).name.localeCompare(E(b).name));
  if(!ids.length) return `<div class="card empty"><b>Nobody Is On A Flexible Schedule</b>HR sets a department or an employee to a flexible shift or weekly off in Configuration › HR Policies › Shift Master › Allocate Shift. Everyone else keeps their fixed shift and weekly off.</div>`;
  const mv = n => J({ tab:'roster', w:addD(ws, 7*n) }), first = R.start, last = addD(R.start, (R.plan[ids[0]]||[]).length - 7);
  const edit = REDIT && REDIT.ws===ws ? REDIT : null, mineIds = ids.filter(id => R.flex[id].planner);
  const head = `<div class="tb"><button class="b sec s" ${ws<=first?'disabled':''} data-go="att-daily" data-p="${mv(-1)}">Previous Week</button><b style="padding:0 6px">Week of ${rWeekName(ws)}</b><button class="b sec s" ${ws>=last?'disabled':''} data-go="att-daily" data-p="${mv(1)}">Next Week</button>
    <span style="flex:1"></span>${!edit && mineIds.length ? btn('Copy Last Week','rostEdit',[ws,1],'sec s') + btn('Plan This Week','rostEdit',[ws,0],'s') : ''}</div>`;
  const vers = R.weeks.filter(w => w.ws===ws);
  const verCard = vers.length ? card('Versions Of This Week', plain(['Version','Status','Employees','Prepared By','Decided By',''], vers.map(w => [lnkA('Roster '+w.id,'rostOpen',w.id), pill(w.status), esc(Object.keys(w.days).map(i => E(i).name).join(', ')), esc(E(w.by).name)+'<div class="xs mut">'+fmtT(w.at)+'</div>', w.appr ? esc(E(w.appr).name) : w.waits ? '<span class="mut">Waiting for '+esc(E(w.waits).name)+'</span>' : '—',
      w.ap ? btn('Open To Decide','rostOpen',w.id,'s') : w.mine && w.status==='Pending Approval' ? btn('Withdraw','rostWithdraw',w.id,'s sec') : '']))) : '';
  const body = edit ? `<div class="note">Choose each person's shift or weekly off for each day. ${isDir() ? 'As Director, your roster is in force as soon as you save it.' : 'It goes to your reporting manager for approval; until then the current plan stays in force.'} Grey choices follow the person's fixed shift or fixed weekly off.</div>` + rosterGrid(ws, mineIds, { edit:edit.plan }) +
      (ws < weekStart(TODAY) || addD(ws,0) < TODAY ? field('f_rreason', 'Reason <span class="xs mut">(needed when a past day changes)</span>', '<textarea id="f_rreason"></textarea>', { full:1 }) : '') +
      `<div class="tb" style="justify-content:flex-end">${btn('Cancel','rostCancel',null,'sec')}${btn(isDir() ? 'Save Roster' : 'Send For Approval','rostSave',ws,'ok')}</div>`
    : rosterGrid(ws, ids);
  return head + card('', body + rLegend() + `<div class="xs mut" style="margin-top:8px">A week without an approved roster keeps each person's usual shift and weekly off. Required hours are ${RV('hoursPerDay')} h for each planned working day, holidays included.</div>`) + (verCard ? gap + verCard : '');
}
const lnkA = (t, act, arg) => `<a class="lk" data-act="${act}" data-arg="${J(arg)}">${esc(t)}</a>`;
Object.assign(A, {
  rostEdit([ws, copy]){ const ids = Object.keys(rost().flex).filter(id => inScope(id) && rost().flex[id].planner), plan = {};
    ids.forEach(id => { plan[id] = [0,1,2,3,4,5,6].map(i => { const d = addD(ws,i), src = copy ? planAt(id, addD(d,-7)) : planAt(id, d), ops = rOpts(rost().flex[id], src, d).map(o => o[0]); return ops.includes(src) ? src : ops[0]; }); });
    REDIT = { ws, plan }; render(); },
  rostCancel(){ REDIT = null; render(); },
  rostPick(v, el){ if(REDIT && REDIT.plan[el.dataset.e]){ REDIT.plan[el.dataset.e][+el.dataset.i] = v; const y = scrollY, r = val('f_rreason'); render(); scrollTo(0, y); const t = $('#f_rreason'); if(t) t.value = r; } },
  rostSave(ws){ if(!REDIT) return; const reason = val('f_rreason'); send('roster.save', { ws, days:REDIT.plan, reason }, { keep:1, then:() => { REDIT = null; render(); } }); },
  rostWithdraw(id){ ask('Withdraw Roster', 'The proposed roster is removed. The current plan stays in force.', 'Withdraw', () => send('roster.withdraw', { id }), {cls:'dng'}); },
  rostOpen(id){ const w = rost().weeks.find(x => x.id===+id); if(!w) return gone();
    ov('Roster '+w.id+' · Week of '+rWeekName(w.ws), `<div class="tb" style="margin:0 0 10px">${pill(w.status)}<span class="sm mut">Prepared by ${esc(E(w.by).name)} on ${fmtT(w.at)}${w.reason ? ' · '+esc(w.reason) : ''}</span></div>` +
      rosterGrid(w.ws, Object.keys(w.days), { ver:w.days }) + '<div class="xs mut" style="margin-top:6px">Days outlined in orange differ from the plan in force now.</div>' + (typeof apHist === 'function' ? apHist(w) : ''),
      w.ap ? btn('Reject','apNo',[w.ap,'Roster'],'dng') + btn('Approve Roster','rostApprove',w.ap,'ok') : w.mine && w.status==='Pending Approval' ? btn('Withdraw','rostWithdraw',w.id,'sec') : '', 'modal wide'); },
  rostApprove(ap){ ask('Approve Roster', 'The roster is in force once approved. Attendance and leave of its days follow it, and the employees are told.', 'Approve Roster', () => send('ap.decide', { id:ap, ok:true }), {cls:'ok'}); },
  rostHist(id){ const ws = rost().weeks.filter(w => w.days[id]).sort((a,b) => b.ws.localeCompare(a.ws) || b.id-a.id), f = rost().flex[id];
    const al = (D.alloc||[]).filter(a => a.level==='Employee' && a.target===id || a.level==='Department' && a.target===E(id).dept || a.level==='Designation' && a.target===E(id).desig || a.level==='Organization');
    ov('Schedule History · '+esc(E(id).name), (f ? `<div class="note">${rKind(f)}. Usual shift ${esc(shiftAt(f.code,TODAY).name)}, usual weekly off ${f.off.split(',').filter(Boolean).map(i => DAYN[i]).join(', ') || 'none'}.</div>` : '') +
      (al.length ? sech('Shift Allocations', plain(['Level','Shift','Schedule','From','Until'], al.map(a => [a.level, esc(shiftAt(a.code,TODAY).name), allocSched(a), fmtD(a.eff), a.till ? fmtD(a.till) : 'Open']))) : '') +
      sech('Weekly Rosters', plain(['Week','Plan','Status','Prepared By','Approved By'], ws.map(w => [rWeekName(w.ws), [0,1,2,3,4,5,6].map(i => { const d = addD(w.ws,i), c = w.days[id][d]; return c==null ? '·' : c===ROFF ? '<b>Off</b>' : esc(shiftAt(c,d).name.split(' ')[0]); }).join(' '), pill(w.status), esc(E(w.by).name), w.appr ? esc(E(w.appr).name) : '—']), 'No Roster Yet')), '', 'modal wide'); }
});
const allocSched = a => (a.timing==='Flexible' ? 'Flexible timing' : 'Fixed timing') + ' · ' + (a.off_mode==='Flexible' ? 'flexible weekly off, usually '+DAYN[+a.off_days] : a.off_mode==='Fixed' ? 'off on '+DAYN[+a.off_days] : 'weekly off as set on the shift');
document.addEventListener('change', ev => { if(ev.target.classList && ev.target.classList.contains('rsel')) A.rostPick(ev.target.value, ev.target); });
const mySchedule = id => { if(!rost().plan[id]) return ''; const ws = weekStart(TODAY);
  const wk = w => `<div class="sch">${[0,1,2,3,4,5,6].map(i => { const d = addD(w,i); return `<div><div class="xs mut" style="text-align:center">${dow(d)} ${pd(d).getDate()}</div>${rCell(planAt(id,d), d, { cls: d===TODAY ? 'td' : '' })}</div>`; }).join('')}</div>`;
  return card('My Schedule', `<div class="g g2"><div><div class="sm" style="margin-bottom:6px">This week</div>${wk(ws)}</div><div><div class="sm" style="margin-bottom:6px">Next week</div>${wk(addD(ws,7))}</div></div>` + (isFlex(id) ? '<div class="xs mut" style="margin-top:8px">Your schedule follows the weekly roster your manager prepares.</div>' : '')) + gap;
};
