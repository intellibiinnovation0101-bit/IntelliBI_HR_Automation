/* HRIntel — Dashboard, My Workspace, My Tasks, Employees, Attendance, Leave. The server calculates; these screens only show. */
'use strict';
const ST_CODE = { 'Present':'P','Late':'L','Early Departure':'ED','Half Day':'HD','Absent':'A','On Leave':'LV','Weekly Off':'WO','Holiday':'H','Missing Punch-In':'MP','Missing Punch-Out':'MP','Awaiting Data':'AD' };
const LEGEND = [['P','Present'],['L','Late Arrival'],['ED','Early Departure'],['HD','Half Day'],['A','Absent'],['LV','On Leave'],['WO','Weekly Off'],['H','Holiday'],['MP','Missing Punch'],['AD','Awaiting Data']];
const legend = () => '<div class="lg">' + LEGEND.map(l => `<span><i class="s-${l[0]}"></i>${l[1]}</span>`).join('') + '</div>';
const mLabel = ym => MON[+ym.slice(5)-1] + ' ' + ym.slice(0,4);
const thisMonth = () => TODAY.slice(0,7);
const mSeg = cur => D.months.length < 2 ? '' : D.months.length === 2 ? `<span class="seg">${D.months.slice().reverse().map(m => `<button class="${m===cur?'on':''}" data-go="${S.route}" data-p="${J(Object.assign({}, S.p, { m }))}">${mLabel(m)}</button>`).join('')}</span>`
  : `<select data-ch="pickMonth" id="mSel" aria-label="Month" style="width:150px">${D.months.map(m => opt(m, mLabel(m), cur)).join('')}</select>`;
A.pickMonth = m => go(S.route, Object.assign({}, S.p, { m }));
const noPunches = () => `<div class="card empty"><b>No Attendance Data Yet</b>Nobody is marked absent until the attendance source is connected.${is('DS') ? '<br><br>'+lnk('Open Integration Status','adm-integ') : ''}</div>`;
const worked = r => r.in!=null || r.out!=null;
const statusOf = r => r.status==='Pending' ? 1 : /Approved|Cancel/.test(r.status) ? 3 : 2;

/* ================= My Tasks ================= */
const niceT = t => String(t).replace(/\d{4}-\d\d-\d\d/g, fmtD);
const taskList = () => D.tasks;
const tStatus = t => t.done ? 'Completed' : t.due < TODAY ? 'Overdue' : t.due === TODAY ? 'Due Today' : 'Upcoming';
function tasksPage(kind){ return p => {
  const all = taskList().filter(t => t.kind===kind), open = all.filter(t => !t.done), st = p.st || 'Pending';
  const n = s => all.filter(t => tStatus(t)===s).length, rows = st==='Pending' ? open : all.filter(t => tStatus(t)===st);
  const c = (l,v,cl) => ({ l, v, c:cl, on:st===l, go:S.route, p:{ st:l } });
  return kpis([c('Pending',open.length,'blu'),c('Due Today',n('Due Today'),'amb'),c('Overdue',n('Overdue'),'red'),c('Upcoming',n('Upcoming'),'teal'),c('Completed',n('Completed'),'grn')]) +
   tbl('tasks', [ {k:'type',t:'Task Type',f:r=>`<b>${esc(r.type)}</b>`,v:r=>r.type}, {k:'title',t:'Record',f:r=>esc(niceT(r.title)),v:r=>r.title}, {k:'on',t:'Raised On',f:r=>fmtD(r.on),v:r=>r.on,nw:1}, {k:'due',t:'Due Date',f:r=>fmtD(r.due),v:r=>r.due,nw:1},
     {k:'st',t:'Status',f:r=>pill(tStatus(r)),v:r=>tStatus(r)}, {k:'a',t:'Actions',f:r=>r.done?'—':`<span class="nw">${btn('Open','taskOpen',r.id,'s')}${r.move?` ${btn('Delegate','taskDelegate',r.id,'s sec')} ${btn('Escalate','taskEscalate',r.id,'s sec')}`:''}</span>`,v:()=>''} ],
     rows, { filters:['type'], row:r=>({act:'taskOpen',arg:r.id}), empty:'No Tasks In This View', emptySub:'New requests appear here automatically when they are assigned to you.' });
}; }
V['tasks'] = { t:'Pending Actions', d:'Work items assigned to you. Open a task to go straight to the record.', r:tasksPage('action') };
V['tasks-appr'] = { t:'Pending Approvals', d:'Requests waiting for your decision. Open a request to approve or reject it, or pass it to another approver.', r:tasksPage('approval') };
Object.assign(A, {
  taskOpen(id){ const t = taskList().find(t => t.id===id); if(t) go(t.go, Object.assign({}, t.p)); },
  taskDelegate(id){ const t = taskList().find(t => t.id===id), who = D.emp.filter(e => isActive(e) && e.id!==D.me && (reports(e.id).length || /HR Head|Director/.test(e.desig)));
    ov('Delegate Task', `<div class="note">${esc(t.type)} · ${esc(niceT(t.title))}</div><div class="fg">${field('f_to','Delegate To', `<select id="f_to">${who.map(e => opt(e.id, e.name+' · '+e.desig)).join('')}</select>`, {req:1, full:1})}</div>`, btn('Delegate Task','taskDelegateOk',id)); },
  taskDelegateOk(id){ send('task.delegate', Object.assign(form(), { id })); },
  taskEscalate(id){ ask('Escalate Task', 'The task moves to the next approval level.', 'Escalate Task', reason => send('task.escalate', { id, reason }), {reason:1}); }
});

/* ================= Dashboard ================= */
const dayRecs = d => scope().map(e => attOf(e.id, d)).filter(Boolean);
const ATTV = { present:['Present', r=>worked(r)&&!OFFDAY.includes(r.st)], absent:['Absent', r=>r.st==='Absent'], late:['Late Arrivals', r=>r.late>0], early:['Early Departures', r=>r.early>0], half:['Half Days', r=>r.st==='Half Day'],
  leave:['On Leave', r=>r.st==='On Leave'], wo:['Weekly Off', r=>r.st==='Weekly Off'], missin:['Missing Punch-In', r=>r.st==='Missing Punch-In'], missout:['Missing Punch-Out', r=>r.st==='Missing Punch-Out'], short:['Insufficient Working Hours', r=>r.short>0], wait:['Awaiting Data', r=>r.st==='Awaiting Data'] };
const attN = (d,k) => dayRecs(d).filter(ATTV[k][1]).length;
const OFFDAY = ['Weekly Off','Holiday','On Leave','Awaiting Data'];
const coverText = () => D.coverage ? 'Attendance data read up to '+fmtT(D.coverage) : 'No attendance data has been read yet';
V['dash-hr'] = { t:'HR Overview', r(){
  const sc = scope(), depts = [...new Set(sc.map(e => e.dept))].map(dn => ({ l:dn||'Not set', v:sc.filter(e => e.dept===dn).length, go:'emp-master', p:{f:{dept:dn}} })).sort((a,b)=>b.v-a.v);
  const up = [];
  sc.filter(e => e.status==='Probation').forEach(e => up.push([probEnd(e), 'Probation Ends', EN(e.id), 'amb']));
  sc.filter(e => e.doj > TODAY).forEach(e => up.push([e.doj, 'New Joiner', EN(e.id), 'blu']));
  if(is('DHM')) D.onb.filter(o => !o.emp_id && o.doj >= TODAY && o.status==='In Progress').forEach(o => up.push([o.doj, 'New Joiner', lnk(o.name,'onb-join',{open:o.id}), 'blu']));
  D.leaves.filter(l => l.status==='Approved' && l.d1 > TODAY && inScope(l.e)).forEach(l => up.push([l.d1, 'Approved Leave', EN(l.e), 'blu']));
  Object.keys(D.hol).filter(d => d > TODAY).forEach(d => up.push([d, 'Holiday', lnk(D.hol[d],'lv-hol',{y:d.slice(0,4)}), 'teal']));
  sc.filter(e => e.status==='Notice Period' && e.lwd).forEach(e => up.push([e.lwd, 'Last Working Date', EN(e.id), 'red']));
  const next = up.filter(u => u[0] >= TODAY).sort((a,b)=>a[0]<b[0]?-1:1).slice(0,7);
  return kpis([ {l:'Total Active Employees',v:sc.length,go:'emp-master'}, {l:'New Joiners',v:sc.filter(e => e.doj >= addD(TODAY,-60)).length,s:'Last 60 days',c:'grn',go:'emp-master',p:{view:'new'}},
    {l:'Employees Under Probation',v:sc.filter(e => e.status==='Probation').length,c:'amb',go:'emp-master',p:{f:{status:'Probation'}}}, {l:'Serving Notice Period',v:sc.filter(e => e.status==='Notice Period').length,c:'red',go:'emp-master',p:{f:{status:'Notice Period'}}},
    {l:'Pending Leave Applications',v:D.leaves.filter(l => l.status==='Pending' && inScope(l.e)).length,c:'pur',go:'lv-apps',p:{f:{status:'Pending'}}}, is('DHM') ? {l:'Open Positions',v:D.reqs.filter(r => r.status==='Approved').reduce((s,r) => s+r.n, 0),c:'navy',go:'ta-req',p:{f:{status:'Approved'}}} : {l:'My Pending Tasks',v:taskList().filter(t=>!t.done).length,c:'navy',go:'tasks'} ], 'six') +
   `<div class="g g3">${card('Department-Wise Headcount', hbar(depts))}
    ${card('Attendance Today <small>'+fmtD(TODAY)+'</small>', D.hasPunches ? hbar(['present','late','early','leave','absent','missin','missout','wait'].map((k,i) => ({ l:ATTV[k][0], v:attN(TODAY,k), go:'att-daily', p:{view:k}, c:['var(--kf-0b8a5b,#0b8a5b)','var(--kf-e0a100,#e0a100)','var(--kf-f45e1e,#f45e1e)','var(--kf-035fff,#035fff)','var(--kf-c8104f,#c8104f)','var(--kb-fa2378,#fa2378)','var(--kb-fa2378,#fa2378)','var(--kb-b4b4b4,#b4b4b4)'][i] })), sc.length) : '<div class="empty">No attendance data yet.</div>', lnk('Attendance Overview','dash-att'))}
    ${card('Coming Up', next.length ? '<div class="xl">' + next.map(u => `<div class="it"><div><div class="tt">${u[2]}</div><div class="ss">${u[1]}</div></div><div class="rr">${pill(fmtD(u[0]),u[3])}</div></div>`).join('') + '</div>' : '<div class="empty">Nothing scheduled.</div>')}</div>`;
} };
V['dash-att'] = { t:'Attendance Overview', act:() => can('refresh') ? btn('Refresh Attendance','attRefresh') : '', r(){
  if(!D.hasPunches) return noPunches();
  const d = TODAY, sc = scope(), recs = dayRecs(d), n = k => recs.filter(ATTV[k][1]).length, exp = recs.filter(r => !OFFDAY.includes(r.st)).length;
  const K = (l,k,c) => ({ l, v:n(k), c, go:'att-daily', p:{view:k} });
  const days = []; for(let x=d, i=0; days.length<12 && i<45; x=addD(x,-1), i++) if(dayRecs(x).some(r => !OFFDAY.includes(r.st))) days.unshift(x);
  const all = Object.values(ATT).filter(r => r.d.startsWith(thisMonth()) && inScope(r.e) && isActive(E(r.e)) && !OFFDAY.includes(r.st));
  const depts = [...new Set(sc.map(e => e.dept))].map(dn => { const rr = all.filter(r => E(r.e).dept===dn), v = rr.length ? Math.round(rr.filter(r => r.st!=='Absent').length/rr.length*100) : 0; return { l:dn||'Not set', v, t:rr.length?v+'%':'—', go:'att-monthly', p:{dept:dn} }; });
  return kpis([ {l:'Total Active Employees',v:sc.length,c:'navy',go:'emp-master'}, K('Present Today','present','grn'), K('Absent Today','absent','red'), K('Late Arrivals','late','amb'), K('Early Departures','early','org'), K('Half Days','half','pur'),
     K('Employees on Leave','leave','blu'), K('Employees on Weekly Off','wo','gry'), K('Missing Punch-In','missin','pink'), K('Missing Punch-Out','missout','pink'),
     {l:'Pending Regularization',v:D.regs.filter(r => r.status==='Pending' && inScope(r.e)).length,c:'amb',go:'att-reg',p:{f:{status:'Pending'}}}, {l:'Attendance Percentage',v:exp?Math.round(n('present')/exp*100)+'%':'—',s:'Present ÷ expected today',c:'teal',go:'att-monthly'} ], 'six') +
   `<div class="g g21">${card('Late Arrivals <small>Last 12 working days</small>', vcol(days.map(x => ({ l:fmtD(x), s:pd(x).getDate()+' '+MON[pd(x).getMonth()], v:attN(x,'late'), go:'att-daily', p:{d:x, view:'late'} })), {label:'Late arrivals per day'}))}
    ${card('Department-Wise Attendance <small>'+mLabel(thisMonth())+'</small>', hbar(depts, 100))}</div>
    ${card('Attendance Source', `<div class="it"><div><div class="tt">Biometric device data</div><div class="ss">${coverText()} · raw punches are kept unchanged, apart from the calculated attendance</div></div><div class="rr">${is('DS')?lnk('Integration Status','adm-integ'):''}</div></div>` +
      (D.unmapped && D.unmapped.length ? `<div class="it"><div><div class="tt">${D.unmapped.length} device user(s) are not linked to an employee</div><div class="ss">Their punches are stored and counted as soon as they are linked</div></div><div class="rr">${btn('Link Device Users','bioMap',null,'s')}</div></div>` : ''))}`;
} };
A.attRefresh = () => send('att.refresh', {}, {keep:1});
A.bioMap = () => ov('Device Users Without An Employee', D.unmapped.length ? `<div class="tw plain"><table><thead><tr><th>Biometric ID</th><th class="num">Punches</th><th>First Punch</th><th>Last Punch</th><th>Employee</th><th></th></tr></thead><tbody>${D.unmapped.map((u,i) => `<tr><td><b>${esc(u.bio)}</b></td><td class="num">${u.n}</td><td class="nw">${fmtT(u.first)}</td><td class="nw">${fmtT(u.last)}</td><td><select id="bm${i}" aria-label="Employee for ${esc(u.bio)}" style="min-width:180px"><option value="">Select</option>${D.emp.filter(e => !e.bio).map(e => opt(e.id, e.name)).join('')}</select></td><td>${btn('Link','bioMapOk',[u.bio,i],'s')}</td></tr>`).join('')}</tbody></table></div><div class="note">Only employees without a Biometric ID are offered. Past attendance is calculated at once.</div>` : '<div class="empty"><b>Every Device User Is Linked</b></div>', '', 'modal wide');
A.bioMapOk = ([bio,i]) => { const emp = val('bm'+i); if(!emp){ toast('Select the employee.', 'er'); return; } send('bio.map', { bio, emp }, { keep:1, then:() => A.bioMap() }); };

