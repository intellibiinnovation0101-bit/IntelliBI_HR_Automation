"""Talent acquisition: requisitions, candidates, interviews and offers. Accepting an offer starts the onboarding."""
from __future__ import annotations

import json
import re

from sqlalchemy import insert, select, update

from . import clock, documents, flow, letters, onboarding
from .access import Ctx, Forbidden, Refuse
from .schema import candidate, candidate_event, interview, offer, requisition
from .service import TYPES, audit, date, minutes, next_id, number, one, txt

STAGES = ["Application Received", "Screening", "Shortlisted", "Interview Scheduled", "Interview Completed", "Selected", "Offer Released", "Offer Accepted",
          "Background Verification", "Joined"]
EXITS = ["Rejected", "On Hold", "Withdrawn", "Offer Declined"]
OFFER_FLOW = ["Draft", "Pending Approval", "Approved", "Sent For Signature", "Signed", "Accepted"]
SOURCES = ["Naukri", "LinkedIn", "Referral", "Walk-In", "College", "Consultant", "Website", "Registration Form", "Other"]
ROUNDS, MODES = ["Technical", "HR", "Managerial", "Final"], ["In Person", "Google Meet", "Phone"]
RECS = ["Shortlist For Next Round", "Select", "Hold", "Reject"]
OPEN_IV = ("Scheduled", "Rescheduled", "Feedback Pending")


# ── requisitions ────────────────────────────────────────────────────────────
def req_save(x: Ctx, d: dict):
    if not (set(x.letters) & set("DHM")):
        raise Forbidden("Your role does not include raising a requisition.")
    dept, wide = txt(d, "dept", "the department", 1), x.can["hireAll"]
    if not wide and dept not in {x.people[e]["dept"] for e in x.scope}:
        raise Refuse("Select your own department.", "dept")
    hm = str(d.get("hm") or "") if wide else x.id
    hm = hm or x.id
    if hm not in x.people or x.people[hm]["status"] == "Relieved":
        raise Refuse("Select the hiring manager.", "hm")
    n = number(d, "n", 1, 100)
    if d.get("type") not in TYPES:
        raise Refuse("Select the employment type.", "type")
    if d.get("prio") not in ("High", "Medium", "Low"):
        raise Refuse("Select the priority.", "prio")
    tjd = date(d, "tjd", "the target joining date")
    if tjd < clock.today():
        raise Refuse("The target joining date is in the past.", "tjd")
    ctc = number(d, "ctc", 0, 100_000_000)
    rid = next_id(x.c, requisition, "REQ")
    x.c.execute(insert(requisition).values(
        id=rid, dept=dept, desig=txt(d, "desig", "the designation", 1), n=int(n or 1), exp=txt(d, "exp", most=60), skills=txt(d, "skills", most=500),
        jd=txt(d, "jd", "the job description", 10, 5000), type=d["type"], ctc=round(ctc) if ctc else None, hm=hm, prio=d["prio"], tjd=tjd, status="Pending Approval",
        on=clock.today(), by_id=x.id))
    s = flow.start(x, "requisition", rid, f"{rid} · {d['desig']} · {int(n or 1)} position(s)", dept=dept)
    audit(x, "Created", f"Requisition {rid}", now=str(d["desig"]))
    return f"Requisition {rid} submitted to {x.name(s['approver'])}."


def _req_hook(x, rec, event, step, d):
    if event != "step":
        ok = event == "approved"
        x.c.execute(update(requisition).where(requisition.c.id == rec).values(status="Approved" if ok else "Rejected", opened_on=clock.today() if ok else ""))
        return f"Requisition {rec} approved. Hiring can start." if ok else f"Requisition {rec} rejected."


def req_close(x: Ctx, d: dict):
    r = one(x.c, requisition, d.get("id"))
    if not (x.can["hire"] or r["hm"] == x.id):
        raise Forbidden("This requisition is not assigned to you.")
    if r["status"] not in ("Approved", "Pending Approval"):
        raise Refuse("This requisition is already closed.")
    why = txt(d, "reason", "a reason", 1, 500)
    flow.close(x.c, "requisition", r["id"])
    x.c.execute(update(requisition).where(requisition.c.id == r["id"]).values(status="Closed", closed_on=clock.today()))
    audit(x, "Closed", f"Requisition {r['id']}", r["status"], why)
    return f"Requisition {r['id']} closed."


# ── candidates ──────────────────────────────────────────────────────────────
def norm_phone(s: str) -> str:
    return re.sub(r"\D", "", s)[-10:]


