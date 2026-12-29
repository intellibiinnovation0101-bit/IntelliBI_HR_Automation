"""HRIntel documents (28-Dec-2026): the IntelliBI letterhead, the import of documents issued earlier, and that every employee still sees
their own documents after the upgrade of a database made before these changes. Offline, like test_hrintel.py."""
import base64
import hashlib
import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert, select, text, update
from test_hrintel import H, World, srv, w  # noqa: F401 — fixtures
from test_hrintel_modules import approve, snap
from hrintel import clock, doc_import, letters, pdfbrand
from hrintel.access import Forbidden, Refuse
from hrintel.documents import get_file, render
from hrintel.schema import app_user, document, import_item, open_engine, stored_file
from hrintel.security import hash_password
from hrintel.server import create


def pdf_bytes(*lines):
    return letters.pdf("Co", [{"k": "p", "t": t} for t in lines] or [{"k": "p", "t": "x"}])


def b64(data):
    return base64.b64encode(data).decode()


def f(name, data):
    return dict(name=name, data=b64(data))


# ── the letterhead ──────────────────────────────────────────────────────────
def test_letterhead_pdf_is_a_valid_a4_with_logo_details_and_page_numbers():
    pypdf = pytest.importorskip("pypdf")             # not installed on every PC: then this check is skipped
    body = [{"k": "p", "t": "Date: 28 Dec 2026"}, {"k": "p", "t": "Subject: Salary revision"}, {"k": "p", "t": "Your CTC is ₹3,00,000 per year."}] + [{"k": "p", "t": "More text. " * 60}] * 14
    data = letters.pdf("IntelliBI", body, "DOC-0001 · v1")
    r = pypdf.PdfReader(io.BytesIO(data))
    assert len(r.pages) >= 2 and [round(float(v)) for v in r.pages[0].mediabox[2:]] == [595, 842]
    t = r.pages[0].extract_text()
    assert "₹3,00,000" in t and "Page 1 of" in t and "Wakad" in t and "U62099PN2023PTC223075" in t and "DOC-0001" in t
    assert "Page 2 of" in r.pages[1].extract_text()
    assert "/FontFile2" in data.decode("latin-1")                                       # the fonts are embedded


def test_letterhead_falls_back_to_the_plain_layout_when_a_font_is_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(pdfbrand, "FONTS", tmp_path)
    data = letters.pdf("IntelliBI", [{"k": "p", "t": "Hello"}], "DOC-0001")
    assert data.startswith(b"%PDF") and b"IntelliBI" not in data[:0] and not pdfbrand.assets_ok()


def test_profile_can_be_changed_in_config_and_unknown_keys_are_ignored():
    p = pdfbrand.profile({"letterhead": {"phone": "123", "bogus": "x", "gst": ""}})
    assert p["phone"] == "123" and p["gst"] == "" and "bogus" not in p and p["cin"].startswith("U62099")