/* ================= Attendance shared views ================= */
function calView(id, ym){
  if(!haveMonth(ym)) return loading;
  const first = pd(ym+'-01'), dim = new Date(first.getFullYear(), first.getMonth()+1, 0).getDate(), lead = (first.getDay()+6)%7;
  let h = '<div class="cal">' + ['Mon','Tue','Wed','Thu','Fri','Sat','Sun'].map(x => `<div class="dh">${x}</div>`).join('') + '<div></div>'.repeat(lead);
  for(let i=1;i<=dim;i++){ const d = ym+'-'+pad(i), r = attOf(id,d);
    h += r ? `<button class="cd s-${ST_CODE[r.st]} ${d===TODAY?'today':''}" data-act="day" data-arg="${J([id,d])}" aria-label="${fmtD(d)}: ${r.st}"><b>${i}</b><span>${r.st}</span>${worked(r)?`<span>${tm(r.in)} – ${tm(r.out)}</span>`:''}</button>`
           : `<div class="cd s-N ${d===TODAY?'today':''}"><b>${i}</b>${D.hol[d]?`<span>${esc(D.hol[d])}</span>`:''}</div>`; }
  return h + '</div>' + legend();
}
const weekRecs = (id, d) => [0,1,2,3,4,5,6].map(i => attOf(id, addD(weekStart(d),i))).filter(Boolean);
const weekHours = (id, d) => weekRecs(id, d).reduce((s,r) => s + r.credit, 0);
const adjWeek = (id, d) => weekRecs(id, d).reduce((o, r) => (o.e += r.ern||0, o.u += r.adj||0, o), { e:0, u:0 });
const adjOn = id => !!D.wadj && D.wadj[id] != null;
// weekly hours adjustment tile on My Dashboard: only for people the setting applies to
const adjTile = id => { if(!adjOn(id)) return []; const w = adjWeek(id, TODAY), b = w.e - w.u, lim = D.wadj[id];
  return [{ l:'Weekly Adjustment', v:dur(b), s: `Earned ${dur(w.e)} · used ${dur(w.u)} this week` + (b ? `. You can arrive up to ${dur(lim ? Math.min(b, lim) : b)} late or leave that early today without penalty.` : ''), c:b ? 'grn' : 'gry', go:'ws-att' }]; };
function weekTable(id, ym){
  if(!haveMonth(ym)) return loading;
  const rows = [], weeks = [];
  for(let w = weekStart(ym+'-01'); w.slice(0,7) <= ym && w <= TODAY; w = addD(w,7)) weeks.push(w);
  const show = adjOn(id) || weeks.some(w => { const a = adjWeek(id, w); return a.e || a.u; });
  for(const w of weeks){ const rs = weekRecs(id, w), m = weekHours(id, w), end = addD(w,6), req = reqWeek(id, w)*60, a = adjWeek(id, w), av = a.e - a.u, cur = end >= TODAY;
    if(rs.length) rows.push(`<tr><td class="nw">${fmtD(w).slice(0,-5)} – ${fmtD(end).slice(0,-5)}</td><td class="num">${dur(m)}</td><td class="num">${req/60} h</td>${show ? `<td class="num">${a.e ? dur(a.e) : '—'}</td><td class="num">${a.u ? dur(a.u) : '—'}</td><td class="num">${cur ? (av ? dur(av) : '—') : av ? '<span class="mut">'+dur(av)+' lapsed</span>' : '—'}</td>` : ''}<td>${m >= req ? pill('Completed','grn') : rs.length < 7 && end >= TODAY ? pill('Week In Progress','blu') : rs.length < 7 ? pill('Partial Week','gry') : pill('Short by '+dur(req-m),'red')}</td></tr>`); }
  return rows.length ? `<div class="tw plain"><table><thead><tr><th>Week</th><th class="num">Hours Credited</th><th class="num">Required</th>${show ? '<th class="num">Earned</th><th class="num">Adjusted</th><th class="num">Available</th>' : ''}<th>Status</th></tr></thead><tbody>${rows.join('')}</tbody></table></div>` : '<div class="empty">No attendance in this month.</div>';
}
const treat = k => pill(k==='Waived' ? 'Waived' : k==='Fine' ? 'Fine' : 'Hourly Deduction');
function shortTable(id, ym){
  if(!haveMonth(ym)) return loading;
  const a = assess(id, ym); if(!a.rows.length) return '<div class="empty"><b>No Working-Hour Shortfalls</b>No completed day of this month has a shortfall.</div>';
  return `<div class="tw plain"><table><thead><tr><th>Date</th><th class="num">Shortfall</th><th>Treatment</th><th class="num">Amount</th><th style="min-width:210px">Reason</th></tr></thead><tbody>` + a.rows.map(r => `<tr class="rk" data-act="day" data-arg="${J([id,r.d])}"><td class="nw">${fmtD(r.d)}</td><td class="num">${r.short} min</td><td>${treat(r.kind)}</td><td class="num">${r.kind==='Waived'?'—':r.amt!=null?inr(r.amt):r.hrs+' h'}</td><td>${esc(r.why)}</td></tr>`).join('') + '</tbody></table></div>' +
    '<div class="xs mut" style="margin-top:8px">Amounts are indicative. Nothing is deducted until payroll is approved.</div>' +
    (a.escalate ? `<div class="note err" style="margin-top:10px">${a.count} shortfall instances this month, above the threshold of ${RV('esc')}.</div>` : '');
}
A.day = ([id,d]) => {
  const r = attOf(id,d), e = E(id); if(!r) return;
  const Sx = shiftAt(r.sh, d), a = assess(id, d.slice(0,7)).rows.find(x => x.d===d), reg = D.regs.find(x => x.e===id && x.d===d), viol = [], cons = [];
  const rl = (n) => is('DHFS') ? lnk('Rule '+n,'cfg-rules',{open:n}) : 'Rule '+n;
  if(r.late) viol.push(`<b>Late Arrival.</b> Punch-in ${tm(r.in)} is ${r.late} minutes after the shift start ${tm(Sx.start)}, beyond the grace period. ${rl('R-ATT-001')}`);
  if(r.lc) cons.push(`<b>Late Arrival covered by a concession.</b> Punch-in ${tm(r.in)} is ${r.lc} minutes after the shift start ${tm(Sx.start)}, within the permitted duration. No fine, deduction or warning applies, and the punch is kept as recorded.`);
  if(r.ec) cons.push(`<b>Early Departure covered by a concession.</b> Punch-out ${tm(r.out)} is ${r.ec} minutes before the shift end ${tm(Sx.end)}, within the permitted duration. No fine, deduction or warning applies, and the punch is kept as recorded.`);
  if(r.early) viol.push(`<b>Early Departure.</b> Punch-out ${tm(r.out)} is before the shift end ${tm(Sx.end)}.`);
  if(a) viol.push(`<b>Working-Hours Shortfall.</b> ${esc(a.why)} ${a.amt?'Indicative amount: '+inr(a.amt)+'.':''} ${rl('R-PAY-001')}`);
  const adjn = [];
  if(r.ern) adjn.push(`<b>Additional hours earned: ${dur(r.ern)}.</b> Effective working hours ${dur(r.eff)} against ${RV('hoursPerDay')} hours required. They can be used on a later working day of the same week by arriving late or leaving early. Unused hours lapse at the end of the week.`);
  if(r.adj) adjn.push(`<b>Adjusted: ${dur(r.adj)} used from the weekly balance.</b> ${r.lad ? 'Late arrival of '+r.lad+' minutes' : ''}${r.lad && r.ead ? ' and ' : ''}${r.ead ? 'early departure of '+r.ead+' minutes' : ''}${r.lad || r.ead ? ' is covered' : 'The shortfall is partly covered'}. The punches are kept as recorded and no fine, deduction or warning applies for the covered time.${r.short ? ' The remaining '+r.short+' minutes follow the standard rules.' : ''}`);
  if(r.st.startsWith('Missing')) viol.push(`<b>${r.st}.</b> Treated as a half day until a regularization request is approved.`);
  ov('Attendance Details', kv([['Employee', esc(e.name)+' · '+e.id],['Date', fmtD(d)+' ('+dow(d)+')'],['Assigned Shift', esc(Sx.name)],['Expected In-Time', tm(Sx.start)],['Actual In-Time', tm(r.in)],['Expected Out-Time', tm(Sx.end)],['Actual Out-Time', tm(r.out)],
     ['Total Working Hours', r.work?dur(r.work):'—'],['Break Duration', Sx.brk?Sx.brk+' min':'Not deducted'],['Effective Working Hours', r.eff?dur(r.eff):'—'],['Late Arrival Duration', r.late?r.late+' min':r.lc?r.lc+' min (concession)':r.lad?r.lad+' min (weekly adjustment)':'—'],['Early Departure Duration', r.early?r.early+' min':r.ec?r.ec+' min (concession)':r.ead?r.ead+' min (weekly adjustment)':'—'],
     ['Attendance Status', pill(r.st)],['Regularization Status', reg?pill(reg.status):'—'],['Attendance Source', esc(r.src||'—')]]) +
    `<div class="sech">Raw Punches</div><div class="note">${r.orig ? 'Original device record: In '+tm(r.orig.in)+', Out '+tm(r.orig.out)+' ('+r.orig.st+'). Kept unchanged for audit. ' : ''}${r.raw.length ? r.raw.map(tm).join(' · ')+' from the biometric device. The device does not record punch direction, so the first punch of the day is the In-Time and the last is the Out-Time.' : r.st==='Awaiting Data' ? 'No punches have been read yet for this date. '+coverText()+'.' : 'No punches were received for this date.'}</div>` +
    (cons.length ? `<div class="sech">Attendance Concession</div>` + cons.map(v => `<div class="note">${v}</div>`).join('') : '') +
    (adjn.length ? `<div class="sech">Weekly Hours Adjustment</div>` + adjn.map(v => `<div class="note">${v}</div>`).join('') : '') +
    (viol.length ? `<div class="sech">Violations And Applicable Rules</div>` + viol.map(v => `<div class="note warn">${v}</div>`).join('') : ''),
    id===D.me && !['Weekly Off','Holiday','On Leave'].includes(r.st) ? btn('Request Regularization','regForm',d) : '');
};
V['att-daily'] = { t:'Daily Attendance', open:id => A.rostOpen(id), r(p){
  const tab = p.tab || 'day', tl = [['day','Daily'],['week','Weekly']].concat(Object.keys(rost().flex).some(inScope) || rost().weeks.length ? [['roster','Roster']] : []);
  if(tab==='roster') return tabs(tl, tab) + rosterTab(p);
  if(!D.hasPunches) return noPunches();
  const d = p.d || TODAY; if(!haveMonth(d.slice(0,7))) return loading;
  let recs = dayRecs(d); if(p.view && ATTV[p.view]) recs = recs.filter(ATTV[p.view][1]);
  const mv = n => J(Object.assign({}, p, { d:addD(d,n) })), reg = r => D.regs.find(x => x.e===r.e && x.d===r.d);
  const ctl = `<div class="tb"><button class="b sec s" data-go="att-daily" data-p="${mv(-1)}">Previous Day</button><input type="date" id="attDate" data-ch="attDate" value="${d}" max="${TODAY}" aria-label="Attendance date" style="width:160px"><button class="b sec s" ${d>=TODAY?'disabled':''} data-go="att-daily" data-p="${mv(1)}">Next Day</button>
    ${p.view?`<span class="chip">View: ${ATTV[p.view][0]}<button data-go="att-daily" data-p="${J({d})}" aria-label="Clear view">×</button></span>`:''}</div>`;
  const day = tbl('attd', [ {k:'e',t:'Employee ID',nw:1}, {k:'name',t:'Employee Name',f:r=>EN(r.e),v:r=>E(r.e).name}, {k:'dept',t:'Department',v:r=>E(r.e).dept,f:r=>esc(E(r.e).dept)},
     {k:'st',t:'Attendance Status',f:r=>pill(r.st),v:r=>r.st}, {k:'in',t:'Actual In-Time',f:r=>tm(r.in),v:r=>r.in??-1}, {k:'out',t:'Actual Out-Time',f:r=>tm(r.out),v:r=>r.out??-1},
     {k:'eff',t:'Effective Working Hours',f:r=>r.eff?dur(r.eff):'—',v:r=>r.eff,num:1}, {k:'late',t:'Late By (Minutes)',f:r=>r.late||'—',v:r=>r.late,num:1}, {k:'early',t:'Early By (Minutes)',f:r=>r.early||'—',v:r=>r.early,num:1}, {k:'short',t:'Shortfall (Minutes)',f:r=>r.short||'—',v:r=>r.short,num:1},
     {k:'ern',t:'Additional Hours Earned (Minutes)',f:r=>r.ern||'—',v:r=>r.ern||0,num:1}, {k:'adj',t:'Adjusted From Weekly Balance (Minutes)',f:r=>r.adj||'—',v:r=>r.adj||0,num:1},
     {k:'sh',t:'Shift',f:r=>esc(shiftAt(r.sh,d).name)}, {k:'ei',t:'Expected In-Time',f:r=>tm(shiftAt(r.sh,d).start)}, {k:'eo',t:'Expected Out-Time',f:r=>tm(shiftAt(r.sh,d).end)},
     {k:'reg',t:'Regularization Status',f:r=>reg(r)?pill(reg(r).status):'—',v:r=>(reg(r)||{}).status||''}, {k:'src',t:'Attendance Source'} ],
     recs, { filters:['dept','st'], preset:p.f, row:r=>({act:'day',arg:[r.e,r.d]}), empty:'No Attendance Records', emptySub:'No records match this date and view. Employees without a Biometric ID have no attendance.' });
  const ws = weekStart(d), wk = tbl('attw', [ {k:'name',t:'Employee Name',f:e=>EN(e.id),v:e=>e.name}, {k:'dept',t:'Department'} ].concat([0,1,2,3,4,5,6].map(i => ({ k:'d'+i, t:dow(addD(ws,i))+' '+pd(addD(ws,i)).getDate(), num:1, f:e=>{const r=attOf(e.id,addD(ws,i));return !r?'—':r.eff?dur(r.eff):`<span class="mut">${ST_CODE[r.st]||'—'}</span>`;}, v:e=>(attOf(e.id,addD(ws,i))||{}).eff||0 })))
     .concat([ {k:'tot',t:'Week Total',num:1,f:e=>`<b>${dur(weekHours(e.id,d))}</b>`,v:e=>weekHours(e.id,d)}, {k:'req',t:'Required',num:1,f:e=>reqWeek(e.id,d)+' h',v:e=>reqWeek(e.id,d)},
       {k:'ern',t:'Earned',num:1,f:e=>adjWeek(e.id,d).e ? dur(adjWeek(e.id,d).e) : '—',v:e=>adjWeek(e.id,d).e}, {k:'adj',t:'Adjusted',num:1,f:e=>adjWeek(e.id,d).u ? dur(adjWeek(e.id,d).u) : '—',v:e=>adjWeek(e.id,d).u},
       {k:'avl',t:'Available',num:1,f:e=>adjOn(e.id) ? dur(adjWeek(e.id,d).e - adjWeek(e.id,d).u) : '—',v:e=>adjWeek(e.id,d).e - adjWeek(e.id,d).u} ]), scope().filter(e => weekRecs(e.id,d).length), { filters:['dept'], row:e=>({go:'att-cal',p:{id:e.id}}) });
  return tabs(tl, tab) + ctl + (tab==='day' ? day : `<p class="desc">Week of ${fmtD(ws)}. Approved leave and holidays are credited at ${RV('hoursPerDay')} hours.</p>` + wk);
} };
A.attDate = v => { if(v && v <= TODAY) go('att-daily', Object.assign({}, S.p, { d:v })); };
V['att-monthly'] = { t:'Monthly Attendance', act:p => mSeg(p.m||thisMonth()), r(p){
  if(!D.hasPunches) return noPunches();
  const ym = p.m || thisMonth(); if(!haveMonth(ym)) return loading;
  const dim = new Date(+ym.slice(0,4), +ym.slice(5), 0).getDate(), days = [...Array(dim)].map((_,i) => ym+'-'+pad(i+1)), has = e => days.some(d => attOf(e.id,d));
  const rows = D.emp.filter(e => e.in && (!p.dept || e.dept===p.dept) && has(e)).map(e => { const rs = days.map(d => attOf(e.id,d)), hv = rs.filter(Boolean), n = f => hv.filter(f).length;
    return { id:e.id, name:e.name, dept:e.dept, rs, present:n(worked), absent:n(r=>r.st==='Absent'), late:n(r=>r.late>0), half:n(r=>r.st==='Half Day'), leave:n(r=>r.st==='On Leave'), hours:Math.round(hv.reduce((s,r)=>s+r.eff,0)/60) }; });
  const cols = [ {k:'name',t:'Employee',f:r=>EN(r.id),v:r=>r.name} ].concat(days.map((d,i) => ({ k:'x'+i, t:pd(d).getDate()+' '+dow(d)[0], f:r => r.rs[i] ? `<button class="mc s-${ST_CODE[r.rs[i].st]}" data-act="day" data-arg="${J([r.id,d])}" title="${fmtD(d)}: ${r.rs[i].st}">${ST_CODE[r.rs[i].st]}</button>` : '<span class="mut">·</span>' })),
     [['present','Present'],['absent','Absent'],['late','Late'],['half','Half Day'],['leave','Leave'],['hours','Hours']].map(c => ({ k:c[0], t:c[1], num:1 })));
  return (p.dept ? `<div class="tb"><span class="chip">Department: ${esc(p.dept)}<button data-go="att-monthly" data-p="${J({m:ym})}" aria-label="Clear filter">×</button></span></div>` : '') + `<div class="mgw">${tbl('attm', cols, rows, { cls:'sticky1', empty:'No Attendance In This Month' })}</div>` + legend();
} };
V['att-cal'] = { t:'Attendance Calendar', act:p => mSeg(p.m||thisMonth()), r(p){
  if(!D.hasPunches) return noPunches();
  const sc = scope(), id = p.id && inScope(p.id) ? p.id : sc[0].id, ym = p.m || thisMonth(); if(!haveMonth(ym)) return loading;
  const rs = Object.values(ATT).filter(r => r.e===id && r.d.startsWith(ym)), a = assess(id, ym), n = f => rs.filter(f).length, list = inScope(id) && !sc.some(e => e.id===id) ? sc.concat(E(id)) : sc;
  return `<div class="tb"><label class="sm mut" for="attEmp">Employee</label><select id="attEmp" data-ch="attEmp" style="width:260px">${list.map(e => opt(e.id, e.name+' · '+e.id, id)).join('')}</select></div>` +
   kpis([ {l:'Present Days',v:n(worked),c:'grn'}, {l:'Late Arrivals',v:n(r=>r.late>0),c:'amb'}, {l:'Early Departures',v:n(r=>r.early>0),c:'org'}, {l:'Absent Days',v:n(r=>r.st==='Absent'),c:'red'}, {l:'Leave Days',v:n(r=>r.st==='On Leave'),c:'blu'}, {l:'Shortfall Instances',v:a.count,c:a.escalate?'red':'gry',s:'Threshold: more than '+RV('esc')} ], 'six') +
   `<div class="g g21">${card(mLabel(ym), calView(id, ym))}<div class="stack">${card('Weekly Hours', weekTable(id, ym))}${card('Working-Hour Shortfalls', shortTable(id, ym))}</div></div>`;
} };
A.attEmp = id => go('att-cal', Object.assign({}, S.p, { id }));
const reqText = r => [r.req_in!=null?'In-Time '+tm(r.req_in):'', r.req_out!=null?'Out-Time '+tm(r.req_out):''].filter(Boolean).join(', ');
V['att-reg'] = { t:'Regularization', d:'Attendance correction requests. The original device record is always kept; an approved request recalculates the day.', act:() => btn('New Request','regForm',TODAY), open:id => A.regOpen(id), r(p){
  const rows = D.regs, n = s => rows.filter(r => r.status===s).length, K = (s,c) => ({ l:s, v:n(s), c, go:'att-reg', p:{f:{status:s}} });
  return kpis([ K('Pending','amb'), K('Approved','grn'), K('Rejected','red') ]) + tbl('regs', regCols(), rows, { filters:['kind','status'], preset:p.f, row:r=>({act:'regOpen',arg:r.id}), empty:'No Regularization Requests' });
} };
const regCols = () => [ {k:'id',t:'Request ID',nw:1}, {k:'name',t:'Employee Name',f:r=>EN(r.e),v:r=>E(r.e).name}, {k:'d',t:'Attendance Date',f:r=>fmtD(r.d),v:r=>r.d,nw:1}, {k:'kind',t:'Correction Type'}, {k:'req',t:'Requested Correction',f:reqText}, {k:'reason',t:'Reason'},
  {k:'appr',t:'Approver',f:r=>esc(E(r.approver).name),v:r=>E(r.approver).name}, {k:'on',t:'Raised On',f:r=>fmtD(r.on),v:r=>r.on,nw:1}, {k:'status',t:'Status',f:r=>pill(r.status),v:r=>r.status} ];
