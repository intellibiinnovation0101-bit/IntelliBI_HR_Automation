"""
================================================================================
  IntelliBI HR Automation — attendance load engine  (common/attendance_loader.py)
  ------------------------------------------------------------------------------
  Copies the attendance tables of the local SQL Server into Google Sheets in the
  HR Drive folder. Pure logic: the SQL source and the Drive sink are passed in,
  so the whole flow is tested offline (tests/test_attendance_loader.py).

  Per configured table (config/attendance_sources.json):

    mode "incremental"  (logs / punches — big, growing tables)
        first run  -> FULL load: the target is cleared and every row written
        later runs -> rows whose watermark column >= last watermark - overlap
                      are read again and UPSERTED by key: new keys appended,
                      changed rows updated in place, unchanged rows skipped
    mode "snapshot"     (masters — employees, departments, shifts, devices)
        every run  -> the whole table is re-read and the target rewritten

  A source may be a wildcard ("dbo.DeviceLogs_*") — e.g. one table per month —
  all matching tables land in ONE target. Big targets can be split one
  spreadsheet per year (partition_by_year). Three lineage columns are added at
  the end of every row: _Source Table, _Row Hash, _Loaded At.

  State (last watermark per source table, when each target was fully loaded)
  is kept in cache/attendance_load_state.json. Deleting it simply makes the
  next run a full load again — always safe, because a full load rewrites.
================================================================================
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from sql_source import to_cell

LINEAGE = ["_Source Table", "_Row Hash", "_Loaded At"]
MAX_CELL = 49_000
BINARY_TYPES = {"image", "varbinary", "binary", "timestamp", "rowversion"}
SHEETS_CELL_LIMIT = 10_000_000
CELL_WARN = 8_000_000


# ─────────────────────────────────────────────────────────────────────────────
#  config
# ─────────────────────────────────────────────────────────────────────────────
@dataclass
class TableSpec:
    source: str
    target: str
    mode: str = "incremental"                 # incremental | snapshot
    watermark_column: str = ""
    key_columns: List[str] = field(default_factory=list)
    partition_by_year: str = ""
    overlap_days: float = 2
    columns: List[str] = field(default_factory=list)
    exclude_columns: List[str] = field(default_factory=list)
    enabled: bool = True

    @staticmethod
    def from_dict(d: dict) -> "TableSpec":
        src = str(d.get("source") or "").strip()
        if not src:
            raise ValueError(f"attendance_sources.json: a table entry has no 'source': {d}")
        tgt = str(d.get("target") or re.sub(r"[_*%]+$", "", src.split(".")[-1]) or src).strip()
        mode = str(d.get("mode") or ("incremental" if d.get("watermark_column") else "snapshot")).strip().lower()
        if mode not in ("incremental", "snapshot"):
            raise ValueError(f"{src}: mode must be 'incremental' or 'snapshot', not {mode!r}")
        if mode == "incremental" and not d.get("watermark_column"):
            raise ValueError(f"{src}: incremental mode needs a 'watermark_column'")
        return TableSpec(source=src, target=tgt, mode=mode,
                         watermark_column=str(d.get("watermark_column") or ""),
                         key_columns=[str(c) for c in (d.get("key_columns") or [])],
                         partition_by_year=str(d.get("partition_by_year") or ""),
                         overlap_days=float(d.get("overlap_days", 2) or 0),
                         columns=[str(c) for c in (d.get("columns") or [])],
                         exclude_columns=[str(c) for c in (d.get("exclude_columns") or [])],
                         enabled=bool(d.get("enabled", True)))


def load_specs(path: str) -> List[TableSpec]:
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh) or {}
    return [TableSpec.from_dict(t) for t in data.get("tables") or [] if isinstance(t, dict)]


# ─────────────────────────────────────────────────────────────────────────────
#  state
# ─────────────────────────────────────────────────────────────────────────────
class LoadState:
    def __init__(self, path: str):
        self.path = path
        self.data = {"targets": {}, "sources": {}}
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as fh:
                    loaded = json.load(fh) or {}
                self.data["targets"] = loaded.get("targets") or {}
                self.data["sources"] = loaded.get("sources") or {}
            except Exception:  # noqa: BLE001 — a corrupt state only means a full load
                pass

    def target(self, name: str) -> dict:
        return self.data["targets"].setdefault(name, {})

    def source(self, name: str) -> dict:
        return self.data["sources"].setdefault(name.lower(), {})

    def save(self):
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.data, fh, indent=2, sort_keys=True)
        os.replace(tmp, self.path)


# ─────────────────────────────────────────────────────────────────────────────
#  helpers
# ─────────────────────────────────────────────────────────────────────────────
def row_hash(cells: List[str]) -> str:
    return hashlib.sha1("\x1f".join(cells).encode("utf-8")).hexdigest()[:16]


def year_of(value) -> str:
    if isinstance(value, (_dt.date, _dt.datetime)):
        return str(value.year)
    m = re.search(r"(19|20)\d{2}", str(value or ""))
    return m.group(0) if m else "Unknown"


def wm_encode(value) -> Tuple[str, str]:
    if isinstance(value, _dt.datetime):
        return "datetime", value.isoformat(sep=" ")
    if isinstance(value, _dt.date):
        return "datetime", _dt.datetime(value.year, value.month, value.day).isoformat(sep=" ")
    if isinstance(value, int) and not isinstance(value, bool):
        return "int", str(value)
    return "str", str(value)


def wm_decode(kind: str, text: str, overlap_days: float):
    """-> (value to compare with, strict '>' ?)."""
    if kind == "datetime":
        return _dt.datetime.fromisoformat(text) - _dt.timedelta(days=overlap_days), False
    if kind == "int":
        return int(text), True
    return text, False


def _greater(a, b) -> bool:
    if b is None:
        return True
    try:
        return a > b
    except TypeError:
        return str(a) > str(b)


@dataclass
class TableResult:
    target: str
    source: str
    mode: str
    rows_read: int = 0
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    wm_from: str = ""
    wm_to: str = ""
    status: str = "OK"
    error: str = ""
    urls: List[str] = field(default_factory=list)


# ─────────────────────────────────────────────────────────────────────────────
#  the loader
# ─────────────────────────────────────────────────────────────────────────────
class AttendanceLoader:
    def __init__(self, source, sink, state: LoadState, folder: List[str], logger, now=None,
                 force_full: bool = False, incremental_only: bool = False):
        self.src, self.sink, self.state, self.folder, self.log = source, sink, state, list(folder), logger
        self.now = now or (lambda: _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        self.force_full, self.incremental_only = force_full, incremental_only
        self._targets: Dict[str, object] = {}
        self._index: Dict[str, Dict[str, Tuple[int, str]]] = {}
        self._nrows: Dict[str, int] = {}

    # ── which columns to read ───────────────────────────────────────────────
    def _cols(self, spec: TableSpec, table: str):
        """Explicit `columns`, else every column except `exclude_columns` and binary ones (photos,
        fingerprints: image / varbinary / binary / timestamp never go to Google Sheets)."""
        if spec.columns:
            return spec.columns
        catalog = getattr(self.src, "columns", None)
        if not callable(catalog):
            return None
        cols = catalog(table)
        drop = {c.lower() for c in spec.exclude_columns}
        keep = [c["name"] for c in cols
                if c["name"].lower() not in drop and c["type"] not in BINARY_TYPES]
        return keep or None

    # ── targets ─────────────────────────────────────────────────────────────
    def _target(self, spec: TableSpec, part: str):
        key = f"{spec.target}|{part}"
        if key not in self._targets:
            if spec.partition_by_year:
                t = self.sink.open_target(self.folder + [spec.target], f"{spec.target} {part}")
            else:
                t = self.sink.open_target(self.folder, spec.target)
            self._targets[key] = t
        return self._targets[key]

    def _key_of(self, spec: TableSpec, rec: Dict[str, str], cells_hash: str) -> str:
        if spec.key_columns:
            return rec.get("_Source Table", "").lower() + "\x1f" + "\x1f".join(rec.get(c, "") for c in spec.key_columns)
        return cells_hash

    def _align(self, t, data_cols: List[str]) -> None:
        """Make sure the target header holds every data column (new ones appended before nothing is lost)."""
        want = [c for c in data_cols if c not in t.header]
        if not t.header:
            self.sink.write_header(t, list(data_cols) + LINEAGE)
        elif want:
            base = [c for c in t.header if c not in LINEAGE]
            self.sink.write_header(t, base + want + [c for c in t.header if c in LINEAGE] +
                                   [c for c in LINEAGE if c not in t.header])
            self.log.info(f"{t.name}: new source column(s) added at the end: {', '.join(want)}")

    def _cells(self, t, rec: Dict[str, str], data_cols: List[str], loaded_at: str) -> Tuple[List[str], str]:
        data = [rec.get(c, "") for c in data_cols]
        h = row_hash([rec.get("_Source Table", "")] + data)
        full = {k: (v if len(v) <= MAX_CELL else v[:MAX_CELL]) for k, v in rec.items()}   # Sheets: 50,000 chars/cell
        full["_Row Hash"] = h
        full["_Loaded At"] = loaded_at
        return [full.get(c, "") for c in t.header], h

    def _load_index(self, spec: TableSpec, t) -> Dict[str, Tuple[int, str]]:
        k = t.key
        if k in self._index:
            return self._index[k]
        grid = self.sink.read_all(t)
        idx: Dict[str, Tuple[int, str]] = {}
        if grid:
            t.header = list(grid[0])
            data_cols = [c for c in t.header if c not in LINEAGE]
            for i, r in enumerate(grid[1:], start=2):
                rec = {h: (r[j] if j < len(r) else "") for j, h in enumerate(t.header)}
                h = rec.get("_Row Hash") or row_hash([rec.get("_Source Table", "")] +
                                                     [rec.get(c, "") for c in data_cols])
                idx[self._key_of(spec, rec, h)] = (i, h)
        else:
            t.header = []
        self._index[k] = idx
        self._nrows[k] = len(grid)
        return idx

    # ── public ──────────────────────────────────────────────────────────────
    def run(self, specs: List[TableSpec]) -> List[TableResult]:
        results: List[TableResult] = []
        for spec in specs:
            if not spec.enabled:
                continue
            try:
                tables = self.src.match_tables(spec.source) if any(ch in spec.source for ch in "*%") \
                    else [spec.source if "." in spec.source else "dbo." + spec.source]
                if not tables:
                    raise RuntimeError(f"no table matches {spec.source!r}")
                tstate = self.state.target(spec.target)
                full = spec.mode == "snapshot" or self.force_full or not tstate.get("full_loaded_at")
                if full and spec.mode == "incremental" and self.incremental_only:
                    raise RuntimeError("never fully loaded; run once without --incremental-only")
                if full:
                    results.extend(self._full(spec, tables))
                else:
                    for tb in tables:
                        results.append(self._incremental(spec, tb))
            except Exception as e:  # noqa: BLE001 — one table failing never stops the others
                self.log.error(f"[{spec.target}] FAILED: {e}", exc_info=True)
                results.append(TableResult(spec.target, spec.source, "error", status="FAILED", error=str(e)[:500]))
        return results

    # ── full load ───────────────────────────────────────────────────────────
    def _full(self, spec: TableSpec, tables: List[str]) -> List[TableResult]:
        loaded_at = self.now()
        mode = "snapshot" if spec.mode == "snapshot" else "full"
        self.log.info(f"[{spec.target}] {mode.upper()} load from {len(tables)} table(s)")
        cleared: set = set()
        results = []
        for tb in tables:
            res = TableResult(spec.target, tb, mode)
            header, rows = self.src.stream(tb, self._cols(spec, tb))
            data_cols = list(header)
            wm_max = None
            wi = header.index(spec.watermark_column) if spec.watermark_column in header else -1
            pi = header.index(spec.partition_by_year) if spec.partition_by_year in header else -1
            if spec.watermark_column and wi < 0:
                raise RuntimeError(f"{tb}: watermark column {spec.watermark_column!r} not found")
            buf: Dict[str, List[List[str]]] = {}

            def flush():
                for part, rws in buf.items():
                    t = self._target(spec, part)
                    if rws:
                        self.sink.append(t, rws)
                buf.clear()

            pending = 0
            for raw in rows:
                part = year_of(raw[pi]) if pi >= 0 else "all"
                t = self._target(spec, part)
                if t.key not in cleared:
                    self.sink.clear_and_write(t, data_cols + LINEAGE, [])
                    self._index[t.key] = {}
                    self._nrows[t.key] = 1
                    cleared.add(t.key)
                self._align(t, data_cols)
                rec = {h: to_cell(v) for h, v in zip(header, raw)}
                rec["_Source Table"] = tb
                cells, h = self._cells(t, rec, data_cols, loaded_at)
                buf.setdefault(part, []).append(cells)
                # keep the row index current, so an incremental run in this same process upserts
                self._nrows[t.key] = self._nrows.get(t.key, 1) + 1
                self._index.setdefault(t.key, {})[self._key_of(spec, rec, h)] = (self._nrows[t.key], h)
                pending += 1
                res.rows_read += 1
                res.inserted += 1
                if wi >= 0 and raw[wi] is not None and _greater(raw[wi], wm_max):
                    wm_max = raw[wi]
                if pending >= 5000:
                    flush()
                    pending = 0
            flush()
            if not res.rows_read and pi < 0:
                # an empty table still gets its (empty) target with a header, so a
                # snapshot of a table that became empty never leaves stale rows behind
                t = self._target(spec, "all")
                if t.key not in cleared:
                    self.sink.clear_and_write(t, data_cols + LINEAGE, [])
                    self._index[t.key] = {}
                    self._nrows[t.key] = 1
                    cleared.add(t.key)
            if wm_max is not None:
                kind, text = wm_encode(wm_max)
                self.state.source(tb).update(wm_type=kind, watermark=text)
                res.wm_to = text
            self.state.source(tb)["last_loaded_at"] = loaded_at
            res.urls = sorted({self.sink.url(self._targets[k]) for k in self._targets if k.startswith(spec.target + "|")})
            self.log.info(f"[{spec.target}] {tb}: {res.rows_read} row(s) written")
            results.append(res)
        self.state.target(spec.target)["full_loaded_at"] = loaded_at
        self.state.save()
        self._warn_size(spec)
        return results

    # ── incremental ─────────────────────────────────────────────────────────
    def _incremental(self, spec: TableSpec, tb: str) -> TableResult:
        loaded_at = self.now()
        res = TableResult(spec.target, tb, "incremental")
        st = self.state.source(tb)
        where_from, strict = None, False
        if st.get("watermark"):
            where_from, strict = wm_decode(st.get("wm_type", "str"), st["watermark"], spec.overlap_days)
            res.wm_from = st["watermark"]
        header, rows = self.src.stream(tb, self._cols(spec, tb), spec.watermark_column, where_from, strict)
        data_cols = list(header)
        wi = header.index(spec.watermark_column) if spec.watermark_column in header else -1
        if wi < 0:
            raise RuntimeError(f"{tb}: watermark column {spec.watermark_column!r} not found")
        pi = header.index(spec.partition_by_year) if spec.partition_by_year in header else -1
        wm_max = None
        appends: Dict[str, List[List[str]]] = {}
        updates: Dict[str, Dict[int, List[str]]] = {}
        for raw in rows:
            res.rows_read += 1
            part = year_of(raw[pi]) if pi >= 0 else "all"
            t = self._target(spec, part)
            idx = self._load_index(spec, t)
            self._align(t, data_cols)
            rec = {h: to_cell(v) for h, v in zip(header, raw)}
            rec["_Source Table"] = tb
            cells, h = self._cells(t, rec, data_cols, loaded_at)
            k = self._key_of(spec, rec, h)
            if k in idx:
                rownum, old = idx[k]
                if old == h:
                    res.unchanged += 1
                else:
                    updates.setdefault(t.key, {})[rownum] = cells
                    idx[k] = (rownum, h)
                    res.updated += 1
            else:
                appends.setdefault(t.key, []).append(cells)
                self._nrows[t.key] = self._nrows.get(t.key, 1) + 1
                idx[k] = (self._nrows[t.key], h)
                res.inserted += 1
            if raw[wi] is not None and _greater(raw[wi], wm_max):
                wm_max = raw[wi]
        by_key = {t.key: t for t in self._targets.values()}
        for tk, rws in updates.items():
            self.sink.update_rows(by_key[tk], rws)
        for tk, rws in appends.items():
            self.sink.append(by_key[tk], rws)
        if wm_max is not None:
            kind, text = wm_encode(wm_max)
            prev = st.get("watermark")
            if not prev or _greater(wm_decode(kind, text, 0)[0], wm_decode(st.get("wm_type", kind), prev, 0)[0]):
                st.update(wm_type=kind, watermark=text)
        res.wm_to = st.get("watermark", "")
        st["last_loaded_at"] = loaded_at
        self.state.save()
        res.urls = sorted({self.sink.url(by_key[k]) for k in set(updates) | set(appends)})
        self.log.info(f"[{spec.target}] {tb}: read {res.rows_read}, inserted {res.inserted}, "
                      f"updated {res.updated}, unchanged {res.unchanged} (since {res.wm_from or 'start'})")
        self._warn_size(spec)
        return res

    def _warn_size(self, spec: TableSpec):
        for k, t in self._targets.items():
            if not k.startswith(spec.target + "|"):
                continue
            cells = self._nrows.get(t.key, 0) * max(1, len(t.header))
            if cells > CELL_WARN:
                self.log.warning(f"{t.name}: ~{cells:,} cells, close to Google Sheets' {SHEETS_CELL_LIMIT:,} "
                                 f"limit. Set partition_by_year for {spec.target} in attendance_sources.json.")