def event(x, cand: str, kind: str, was: str, now: str, note: str = "") -> None:
    x.c.execute(insert(candidate_event).values(cand=cand, at=clock.stamp(), by_id=x.id, kind=kind, was=was, now=now[:300], note=note[:500]))


def set_stage(x, c: dict, stage: str, note: str = "") -> None:
    if c["stage"] != stage:
        x.c.execute(update(candidate).where(candidate.c.id == c["id"]).values(stage=stage))
        event(x, c["id"], "Stage", c["stage"], stage, note)
        c["stage"] = stage


def raise_stage(x, c: dict, stage: str, note: str = "") -> None:
    """Moves forward only: a second interview never throws a selected candidate back."""
    if c["stage"] in EXITS or STAGES.index(c["stage"]) < STAGES.index(stage):
        set_stage(x, c, stage, note)


def cand_save(x: Ctx, d: dict):
    x.need("hire")
    old = one(x.c, candidate, d["id"]) if d.get("id") else None
    phone, email = txt(d, "phone", "the contact number", 1, 40), txt(d, "email").lower()
    if len(norm_phone(phone)) < 10 and not x.cfg.get("demo"):
        raise Refuse("Enter a contact number with 10 digits.", "phone")
    if email and ("@" not in email or " " in email):
        raise Refuse("Enter a valid e-mail address.", "email")
    r = one(x.c, requisition, d.get("req")) if d.get("req") else None
    if not r or r["status"] != "Approved" and not (old and old["req"] == r["id"]):
        raise Refuse("Select an open requisition.", "req")
    if d.get("src") not in SOURCES:
        raise Refuse("Select the candidate source.", "src")
    rec = str(d.get("rec_id") or x.id)
    if rec not in x.people:
        raise Refuse("Select the recruiter.", "rec_id")
    v = dict(name=txt(d, "name", "the candidate name", 2), phone=phone, phone_n=norm_phone(phone), email=email, req=r["id"], src=d["src"], company=txt(d, "company"),
             cur_desig=txt(d, "cur_desig"), texp=number(d, "texp", 0, 60), rexp=number(d, "rexp", 0, 60), np=txt(d, "np", most=40), rec_id=rec, note=txt(d, "note", most=2000))
    if x.can["pay"] or not old:
        v.update(cctc=number(d, "cctc", 0, 10**8), ectc=number(d, "ectc", 0, 10**8))
    if not old or d.get("phone") != old["phone"] or email != old["email"]:
        same = [c for c in x.c.execute(select(candidate)).mappings()
                if c["id"] != (old or {}).get("id") and (len(v["phone_n"]) == 10 and c["phone_n"] == v["phone_n"] or email and c["email"] == email)]
        if same and not d.get("dup_ok"):
            raise Refuse(f"{same[0]['name']} ({same[0]['id']}, {same[0]['stage']}) has the same contact number or e-mail. Tick the box to save anyway.", "phone")
        v["dup"] = same[0]["id"] if same else ""
    if old:
        x.c.execute(update(candidate).where(candidate.c.id == old["id"]).values(**v))
        cid = old["id"]
        event(x, cid, "Updated", "", "Details updated")
    else:
        cid = next_id(x.c, candidate, "CND")
        x.c.execute(insert(candidate).values(id=cid, stage=STAGES[0], on=clock.today(), **v))
        event(x, cid, "Stage", "", STAGES[0])
    if (d.get("file") or {}).get("data"):
        x.c.execute(update(candidate).where(candidate.c.id == cid).values(resume=documents.put_file(x, d, "cand:" + cid)))
    audit(x, "Updated" if old else "Created", f"Candidate {cid}", now=v["name"])
    return dict(message=f"Candidate {cid} saved.", id=cid)


def cand_move(x: Ctx, d: dict):
    x.need("hire")
    c, to = one(x.c, candidate, d.get("id")), d.get("to")
    if c["stage"] in ("Joined", "Offer Accepted", "Background Verification"):
        raise Refuse("This candidate is in onboarding. The stage follows the onboarding case.")
    if to in EXITS[:3]:
        why = txt(d, "reason", "a reason", 1, 500)
        live = x.c.execute(select(offer).where(offer.c.cand == c["id"], offer.c.status.in_(OFFER_FLOW[:5]))).mappings().first()
        if live:
            raise Refuse(f"Offer {live['id']} is open. Cancel the offer first.")
        x.c.execute(update(interview).where(interview.c.cand == c["id"], interview.c.status.in_(OPEN_IV)).values(status="Cancelled", note=why))
    elif to in STAGES[:6]:
        why = txt(d, "reason", most=500)
        if to == "Interview Scheduled" or c["stage"] == "Offer Released":
            raise Refuse("This stage is set by the interview or the offer.")
    else:
        raise Refuse("This stage is set by the offer and the onboarding.")
    was = c["stage"]
    set_stage(x, c, to, why)
    audit(x, "Moved candidate", c["id"], was, f"{to}{' · ' + why if why else ''}")
    return f"{c['name']} moved to {to}."


