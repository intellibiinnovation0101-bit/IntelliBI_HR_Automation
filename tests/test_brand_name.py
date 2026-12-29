"""28-Dec-2026: the company name is IntelliBI wherever a person reads it."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hrintel_app"))

from sqlalchemy import create_engine, insert, select  # noqa: E402

from hrintel import schema  # noqa: E402
from hrintel.brand import brand_name  # noqa: E402


def test_only_the_stand_alone_word_is_changed():
    assert brand_name("Intellibi Director") == "IntelliBI Director"
    assert brand_name("INTELLIBI Innovations") == "IntelliBI Innovations"
    assert brand_name("Intelli BI team") == "IntelliBI team"
    assert brand_name("IntelliBI") == "IntelliBI"
    for keep in ("info@intellibiinnovationstechnologies.in", "hr.intellibi.internal", "https://crm.intellibi.internal/x", "intellibi_app", ""):
        assert brand_name(keep) == keep
    assert brand_name(None) is None


def test_an_old_employee_record_is_corrected_once_when_the_database_opens(tmp_path):
    url = f"sqlite:///{tmp_path / 'h.db'}"
    eng = create_engine(url, future=True)
    schema.md.create_all(eng)
    cols = {c.name for c in schema.employee.columns if not c.nullable and c.default is None and c.server_default is None}
    row = {c: "x" for c in cols}
    row.update(id="IBI-0001", name="Intellibi Director", email="a@b.c")
    with eng.begin() as c:
        c.execute(insert(schema.employee).values(**row))
    eng.dispose()
    eng = schema.open_engine(url)
    with eng.begin() as c:
        assert c.execute(select(schema.employee.c.name)).scalar() == "IntelliBI Director"
    assert schema.brand_names(eng) == 0                      # nothing left to change
