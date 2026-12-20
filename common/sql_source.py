"""
================================================================================
  IntelliBI HR Automation — Microsoft SQL Server source  (common/sql_source.py)
  ------------------------------------------------------------------------------
  The ONLY code that talks to the local SQL Server (attendance database).
  Read-only: it issues SELECT statements and catalog queries, nothing else.

  Connection settings come from config/config.yaml › sql_server, the password
  from (first found):
      1. env HR_SQL_PASSWORD
      2. credentials/sql_server.json   {"username": "...", "password": "..."}
  Windows authentication (auth: windows) needs no password at all.

  Works with SQL Server 2008 R2: no OFFSET/FETCH, rows are streamed with
  cursor.fetchmany().
================================================================================
"""
from __future__ import annotations

import datetime as _dt
import decimal
import fnmatch
import json
import os
import re
import uuid
from typing import Dict, Iterator, List, Optional, Sequence, Tuple

import paths

# Preferred ODBC drivers, best first. "SQL Server" ships with every Windows install
# and talks to 2008 R2; the newer ones are used when present.
_DRIVER_PREFERENCE = (
    "ODBC Driver 17 for SQL Server",
    "ODBC Driver 18 for SQL Server",
    "SQL Server Native Client 11.0",
    "SQL Server Native Client 10.0",
    "SQL Server",
)

_IDENT_RE = re.compile(r"^[A-Za-z0-9_ \-\$#@]+$")


def quote_ident(name: str) -> str:
    """[schema].[table] / [column] quoting. Rejects anything that is not a plain identifier."""
    parts = [p.strip().strip("[]") for p in str(name).split(".")]
    for p in parts:
        if not p or not _IDENT_RE.match(p):
            raise ValueError(f"Unsafe SQL identifier: {name!r}")
    return ".".join(f"[{p}]" for p in parts)


def to_cell(value) -> str:
    """One SQL value -> the text written to Google Sheets (stable, sortable, no locale)."""
    if value is None:
        return ""
    if isinstance(value, _dt.datetime):
        if value.microsecond:
            return value.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, _dt.date):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, _dt.time):
        return value.strftime("%H:%M:%S")
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, decimal.Decimal):
        s = format(value, "f")
        return s.rstrip("0").rstrip(".") if "." in s else s
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, (bytes, bytearray, memoryview)):
        return "0x" + bytes(value).hex()
    if isinstance(value, uuid.UUID):
        return str(value)
    return str(value)


def load_credentials() -> Tuple[str, str]:
    """(username, password) for SQL authentication. Never logged."""
    user = os.environ.get("HR_SQL_USERNAME", "")
    pwd = os.environ.get("HR_SQL_PASSWORD", "")
    f = paths.CREDENTIALS_DIR / "sql_server.json"
    if f.exists():
        with open(f, encoding="utf-8") as fh:
            data = json.load(fh) or {}
        user = user or str(data.get("username") or "")
        pwd = pwd or str(data.get("password") or "")
    return user, pwd


def pick_driver(available: Sequence[str], preferred: str = "") -> str:
    if preferred:
        if preferred in available:
            return preferred
        raise RuntimeError(f"ODBC driver {preferred!r} is not installed. Installed: {', '.join(available) or 'none'}")
    for d in _DRIVER_PREFERENCE:
        if d in available:
            return d
    sql_like = [d for d in available if "SQL Server" in d]
    if sql_like:
        return sql_like[0]
    raise RuntimeError("No SQL Server ODBC driver is installed. Install 'ODBC Driver 17 for SQL Server'.")


def build_connection_string(cfg: dict, driver: str, username: str = "", password: str = "") -> str:
    server = str(cfg.get("server") or "localhost")
    port = cfg.get("port")
    if port:
        server = f"{server},{port}"
    parts = [f"DRIVER={{{driver}}}", f"SERVER={server}"]
    database = str(cfg.get("database") or "")
    if database:
        parts.append(f"DATABASE={database}")
    auth = str(cfg.get("auth") or "sql").strip().lower()
    if auth == "windows":
        parts.append("Trusted_Connection=yes")
    else:
        if not username or not password:
            raise RuntimeError(
                "SQL Server login missing: set auth: windows in config.yaml, or put username/password in "
                "credentials/sql_server.json (or env HR_SQL_USERNAME / HR_SQL_PASSWORD).")
        parts.append(f"UID={username}")
        parts.append("PWD={" + password.replace("}", "}}") + "}")
    if driver.startswith("ODBC Driver 18"):
        # Driver 18 encrypts by default; a local 2008 R2 has no trusted certificate.
        parts.append("Encrypt=no")
        parts.append("TrustServerCertificate=yes")
    if driver.startswith("ODBC Driver") or driver == "SQL Server Native Client 11.0":
        # only these drivers know the keyword; Native Client 10.0 / "SQL Server" reject it
        # ("Invalid connection string attribute")
        parts.append("ApplicationIntent=ReadOnly")
    return ";".join(parts) + ";"