def cand_note(x: Ctx, d: dict):
    """The communication history. HRIntel opens WhatsApp or the phone; the person sends."""
    x.need("hire")
    c = one(x.c, candidate, d.get("id"))
    kind = d.get("kind") if d.get("kind") in ("WhatsApp", "Phone Call", "Email", "Note") else "Note"
    event(x, c["id"], kind, "", txt(d, "text", "the note", 2, 300))
    return "" if d.get("quiet") else "Saved in the communication history."


# ── interviews ──────────────────────────────────────────────────────────────
def _slot(x: Ctx, d: dict) -> dict:
    on = date(d, "on", "the interview date")
    if on < clock.today() or clock.weekday(on) == 6:
        raise Refuse("Choose a working day from today onwards.", "on")
    at = minutes(d, "at")
    if at is None:
        raise Refuse("Enter the interview time.", "at")
    return dict(on=on, at=f"{at // 60:02d}:{at % 60:02d}")


def iv_save(x: Ctx, d: dict):
    x.need("hire")
    c = one(x.c, candidate, d.get("cand"))
    if c["stage"] not in STAGES[:6]:
        raise Refuse("An interview cannot be scheduled at this stage.")
    by = x.people.get(str(d.get("by_id") or ""))
    if not by or by["status"] == "Relieved":
        raise Refuse("Select the interviewer.", "by_id")
    if d.get("round") not in ROUNDS or d.get("mode") not in MODES:
        raise Refuse("Select the round and the mode.", "round")
    v = _slot(x, d)
    clash = x.c.execute(select(interview.c.id).where(interview.c.by_id == by["id"], interview.c.on == v["on"], interview.c.at == v["at"], interview.c.status.in_(OPEN_IV))).scalar()
    if clash:
        raise Refuse(f"{by['name']} already has {clash} at this time.", "at")
    iid = next_id(x.c, interview, "IV")
    x.c.execute(insert(interview).values(id=iid, cand=c["id"], round=d["round"], by_id=by["id"], mode=d["mode"], status="Scheduled", set_by=x.id, **v))
    raise_stage(x, c, "Interview Scheduled", f"{iid} · {d['round']}")
    audit(x, "Scheduled interview", iid, now=f"{c['name']} · {v['on']} {v['at']}")
    return f"Interview {iid} scheduled. {by['name']} sees it under My Tasks."


def _iv(x: Ctx, d: dict) -> dict:
    i = one(x.c, interview, d.get("id"))
    if i["by_id"] != x.id and not x.can["hire"]:
        raise Forbidden("This interview is not assigned to you.")
    if i["status"] not in OPEN_IV:
        raise Refuse(f"This interview is already {i['status'].lower()}.")
    return i


def iv_change(x: Ctx, d: dict):
    i, why = _iv(x, d), txt(d, "reason", "a reason", 1, 500)
    v = dict(status="Cancelled") if d.get("to") == "Cancelled" else dict(status="Rescheduled", **_slot(x, d))
    x.c.execute(update(interview).where(interview.c.id == i["id"]).values(note=why, **v))
    event(x, i["cand"], "Interview", f"{i['on']} {i['at']}", f"{i['id']} {v['status'].lower()}" + (f" to {v['on']} {v['at']}" if "on" in v else ""), why)
    audit(x, f"{v['status']} interview", i["id"], f"{i['on']} {i['at']}", why)
    return f"Interview {v['status'].lower()}."


def iv_feedback(x: Ctx, d: dict):
    i, rating = _iv(x, d), number(d, "rating", 1, 5)
    if i["on"] > clock.today():
        raise Refuse("The interview has not taken place yet.")
    if rating is None or d.get("rec") not in RECS:
        raise Refuse("Select the rating and the recommendation.", "rating")
    fb = txt(d, "fb", "feedback", 10, 3000)
    x.c.execute(update(interview).where(interview.c.id == i["id"]).values(status="Completed", rating=rating, rec=d["rec"], fb=fb))
    c = one(x.c, candidate, i["cand"])
    if c["stage"] in STAGES[:4]:
        raise_stage(x, c, "Interview Completed", f"{i['id']} · {d['rec']}")
    audit(x, "Recorded interview feedback", i["id"], now=f"{rating:g} / 5 · {d['rec']}")
    return f"Feedback saved. Recommendation: {d['rec']}. HR decides the next step."