const decided = r => r.decided_by ? [['Decided By', esc(E(r.decided_by).name)],['Decided On', fmtT(r.decided_at)],['Comment', esc(r.decision_note||'—')]] : [];
Object.assign(A, {
  regOpen(id){ const r = D.regs.find(x => x.id===id); if(!r){ toast('This request is not available to you.', 'er'); return; }
    const a = attOf(r.e, r.d), o = a ? (a.orig || a) : null, cnt = D.regs.filter(x => x.e===r.e && x.d.slice(0,7)===r.d.slice(0,7) && x.status!=='Rejected').length;
    ov('Regularization Request '+r.id, `<div class="pname">${esc(E(r.e).name)}</div>` + steps(['Request Submitted','Approver Decision','Attendance Recalculated'], statusOf(r)) +
      kv([['Attendance Date', fmtD(r.d)],['Correction Type', r.kind],['Requested Correction', reqText(r)],['Reason', esc(r.reason)],['Approver', esc(E(r.approver).name)],['Raised On', fmtD(r.on)],['Status', pill(r.status)]].concat(decided(r))) +
      (o ? `<div class="sech">Original Record</div><div class="note">In-Time ${tm(o.in)} · Out-Time ${tm(o.out)} · ${o.st||'—'}. This record stays available for audit after approval.</div>` : '') +
      `<div class="note">Requests for this month: ${cnt} of ${RV('regMax')} · submitted ${Math.max(0,Math.round((pd(r.on)-pd(r.d))/864e5))} day(s) after the attendance date. The limits stay information only until their rules are approved.</div>`,
      r.can ? btn('Reject','regDecide',[id,0],'dng') + btn('Approve','regDecide',[id,1],'ok') : '', 'drawer'); },
  regDecide([id,ok]){ const r = D.regs.find(x => x.id===id), done = reason => send('reg.decide', { id, ok:!!ok, reason });
    ok ? ask('Approve Regularization', 'The attendance for '+fmtD(r.d)+' is recalculated with the requested correction.', 'Approve Request', done, {cls:'ok'}) : ask('Reject Regularization', 'The attendance record stays as captured by the device.', 'Reject Request', done, {reason:1, cls:'dng'}); },
  regForm(d){ const a = attOf(D.me, d) || {}; ov('Request Attendance Regularization', `<div class="fg">${field('f_d','Attendance Date', `<input type="date" id="f_d" value="${d}" max="${TODAY}">`, {req:1})}
     ${field('f_kind','Correction Type', sel('f_kind',['Missing Punch-In','Missing Punch-Out','Incorrect Punch-In','Incorrect Punch-Out','Incorrect Attendance Status','Other Approved Reason'], a.st), {req:1})}
     ${field('f_req_in','Requested In-Time','<input type="time" id="f_req_in">')}${field('f_req_out','Requested Out-Time','<input type="time" id="f_req_out">')}
     ${field('f_reason','Reason','<textarea id="f_reason"></textarea>', {req:1, full:1, hint:'At least 10 characters.'})}</div>`,
     btn('Submit Request','regSave'), 'modal', esc(me().name)+(me().mgr?' · approver: '+esc(E(me().mgr).name):'')); },
  regSave(){ send('reg.create', form()); }
});

