"""HRIntel reads the new punches straight after each attendance load, not only every refresh_minutes."""
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "common"), str(ROOT / "hrintel_app")]
from hrintel.server import App  # noqa: E402


def test_reads_right_after_an_attendance_load(tmp_path):
    h = App({"database_url": f"sqlite:///{(tmp_path / 't.db').as_posix()}", "attendance_source": "none",
             "refresh_minutes": 60}, tmp_path)
    runs = []
    h.daily = lambda: None
    h.refresh = lambda: runs.append(time.time())
    h.poll = 0.05
    t = threading.Thread(target=h.work, daemon=True)
    t.start()
    try:
        for _ in range(100):
            if runs:
                break
            time.sleep(0.02)
        assert len(runs) == 1                                   # the first turn at start-up
        time.sleep(0.2)
        assert len(runs) == 1                                   # nothing new: waits for the hour
        (tmp_path / "cache").mkdir()
        (tmp_path / "cache" / "attendance_load.done").write_text("2026-12-22 18:00:10")
        for _ in range(100):
            if len(runs) == 2:
                break
            time.sleep(0.02)
        assert len(runs) == 2                                   # the load was picked up at once
    finally:
        h.stop.set()
        t.join(5)