# ── offers ──────────────────────────────────────────────────────────────────
def _offer_letter(x, o: dict, c: dict) -> tuple:
    t, v = documents.template(x.c, "Offer Letter")
    e = dict(id="", name=c["name"], desig=o["desig"], dept=o["dept"], doj=o["doj"], branch=o["location"], mgr=o["mgr"], type=o["type"], lwd="")
    vals = documents.values(x, e, o["doj"], t["sign"], {
        "Annual CTC": letters.rupees(o["ctc"]), "Probation Period": f"{o['prob']} months", "Notice Period": f"{o['notice']} days", "Incentive Eligibility": o["incentive"]})
    return json.dumps(letters.blocks(v["text"], vals, documents.salary_table(x.c, e, o["ctc"], o["doj"])), ensure_ascii=False), v["ver"]


def offer_save(x: Ctx, d: dict):
    x.need("offer")
    old = one(x.c, offer, d["id"]) if d.get("id") else None
    if old and old["status"] not in ("Draft", "Rejected"):
        raise Refuse("Only a draft can be changed.")
    c = one(x.c, candidate, old["cand"] if old else d.get("cand"))
    if not old:
        if c["stage"] != "Selected":
            raise Refuse("Move the candidate to Selected first.")
        if x.c.execute(select(offer.c.id).where(offer.c.cand == c["id"], offer.c.status.in_(OFFER_FLOW + ["Rejected"]))).first():
            raise Refuse("This candidate already has an offer.")
    ctc, r = number(d, "ctc", 1, 100_000_000), one(x.c, requisition, c["req"])
    if ctc is None:
        raise Refuse("Enter the annual CTC.", "ctc")
    if r["ctc"] and ctc > r["ctc"] and len(str(d.get("note") or "").strip()) < 10:
        raise Refuse(f"This is above the budget of {letters.rupees(r['ctc'])}. Enter the reason in the remarks.", "note")
    doj = date(d, "doj", "the joining date")
    if doj < clock.today():
        raise Refuse("The joining date is in the past.", "doj")
    mgr = x.people.get(str(d.get("mgr") or ""))
    if not mgr or mgr["status"] == "Relieved":
        raise Refuse("Select the reporting manager.", "mgr")
    if d.get("type") not in TYPES:
        raise Refuse("Select the employment type.", "type")
    v = dict(desig=txt(d, "desig", "the designation", 1), dept=txt(d, "dept", "the department", 1), doj=doj, ctc=round(ctc), mgr=mgr["id"], type=d["type"],
             location=txt(d, "location", "the work location", 1), incentive=txt(d, "incentive", most=200) or "Not applicable", prob=int(number(d, "prob", 0, 24) or 0),
             notice=int(number(d, "notice", 0, 180) or 0), note=txt(d, "note", most=500))
    v["letter"], v["tpl_ver"] = _offer_letter(x, v, c)
    if old:
        oid = old["id"]
        x.c.execute(update(offer).where(offer.c.id == oid).values(status="Pending Approval", **v))
    else:
        oid = next_id(x.c, offer, "OFR")
        x.c.execute(insert(offer).values(id=oid, cand=c["id"], status="Pending Approval", by_id=x.id, on=clock.today(), **v))
    s = flow.start(x, "offer", oid, f"{oid} · {c['name']} · {v['desig']}", dept=v["dept"])
    audit(x, "Created" if not old else "Updated", f"Offer {oid}", now=f"{c['name']} (amount restricted)")
    return dict(message=f"Offer {oid} sent to {x.name(s['approver'])} for approval.", id=oid)


def _offer_hook(x, rec, event_, step, d):
    if event_ != "step":
        x.c.execute(update(offer).where(offer.c.id == rec).values(status="Approved" if event_ == "approved" else "Rejected", note=step["note"]))
        return f"Offer {rec} approved. HR can send it for signature." if event_ == "approved" else f"Offer {rec} rejected. HR can correct and resubmit it."