/* ================= Leave ================= */
const lvRows = () => D.leaves;
Object.assign(A, {
  lvOpenForm(){ ov('Set Opening Leave Balance', `<div class="note">The Earned Leave balance at the start of a month, before that month's credit. Monthly credits after it are added as usual; leave taken is deducted.</div><div class="fg">${field('f_emp','Employee',sel('f_emp',scope().filter(e => e.status!=='Relieved').map(e => e.name+' · '+e.id)))}${inpt('opening','Opening Leave Balance (days)','',{type:'number',req:1,a:'min="0" step="0.5"'})}${inpt('opening_on','Balance At The Start Of','',{type:'month',req:1})}</div>`, btn('Save Opening Balance','lvOpenSave')); },
  lvOpenSave(){ const f = form(); send('leave.opening', { id:(f.emp||'').split(' · ').pop(), opening:f.opening, opening_on:(f.opening_on||'')+(f.opening_on&&f.opening_on.length===7?'-01':'') }); },
  async ledger(id){ try { const rows = await api('ledger?id='+encodeURIComponent(id));
    ov('Leave Transaction History', `<div class="pname">${esc(E(id).name)}</div>` + (rows.length ? `<div class="tw plain"><table><thead><tr><th>Date</th><th>Transaction</th><th class="num">Credit</th><th class="num">Debit</th><th class="num">Balance</th></tr></thead><tbody>` +
     rows.map(r => `<tr><td class="nw">${fmtD(r[0])}</td><td>${esc(r[1])}</td><td class="num">${r[2]||'—'}</td><td class="num">${r[3]||'—'}</td><td class="num"><b>${r[4]}</b></td></tr>`).join('') + '</tbody></table></div><div class="note">Balances are built from this ledger, so every credit and deduction can be traced.</div>' : '<div class="empty"><b>No Transactions Yet</b></div>')); } catch(e){ toast(e.message, 'er'); } },
  coDecide([id,ok]){ const r = (D.co||[]).find(x => x.id===id), done = reason => send('co.decide', { id, ok:!!ok, reason });
    ok ? ask('Approve Compensatory Off', `${esc(E(r.e).name)} worked on ${esc(r.hname||'a holiday')} (${fmtD(r.d)}). ${r.days} day(s) are credited to their Compensatory Off balance.`, 'Approve Claim', done, {cls:'ok'}) : ask('Reject Compensatory Off', 'The claim is closed and nothing is credited.', 'Reject Claim', done, {reason:1, cls:'dng'}); },
  lvOpen(id){ if(String(id).startsWith('CO-')){ const r = (D.co||[]).find(x => x.id===id); if(r) ov('Compensatory Off Claim '+r.id, `<div class="pname">${esc(E(r.e).name)}</div>` + kv([['Holiday', esc(r.hname||'Holiday')],['Date', fmtD(r.d)],['Worked', r.in_m==null?'—':tm(r.in_m)+' – '+tm(r.out_m)+(r.work?' · '+dur(r.work):'')],['Days To Credit', r.days],['Approver', esc(E(r.approver).name)],['Status', coPill(r)]]) + (r.flag ? `<div class="note warn">${esc(r.flag)}</div>` : ''), r.can ? btn('Reject','coDecide',[id,0],'dng') + btn('Approve','coDecide',[id,1],'ok') : ''); return; }
    const l = D.leaves.find(x => x.id===id); if(!l){ toast('This application is not available to you.', 'er'); return; }
    const e = E(l.e), clash = D.leaves.filter(x => x.id!==id && /Pending|Approved|Requested/.test(x.status) && E(x.e).dept===e.dept && x.e!==l.e && x.d1<=l.d2 && x.d2>=l.d1), ask2 = l.status==='Cancellation Requested';
    ov('Leave Application '+l.id, `<div class="pname">${esc(e.name)}</div>` + steps(['Applied','Approver Decision','Balance And Attendance Updated'], statusOf(l)) +
      kv([['Leave Type', esc(ltName(l.type))],['From Date', fmtD(l.d1)],['To Date', fmtD(l.d2)],['Full Day / Half Day', l.half?'Half Day':'Full Day'],['Number of Leave Days', l.days],D.bal[l.e]?['Available Leave Balance', bal(l.e).avail+' days']:null,['Reason', esc(l.reason)],['Approver', esc(E(l.approver).name)],['Applied On', fmtD(l.on)],['Approval Status', pill(l.status)]].concat(decided(l))) +
      (ask2 ? `<div class="note warn"><b>Cancellation requested.</b> ${esc(l.decision_note)}</div>` : '') +
      (l.can ? `<div class="sech">Team Availability For These Dates</div>` + (clash.length ? clash.map(x => `<div class="note warn">${esc(E(x.e).name)} has ${x.status==='Pending'?'requested':'approved'} leave from ${fmtD(x.d1)} to ${fmtD(x.d2)}.</div>`).join('') : `<div class="note good">No one else in ${esc(e.dept)} is on leave during this period.</div>`) : ''),
      l.can ? btn(ask2?'Keep The Leave':'Reject','lvDecide',[id,0],'dng') + btn(ask2?'Confirm Cancellation':'Approve','lvDecide',[id,1],'ok') : l.e!==D.me ? '' : l.status==='Pending' ? btn('Withdraw Application','lvCancel',id,'sec') : l.status==='Approved' && l.d1 > TODAY ? btn('Request Cancellation','lvCancel',id,'sec') : '', 'drawer'); },
  lvDecide([id,ok]){ const l = D.leaves.find(x => x.id===id), c = l.status==='Cancellation Requested', done = reason => send('leave.decide', { id, ok:!!ok, reason }), what = `${l.days} day(s) of ${esc(ltName(l.type))} for ${esc(E(l.e).name)}.`;
    ok ? ask(c?'Confirm Cancellation':'Approve Leave', what+(c?' The balance and the attendance are restored.':''), c?'Confirm Cancellation':'Approve Leave', done, {cls:'ok'}) : ask(c?'Keep The Leave':'Reject Leave', 'The leave balance is not changed.', c?'Keep The Leave':'Reject Leave', done, {reason:1, cls:'dng', cancel:'Go Back'}); },
  lvCancel(id){ const l = D.leaves.find(x => x.id===id);
    l.status==='Pending' ? ask('Withdraw Application', 'The application is closed. You can apply again.', 'Withdraw Application', () => send('leave.cancel', { id })) :
    ask('Request Leave Cancellation', 'Approved leave is cancelled only after the approver confirms. The balance is restored on confirmation.', 'Send Cancellation Request', reason => send('leave.cancel', { id, reason }), {reason:1}); },
  leaveForm(){ const b = bal(D.me), d = addD(TODAY,1);
    ov('Apply For Leave', `<div class="note">Available Earned Leave balance: <b>${b.avail} days</b>${b.pending?' · '+b.pending+' day(s) already awaiting approval':''}</div><div class="fg">
     ${field('f_type','Leave Type', `<select id="f_type">${D.leaveTypes.filter(t => t.status==='Active').map(t => opt(t.code, t.name)).join('')}</select>`, {req:1})}<div class="f"><label>Half Day</label><label class="chk"><input type="checkbox" id="f_half"> Half day (one date only)</label></div>
     ${field('f_d1','From Date', `<input type="date" id="f_d1" value="${d}">`, {req:1})}${field('f_d2','To Date', `<input type="date" id="f_d2" value="${d}">`, {req:1})}
     ${field('f_reason','Reason','<textarea id="f_reason"></textarea>', {req:1, full:1})}</div>`, btn('Submit Application','leaveSave'), 'modal', esc(me().name)+(me().mgr?' · approver: '+esc(E(me().mgr).name):'')); },
  leaveSave(){ send('leave.apply', form()); },
  holForm([y,id]){ const h = id ? D.cals.find(c => c.year===y).rows.find(r => r.id===id) : { name:'', d:'', type:'Festival', mand:'Mandatory' };
    ov(id?'Edit Holiday':'Add Holiday', `<div class="fg">${field('f_name','Holiday Name',`<input id="f_name" value="${esc(h.name)}">`,{req:1})}${field('f_d','Holiday Date',`<input type="date" id="f_d" value="${h.d}" min="${y}-01-01" max="${y}-12-31">`,{hint:'Every date is needed before the calendar can be submitted.'})}
      ${field('f_type','Holiday Type',sel('f_type',['Festival','National','National / State','Company'],h.type))}${field('f_mand','Mandatory / Optional',sel('f_mand',['Mandatory','Optional'],h.mand))}</div>`, (id?btn('Remove Holiday','holRemove',[y,id],'dng'):'')+btn('Save Holiday','holSave',[y,id])); },
  holSave([year,id]){ send('hol.save', Object.assign(form(), { year, id })); },
  holRemove([year,id]){ ask('Remove Holiday', 'The holiday is removed from the draft calendar.', 'Remove Holiday', () => send('hol.remove', { year, id }), {cls:'dng'}); },
  holStep([year,step]){ const t = { submit:['Submit Calendar For Review','The Director is asked to review the calendar.','Submit For Review'], approve:['Approve Holiday Calendar','HR can publish the calendar after your approval.','Approve Calendar'],
      publish:['Publish Holiday Calendar','The calendar becomes visible to all employees and is used by Attendance and Leave. A published calendar cannot be edited.','Publish Calendar'], return:['Return To Draft','HR can edit the calendar again.','Return To Draft'] }[step];
    ask(t[0]+' '+year, t[1], t[2], () => send('hol.step', { year, step }), {cls:step==='return'?'dng':'ok'}); }
});
const lvCols = () => [ {k:'id',t:'Application ID',nw:1}, {k:'name',t:'Employee Name',f:l=>EN(l.e),v:l=>E(l.e).name}, {k:'type',t:'Leave Type',f:l=>esc(ltName(l.type)),v:l=>ltName(l.type)}, {k:'d1',t:'From Date',f:l=>fmtD(l.d1),v:l=>l.d1,nw:1}, {k:'d2',t:'To Date',f:l=>fmtD(l.d2),v:l=>l.d2,nw:1},
  {k:'days',t:'Leave Days',num:1}, {k:'reason',t:'Reason'}, {k:'appr',t:'Approver',f:l=>esc(E(l.approver).name),v:l=>E(l.approver).name}, {k:'on',t:'Applied On',f:l=>fmtD(l.on),v:l=>l.on,nw:1}, {k:'status',t:'Approval Status',f:l=>pill(l.status),v:l=>l.status} ];
/* Compensatory Off (24-Dec-2026): earned by working on a designated holiday, approved by the Reporting Manager */
const coPill = r => pill(r.status, r.status==='Credited' ? 'grn' : r.status==='Withdrawn' ? 'gry' : null);
const coCols = () => [ {k:'name',t:'Employee',f:r=>EN(r.e),v:r=>E(r.e).name}, {k:'hname',t:'Holiday',f:r=>esc(r.hname||'Holiday')+(r.flag?`<div class="xs" style="color:var(--kf-b45309,#b45309)">${esc(r.flag)}</div>`:''),v:r=>r.hname},
  {k:'d',t:'Date',f:r=>fmtD(r.d),v:r=>r.d,nw:1}, {k:'worked',t:'Worked',f:r=>r.in_m==null?'—':tm(r.in_m)+' – '+tm(r.out_m)+(r.work?' · '+dur(r.work):''),v:r=>r.in_m||0,nw:1},
  {k:'days',t:'Days',f:r=>r.days,v:r=>r.days,num:1}, {k:'status',t:'Status',f:coPill,v:r=>r.status},
  {k:'a',t:'',f:r=>r.can ? `<span class="nw">${btn('Reject','coDecide',[r.id,0],'s dng')} ${btn('Approve','coDecide',[r.id,1],'s ok')}</span>` : '',v:()=>''} ];
const coMine = () => { const b = (D.coBal||{})[D.me] || {earned:0,used:0,pending:0,expired:0,avail:0}, mine = (D.co||[]).filter(r => r.e===D.me);
  return kpis([ {l:'Compensatory Off Earned',v:b.earned,c:'grn'}, {l:'Used',v:b.used,c:'org'}, {l:'Waiting For Approval',v:b.pending,c:'amb'}, {l:'Available',v:b.avail,c:'blu'} ].concat(b.expired ? [{l:'Expired',v:b.expired,c:'red'}] : []), 'six') +
    (mine.length ? tbl('myco', coCols().filter(c => c.k!=='name' && c.k!=='a'), mine, { search:false }) : `<div class="xs mut" style="margin-top:8px">Work at least ${RV('compOffMin')} minutes on a designated holiday to earn ${RV('compOffDays')} days of Compensatory Off. Use it from Apply For Leave.</div>`); };
const coList = () => { const rows = (D.co||[]).filter(r => r.e!==D.me || r.can).sort((a,b) => (a.status==='Pending'?0:1)-(b.status==='Pending'?0:1) || (a.d<b.d?1:-1));
  return rows.length ? card('Compensatory Off Claims <small>Created automatically from holiday attendance</small>', tbl('colist', coCols(), rows, { search:false, empty:'No Claims' })) + '<div style="height:14px"></div>' : ''; };
