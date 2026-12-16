"""pyAttendanceSqlLoad.main() in --dry-run, with the SQL source faked (checks the wiring, lock and run log)."""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "common"))
sys.path.insert(0, str(ROOT / "hr_data_collection"))


def test_dry_run_main(tmp_path, monkeypatch):
    import paths
    for name in ("CACHE_DIR", "OUTPUT_EXPORTS_DIR", "LOGS_DIR", "CONFIG_DIR"):
        monkeypatch.setattr(paths, name, tmp_path / name.lower())
        (tmp_path / name.lower()).mkdir()
    (tmp_path / "config_dir" / "attendance_sources.json").write_text(json.dumps({"tables": [
        {"source": "dbo.DeviceLogs", "watermark_column": "LogDate", "key_columns": ["Id"]}]}))
    import pyAttendanceSqlLoad as m
    from test_attendance_loader import FakeSource

    class Src(FakeSource):
        def __init__(self, cfg):
            super().__init__({"dbo.DeviceLogs": (["Id", "LogDate"], [[1, dt.datetime(2026, 12, 1)]])})
        def connect(self): return self
        def close(self): pass
        def server_info(self): return {"server": "S", "version": "10.50", "edition": "Express", "database": "d", "driver": "x"}

    monkeypatch.setattr(m, "SqlSource", Src)
    assert m.main(["--dry-run"]) == 0
    out = tmp_path / "output_exports_dir" / "drive_preview"
    assert (out / "01 Raw Data" / "SQL Server Attendance" / "DeviceLogs.csv").exists()
    log = (out / "06 Logs" / "HR Attendance Load Log.csv").read_text()
    assert "Run ID" in log and "DeviceLogs" in log and ",full," in log
    assert m.main(["--dry-run"]) == 0                       # second run: incremental
    assert ",incremental," in (out / "06 Logs" / "HR Attendance Load Log.csv").read_text()
    assert not (tmp_path / "cache_dir" / "pyAttendanceSqlLoad.lock").exists()