class SqlSource:
    """Thin read-only wrapper around a pyodbc connection."""

    def __init__(self, cfg: dict, connection=None):
        self.cfg = cfg or {}
        self.fetch_size = int(self.cfg.get("fetch_size") or 5000)
        self._conn = connection
        self.driver = ""

    # ── connection ──────────────────────────────────────────────────────────
    def connect(self):
        if self._conn is not None:
            return self._conn
        import pyodbc  # imported here so tests and --help work without it
        self.driver = pick_driver(pyodbc.drivers(), str(self.cfg.get("odbc_driver") or ""))
        user, pwd = ("", "")
        if str(self.cfg.get("auth") or "sql").lower() != "windows":
            user, pwd = load_credentials()
            user = user or str(self.cfg.get("username") or "")
        conn_str = build_connection_string(self.cfg, self.driver, user, pwd)
        self._conn = pyodbc.connect(conn_str, timeout=int(self.cfg.get("login_timeout") or 30), autocommit=True)
        try:
            self._conn.timeout = int(self.cfg.get("query_timeout") or 0)
        except Exception:  # noqa: BLE001
            pass
        return self._conn

    def close(self):
        if self._conn is not None:
            try:
                self._conn.close()
            finally:
                self._conn = None

    def _cursor(self):
        return self.connect().cursor()

    def query(self, sql: str, params: Sequence = ()) -> List[tuple]:
        cur = self._cursor()
        cur.execute(sql, *params) if params else cur.execute(sql)
        return [tuple(r) for r in cur.fetchall()]

    # ── catalog ─────────────────────────────────────────────────────────────
    def server_info(self) -> dict:
        rows = self.query("SELECT @@SERVERNAME, CAST(SERVERPROPERTY('ProductVersion') AS varchar(50)), "
                          "CAST(SERVERPROPERTY('Edition') AS varchar(100)), DB_NAME()")
        name, version, edition, db = rows[0]
        return {"server": name, "version": version, "edition": edition, "database": db, "driver": self.driver}

    def databases(self) -> List[str]:
        return [r[0] for r in self.query(
            "SELECT name FROM sys.databases WHERE database_id > 4 AND state = 0 ORDER BY name")]

    def tables(self) -> List[str]:
        """'schema.table' of every user table in the current database."""
        return [f"{s}.{t}" for s, t in self.query(
            "SELECT s.name, t.name FROM sys.tables t JOIN sys.schemas s ON s.schema_id = t.schema_id "
            "WHERE t.is_ms_shipped = 0 ORDER BY s.name, t.name")]

    def match_tables(self, pattern: str) -> List[str]:
        """Tables matching a name or a wildcard (`*` or `%`), e.g. 'dbo.DeviceLogs_*'."""
        pat = pattern.replace("%", "*").lower()
        if "." not in pat:
            pat = "dbo." + pat
        return [t for t in self.tables() if fnmatch.fnmatchcase(t.lower(), pat)]

    def columns(self, table: str) -> List[dict]:
        schema, name = _split(table)
        rows = self.query(
            "SELECT c.name, ty.name, c.max_length, c.is_nullable, c.is_identity "
            "FROM sys.columns c JOIN sys.types ty ON ty.user_type_id = c.user_type_id "
            "JOIN sys.tables t ON t.object_id = c.object_id JOIN sys.schemas s ON s.schema_id = t.schema_id "
            "WHERE s.name = ? AND t.name = ? ORDER BY c.column_id", (schema, name))
        return [{"name": r[0], "type": r[1], "max_length": r[2], "nullable": bool(r[3]), "identity": bool(r[4])}
                for r in rows]

    def primary_key(self, table: str) -> List[str]:
        schema, name = _split(table)
        rows = self.query(
            "SELECT c.name FROM sys.indexes i "
            "JOIN sys.index_columns ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id "
            "JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id "
            "JOIN sys.tables t ON t.object_id = i.object_id JOIN sys.schemas s ON s.schema_id = t.schema_id "
            "WHERE i.is_primary_key = 1 AND s.name = ? AND t.name = ? ORDER BY ic.key_ordinal", (schema, name))
        return [r[0] for r in rows]

    def row_count(self, table: str) -> int:
        schema, name = _split(table)
        rows = self.query(
            "SELECT SUM(p.rows) FROM sys.partitions p JOIN sys.tables t ON t.object_id = p.object_id "
            "JOIN sys.schemas s ON s.schema_id = t.schema_id "
            "WHERE s.name = ? AND t.name = ? AND p.index_id IN (0, 1)", (schema, name))
        return int(rows[0][0] or 0) if rows else 0

    def min_max(self, table: str, column: str) -> Tuple[object, object]:
        q = f"SELECT MIN({quote_ident(column)}), MAX({quote_ident(column)}) FROM {quote_ident(table)}"
        return tuple(self.query(q)[0])

    # ── data ────────────────────────────────────────────────────────────────
    def stream(self, table: str, columns: Optional[List[str]] = None, where_col: str = "",
               where_from=None, strict: bool = False, order_by: str = "") -> Tuple[List[str], Iterator[list]]:
        """(header, iterator of raw row lists). Optional `where_col >= where_from` (or > when strict)."""
        cols = ", ".join(quote_ident(c) for c in columns) if columns else "*"
        sql = f"SELECT {cols} FROM {quote_ident(table)} WITH (NOLOCK)"
        params: tuple = ()
        if where_col and where_from is not None:
            sql += f" WHERE {quote_ident(where_col)} {'>' if strict else '>='} ?"
            params = (where_from,)
        if order_by:
            sql += f" ORDER BY {quote_ident(order_by)}"
        cur = self._cursor()
        cur.execute(sql, *params) if params else cur.execute(sql)
        header = [d[0] for d in cur.description]

        def _rows():
            while True:
                batch = cur.fetchmany(self.fetch_size)
                if not batch:
                    break
                for r in batch:
                    yield list(r)

        return header, _rows()


def _split(table: str) -> Tuple[str, str]:
    parts = [p.strip().strip("[]") for p in table.split(".")]
    if len(parts) == 1:
        return "dbo", parts[0]
    return parts[-2], parts[-1]