V['lv-apps'] = { t:'Leave Applications', act:() => btn('Apply For Leave','leaveForm'), open:id => A.lvOpen(id), r(p){
  const rows = lvRows(), live = rows.filter(l => /Pending|Approved|Requested/.test(l.status)), n = s => rows.filter(l => l.status===s).length, tab = p.tab || 'list';
  const days = [...Array(14)].map((_,i) => addD(TODAY, i-1)), who = scope().filter(e => live.some(l => l.e===e.id && l.d2 >= days[0] && l.d1 <= days[13]));
  const off = (e,d) => offOn(e.id, d);
  const cal = () => `<div class="tw sticky1"><table class="mg"><thead><tr><th>Employee</th>${days.map(d => `<th>${pd(d).getDate()} ${MON[pd(d).getMonth()]}<br>${dow(d)}</th>`).join('')}</tr></thead><tbody>` + (who.length ? who.map(e => `<tr><td>${EN(e.id)}<div class="xs mut">${esc(e.dept)}</div></td>` + days.map(d => { const l = live.find(x => x.e===e.id && x.d1<=d && x.d2>=d);
      return off(e,d) ? '<td><span class="mc s-WO">WO</span></td>' : D.hol[d] ? '<td><span class="mc s-H">H</span></td>' : l ? `<td><button class="mc ${l.status==='Pending'?'s-L':'s-LV'}" data-act="lvOpen" data-arg="${J(l.id)}" title="${esc(ltName(l.type))} · ${l.status}">${l.status==='Pending'?'?':'LV'}</button></td>` : '<td class="mut">·</td>'; }).join('') + '</tr>').join('') : `<tr><td colspan="15"><div class="empty"><b>No Leave In The Next Two Weeks</b></div></td></tr>`) +
    `</tbody></table></div><div class="lg"><span><i class="s-LV"></i>Approved Leave</span><span><i class="s-L"></i>Awaiting Approval</span><span><i class="s-WO"></i>Weekly Off</span><span><i class="s-H"></i>Holiday</span></div>`;
  return kpis([ {l:'Pending Leave Applications',v:n('Pending'),c:'amb',go:'lv-apps',p:{f:{status:'Pending'}}}, {l:'Approved Leaves',v:n('Approved'),c:'grn',go:'lv-apps',p:{f:{status:'Approved'}}}, {l:'Rejected Leaves',v:n('Rejected'),c:'red',go:'lv-apps',p:{f:{status:'Rejected'}}},
     {l:'Leave Without Pay',v:scope().reduce((s,e)=>s+bal(e.id).lwp,0),s:'Days this year',c:'pur',go:'lv-apps',p:{f:{type:'Leave Without Pay'}}}, {l:'Upcoming Leaves',v:rows.filter(l=>l.status==='Approved'&&l.d1>TODAY).length,c:'blu',go:'lv-apps',p:{tab:'cal'}} ]) +
    tabs([['list','Applications'],['cal','Team Leave Calendar']], tab) + (tab==='cal' ? cal() : coList() + tbl('lv', lvCols(), rows, { filters:['type','status'], preset:p.f, row:l=>({act:'lvOpen',arg:l.id}), empty:'No Leave Applications Yet' }));
} };
V['lv-bal'] = { t:'Leave Balances', d:'Earned Leave is credited automatically on the 1st of every month. Select a row to see every credit and deduction.', act:() => can('empEdit') ? btn('Set Opening Balance','lvOpenForm') : '', r:p =>
  tbl('lvb', [ {k:'id',t:'Employee ID',nw:1}, {k:'name',t:'Employee Name',f:e=>EN(e.id),v:e=>e.name}, {k:'dept',t:'Department'} ].concat([['open','Opening Leave Balance'],['credited','Earned Leave Credited'],['availed','Leaves Availed'],['avail','Available Leave Balance'],['pending','Pending Approval'],['lwp','Leave Without Pay']].map(c => ({ k:c[0], t:c[1], num:1, v:e=>bal(e.id)[c[0]], f:e=>c[0]==='avail'?`<a class="lk">${bal(e.id).avail}</a>`:bal(e.id)[c[0]] }))),
    scope(), { filters:['dept'], preset:p.f, row:e=>({act:'ledger',arg:e.id}) }) };
V['lv-hist'] = { t:'Leave History', r:() => tbl('lvh', lvCols(), lvRows().filter(l => l.status!=='Pending').sort((a,b)=>a.d1<b.d1?1:-1), { filters:['type','status'], row:l=>({act:'lvOpen',arg:l.id}), empty:'No Leave History Yet' }) };
V['lv-hol'] = { t:'Annual Holiday Calendar', r(p){
  if(!D.cals.length) return '<div class="card empty"><b>No Published Holiday Calendar</b>The calendar appears here when HR publishes it.</div>';
  const y = +(p.y || TODAY.slice(0,4)), c = D.cals.find(k => k.year===y) || D.cals[D.cals.length-1], edit = can('holEdit') && c.stage===0, stat = ['Draft','In Review','Approved','Published'][c.stage];
  const seg = D.cals.length > 1 ? `<div class="tb"><span class="seg">${D.cals.map(k => `<button class="${k===c?'on':''}" data-go="lv-hol" data-p="${J({y:String(k.year)})}">${k.year}</button>`).join('')}</span></div>` : '';
  const sb = (t,s,cls='ok') => btn(t,'holStep',[c.year,s],'s '+cls);
  return seg + card(`Holiday Calendar ${c.year} <small>${stat}</small>`, (c.stage<3 ? steps(['Draft','Review','Approved','Published'], c.stage) : '') +
    `<div class="tw plain"><table><thead><tr><th>Holiday Name</th><th>Holiday Date</th><th>Day</th><th>Holiday Type</th><th>Mandatory / Optional</th><th>Check</th>${edit?'<th></th>':''}</tr></thead><tbody>` +
    c.rows.map(r => `<tr><td>${esc(r.name)}</td><td class="nw">${fmtD(r.d)}</td><td>${r.d?dow(r.d):'—'}</td><td>${esc(r.type)}</td><td>${r.mand}</td><td>${!r.d ? pill('Date Not Set','red') : pd(r.d).getDay()===0 ? pill('Falls On Sunday','amb') : pill('Working Day','grn')}</td>${edit?`<td>${btn('Edit','holForm',[c.year,r.id],'s sec')}</td>`:''}</tr>`).join('') + '</tbody></table></div>' +
    (c.stage<3 ? `<div class="note warn" style="margin-top:10px">A calendar affects attendance and leave only after it is published. Check festival dates against the Maharashtra Government notification before you submit them.</div>` : '') +
    (!can('holEdit') && (c.stage===0 || c.stage===2) ? `<div class="note" style="margin-top:10px">${c.stage===0 ? 'The HR Head edits this calendar and submits it for review' : 'The HR Head publishes this calendar'}${can('holApprove') ? '; you approve it in between' : ''}. Give the HR Head a login in Admin › Users if they have none yet.</div>` : ''),
    (edit ? btn('Add Holiday','holForm',[c.year,0],'s sec') + btn('Submit For Review','holStep',[c.year,'submit'],'s') : '') + (can('holApprove') && c.stage===1 ? sb('Return To Draft','return','sec') + sb('Approve Calendar','approve') : '') + (can('holEdit') && c.stage===2 ? sb('Publish Calendar','publish') : ''));
} };

/* ================= My Workspace ================= */
V['ws-home'] = { t:'My Dashboard', r(){
  const e = me(), m = thisMonth(), a = assess(e.id, m), wk = weekHours(e.id, TODAY), b = bal(e.id), td = attOf(e.id, TODAY) || {}, mine = r => r.e===e.id && /Pending|Requested/.test(r.status), nh = Object.keys(D.hol).sort().find(d => d > TODAY), hr = +new Date().getHours();
  return `<div class="card" style="margin-bottom:14px;display:flex;gap:14px;align-items:center;flex-wrap:wrap"><span class="av lg">${ini(e.name)}</span><div><div class="pname">Good ${hr<12?'morning':hr<17?'afternoon':'evening'}, ${esc(e.name.split(' ')[0])}</div><div class="sm mut">${esc(e.desig)} · ${esc(e.dept)} · ${e.id}</div></div>
     <div class="ha">${btn('Apply For Leave','leaveForm')}${btn('Request Regularization','regForm',TODAY,'sec')}</div></div>` +
   kpis([ {l:'Hours This Week',v:dur(wk),s:'Of '+reqWeek(e.id,TODAY)+' hours required',c:wk>=reqWeek(e.id,TODAY)*60?'grn':'amb',go:'ws-att'}, {l:'Working-Hour Shortfalls',v:a.count,s:mLabel(m)+' · threshold: more than '+RV('esc'),c:a.escalate?'red':a.count?'amb':'grn',go:'ws-att'}].concat(dedTile(m)).concat([
     {l:'Available Leave Balance',v:b.avail,s:'Earned Leave days',c:'blu',go:'ws-leave'}, {l:'Open Requests',v:D.leaves.filter(mine).length+D.regs.filter(mine).length,c:'pur',go:'ws-req'}, {l:'My Pending Tasks',v:taskList().filter(t=>!t.done).length,c:'navy',go:'tasks'}, {l:'Next Holiday',v:nh?pd(nh).getDate()+' '+MON[pd(nh).getMonth()]:'—',s:nh?esc(D.hol[nh]):'',c:'teal',go:'lv-hol'} ]).concat(adjTile(e.id)), 'six') +
   `<div class="g g21">${card('Working-Hour Notices <small>'+mLabel(m)+'</small>', shortTable(e.id, m), lnk('My Attendance','ws-att'))}
    <div class="stack">${card('Today <small>'+fmtD(TODAY)+'</small>', kv([['In-Time', tm(td.in)],['Out-Time', tm(td.out)],['Effective Hours', td.eff?dur(td.eff):'—'],['Status', pill(td.st||'—')]]) + `<div class="xs mut" style="margin-top:8px">${coverText()}.</div>`)}
    ${card('Company Policies', `<div class="it"><div><div class="tt">Attendance and Working Hours Policy</div></div><div class="rr">${D.ack ? pill('Acknowledged','grn') : btn('Read And Acknowledge','policy',null,'s')}</div></div><div class="it"><div><div class="tt">Internal Communication Policy</div></div><div class="rr">${D.ackComm ? pill('Acknowledged','grn') : btn('Read And Acknowledge','policyComm',null,'s')}</div></div>`, lnk('See All','ws-pol'))}
    ${card('My Latest Documents', D.docs.filter(d => d.e===e.id).sort((p,q) => (q.pub_on||q.iss||q.on).localeCompare(p.pub_on||p.iss||p.on)).slice(0,3).map(d => `<div class="it"><div><div class="tt"><a class="lk" data-act="docView" data-arg="${J(d.id)}">${esc(d.name)}</a></div><div class="ss">${d.src==='imported' ? 'Issued '+fmtD(d.iss||d.on) : fmtD(d.pub_on||d.on)}</div></div></div>`).join('') || '<div class="empty">No documents yet.</div>', lnk('See All','ws-docs'))}</div></div>`;
} };
V['ws-att'] = { t:'My Attendance', act:p => mSeg(p.m||thisMonth()), r(p){ const id = D.me, ym = p.m || thisMonth();
  if(!me().bio) return mySchedule(id) + '<div class="card empty"><b>No Biometric ID On Your Record</b>Ask HR to link your attendance device number.</div>'; if(!D.hasPunches) return mySchedule(id) + noPunches();
  if(!DED[ym] && haveMonth(ym)) return mySchedule(id) + `<div class="g g21">${card('My Attendance Calendar <small>'+mLabel(ym)+'</small>', calView(id, ym))}<div class="stack">${card('Weekly Hours', weekTable(id, ym))}${card('Working-Hour Shortfalls', shortTable(id, ym))}</div></div>`;
  if(p.ded) setTimeout(() => { const t = document.getElementById('dedt'); if(t) t.scrollIntoView({ block:'start' }); });
  return mySchedule(id) + dedCards(id, ym) + dedNote(ym) + `<div id="dedt">${card('Deductions <small>'+mLabel(ym)+(DEDF ? ' · '+DEDN[DEDF] : '')+'</small>', dedTable(id, ym), DEDF ? btn('Show All','dedF','','s sec') : '')}</div>${gap}<div class="g g21">${card('My Attendance Calendar <small>'+mLabel(ym)+'</small>', calView(id, ym))}<div class="stack" id="wkh">${card('Weekly Hours', weekTable(id, ym))}</div></div>`; } };
/* ---------- 29-Dec-2026: an employee's own deductions, from the first day of the month ----------
   The figures come from the server (payroll.own_month): the payroll calculation for this one person, or the locked
   payroll line of a past month. This file only shows them. Nothing here is calculated a second way except the hours
   on the first two cards, which add up the day records already on the page. */
const inr2 = n => '₹'+Number(n).toLocaleString('en-IN', { minimumFractionDigits:2, maximumFractionDigits:2 });   // a rate is shown to the paisa; amounts are rounded as on the slip
const dedStatus = (d, r) => d.final ? pill('Final','grn') : r && r.pend ? pill('Pending Approval','blu') : pill('Estimated','amb');
const dedTile = m => { const d = DED[m]; if(!d) return [];
  return [{ l:d.final ? 'Deduction (Final)' : 'Estimated Deduction', v:d.paid ? inr(d.total) : '—', s:mLabel(m)+' · '+(!d.paid ? 'no salary on record' : d.final ? 'as on the salary slip' : (d.unpaid ? d.unpaid+' unpaid day'+(d.unpaid===1?'':'s')+' · ' : '')+'provisional'), c:!d.paid ? 'gry' : d.total ? 'red' : 'grn', go:'ws-att', p:{ ded:1 } }]; };
let DEDF = '';
const DEDN = { unpaid:'unpaid days', short:'working-hour shortfalls', fine:'fines' };
const dedPick = r => !DEDF || (DEDF==='unpaid' ? r.days != null : DEDF==='fine' ? r.cat==='Shortfall Fine' : r.short != null);
A.dedF = k => { if(k !== 'hrs') DEDF = DEDF===k ? '' : k; render(); const t = document.getElementById(k==='hrs' ? 'wkh' : 'dedt'); if(t) t.scrollIntoView({ block:'nearest' }); };
function dedCards(id, ym){ const d = DED[ym]; if(!haveMonth(ym) || !d) return '';
  const days = Object.values(ATT).filter(r => r.e===id && r.d.startsWith(ym) && r.d < TODAY && !OFFDAY.includes(r.st)), req = days.length * d.hpd * 60, act = days.reduce((s,r) => s + (r.credit||0), 0);
  const net = d.lines.filter(r => r.short != null && r.cat!=='Waived').reduce((s,r) => s + r.short, 0), K = (l,v,s,c,k) => ({ l, v, s, c, on:DEDF===k, act:'dedF', arg:k });
  return kpis([ K('Required Working Hours', dur(req), 'Completed working days', 'navy', 'hrs'), K('Actual Working Hours', dur(act), 'Hours credited', act >= req ? 'grn' : 'amb', 'hrs'),
    K('Net Shortfall Hours', d.ok ? dur(net) : d.hrs+' h', d.hrs+' h deducted · after tolerance and adjustments', net ? 'org' : 'grn', 'short'), K('Unpaid Days', d.unpaid, 'Absence, half day, unpaid leave', d.unpaid ? 'red' : 'grn', 'unpaid'),
    K('Fines', d.paid ? inr(d.fine) : d.nfine, d.nfine+' shortfall fine'+(d.nfine===1?'':'s'), d.nfine ? 'org' : 'grn', 'fine'),
    { l:d.final ? 'Deduction (Final)' : 'Estimated Deduction', v:d.paid ? inr(d.total) : '—', s:d.final ? 'As on the salary slip' : d.lines.some(r => r.pend) ? 'Includes a line pending approval' : 'Provisional', c:!d.paid ? 'gry' : d.total ? 'red' : 'grn', go:'ws-pay', p:{ m:ym } } ], 'six'); }