# ── documents made before this release stay with their employees ────────────────────────────────────────────
@pytest.fixture
def old(tmp_path, w):
    """A database in the format of the previous release (no source/issue-date/checksum/frozen columns, no import tables) holding papers of two employees."""
    body = json.dumps([{"k": "p", "t": "Dear Emp, you are confirmed."}])
    w.engine.dispose()
    eng = open_engine(f"sqlite:///{(tmp_path / 't.db').as_posix()}")
    with eng.begin() as c:
        for col in ("src", "issued_on", "sha", "frozen"):
            c.execute(text(f"ALTER TABLE document DROP COLUMN {col}"))
        c.execute(text("DROP TABLE import_item"))
        c.execute(text("DROP TABLE import_batch"))
        rows = [("DOC-0001", "IBI-0004", "Confirmation Letter", "Confirmation Letter", "", "Published", "2026-01-05", 0, 0, body, 0),
                ("DOC-0002", "IBI-0004", "Salary Slip", "Salary Slip Nov 2026", "2026-11", "Published", "2026-12-01", 0, 1, body, 0),
                ("DOC-0003", "IBI-0004", "Warning Letter", "Warning Letter", "", "Approved", "2026-12-02", 1, 0, body, 0),      # not published: the employee must not see it
                ("DOC-0004", "IBI-0004", "Form 16", "Form 16 – FY 2025-26", "FY 2025-26", "Published", "2026-04-01", 0, 1, "", 0),
                ("DOC-0005", "IBI-0005", "Confirmation Letter", "Confirmation Letter", "", "Published", "2026-01-06", 0, 0, body, 0)]
        for i, e, t, n, p, st, on, res, pay, b, fl in rows:
            c.execute(text('INSERT INTO document (id, emp_id, type, name, period, status, "on", restricted, pay, body, file, tpl_ver, by_id, pub_on, note) '
                           'VALUES (:i, :e, :t, :n, :p, :st, :on, :res, :pay, :b, :fl, 0, :by, :pub, "")'), dict(i=i, e=e, t=t, n=n, p=p, st=st, on=on, res=res, pay=pay, b=b, fl=fl or None,
                                                                                                                     by="IBI-0002", pub=on if st == "Published" else ""))
    eng.dispose()
    app = create({"database_url": f"sqlite:///{(tmp_path / 't.db').as_posix()}", "attendance_source": "none"}, tmp_path, worker=False)         # the upgrade runs here
    with app.state.h.engine.begin() as c:
        c.execute(update(app_user).values(hash=hash_password("Passw0rd")))
        fid = c.execute(insert(stored_file).values(ref="doc:DOC-0004", name="Form16.pdf", mime="application/pdf", size=9, data=app.state.h.keys.encrypt_bytes(pdf_bytes("Form 16")),
                                                    by_id="IBI-0007", at="2026-04-01 10:00:00")).inserted_primary_key[0]
        c.execute(update(document).where(document.c.id == "DOC-0004").values(file=fid))

    def client(who=""):
        cl = TestClient(app, headers=H, raise_server_exceptions=False)
        if who:
            assert cl.post("/api/login", json=dict(email=who + "@x.in", password="Passw0rd")).status_code == 200
        return cl
    client.app = app
    return client


def test_upgrade_adds_the_new_columns_without_touching_old_documents(old):
    with old.app.state.h.engine.connect() as c:
        cols = {r[1] for r in c.execute(text("PRAGMA table_info(document)"))}
        rows = {r["id"]: dict(r) for r in c.execute(select(document)).mappings()}
    assert {"src", "issued_on", "sha", "frozen"} <= cols and len(rows) == 5
    assert rows["DOC-0001"]["status"] == "Published" and rows["DOC-0001"]["src"] == "" and rows["DOC-0001"]["frozen"] is None and rows["DOC-0001"]["on"] == "2026-01-05"


def test_each_employee_still_sees_exactly_their_own_published_documents(old):
    mine = {d["id"]: d for d in old("emp").get("/api/snap").json()["docs"]}
    assert set(mine) == {"DOC-0001", "DOC-0002", "DOC-0004"}                             # the draft warning is not shown; nobody else's paper is
    assert mine["DOC-0001"]["src"] == "generated" and mine["DOC-0004"]["src"] == "uploaded" and mine["DOC-0004"]["file"]
    assert {d["id"] for d in old("other").get("/api/snap").json()["docs"]} == {"DOC-0005"}