def offer_step(x: Ctx, d: dict):
    x.need("offer")
    o, to = one(x.c, offer, d.get("id")), d.get("to")
    c, st = one(x.c, candidate, o["cand"]), o["status"]
    v = dict(status=to)
    if to == "Sent For Signature" and st == "Approved":
        v["sent_on"] = clock.today()
        set_stage(x, c, "Offer Released", o["id"])
    elif to == "Signed" and st == "Sent For Signature":
        if (d.get("file") or {}).get("data"):
            v["signed"] = documents.put_file(x, d, "offer:" + o["id"], pdf_only=True)
    elif to == "Accepted" and st in ("Signed", "Sent For Signature"):
        v["done_on"] = clock.today()
        set_stage(x, c, "Offer Accepted", o["id"])
        onboarding.start(x, dict(o, **v), c)
    elif to in ("Declined", "Cancelled") and st in ("Rejected", "Approved", "Sent For Signature", "Signed", "Pending Approval", "Draft"):
        v.update(note=txt(d, "reason", "a reason", 1, 500), done_on=clock.today())
        flow.close(x.c, "offer", o["id"])
        set_stage(x, c, "Offer Declined" if to == "Declined" else "Selected", v["note"])
    else:
        raise Refuse("The offer is not at this step.")
    x.c.execute(update(offer).where(offer.c.id == o["id"]).values(**v))
    audit(x, f"Offer {to.lower()}", o["id"], st, v.get("note") or to)
    return f"Offer {o['id']}: {to.lower()}." + (" Onboarding has started." if to == "Accepted" else " Nothing was sent by HRIntel." if to == "Sent For Signature" else "")


# ── what one person sees ────────────────────────────────────────────────────
def snap(x: Ctx, steps) -> dict:
    c, wide, pay = x.c, x.can["hireAll"], x.can["pay"]
    reqs = {r["id"]: dict(r) for r in c.execute(select(requisition).order_by(requisition.c.id.desc())).mappings()}
    ivs = [dict(r) for r in c.execute(select(interview).order_by(interview.c.on.desc(), interview.c.at.desc())).mappings()]
    seen = {i for i, r in reqs.items() if wide or r["hm"] == x.id or r["by_id"] == x.id or steps.of("requisition", i)["ap"]}
    mine = {i["cand"] for i in ivs if i["by_id"] == x.id}
    cands, ev = [], {}
    for r in c.execute(select(candidate).order_by(candidate.c.id.desc())).mappings():
        if r["req"] in seen or r["id"] in mine or wide:
            o = {k: r[k] for k in ("id", "name", "req", "stage", "src", "company", "cur_desig", "texp", "rexp", "np", "rec_id", "resume", "on", "note")}
            if wide or r["req"] in seen:
                o.update(phone=r["phone"], email=r["email"], dup=r["dup"], emp=r["emp_id"])
            if pay:
                o.update(cctc=r["cctc"], ectc=r["ectc"])
            cands.append(o)
    ids = {o["id"] for o in cands if "phone" in o}
    for r in c.execute(select(candidate_event).order_by(candidate_event.c.id.desc())).mappings():
        if r["cand"] in ids:
            ev.setdefault(r["cand"], []).append([r["at"], r["kind"], r["was"], r["now"], r["note"], x.name(r["by_id"])])
    for o in cands:
        o["ev"] = ev.get(o["id"], [])
    out = dict(
        reqs=[dict({k: v for k, v in r.items() if k != "ctc" or pay}, **steps.of("requisition", i)) for i, r in reqs.items() if i in seen or i in {o["req"] for o in cands}],
        cands=cands, ivs=[i for i in ivs if wide or i["by_id"] == x.id or i["cand"] in ids],
        hiring=dict(stages=STAGES, exits=EXITS, flow=OFFER_FLOW, sources=SOURCES, rounds=ROUNDS, modes=MODES, recs=RECS))
    if pay and wide:
        out["offers"] = [dict({k: r[k] for k in ("id", "cand", "desig", "dept", "doj", "ctc", "mgr", "type", "location", "incentive", "prob", "notice", "status", "tpl_ver", "on",
                                                 "sent_on", "done_on", "signed", "note")}, **steps.of("offer", r["id"]))
                         for r in c.execute(select(offer).order_by(offer.c.id.desc())).mappings()]
    return out


def tasks(x: Ctx, s: dict, add) -> None:
    names = {c["id"]: c["name"] for c in s["cands"]}
    for i in s["ivs"]:
        if i["by_id"] == x.id and i["status"] in OPEN_IV:
            due = i["on"] <= clock.today()
            add("T-" + i["id"], "action", "Pending Interview Feedback" if due else "Interview", f"{i['id']} · {names.get(i['cand'], '')} ({i['round']} round)",
                i["on"], clock.add_days(i["on"], 1) if due else i["on"], "ta-iv" if set(x.letters) & set("DHM") else "ws-iv", {"open": i["id"]})


flow.HOOK.update(requisition=_req_hook, offer=_offer_hook)
ACTIONS = {"req.save": req_save, "req.close": req_close, "cand.save": cand_save, "cand.move": cand_move, "cand.note": cand_note, "iv.save": iv_save, "iv.change": iv_change,
           "iv.feedback": iv_feedback, "offer.save": offer_save, "offer.step": offer_step}