const dedNote = ym => { const d = DED[ym]; if(!haveMonth(ym) || !d) return '';
  return d.final ? `<div class="note good" style="margin-bottom:14px"><b>Final.</b> The payroll of ${mLabel(ym)} is locked. These are the figures on your salary slip.</div>`
    : `<div class="note warn" style="margin-bottom:14px"><b>Provisional.</b> Calculated from the attendance and leave records read so far. Nothing is deducted until payroll is finalized, and an approved regularization or leave changes it at once.${d.paid ? '' : ' No salary is recorded for you yet, so days and hours are shown without amounts.'}</div>`; };
function dedTable(id, ym){ const d = DED[ym]; if(!haveMonth(ym)) return loading; if(!d) return '';
  if(!d.ok) return `<div class="empty"><b>Totals Only</b>The dates of this month no longer match the locked payroll, so the lines are not listed. The totals are on Salary &amp; Payslips.</div>`;
  const rows = d.lines.filter(dedPick), mine = ym===thisMonth() || !d.final, cur = r => r.amt == null ? '—' : r.amt ? inr(r.amt) : '—';
  if(!d.lines.length) return '<div class="empty"><b>No Deductions</b>No completed day of this month has a shortfall or an unpaid day.</div>';
  const calc = r => r.days != null ? r.days+' day'+(r.days===1?'':'s')+(d.paid ? ' × '+inr2(d.day)+' a day' : '') : r.cat==='Hourly Deduction' ? r.hrs+' h'+(d.paid ? ' × '+inr2(d.rate)+' an hour' : '') : r.cat==='Shortfall Fine' ? 'Fixed fine' : 'No deduction';
  const why = r => d.final && /^Missing/.test(r.cat) ? 'Counted as a half day.' : r.why, fix = r => d.final || r.pend || !mine || !r.d ? '' : /^Missing/.test(r.cat) ? btn('Request Regularization','regForm',r.d,'s sec') : r.cat==='Absent' ? btn('Apply For Leave','leaveForm',null,'s sec') : '';
  return `<div class="tw plain"><table><thead><tr><th>Date</th><th>Category</th><th style="min-width:220px">Reason</th><th>Calculation</th><th class="num">Amount</th><th>Status</th><th></th></tr></thead><tbody>` +
    (rows.map(r => `<tr ${r.d ? `class="rk" data-act="day" data-arg="${J([id,r.d])}"` : ''}><td class="nw">${r.d ? fmtD(r.d) : '—'}</td><td class="nw"><b>${esc(r.cat)}</b></td><td>${esc(why(r))}${r.pend && !d.final ? ' <span class="mut">A request for this date is waiting for approval; if it is approved this line changes.</span>' : ''}</td><td class="nw">${calc(r)}</td><td class="num">${cur(r)}</td><td>${dedStatus(d, r)}</td><td>${fix(r)}</td></tr>`).join('') || `<tr><td colspan="7"><div class="empty">No line of this kind in ${mLabel(ym)}.</div></td></tr>`) +
    (DEDF || !d.paid ? '' : `<tr><td colspan="4"><b>${d.final ? 'Total deducted' : 'Estimated total so far'}</b></td><td class="num"><b>${inr(d.total)}</b></td><td colspan="2"></td></tr>`) + '</tbody></table></div>' +
    (d.paid ? `<div class="xs mut" style="margin-top:8px">A day is ${inr2(d.day)} (monthly gross ÷ ${d.payDays} pay days) and an hour is ${inr2(d.rate)} (a day ÷ ${d.hpd} hours). Late arrival and early departure are not charged by themselves: only a day that ends short of the required hours is.</div>` : ''); }
function dedStatement(ym){ const d = DED[ym]; if(!haveMonth(ym)) return loading; if(!d) return '';
  if(!d.paid) return card(`Attendance Deductions <small>${mLabel(ym)}</small>`, `<div class="empty"><b>No Salary Recorded</b>${d.unpaid} unpaid day(s) and ${d.hrs} shortfall hour(s) so far. Amounts appear when a salary is on your record.</div>`, lnk('See The Dates','ws-att',{ m:ym, ded:1 }));
  const st = pend => d.final ? pill('Final','grn') : pend ? pill('Pending Approval','blu') : pill('Estimated','amb'), L = (t, sub, amt, p) => `<tr><td>${t}<div class="xs mut">${sub}</div></td><td class="num">${amt ? '− '+inr(amt) : '—'}</td><td>${amt ? st(p) : ''}</td></tr>`;
  return card(`Attendance Deductions <small>${mLabel(ym)} · ${d.final ? 'Final' : 'Provisional'}</small>`, `<div class="tw plain"><table><tbody><tr><td>Monthly gross</td><td class="num">${inr(d.gross)}</td><td></td></tr>` +
    L('Unpaid days', `${d.unpaid} day(s) × ${inr2(d.day)} a day (monthly gross ÷ ${d.payDays} pay days)`, d.unpaidAmt, d.lines.some(r => r.pend && r.days != null)) + L('Hourly shortfall deduction', `${d.hrs} h × ${inr2(d.rate)} an hour (a day ÷ ${d.hpd} hours)`, d.ded, false) + L('Shortfall fine', `${d.nfine} fine(s)`, d.fine, false) +
    `<tr><td><b>${d.final ? 'Attendance deductions' : 'Estimated attendance deductions'}</b></td><td class="num"><b>${inr(d.total)}</b></td><td></td></tr></tbody></table></div>` +
    `<div class="xs mut" style="margin-top:8px">${d.final ? 'The payroll of this month is locked; these figures are on your salary slip.' : 'Provisional until payroll is finalized. A final figure can differ when a request is approved later, attendance is read late, your salary changes within the month, or Finance enters an adjustment during payroll.'} PF, professional tax, TDS and adjustments entered by Finance are not attendance deductions; they appear on the salary slip.</div>`, lnk('See The Dates','ws-att',{ m:ym, ded:1 })); }

V['ws-leave'] = { t:'My Leaves', act:() => btn('Apply For Leave','leaveForm'), r(){ const b = bal(D.me), mine = D.leaves.filter(l => l.e===D.me), K = (l,v,c) => ({ l, v, c, act:'ledger', arg:D.me });
  return kpis([ K('Opening Leave Balance',b.open,'gry'), K('Earned Leave Credited',b.credited,'grn'), K('Leaves Availed',b.availed,'org'), K('Available Leave Balance',b.avail,'blu'), {l:'Days Awaiting Approval',v:b.pending,c:'amb'}, {l:'Leave Without Pay',v:b.lwp,c:'pur'} ], 'six') +
    tbl('mylv', lvCols().filter(c => c.k!=='name'), mine.slice().sort((a,b)=>a.d1<b.d1?1:-1), { row:l=>({act:'lvOpen',arg:l.id}), search:false, empty:'No Leave Applications Yet', emptySub:'Use Apply For Leave to raise your first request.' }) + '<div style="height:14px"></div>' + card('Compensatory Off <small>Earned by working on a designated holiday</small>', coMine()); } };
const docGroup = d => /^Salary Slip/.test(d.type) ? 'Salary Slip' : /Form 16|Investment Declaration/.test(d.type) ? 'Tax' : /Letter$/.test(d.type) ? 'Letter' : 'Other';
const MYD = { chip:'All' };
const polRow = () => `<div class="it"><div><div class="tt">Attendance and Working Hours Policy</div><div class="ss">Working hours, the weekly tolerance, the shortfall fine and hourly deductions.${D.ack?' Acknowledged on '+fmtT(D.ack)+'.':''}</div></div><div class="rr">${D.ack ? pill('Acknowledged','grn') : ''} ${btn(D.ack?'Read Policy':'Read And Acknowledge','policy',null,'s')}</div></div>`;
const docRow = d => `<div class="it"><div><div class="tt"><a class="lk" data-act="docView" data-arg="${J(d.id)}">${esc(d.name)}</a> ${d.src==='imported'?pill('Issued earlier','blu'):''}</div><div class="ss">${d.src==='imported' ? 'Issued '+fmtD(d.iss||d.on) : 'Published '+fmtD(d.pub_on||d.on)}</div></div><div class="rr">${d.file ? `<a class="lk" href="/api/file/${d.file}" target="_blank" rel="noopener">Open</a>` : `<a class="lk" href="/api/pdf/doc/${encodeURIComponent(d.id)}" download>Download PDF</a>`}</div></div>`;
const issuedNote = a => a.some(d => d.src==='imported') ? '<div class="note" style="margin-top:12px">Documents marked <b>Issued earlier</b> were issued before HRIntel. They are the original files.</div>' : '';
/* 29-Dec-2026 menu: salary slips are listed once, under Salary & Payslips; the policy under Policies. */
V['ws-docs'] = { t:'My Documents', act:() => btn('Upload Investment Declaration','docUp','OwnDeclaration','sec'), open:id => A.docView(id), r(){
  const all = D.docs.filter(d => d.e===D.me && docGroup(d)!=='Salary Slip'), g = k => all.filter(d => docGroup(d)===k), when = d => d.iss || d.on, chip = MYD.chip==='Salary Slip' ? 'All' : MYD.chip;
  const rows = all.filter(d => chip==='All' || docGroup(d)===chip).sort((a,b) => when(a)<when(b)?1:-1);
  return kpis([ {l:'All Documents',v:all.length,c:'blu'}, {l:'Letters',v:g('Letter').length,c:'grn'}, {l:'Tax Documents',v:g('Tax').length,c:'org'}, {l:'Other Documents',v:g('Other').length,c:'pur'} ]) +
    `<div class="chips">${['All','Letter','Tax','Other'].map(k => `<button class="${k===chip?'on':''}" data-act="mdChip" data-arg="${J(k)}">${k==='All'?'All Documents':k==='Letter'?'Letters':k==='Tax'?'Tax Documents':'Other Documents'}</button>`).join('')}</div>` +
    tbl('mydocs', docCols().filter(c => !['emp','acc','id'].includes(c.k)), rows, { row:d=>({act:'docView',arg:d.id}), search:false, empty:'No Documents Yet', emptySub:'Letters appear here after they are published. Salary slips are under Salary & Payslips.' }) + issuedNote(all); } };
V['ws-pay'] = { t:'My Salary And Payslips', act:p => DED[thisMonth()] ? mSeg(p.m||thisMonth()) : '', open:id => A.docView(id), r(p){ const e = me(), st = dedStatement(p.m || thisMonth()), when = d => d.iss || d.on, slips = D.docs.filter(d => d.e===e.id && docGroup(d)==='Salary Slip').sort((a,b) => when(a)<when(b)?1:-1), years = [...new Set(slips.map(d => (d.period||when(d)).slice(0,4)))], of = y => slips.filter(d => (d.period||when(d)).startsWith(y));
  return (st ? st + gap : '') + salView(e, e.id, true) + gap + card('Payslips <small>One for each month</small>', years.map((y,i) => `<details class="yr" ${i===0?'open':''}><summary><b>${y}</b> <span class="mut">${of(y).length} slip(s)</span></summary>${of(y).map(docRow).join('')}</details>`).join('') || '<div class="empty"><b>No Payslips Yet</b>A payslip appears here after the payroll of the month is published.</div>') + issuedNote(slips); } };
const polRowComm = () => `<div class="it"><div><div class="tt">Internal Communication Policy</div><div class="ss">Rules for IntelliBI chat: conduct, privacy, how long messages are kept, files, and compliance exports.${D.ackComm?' Acknowledged on '+fmtT(D.ackComm)+'.':''}</div></div><div class="rr">${D.ackComm ? pill('Acknowledged','grn') : ''} ${btn(D.ackComm?'Read Policy':'Read And Acknowledge','policyComm',null,'s')}</div></div>`;
V['ws-pol'] = { t:'Company Policies', r:() => card('', polRow() + polRowComm()) };
V['ws-profile'] = { t:'My Profile', r:p => V['emp-profile'].r({ id:D.me, tab:p.tab==='sal' ? 'ov' : p.tab }) };
const resignMay = () => /Active|Probation/.test(me().status) && !D.res.some(r => r.e===D.me && /Pending|Approved/.test(r.status));
V['ws-resign'] = { t:'My Resignation', open:id => A.resOpen(id), act:() => resignMay() ? btn('Submit Resignation','resignForm',null,'sec') : '', r(){
  const mine = D.res.filter(r => r.e===D.me).sort((a,b) => a.on<b.on?1:-1), cur = mine.find(r => /Pending|Approved/.test(r.status)), old = mine.filter(r => r!==cur);
  const top = cur ? card('Resignation '+esc(cur.id), (cur.stage ? steps(D.resFlow, cur.stage) : '') + kv([['Submission Date', fmtD(cur.on)],['Notice Period', cur.np+' days'],['Proposed Last Working Date', fmtD(cur.plwd)],['Approved Last Working Date', fmtD(cur.alwd)],['Approval Status', pill(cur.status)],['Exit Status', pill(cur.exit)]]) +
      '<div class="note" style="margin-top:10px">Application and e-mail access stay active until the approved last working date.</div>', btn('Open','resOpen',cur.id,'s') + (cur.status==='Pending Approval' ? btn('Withdraw Resignation','resBack',cur.id,'s sec') : ''))
    : `<div class="card empty"><b>No Resignation In Progress</b>${resignMay() ? 'If you decide to leave, use Submit Resignation. The request goes to your reporting manager, then HR and the Director. Your access is not removed on submission, and you can withdraw the request while it is pending.' : 'Nothing is waiting here.'}</div>`;
  return top + (old.length ? gap + card('Earlier Requests', old.map(r => `<div class="it"><div><div class="tt"><a class="lk" data-act="resOpen" data-arg="${J(r.id)}">${esc(r.id)}</a></div><div class="ss">Submitted ${fmtD(r.on)}</div></div><div class="rr">${pill(r.status)}</div></div>`).join('')) : ''); } };