def test_old_documents_download_for_their_owner_only_and_stay_the_same_afterwards(old):
    emp = old("emp")
    first = emp.get("/api/pdf/doc/DOC-0001")
    assert first.status_code == 200 and first.content.startswith(b"%PDF")
    assert emp.get("/api/pdf/doc/DOC-0001").content == first.content                      # kept as published: the second download is the same file
    assert emp.get("/api/pdf/doc/DOC-0002").status_code == 200
    assert emp.get("/api/pdf/doc/DOC-0003").status_code in (403, 404)                      # still a draft
    fid = old("emp").get("/api/snap").json()["docs"]
    fid = next(d["file"] for d in fid if d["id"] == "DOC-0004")
    assert emp.get(f"/api/file/{fid}").content.startswith(b"%PDF")
    for who in ("other", "mgr"):                                                           # a colleague or a manager cannot open another person's paper
        c = old(who)
        assert c.get("/api/pdf/doc/DOC-0001").status_code in (403, 404) and c.get(f"/api/file/{fid}").status_code in (403, 404)
        assert c.get("/api/view/doc/DOC-0002").status_code in (403, 404)
    assert old().get("/api/pdf/doc/DOC-0001").status_code == 401
    assert old("hr").get("/api/pdf/doc/DOC-0001").status_code == 200                       # HR keeps its own access


# ── import of documents issued earlier ──────────────────────────────────────
def batch(w, n=2):
    with w.engine.connect() as c:
        return [dict(r) for r in c.execute(select(import_item).order_by(import_item.c.id)).mappings()]


def test_only_director_and_hr_head_can_import(w):
    for n in (3, 4, 5, 7):
        with pytest.raises(Forbidden):
            w.do(n, "docimp.add", file=f("a.pdf", pdf_bytes()))


def test_import_matches_reviews_and_keeps_the_file_byte_for_byte(w):
    raw = pdf_bytes("Offer letter issued in 2025")
    r = w.do(2, "docimp.add", file=f("IBI-0004 Offer Letter 02-01-2025.pdf", raw))
    w.do(2, "docimp.add", batch=r["batch"], file=f("scan0001.pdf", pdf_bytes("unknown")))
    items = batch(w)
    assert [(i["emp_id"], i["type"], i["issued_on"], i["state"]) for i in items] == [("IBI-0004", "Offer Letter", "2025-01-02", "Matched"), ("", "", "", "Choose")]
    with pytest.raises(Refuse, match="still need a choice"):
        w.do(2, "docimp.commit", batch=r["batch"])
    w.do(2, "docimp.item", id=items[1]["id"], skip=True)
    assert w.get(select(document)) == []                                                  # nothing exists before the review is confirmed
    w.do(2, "docimp.commit", batch=r["batch"], publish=True)
    d = w.get(select(document))[0]
    assert (d["emp_id"], d["type"], d["status"], d["src"], d["issued_on"], d["on"], d["pay"]) == ("IBI-0004", "Offer Letter", "Published", "imported", "2025-01-02", "2025-01-02", 1)
    assert d["sha"] == hashlib.sha256(raw).hexdigest()
    with w.engine.begin() as c:
        name, mime, data = get_file(w.x(c, 4), d["file"])
        assert data == raw and mime == "application/pdf"                                  # the owner opens the original bytes
        with pytest.raises(Forbidden):
            get_file(w.x(c, 5), d["file"])
        with pytest.raises(Refuse):
            render(w.x(c, 4), "doc", d["id"])                                              # an imported file is never redrawn
    stored = w.get(select(stored_file))[0]["data"]
    assert raw not in stored and b"%PDF" not in stored                                      # encrypted at rest
    assert [x["src"] for x in snap(w, 4)["docs"]] == ["imported"] and snap(w, 5)["docs"] == []
    assert not any(i["data"] for i in batch(w))                                            # the working copies are emptied


def test_import_without_publish_waits_for_hr_and_the_employee_sees_it_only_after_publication(w):
    r = w.do(2, "docimp.add", file=f("IBI-0004 Experience 2025-06-30.pdf", pdf_bytes("exp")))
    w.do(2, "docimp.commit", batch=r["batch"], publish=False)
    assert snap(w, 4)["docs"] == [] and [x["status"] for x in snap(w, 2)["docs"]] == ["Approved"]
    w.do(2, "doc.step", id="DOC-0001", to="Published")
    assert [x["type"] for x in snap(w, 4)["docs"]] == ["Experience Letter"]


