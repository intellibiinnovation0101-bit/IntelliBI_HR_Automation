"""pyOnboardingSync: cleaning and matching (made-up people, no real data)."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("onb", ROOT / "hr_data_collection" / "pyOnboardingSync.py")
onb = importlib.util.module_from_spec(spec)
sys.argv = ["x"]
spec.loader.exec_module(onb)


def sheet(name, **kw):
    r = {"Full Name (As per Government ID)": name, "Mobile Number": kw.get("phone", ""), "Personal Email ID": kw.get("mail", ""),
         "Official IntelliBI Email ID": kw.get("office", ""), "Joining Date": kw.get("doj", "8/5/2026"), "Date of Birth": "5/16/2002",
         "Designation": kw.get("desig", " seo executive "), "Employment Type": kw.get("type", "Full-Time"),
         "Alternative Mobile Number": "Na", "Is Active Employee (Y/N)": kw.get("active", ""), "IFSC Code": " sbin0001234 "}
    return onb.clean_row(r)


def test_cleaning():
    assert onb.clean_name("  priya   SURESH naik ") == "Priya Naik"
    assert onb.clean_name("Pathan Arshkhan") == "Pathan Arshkhan"
    assert onb.clean_phone("+91 95796 53151") == "9579653151" and onb.clean_phone("Na") == "" and onb.clean_phone("12345") == ""
    assert onb.clean_email(" Some.One@Gmail.COM ") == "some.one@gmail.com" and onb.clean_email("-") == ""
    assert onb.clean_date("5/26/2025") == "2025-05-26" and onb.clean_date("unavailable") == ""
    assert onb.clean_title(" seo executive ") == "SEO Executive" and onb.clean_title("HR / operations executive") == "HR / Operations Executive"
    r = sheet("ravi kumar sharma", phone="+91 98765 43210", type="Internship")
    assert r["Employee Name"] == "Ravi Sharma" and r["Employment Type"] == "Intern" and r["IFSC"] == "SBIN0001234" and r["Date Of Birth"] == "2002-05-16"


def test_merge_keeps_confirmed_values_and_lists_the_rest():
    base = [{"Employee Name": "Ravi Kumar Sharma", "Designation": "Sales Manager", "Biometric ID": "7", "Joining Date": "2026-09-01",
             "Contact Number": "", "Branch": "Pune"},
            {"Employee Name": "Asha Patil", "Designation": "HR", "Contact Number": "9000000001"}]
    rows, review = onb.merge(base, [
        sheet("Ravi Kumar Sharma", phone="98765 43210", desig="sales executive", office="ravi.sharma@x.in"),   # same name: filled
        sheet("asha s patil", phone="+91 90000 00001"),                                                      # same mobile: matched
        sheet("Meena Joshi"),                                                                                  # new: confirm first
        sheet("Kiran Rao", active="N"),                                                                        # inactive
        sheet("Asha Deshmukh")], {"kiran rao"}, set())                                                        # shares a first name
    ravi = rows[0]
    assert ravi["Employee Name"] == "Ravi Sharma" and ravi["Designation"] == "Sales Manager" and ravi["Biometric ID"] == "7"
    assert ravi["Contact Number"] == "9876543210" and ravi["Official Email"] == "ravi.sharma@x.in"
    assert len(rows) == 2
    what = {(w, n) for w, n, _ in review}
    assert ("Kept the confirmed value", "Ravi Sharma") in what and ("New person - confirm first", "Meena Joshi") in what
    assert ("Inactive - not added", "Kiran Rao") in what and ("Doubtful match - not merged", "Asha Deshmukh") in what
    rows, review = onb.merge(base, [sheet("Meena Joshi", desig="x")], set(), {"meena joshi"})
    assert ("New person - Department needed", "Meena Joshi") in {(w, n) for w, n, _ in review}
    m = sheet("Meena Joshi")
    m["Department"] = "Sales"
    rows, review = onb.merge(base, [m], set(), {"meena joshi"})
    assert rows[-1]["Employee Name"] == "Meena Joshi" and rows[-1]["Branch"] == "Pune"


def test_csv_saved_by_excel_is_refused(tmp_path):
    import pytest
    head = "Full Name (As per Government ID),Account Number,Mobile Number\n"
    for body, enc, why in [("Ravi — Sharma,12345678901234,9876543210\n", "cp1252", "not the file Google Sheets gives"),
                           ("Ravi Sharma,1.23457E+13,9876543210\n", "utf-8", r"1\.23E\+13"), ("", "utf-8", "not the onboarding")]:
        f = tmp_path / "x.csv"
        f.write_bytes((head if body or why != "not the onboarding" else "a,b\n").encode(enc) + body.encode(enc))
        with pytest.raises(SystemExit, match=why):
            onb.read_csv(str(f))
    with pytest.raises(SystemExit, match="No CSV"):
        onb.read_csv("")
    f.write_text(head + "Ravi Sharma,12345678901234,9876543210\n", encoding="utf-8")
    assert onb.read_csv(str(f))[0]["Account Number"] == "12345678901234"