A.mdChip = k => { MYD.chip = k; render(); };
A.policy = () => { const s = myShift(D.me), li = t => `<li>${t}</li>`;
  ov('Attendance and Working Hours Policy', `<ul style="margin:0;padding-left:18px;line-height:1.7">${[`Your shift is ${esc(s.name)}, ${tm(s.start)} to ${tm(s.end)}. The grace period for arrival is ${RV('grace')} minutes.`, `The required working time is ${RV('hoursPerDay')} hours per day and ${RV('hoursPerWeek')} hours per week.`,
    'The first punch of the day is your In-Time and the last is your Out-Time.', 'A day with a missing punch counts as a half day until a regularization request is approved.', `A shortfall of up to ${RV('tolMin')} minutes is tolerated ${RV('tolPerWeek')} time(s) per week. From the next instance in the same week a fine of ${inr(RV('fine'))} per day applies.`,
    `A shortfall above ${RV('tolMin')} minutes is rounded up to the next full hour at the hourly rate.`, `More than ${RV('esc')} shortfalls in a month are reported to your manager and HR.`, 'If a record is wrong, request a regularization from My Attendance.'].map(li).join('')}</ul><div class="note">The values come from the approved rule master and may change with notice.</div>`, D.ack ? '' : btn('Acknowledge Policy','ack')); };
A.ack = () => send('policy.ack', {});
A.policyComm = () => { const li = t => `<li>${t}</li>`;
  ov('Internal Communication Policy', `<ul style="margin:0;padding-left:18px;line-height:1.7">${['IntelliBI chat is for work. Be respectful. Harassment, abuse and discrimination are not allowed.',
    'Do not send passwords, card or bank numbers, or customer data that the person does not need for the work.',
    'Your messages are private to the people in the conversation. Nobody reads them inside the product.',
    'Messages and files are kept for 3 years and then removed automatically.',
    'You may edit a message for 15 minutes and delete it for everyone for 24 hours. A deleted or edited message disappears from every screen, but its earlier text stays hidden in protected storage for the same 3 years.',
    'That hidden text can be read only through a compliance export. A Director must ask with a written reason; another approver must agree when the Director is in the conversation. Every export is logged, and the number of exports in the year is shown to all employees in their chat settings.',
    'Files can be up to 20 MB. Programs and macro files are not allowed. Every file is scanned, and a file that cannot be scanned is not sent.',
    'Announcements are posted by HR and Directors only. Anyone may create a group (up to 50 people); the person who creates it is responsible for who is in it.',
    'Breaking this policy is handled under the company disciplinary process.'].map(li).join('')}</ul><div class="note">You also see a short notice the first time you open chat.</div>`, D.ackComm ? '' : btn('Acknowledge Policy','ackComm')); };
A.ackComm = () => send('policy.ack', {policy:'comm-v1'});
V['ws-req'] = { t:'My Requests', open:id => id.startsWith('ONB') ? A.onbOpen(id) : A.resOpen(id), r(){ const id = D.me, onb = D.onb.filter(o => o.emp_id===id && o.status==='In Progress');
  const rows = D.leaves.filter(l => l.e===id).map(l => ({ id:l.id, type:'Leave Application', det:ltName(l.type)+' · '+fmtD(l.d1)+(l.d2!==l.d1?' to '+fmtD(l.d2):''), on:l.on, appr:E(l.approver).name, status:l.status, act:'lvOpen' }))
    .concat(D.regs.filter(r => r.e===id).map(r => ({ id:r.id, type:'Attendance Regularization', det:r.kind+' · '+fmtD(r.d), on:r.on, appr:E(r.approver).name, status:r.status, act:'regOpen' })))
    .concat(D.res.filter(r => r.e===id).map(r => ({ id:r.id, type:'Resignation', det:'Last working date '+fmtD(r.alwd||r.plwd), on:r.on, appr:r.waits?E(r.waits).name:'—', status:r.status, act:'resOpen' }))).sort((a,b)=>a.on<b.on?1:-1);
  return onb.map(o => card('My Onboarding', bar(pct(o)), btn('Open Checklist','onbOpen',o.id,'s')) + '<div style="height:14px"></div>').join('') + tbl('myreq', reqCols(), rows, { filters:['type','status'], row:r=>({act:r.act,arg:r.id}), empty:'No Requests Yet' }); } };
const reqCols = () => [ {k:'id',t:'Request ID',nw:1}, {k:'type',t:'Request Type'}, {k:'det',t:'Details'}, {k:'on',t:'Raised On',f:r=>fmtD(r.on),v:r=>r.on,nw:1}, {k:'appr',t:'Approver'}, {k:'status',t:'Status',f:r=>pill(r.status),v:r=>r.status} ];

/* ================= Employees ================= */
V['emp-master'] = { t:'Employee Master', act:() => can('empEdit') ? btn('Import From Excel','impForm',null,'sec') + btn('Add Employee','empForm') : '', r(p){
  const tab = p.tab || 'cur'; let rows = tab==='former' ? D.emp.filter(e => e.in && !isActive(e)) : scope();
  if(p.view==='new') rows = rows.filter(e => e.doj >= addD(TODAY,-60));
  const cols = [ {k:'id',t:'Employee ID',nw:1}, {k:'name',t:'Employee Name',f:e=>EN(e.id),v:e=>e.name}, {k:'dept',t:'Department'}, {k:'desig',t:'Designation'}, {k:'mgr',t:'Reporting Manager',f:e=>EN(e.mgr),v:e=>e.mgr?E(e.mgr).name:''}, {k:'branch',t:'Branch'},
    {k:'doj',t:'Joining Date',f:e=>fmtD(e.doj),v:e=>e.doj,nw:1}, {k:'type',t:'Employment Type'}, {k:'status',t:'Employment Status',f:e=>pill(e.status),v:e=>e.status}, {k:'bio',t:'Biometric ID',f:e=>e.bio?esc(e.bio):pill('Not Set','red'),v:e=>e.bio||''} ];
  if(tab==='former') cols.push({k:'lwd',t:'Last Working Date',f:e=>fmtD(e.lwd),v:e=>e.lwd,nw:1});
  if(can('pay')) cols.push({k:'ctc',t:'Annual CTC',num:1,f:e=>inr(e.ctc),v:e=>e.ctc??0});
  return (is('DHF') ? tabs([['cur','Current Employees'],['former','Former Employees']], tab) : '') + (p.view==='new' ? `<div class="tb"><span class="chip">New joiners in the last 60 days<button data-go="emp-master" aria-label="Clear">×</button></span></div>` : '') +
    tbl('emp', cols, rows, { filters:['dept','status','type'], preset:p.f, row:e=>({go:'emp-profile',p:{id:e.id}}), empty:tab==='former'?'No Former Employees':'No Employees Yet' });
} };
Object.assign(A, {
  empForm(id){ const e = id ? E(id) : { type:'Full-Time', doj:TODAY }, t = (k,l,o={},type='text') => field('f_'+k, l, `<input type="${type}" id="f_${k}" value="${esc(e[k]??'')}" ${o.list?`list="${o.list}"`:''}>`, o);
    const list = (n,k) => `<datalist id="${n}">${[...new Set(D.emp.map(x => x[k]).filter(Boolean))].sort().map(v => `<option value="${esc(v)}">`).join('')}</datalist>`;
    ov(id?'Edit Employee':'Add Employee', `<div class="sech">Employment</div><div class="fg">${t('name','Employee Name',{req:1})}${t('dept','Department',{req:1,list:'dlD'})}${t('desig','Designation',{req:1,list:'dlG'})}
      ${field('f_mgr','Reporting Manager',`<select id="f_mgr"><option value="">None</option>${D.emp.filter(x => isActive(x) && x.id!==id).map(x => opt(x.id, x.name+' · '+x.desig, e.mgr)).join('')}</select>`,{hint:'Approves leave and regularization.'})}${t('branch','Branch',{list:'dlB'})}${t('doj','Joining Date',{req:1},'date')}
      ${field('f_type','Employment Type',sel('f_type',['Full-Time','Intern','Contract'],e.type))}${field('f_status','Employment Status',`<select id="f_status">${id?'':'<option value="">From the joining date</option>'}${['Active','Probation','Notice Period','Relieved'].map(s => opt(s,s,e.status)).join('')}</select>`)}${t('lwd','Last Working Date',{hint:'For Notice Period and Relieved.'},'date')}
      ${t('bio','Biometric ID',{hint:'The user number on the attendance device.'})}${t('email','Official Email ID')}${t('phone','Contact Number')}</div>${list('dlD','dept')}${list('dlG','desig')}${list('dlB','branch')}
      <div class="sech">Personal</div><div class="fg">${t('dob','Date of Birth',{},'date')}${t('personal_email','Personal Email')}${t('emg_name','Emergency Contact Name')}${t('emg_rel','Relationship')}${t('emg_phone','Emergency Contact Number')}</div>
      ${id ? `<div class="sech">This Change</div><div class="fg">${field('f_eff','Effective From',`<input type="date" id="f_eff" value="${TODAY}">`,{hint:'Recorded in the employment history.'})}</div>`
        : `<div class="sech">Opening Values</div><div class="fg">${can('salaryEdit')?field('f_ctc','Annual CTC (₹)','<input id="f_ctc" inputmode="numeric">'):''}${field('f_opening','Opening Leave Balance (Days)','<input id="f_opening" inputmode="decimal">')}${field('f_opening_on','Opening Balance Date',`<input type="date" id="f_opening_on" value="${TODAY.slice(0,7)}-01">`,{hint:'Monthly credits start from this month.'})}</div>`}`,
      btn('Save Employee','empSave',id||''), 'modal wide', id||'The Employee ID is generated when you save.'); },
  empSave(id){ send('emp.save', Object.assign(form(), id ? { id } : {}), { then:d => go('emp-profile', { id:d.id }) }); },
  salForm(id){ ov('Record Salary', `<div class="fg">${field('f_ctc','Annual CTC (₹)','<input id="f_ctc" inputmode="numeric">',{req:1})}${field('f_eff','Effective From',`<input type="date" id="f_eff" value="${TODAY}">`,{req:1})}${field('f_reason','Reason',sel('f_reason',['Annual revision','Promotion','Confirmation','Joining salary','Correction']),{req:1})}</div><div class="note">A new dated row is added. Earlier salaries stay in the history.</div>`, btn('Save Salary','salSave',id), 'modal', esc(E(id).name)); },
  salSave(id){ send('emp.salary', Object.assign(form(), { id })); },
  sensForm(id){ ov('Statutory And Banking Information', `<div class="note">Leave a field empty to keep its stored value. Values are stored encrypted and shown masked.</div><div class="fg">${SENS.map(s => field('f_'+s[0], s[1], `<input id="f_${s[0]}" autocomplete="off">`)).join('')}</div>`, btn('Save','sensSave',id), 'modal', esc(E(id).name)); },
  sensSave(id){ send('emp.sensitive', Object.assign(form(), { id })); },
  reveal([id,f,label]){ ask('Reveal '+label, 'The full value is shown once. Your access is recorded in the audit log.', 'Reveal Value', reason => send('emp.reveal', { id, field:f, reason }, { then:d => ov(label, `<div class="pname num">${esc(d.value)}</div>`, '', 'modal', esc(E(id).name)) }), {reason:1, reasonLabel:'Reason For Access'}); },
  impForm(){ ov('Import Employees From Excel', `<div class="note">1. Download the template and fill one row per employee. 2. Select the file: every row is checked first and nothing is saved. 3. Import when the check has no errors.</div><div><a class="b sec s" href="/api/employee-template" download>Download Template</a></div>
     <div class="f"><label for="impFile">Excel or CSV file</label><input type="file" id="impFile" data-ch="impCheck" accept=".xlsx,.csv" style="padding-top:6px"></div><div id="impOut"></div>`, '<span id="impGo"></span>', 'modal wide'); },
  async impCheck(_v, el){ const f = el.files[0]; if(!f) return; if(f.size > 5e6){ toast('Select a file of at most 5 MB.', 'er'); return; }
    const data = await new Promise(ok => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(',')[1] || ''); r.readAsDataURL(f); }); IMP = { file:f.name, data }; $('#impOut').innerHTML = loading; $('#impGo').innerHTML = '';
    const d = await send('emp.import', IMP, { keep:1 }), out = $('#impOut'); if(!out) return; if(!d){ out.innerHTML = ''; return; }
    out.innerHTML = (d.errors.length ? `<div class="note err"><b>${d.errors.length} row(s) need a correction.</b> Correct the sheet and select it again. Nothing was saved.</div><div class="tw plain" style="margin-top:8px"><table><thead><tr><th>Row</th><th>Employee</th><th>Problem</th></tr></thead><tbody>${d.errors.map(r => `<tr><td>${r.row}</td><td>${esc(r.name)}</td><td>${esc(r.error)}</td></tr>`).join('')}</tbody></table></div>`
      : `<div class="note good"><b>${d.rows.length} employee(s) are ready to import.</b> Nothing is saved yet.</div>`) + (d.rows.length ? `<div class="tw plain" style="margin-top:8px"><table><thead><tr><th>Row</th><th>Employee</th><th>Department</th><th>Designation</th><th>Note</th></tr></thead><tbody>${d.rows.map(r => `<tr><td>${r.row}</td><td>${esc(r.name)}</td><td>${esc(r.dept)}</td><td>${esc(r.desig)}</td><td>${esc(r.warn)||'—'}</td></tr>`).join('')}</tbody></table></div>` : '');
    if(!d.errors.length) $('#impGo').innerHTML = btn('Import '+d.rows.length+' Employee(s)','impSave',null,'ok'); },
  impSave(){ send('emp.import', Object.assign({ commit:true }, IMP), { then:() => go('emp-master') }); }
});
let IMP = null;
let PFQ = '';                                              // 29-Dec-2026: the search is kept while a profile is open
V['emp-profiles'] = { t:'Employee Profiles', r(){ setTimeout(() => { if(PFQ) document.querySelectorAll('#pgrid [data-s]').forEach(b => b.style.display = b.dataset.s.includes(PFQ) ? '' : 'none'); });
  return `<div class="tb"><input type="search" id="pfq" placeholder="Search by name, department or designation" aria-label="Search profiles" style="width:320px" value="${esc(PFQ)}"></div><div class="kg" id="pgrid" style="grid-template-columns:repeat(auto-fill,minmax(230px,1fr))">` +
  scope().map(e => `<button class="k" style="flex-direction:row;gap:11px;align-items:center;border-left-width:1px" data-go="emp-profile" data-p="${J({id:e.id})}" data-s="${esc((e.name+' '+e.dept+' '+e.desig).toLowerCase())}"><span class="av">${ini(e.name)}</span><span><span class="tt" style="font-weight:700;display:block">${esc(e.name)}</span><span class="s">${esc(e.desig)}</span><span class="s" style="display:block">${esc(e.dept)}</span></span></button>`).join('') + '</div>'; } };