def test_import_blocks_a_second_copy_wrong_files_and_other_peoples_batches(w):
    raw = pdf_bytes("slip")
    r = w.do(2, "docimp.add", file=f("IBI-0004 Salary Slip Nov-26.pdf", raw))
    assert batch(w)[0]["period"] == "2026-11" and batch(w)[0]["issued_on"] == "2026-11-30"
    w.do(2, "docimp.commit", batch=r["batch"], publish=True)
    r2 = w.do(2, "docimp.add", file=f("IBI-0004 Salary Slip Nov-26 copy.pdf", raw))
    assert [i["state"] for i in batch(w)][-1] == "Duplicate"
    with pytest.raises(Refuse):
        w.do(2, "docimp.commit", batch=r2["batch"])
    with pytest.raises(Refuse):
        w.do(2, "docimp.add", file=f("virus.pdf", b"MZ program"))
    with pytest.raises(Refuse):
        w.do(2, "docimp.add", file=f("x.docx", b"PK\x03\x04"))
    with pytest.raises(Refuse):
        w.do(1, "docimp.add", batch=r2["batch"], file=f("a.pdf", raw))                    # another person's open batch
    w.do(2, "docimp.cancel", batch=r2["batch"])
    assert len(w.get(select(document))) == 1


def test_zip_and_index_sheet_and_choice_of_a_missing_employee(w):
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("2025/IBI-0004 Hike Letter 01-04-2025.pdf", pdf_bytes("hike"))
        zf.writestr("scan2.pdf", pdf_bytes("other"))
        zf.writestr("notes.txt", "ignore")
        zf.writestr("__MACOSX/._x.pdf", "ignore")
    r = w.do(2, "docimp.add", file=f("old.zip", z.getvalue()))
    items = batch(w)
    assert [i["name"] for i in items] == ["IBI-0004 Hike Letter 01-04-2025.pdf", "scan2.pdf"] and items[0]["state"] == "Matched"
    w.do(2, "docimp.add", batch=r["batch"], file=f("index.csv", b"File,Employee,Type,Date\nscan2.pdf,IBI-0005,Promotion Letter,15-07-2025\n"))
    second = batch(w)[1]
    assert (second["emp_id"], second["type"], second["issued_on"], second["state"]) == ("IBI-0005", "Promotion Letter", "2025-07-15", "Matched")
    w.do(2, "docimp.item", id=second["id"], emp="IBI-0003")
    assert batch(w)[1]["emp_id"] == "IBI-0003"
    with pytest.raises(Refuse):
        w.do(2, "docimp.item", id=second["id"], emp="IBI-9999")
    w.do(2, "docimp.commit", batch=r["batch"], publish=True)
    assert sorted((d["emp_id"], d["type"]) for d in w.get(select(document))) == [("IBI-0003", "Promotion Letter"), ("IBI-0004", "Hike Letter")]


def test_a_payroll_report_with_several_employees_is_split_by_page(w):
    pytest.importorskip("pypdf")
    from fpdf import FPDF
    p = FPDF()
    for emp in ("IBI-0004", "IBI-0004", "IBI-0005"):
        p.add_page()
        p.set_font("Helvetica", size=12)
        p.cell(0, 10, f"Salary Payslip Report Jan-26 Employee ID {emp}")
    r = w.do(2, "docimp.add", file=f("Salary Payslip Report Jan-26.pdf", bytes(p.output())))
    items = batch(w)
    assert [(i["emp_id"], i["type"], i["period"], i["state"]) for i in items] == [("IBI-0004", "Salary Slip", "2026-01", "Matched"), ("IBI-0005", "Salary Slip", "2026-01", "Matched")]
    assert items[0]["page"] == "pages 1-2" and items[1]["page"] == "page 3"
    w.do(2, "docimp.commit", batch=r["batch"], publish=True)
    assert sorted(d["emp_id"] for d in w.get(select(document))) == ["IBI-0004", "IBI-0005"]
