"""
================================================================================
  IntelliBI HR Automation — Layer 1 helper
  pySqlDiscover.py — what is in the local SQL Server attendance database?
  ------------------------------------------------------------------------------
  Read-only. Connects with config/config.yaml › sql_server and writes:

    output/exports/sql_discovery_<db>_<time>.md    tables, row counts, columns,
                                                   primary keys, date ranges
    output/exports/sql_discovery_<db>_<time>.json  the same, machine-readable
    output/exports/attendance_sources.suggested.json
                                                   a starting point for
                                                   config/attendance_sources.json

  With no database in config.yaml it only lists the databases on the server.

  Usage (from the project root):
      python hr_data_collection\\pySqlDiscover.py
      python hr_data_collection\\pySqlDiscover.py --database eTimeTrackLite1
================================================================================
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import _bootstrap  # noqa: E402,F401

import config_loader  # noqa: E402
import paths  # noqa: E402
from logging_utils import get_logger  # noqa: E402
from sql_source import SqlSource, to_cell  # noqa: E402

DATE_TYPES = {"datetime", "datetime2", "smalldatetime", "date", "datetimeoffset"}
INT_TYPES = {"int", "bigint"}
LOG_HINT = re.compile(r"(log|punch|attend|inout|in_out|swipe|transaction|raw)", re.I)
TIME_HINT = re.compile(r"(date|time|stamp|punch|logged|created|modified|updated)", re.I)
BIG_TABLE_ROWS = 200_000


def suggest(table: str, cols: list, pk: list, rows: int) -> dict:
    date_cols = [c["name"] for c in cols if c["type"] in DATE_TYPES]
    preferred = sorted(date_cols, key=lambda n: (not TIME_HINT.search(n), not re.search("modif|updat", n, re.I)))
    ident = [c["name"] for c in cols if c["identity"] and c["type"] in INT_TYPES]
    is_log = bool(LOG_HINT.search(table)) or rows >= 50_000
    entry = {"source": table, "target": re.sub(r"_\d{1,2}_\d{4}$", "", table.split(".")[-1])}
    if is_log and (preferred or ident):
        entry["mode"] = "incremental"
        entry["watermark_column"] = preferred[0] if preferred else ident[0]
        entry["key_columns"] = pk or ident or []
        entry["overlap_days"] = 2 if preferred else 0
        if preferred and rows >= BIG_TABLE_ROWS:
            entry["partition_by_year"] = preferred[0]
    else:
        entry["mode"] = "snapshot"
        entry["key_columns"] = pk
    return entry


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="List what the attendance SQL Server database contains (read-only).")
    ap.add_argument("--database", default="", help="database to inspect (default: sql_server.database)")
    args = ap.parse_args(argv)
    log = get_logger("pySqlDiscover")

    cfg = dict(config_loader.get("sql_server", {}) or {})
    if args.database:
        cfg["database"] = args.database
    src = SqlSource(cfg)
    src.connect()
    info = src.server_info()
    log.info(f"Connected: {info['server']} SQL Server {info['version']} {info['edition']} via {info['driver']}")
    dbs = src.databases()
    log.info(f"User databases: {', '.join(dbs) or '(none)'}")
    stamp = time.strftime("%Y%m%d_%H%M%S")
    out = paths.OUTPUT_EXPORTS_DIR

    if not cfg.get("database"):
        log.info("No database chosen. Set sql_server.database in config/config.yaml (or pass --database) and run again.")
        (out / f"sql_discovery_databases_{stamp}.json").write_text(json.dumps({"server": info, "databases": dbs},
                                                                              indent=2), encoding="utf-8")
        return 0

    tables = []
    for t in src.tables():
        cols = src.columns(t)
        pk = src.primary_key(t)
        rows = src.row_count(t)
        ranges = {}
        for c in cols:
            if c["type"] in DATE_TYPES and rows:
                try:
                    lo, hi = src.min_max(t, c["name"])
                    ranges[c["name"]] = [to_cell(lo), to_cell(hi)]
                except Exception as e:  # noqa: BLE001
                    ranges[c["name"]] = [f"error: {e}", ""]
        tables.append({"table": t, "rows": rows, "primary_key": pk, "columns": cols, "date_ranges": ranges,
                       "suggested": suggest(t, cols, pk, rows)})
        log.info(f"{t:<45} {rows:>10,} rows  {len(cols):>3} cols  pk={','.join(pk) or '-'}")
    src.close()

    db = re.sub(r"[^A-Za-z0-9_-]", "_", info["database"])
    payload = {"server": info, "databases": dbs, "tables": tables}
    (out / f"sql_discovery_{db}_{stamp}.json").write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")

    md = [f"# SQL Server discovery: {info['database']} on {info['server']}", "",
          f"SQL Server {info['version']} ({info['edition']}), driver {info['driver']}, {time.strftime('%d-%b-%Y %H:%M')}",
          "", "| Table | Rows | Primary key | Date columns (min → max) | Suggested |", "|---|---:|---|---|---|"]
    for t in sorted(tables, key=lambda x: -x["rows"]):
        dr = "<br>".join(f"{k}: {v[0]} → {v[1]}" for k, v in t["date_ranges"].items()) or "-"
        s = t["suggested"]
        sug = s["mode"] + (f" on {s['watermark_column']}" if s.get("watermark_column") else "")
        md.append(f"| {t['table']} | {t['rows']:,} | {', '.join(t['primary_key']) or '-'} | {dr} | {sug} |")
    md += ["", "## Columns", ""]
    for t in tables:
        md.append(f"**{t['table']}**: " + ", ".join(f"{c['name']} ({c['type']})" for c in t["columns"]))
        md.append("")
    (out / f"sql_discovery_{db}_{stamp}.md").write_text("\n".join(md), encoding="utf-8")

    # one entry per wildcard family (DeviceLogs_1_2026, DeviceLogs_2_2026, ... -> dbo.DeviceLogs_*)
    seen, suggested = set(), []
    for t in tables:
        s = dict(t["suggested"])
        if re.search(r"_\d{1,2}_\d{4}$", t["table"]):
            s["source"] = re.sub(r"_\d{1,2}_\d{4}$", "_*", t["table"])
        if s["source"] in seen:
            continue
        seen.add(s["source"])
        s["enabled"] = t["rows"] > 0
        suggested.append(s)
    (out / "attendance_sources.suggested.json").write_text(
        json.dumps({"_note": "Review, then copy the tables you want into config/attendance_sources.json",
                    "tables": suggested}, indent=2), encoding="utf-8")
    log.info(f"Wrote {out / f'sql_discovery_{db}_{stamp}.md'} and attendance_sources.suggested.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