document.addEventListener('input', ev => { if(ev.target.id==='pfq'){ const q = PFQ = ev.target.value.toLowerCase(); document.querySelectorAll('#pgrid [data-s]').forEach(b => b.style.display = b.dataset.s.includes(q) ? '' : 'none'); } });
V['emp-org'] = { t:'Organization Structure', d:'Built from the Reporting Manager field in the Employee Master. It also decides who sees a team and who approves.', r(){
  const node = e => { const r = reports(e.id); return `<li><span class="nd"><span class="av">${ini(e.name)}</span><span>${EN(e.id)}<br><span class="ss">${esc(e.desig)}${r.length?' · '+r.length+' direct report'+(r.length>1?'s':''):''}</span></span></span>${r.length ? `<ul${r.length>1 && r.every(c => !reports(c.id).length) ? ' class="lv"' : ''}>`+r.map(node).join('')+'</ul>' : ''}</li>`; };
  const roots = is('DHF') ? D.emp.filter(e => isActive(e) && !isActive(Object.assign({status:'Relieved'}, EMP[e.mgr]))) : [me()]; setTimeout(() => { const o = $('.org'); if(o) o.scrollLeft = (o.scrollWidth - o.clientWidth) / 2; });   // the top of the chart in view
  return card('', `<div class="org"><ul class="tree">${roots.map(node).join('')}</ul></div>`); } };
const SENS = [['pan','PAN'],['uan','UAN'],['pf_no','PF Number'],['esic','ESIC'],['bank_name','Bank Name'],['bank_account','Account Number'],['ifsc','IFSC']];
const PT = [['ov','Overview'],['pers','Personal Information'],['hist','Employment History'],['att','Attendance'],['lv','Leave'],['sal','Salary'],['docs','Documents'],['perf','Performance'],['fb','Feedback & PIP'],['req','Requests & Approvals'],['aud','Audit History']];
const restricted = what => `<div class="card empty"><b>Restricted Information</b>${what} is visible only to authorized users.</div>`;
let MASK = {};
const salView = (e, id, pay) => !pay ? restricted('Compensation') : card('Salary Revision History', e.pay && e.pay.length ? `<div class="tw plain"><table><thead><tr><th>Effective From</th><th>Change</th><th class="num">Annual CTC</th><th class="num">Monthly Gross</th><th>Recorded By</th></tr></thead><tbody>${e.pay.slice().reverse().map(x => `<tr><td class="nw">${fmtD(x[0])}</td><td>${esc(x[1])}</td><td class="num">${inr(x[2])}</td><td class="num">${inr(x[2]/12)}</td><td>${esc(x[3])}</td></tr>`).join('')}</tbody></table></div>` : '<div class="empty"><b>No Salary Recorded</b>Hourly deductions show hours only until a salary is recorded.</div>', can('salaryEdit') ? btn('Record Salary','salForm',id,'s') : '') + (e.ctc && D.myStruct[id] ? gap + card('Salary Structure', breakup(e.ctc, D.myStruct[id], !(D.structs||[]).some(s => s.status==='Active'))) : '') +
    (D.inc.some(i => i.e===id) ? gap + card('Incentives', tbl('pinc', incCols().filter(c => ['id','ym','rule','fin','paid','status'].includes(c.k)), D.inc.filter(i => i.e===id), { bare:1, row:i=>({act:'incOpen',arg:i.id}) })) : '');
V['emp-profile'] = { g:'Employees', home:'emp-profiles', roles:'E', t:p => E(p.id || D.me).name, r(p){
  const e = E(p.id || D.me), id = e.id, own = id===D.me, tab = p.tab || 'ov'; if(!e.in) return restricted('This employee profile');
  const pay = can('pay') || own, pers = can('personal') || own, sens = can('sensitive') || own, b = bal(id), m = thisMonth(), dec = Object.values(ATT).filter(r => r.e===id && r.d.startsWith(m)), wd = dec.filter(r => !OFFDAY.includes(r.st)), sh = myShift(id);
  const head = `<div class="card" style="margin-bottom:14px;display:flex;gap:14px;align-items:center;flex-wrap:wrap"><span class="av lg">${ini(e.name)}</span><div><div class="pname">${esc(e.name)}</div><div class="sm mut">${e.id} · ${esc(e.desig)} · ${esc(e.dept)}</div></div><div class="ha">${pill(e.status)} ${e.mgr?'<span class="sm mut">Reports to '+EN(e.mgr)+'</span>':''} ${can('empEdit')?btn('Edit Employee','empForm',id,'s'):''}</div></div>`;
  const mine = S.route==='ws-profile', go2 = t => ({ go:mine ? 'ws-profile' : 'emp-profile', p:{ id, tab:t } }); let h = '';   // My Profile: the same page for your own record; your salary is under Salary & Payslips
  if(tab==='ov') h = kpis([ Object.assign({l:'Attendance This Month',v:wd.length?Math.round(wd.filter(r=>r.st!=='Absent').length/wd.length*100)+'%':'—',c:'grn'}, go2('att')), Object.assign({l:'Late Arrivals This Month',v:dec.filter(r=>r.late>0).length,c:'amb'}, go2('att')), Object.assign({l:'Working-Hour Shortfalls',v:assess(id,m).count,s:mLabel(m),c:'org'}, go2('att')), {l:'Available Leave Balance',v:b.avail,c:'blu',act:'ledger',arg:id} ]) +
    card('Employment And Organization', kv([['Employee ID', e.id],['Department', esc(e.dept)],['Designation', esc(e.desig)],['Branch', esc(e.branch||'—')],['Reporting Manager', EN(e.mgr)],['Joining Date', fmtD(e.doj)],['Employment Type', e.type],['Employment Status', pill(e.status)],
      e.status==='Probation' ? ['Probation Ends', fmtD(probEnd(e))] : e.confirm_on ? ['Confirmed On', fmtD(e.confirm_on)] : null, e.lwd?['Last Working Date', fmtD(e.lwd)]:null,['Tenure', tenure(e)],['Official Email ID', esc(e.email||'—')],['Contact Number', esc(e.phone||'—')],['Biometric ID', e.bio?esc(e.bio):pill('Not Set','red')],['Shift', `${esc(sh.name)} (${tm(sh.start)} to ${tm(sh.end)})`]]));
  else if(tab==='pers'){ if(!pers && !sens) h = restricted('Personal, statutory and banking information'); else {
    if(sens && !MASK[id]){ MASK[id] = {}; api('masked?id='+encodeURIComponent(id)).then(r => { MASK[id] = r; render(); }).catch(() => {}); }
    const M = MASK[id] || {}, F = k => { const s = SENS.find(s => s[0]===k); return [s[1], M[k] ? `<span class="num">${esc(M[k])}</span> ${k==='bank_name'?'':btn('Reveal','reveal',[id,k,s[1]],'s sec')}` : 'Not recorded']; }, ed = can('sensEdit') ? btn('Edit','sensForm',id,'s sec') : '';
    h = `<div class="g g2">${pers ? card('Personal Information', kv([['Date of Birth', fmtD(e.dob)],['Contact Number', esc(e.phone||'—')],['Personal Email', esc(e.personal_email||'—')]])) + card('Emergency Contact', kv([['Contact Name', esc(e.emg_name||'—')],['Relationship', esc(e.emg_rel||'—')],['Contact Number', esc(e.emg_phone||'—')]])) : ''}
     ${sens ? card('Statutory Information', kv(['pan','uan','pf_no','esic'].map(F)), ed) + card('Banking Information', kv(['bank_name','bank_account','ifsc'].map(F)), ed) : ''}</div>${sens?'<div class="note">Statutory and banking fields are encrypted in the database and masked on screen. Every reveal is logged.</div>':''}`; } }
  else if(tab==='hist'){ const ev = D.history.filter(x => x.e===id).map(x => [x.eff, x.kind, x.detail]).concat((pay && e.pay || []).filter(x => x[1]!=='Joining salary').map(x => [x[0], 'Salary Revision', x[1]+' · '+inr(x[2])])).sort((a,b)=>a[0]<b[0]?1:-1);
    h = card('Employment History', ev.length ? '<div class="tl">' + ev.map(x => `<div class="ev"><div class="tt" style="font-weight:600">${esc(x[1])} · ${fmtD(x[0])}</div><div class="sm mut">${esc(x[2])}</div></div>`).join('') + '</div>' : '<div class="empty">No history recorded.</div>'); }
  else if(tab==='att') h = !e.bio ? '<div class="card empty"><b>No Biometric ID</b>Attendance starts when the device number is on the employee record.</div>' : `<div class="g g21">${card('Attendance Calendar <small>'+mLabel(m)+'</small>', calView(id, m), lnk('Open Full Calendar', is('DHFM')?'att-cal':'ws-att', {id}))}<div class="stack">${card('Weekly Hours', weekTable(id, m))}${card('Working-Hour Shortfalls', shortTable(id, m))}</div></div>`;
  else if(tab==='lv') h = kpis([['Opening Leave Balance',b.open,'gry'],['Earned Leave Credited',b.credited,'grn'],['Leaves Availed',b.availed,'org'],['Available Leave Balance',b.avail,'blu']].map(x => ({ l:x[0], v:x[1], c:x[2], act:'ledger', arg:id }))) + tbl('plv', lvCols().filter(c => c.k!=='name'), D.leaves.filter(l => l.e===id), { row:l=>({act:'lvOpen',arg:l.id}), bare:1, empty:'No Leave Applications' });
  else if(tab==='sal') h = salView(e, id, pay);
  else if(tab==='docs') h = tbl('pdoc', docCols().filter(c => c.k!=='emp'), D.docs.filter(d => d.e===id), { filters:['type'], row:d=>({act:'docView',arg:d.id}), empty:'No Documents In Your Access' });
  else if(tab==='perf') h = tbl('prev', revCols(1), D.revs.filter(r => r.e===id), { bare:1, row:r=>({act:'revOpen',arg:r.id}), empty:'No Evaluations In Your Access' });
  else if(tab==='fb') h = card('Feedback', fbLine(D.fb.filter(f => f.e===id)), !own && (is('M')||can('hire')||can('perfAll')) ? btn('Record Feedback','fbForm',id,'s') : '') + gap + card('Improvement Plans', tbl('ppip', pipCols().filter(c => c.k!=='name'), D.pip.filter(x => x.e===id), { bare:1, row:x=>({act:'pipOpen',arg:x.id}), empty:'No Improvement Plans' }));
  else if(tab==='req'){ const rows = D.leaves.filter(l => l.e===id).map(l => ({ id:l.id, type:'Leave Application', det:ltName(l.type)+' · '+fmtD(l.d1), on:l.on, appr:E(l.approver).name, status:l.status, act:'lvOpen' })).concat(D.regs.filter(r => r.e===id).map(r => ({ id:r.id, type:'Attendance Regularization', det:r.kind+' · '+fmtD(r.d), on:r.on, appr:E(r.approver).name, status:r.status, act:'regOpen' })));
    h = tbl('preq', reqCols(), rows, { row:r=>({act:r.act,arg:r.id}), bare:1, empty:'No Requests' }); }
  else if(tab==='aud') h = !is('DH') ? restricted('Audit history') : tbl('paud', audCols(), D.audit.filter(a => a.e===id), { bare:1, empty:'No Audit Entries For This Employee' });
  return head + tabs(mine ? PT.filter(t => t[0]!=='sal') : PT, tab, mine ? {} : { id }) + h;
} };
const audCols = () => [ {k:'at',t:'Date And Time',nw:1,f:r=>fmtT(r.at),v:r=>r.at}, {k:'by',t:'User'}, {k:'act',t:'Action'}, {k:'rec',t:'Record'}, {k:'was',t:'Before'}, {k:'now',t:'After'} ];
