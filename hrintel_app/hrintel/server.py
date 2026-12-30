"""
The HRIntel web server: login, the snapshot of one person, and the actions. All rules live in service.py / access.py.

Every change is one transaction under one lock: the action, its audit entry and the recalculation are saved together
or not at all.
"""
from __future__ import annotations

import gzip
import json
import logging
import sqlite3
import threading
import time
from pathlib import Path

from fastapi import Body, FastAPI, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, insert, select, update

from . import clock, demo, documents, employee_import, importer, memo, modules, notify, seed, service, snapshot, tls
from . import help as help_centre     # 30-Dec-2026: Help Centre (the manual, by role)
from . import chat_away                     # 30-Dec-2026: who is on leave without a punch-in, for chat's out of office
from . import chat_glue                     # 29-Dec-2026: IntelliBI Chat (Phase 1; off unless config/chat.json enables it)
from . import sso_glue                      # 23-Dec-2026: IntelliBI sign-in (Phase 2; off unless config/sso.json enables it)
from .access import Ctx, Forbidden, Refuse
from .attendance import get_setting, process, put_setting
from .schema import app_user, employee, open_engine
from .security import SESSION_HOURS, Keys, Throttle, code_hash, hash_password, password_problem, verify_password

WEB = Path(__file__).resolve().parents[1] / "web"
LOCAL = {"localhost", "127.0.0.1", "::1", "testclient"}
MAX_BODY = 7_500_000
log = logging.getLogger("hrintel")


class SignIn(Exception):
    pass


def release() -> str:
    """The version stamped by deploy/HRIntel_Deploy_Dell.bat ("dev" in a working copy that was never released)."""
    try:
        return str(json.loads((Path(__file__).resolve().parents[2] / "deploy" / "release.json").read_text(encoding="utf-8"))["version"])
    except (OSError, ValueError, KeyError, TypeError):
        return "dev"


def as_json(data) -> bytes:
    """The same text FastAPI writes for a JSON answer (jsonable_encoder is what it runs first, for values that are not
    plain JSON; plain values pass through it unchanged)."""
    try:
        return json.dumps(data, ensure_ascii=False, allow_nan=False, indent=None, separators=(",", ":")).encode("utf-8")
    except (TypeError, ValueError):
        from fastapi.encoders import jsonable_encoder
        return json.dumps(jsonable_encoder(data), ensure_ascii=False, allow_nan=False, indent=None, separators=(",", ":")).encode("utf-8")


def send_json(request: Request, raw: bytes, packed: bytes | None = None) -> Response:
    """Compressed when the browser accepts it and the answer is worth compressing."""
    if len(raw) >= 1400 and "gzip" in request.headers.get("accept-encoding", "").lower():
        return Response(packed if packed is not None else gzip.compress(raw, 5), media_type="application/json",
                        headers={"Content-Encoding": "gzip", "Vary": "Accept-Encoding"})
    return Response(raw, media_type="application/json")


class App:
    """Engine, keys and lock of one running server."""

    def __init__(self, cfg: dict, root: Path):
        self.cfg, self.root, self.demo = cfg, root, bool(cfg.get("demo"))
        if self.demo:
            demo.freeze()
            folder = root / "temp" / "hrintel_demo"
            folder.mkdir(parents=True, exist_ok=True)
            for f in folder.glob("demo.db*"):
                f.unlink()
            url, keys = f"sqlite:///{(folder / 'demo.db').as_posix()}", folder
        else:
            (root / "data").mkdir(exist_ok=True)
            url, keys = cfg.get("database_url") or f"sqlite:///{(root / 'data' / 'hrintel.db').as_posix()}", root / "credentials"
        self.engine, self.keys = open_engine(url), Keys(keys)
        self.cookie = "hrintel_demo" if self.demo else "hrintel"
        self.lock, self.logins, self.stop = threading.RLock(), Throttle(), threading.Event()
        self.sso = None                      # 23-Dec-2026: set by create() (hrintel/sso_glue.py)
        # 29-Dec-2026 (speed): the last snapshot sent to each person, kept only while the database has not changed
        self.version, self.snaps = memo.Version(self.engine), {}
        # One calculation at a time. Python runs one thread at a time anyway; several requests calculating together only
        # got in each other's way (three people at once: 2.5 to 10 seconds per click instead of half a second), so they
        # take turns and each one runs at full speed. Short answers and kept snapshots do not wait.
        self.turn = threading.RLock()
        with self.engine.begin() as c:
            seed.run(c)
            modules.seed_missing(c)
            if self.demo:
                demo.build(c, self.keys, cfg)

    def caller(self, c, request: Request, checked: bool = False) -> Ctx:
        """`checked`: the IntelliBI sign-in check of this request was already made (it is made, and counted, once)."""
        t = self.keys.read_token(request.cookies.get(self.cookie, ""))
        u = c.execute(select(app_user).where(app_user.c.emp_id == t[0])).mappings().first() if t else None
        if not u or not u["active"] or t[1] < u["valid_from"]:
            raise SignIn()
        if not checked and self.sso is not None and self.sso.refusal(request, u["emp_id"]):   # 23-Dec-2026: IntelliBI sign-in (enforce mode)
            raise SignIn()
        e = c.execute(select(employee).where(employee.c.id == u["emp_id"])).mappings().one()
        return Ctx(c, dict(e), u["roles"].split(","), self.keys, self.cfg)

    def sign_in(self, request: Request, body: dict, emp_id: str) -> JSONResponse:
        r = JSONResponse(body)
        r.set_cookie(self.cookie, self.keys.token(emp_id), max_age=SESSION_HOURS * 3600, httponly=True, samesite="strict",
                     secure=request.url.scheme == "https")
        return r

    # ── the snapshot, as the text that is sent (29-Dec-2026, speed) ────────────
    def snap_text(self, request: Request, checked: bool = False) -> tuple:
        """(JSON text, the same text compressed) of the caller's snapshot.

        A kept answer is reused only while the database version, the day, the person, the roles and the settings are the
        same as when it was built, and the version is read BEFORE anything else, so a kept answer is always the answer
        a fresh calculation would give. A fresh calculation waits for its turn and then reads everything anew."""
        for turn in (None, self.turn):
            if turn is not None:
                turn.acquire()
            try:
                version = self.version.now()
                with self.engine.connect() as c:
                    x = self.caller(c, request, checked)
                    checked = True
                    key = (version, clock.today(), tuple(sorted(x.roles)), repr(self.cfg))
                    hit = self.snaps.get(x.id) if version is not None else None
                    if hit and hit[0] == key:
                        if memo.VERIFY and as_json(snapshot.build(x)) != hit[1]:
                            raise AssertionError("HRIntel kept a snapshot that is out of date")
                        return hit[1], hit[2]
                    if turn is None:
                        continue                 # not kept: wait for the turn, then look again and build
                    raw = as_json(snapshot.build(x))
                    packed = gzip.compress(raw, 5)
                    if version is not None:
                        self.snaps[x.id] = (key, raw, packed)
                    return raw, packed
            finally:
                if turn is not None:
                    turn.release()

    # ── background work ─────────────────────────────────────────────────────
    def daily(self) -> None:
        """Once per day: leave credit, day records, next year's holiday draft and the backup."""
        today = clock.today()
        with self.lock, self.engine.begin() as c:
            last = get_setting(c, "daily_done")
            if last == today:
                return
            seed.add_year(c, int(today[:4]) + 1)
            service.accrue(c)
            process(c, None, clock.add_days(last or today, -1))
            put_setting(c, "daily_done", today)
        self.backup(today)

    def backup(self, day: str) -> None:
        src = self.engine.url.database
        if self.engine.url.get_backend_name() != "sqlite" or not src or src == ":memory:":
            return
        folder = self.root / "output" / "backups"
        folder.mkdir(parents=True, exist_ok=True)
        a, b = sqlite3.connect(src), sqlite3.connect(folder / f"hrintel-{day}.db")
        try:
            a.backup(b)
        finally:
            a.close()
            b.close()
        for old in sorted(folder.glob("hrintel-*.db"))[:-max(1, int(self.cfg.get("backup_keep", 14)))]:
            old.unlink()

    def refresh(self) -> dict:
        out = importer.refresh(self.engine, self.cfg, self.lock)
        with self.lock, self.engine.begin() as c:
            notify.scan(c, self.cfg)
        return out

    def away_tick(self) -> None:
        """30-Dec-2026 (chat out of office): rebuild the "on leave, no punch-in" list at most every 5 minutes. A failure is logged and never stops anything."""
        t = time.time()
        if t - getattr(self, "_away_at", 0.0) < 300:
            return
        self._away_at = t
        try:
            chat_away.refresh(self.engine, self.lock)
        except Exception:  # noqa: BLE001
            log.exception("Out-of-office list failed")

    def load_mark(self) -> float:
        """When the attendance load (pyAttendanceSqlLoad, 8 times a day) last finished: it writes cache/attendance_load.done."""
        try:
            return (self.root / "cache" / "attendance_load.done").stat().st_mtime
        except OSError:
            return 0.0

    def work(self) -> None:
        every = max(1, int(self.cfg.get("refresh_minutes", 15))) * 60
        while not self.stop.is_set():
            seen = self.load_mark()
            for step in (self.daily, self.refresh, self.away_tick, lambda: notify.send(self.engine, self.cfg, self.lock, self.root / "credentials" / "hr_mail.json")):
                try:
                    step()
                except Exception:  # noqa: BLE001 — one failed step is logged and tried again; it never stops the server
                    log.exception("Background step failed")
            # wait for the next turn, or less: a finished attendance load is read within 30 seconds
            waited, poll = 0.0, getattr(self, "poll", 30)
            while waited < every and not self.stop.wait(poll):
                waited += poll
                self.away_tick()
                if self.load_mark() != seen:
                    log.info("Attendance load finished - reading the new punches now")
                    break


def create(cfg: dict, root: Path, worker: bool = True, sso_config=None) -> FastAPI:
    h = App(cfg, Path(root))
    app = FastAPI(title="HRIntel", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.h = h
    tc = tls.config(cfg, Path(root))

    # 23-Dec-2026: IntelliBI sign-in (Phase 2). HRIntel keeps its own roles; IntelliBI says who the person is.
    h.sso = None if h.demo else sso_glue.load(Path(root), sso_config)
    # 29-Dec-2026: one password per person. While the IntelliBI sign-in is on, HRIntel hands out no password of its own
    # (service.user_save, snapshot); sso_keep = the emergency login(s) that keep their HRIntel password.
    h.cfg["sso_mode"] = h.sso.cfg.mode if h.sso is not None and h.sso.cfg.enabled else "off"
    h.cfg["sso_keep"] = list(h.sso.cfg.break_glass_ids) if h.sso is not None and h.sso.cfg.enabled else []
    if h.sso is not None:
        def _sso_issue(request, ident, resp) -> bool:
            from sqlalchemy.exc import IntegrityError
            emp, email = ident["sub"], str(ident.get("email") or "").strip().lower()
            try:
                with h.lock, h.engine.begin() as c:
                    e = c.execute(select(employee).where(employee.c.id == emp)).mappings().first()
                    if not e or e["status"] not in sso_glue.LOGIN_STATUSES:
                        return False
                    u = c.execute(select(app_user).where(app_user.c.emp_id == emp)).mappings().first()
                    if u is None:
                        if "@" not in email:
                            return False
                        c.execute(insert(app_user).values(emp_id=emp, email=email, hash="", active=True, valid_from=0, roles="Employee"))
                        x = Ctx(c, dict(e), [], h.keys, h.cfg)
                        service.audit(x, "Created login", f"User {email}", now="IntelliBI sign-in", emp=emp)
                        h.sso.stats["provisioned"] += 1
                    elif not u["active"]:
                        return False
                    c.execute(update(app_user).where(app_user.c.emp_id == emp).values(last_login=clock.stamp()))
            except IntegrityError:
                return False
            resp.set_cookie(h.cookie, h.keys.token(emp), max_age=SESSION_HOURS * 3600, httponly=True, samesite="strict",
                            secure=request.url.scheme == "https")
            return True

        app.include_router(h.sso.client.router(issue_local=_sso_issue, clear_local=lambda resp: resp.delete_cookie(h.cookie)))

    h.chat = chat_glue.load(Path(root))          # 29-Dec-2026: IntelliBI Chat (off by default); HRIntel only serves the window and relays a ticket
    app.include_router(chat_glue.router(h))
    from .intellibi_theme import assets_router as _theme_assets          # 29-Dec-2026: the appearance files every page loads
    app.include_router(_theme_assets())

    def local(request: Request) -> bool:
        """On this computer, under its own name (a web page elsewhere cannot point a browser here)."""
        return bool(request.client) and request.client.host in LOCAL and (request.url.hostname or "") in LOCAL | {"testserver"}

    # 29-Dec-2026: the chat window opens one WebSocket to the chat service; only that address is added, and only while chat is on
    csp_chat = f"; connect-src 'self' {h.chat.origin}" if h.chat.enabled and h.chat.origin else ""

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if request.method == "GET" and request.url.scheme == "http" and not request.url.path.startswith("/api"):
            # https://hr.intellibi.internal: browser pages on HTTP move to HTTPS (never on this PC itself)
            to = tls.redirect_url(tc, request.headers.get("host", ""), request.url.path, request.url.query)
            if to:
                return Response(status_code=308, headers={"Location": to})
        if request.method == "POST" and request.url.path != "/sso/backchannel-logout":   # 23-Dec-2026: signed by IntelliBI, no browser involved
            # browsers cannot add this header from another site, so a foreign page cannot trigger an action
            # 29-Dec-2026: the shared IntelliBI header script (welcome and logoff cards, its own switches) posts to /sso/... with ITS
            # header, X-IBI, never X-HRIntel. HRIntel asked for X-HRIntel there as well, so on HRIntel pages the card request was
            # refused (403) and no welcome or logoff card was ever shown. A page on another site cannot send X-IBI either.
            own = "x-ibi" if request.url.path.startswith("/sso/") else "x-hrintel"
            if request.headers.get(own) != "1":
                return JSONResponse({"error": "This request did not come from HRIntel."}, 403)
            if not request.headers.get("content-length", "").isdigit() or int(request.headers["content-length"]) > MAX_BODY:
                return JSONResponse({"error": "The file is too large."}, 413)
        if h.demo and not local(request):
            return JSONResponse({"error": "Sample-data mode opens only on this computer."}, 403)
        r = await call_next(request)
        r.headers.update({"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
                          "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                                                     "frame-ancestors 'none'; base-uri 'none'; form-action 'self'" + csp_chat,
                          "Cache-Control": "no-store" if request.url.path.startswith("/api") else "no-cache"})
        return r

    @app.exception_handler(Refuse)
    async def _refuse(_r, e):
        return JSONResponse({"error": str(e), "field": e.field}, 400)

    @app.exception_handler(Forbidden)
    async def _forbid(_r, e):
        return JSONResponse({"error": str(e)}, 403)

    @app.exception_handler(SignIn)
    async def _sign(_r, _e):
        return JSONResponse({"error": "Sign in to continue."}, 401)

    @app.exception_handler(Exception)
    async def _error(r, e):
        log.error("Error in %s", r.url.path, exc_info=e)
        return JSONResponse({"error": "Something went wrong. Nothing was saved. The details are in the HRIntel log."}, 500)

    @app.get("/healthz")
    def health():
        return {"app": "HRIntel", "demo": h.demo, "version": release(), "tls": tls.health(tc)}

    # ── sign in ─────────────────────────────────────────────────────────────
    @app.get("/api/start")
    def start(request: Request):
        with h.engine.connect() as c:
            users = c.execute(select(func.count()).select_from(app_user)).scalar()
            try:
                who = h.caller(c, request).id
            except SignIn:
                who = ""
        return {"demo": h.demo, "signedIn": bool(who), "firstRun": not users, "local": local(request),
                "personas": [[k, v[0]] for k, v in demo.PERSONAS.items()] if h.demo else []}

    @app.post("/api/first-run")
    def first_run(request: Request, d: dict = Body(...)):
        """The first login: only while there is none, and only from the server computer itself."""
        if h.demo or not local(request):
            raise Forbidden("The first login is created on the computer where HRIntel runs.")
        email = service.txt(d, "email", "the login e-mail", 1).lower()
        if "@" not in email:
            raise Refuse("Enter a valid e-mail address.", "email")
        f, m = password_problem(str(d.get("new") or ""), str(d.get("confirm") or ""), email)
        if m:
            raise Refuse(m, f)
        role = d.get("role") if d.get("role") in ("Director", "HR Head") else ""
        with h.lock, h.engine.begin() as c:
            if c.execute(select(app_user.c.emp_id)).first():
                raise Forbidden("A login already exists. Ask a Super Admin for yours.")
            if "@" in str(d.get("name") or ""):
                raise Refuse("Enter your name, not an e-mail address. The e-mail goes in Login E-Mail.", "name")
            v = dict(name=service.txt(d, "name", "your name", 1), dept=service.txt(d, "dept", "the department", 1),
                     desig=service.txt(d, "desig", "the designation", 1), doj=service.date(d, "doj", "the joining date"))
            # employees imported before the first login: the login joins the one with this e-mail, or takes the next number
            same = c.execute(select(employee.c.id).where(func.lower(employee.c.email) == email)).scalar()
            eid = same or ("IBI-0001" if not c.execute(select(employee.c.id).where(employee.c.id == "IBI-0001")).first()
                           else service.next_id(c, employee, "IBI"))
            if not same:
                c.execute(insert(employee).values(id=eid, email=email, type="Full-Time", status="Active", created_at=clock.stamp(), **v))
            c.execute(insert(app_user).values(emp_id=eid, email=email, hash=hash_password(d["new"]), active=True, valid_from=0,
                                              roles=",".join(r for r in (role, "Super Admin") if r)))
            x = Ctx(c, dict(c.execute(select(employee).where(employee.c.id == eid)).mappings().one()), ["Super Admin"], h.keys, h.cfg)
            if not same:
                service.history(x, x.id, v["doj"], "Joined", f"Joined as {v['desig']} in {v['dept']}")
                service.ledger_add(c, x.id, max(clock.today()[:7] + "-01", v["doj"]), "Opening", 0, "Opening balance", f"OPEN:{x.id}")
            service.audit(x, "Created login", f"User {email}", now="First login")
        return h.sign_in(request, {"ok": True}, eid)

    @app.post("/api/login")
    def login(request: Request, d: dict = Body(...)):
        email, ip = str(d.get("email") or "").strip().lower(), request.client.host if request.client else ""
        wait = max(h.logins.wait("u:" + email), h.logins.wait("i:" + ip))
        if wait:
            return JSONResponse({"error": f"Too many failed attempts. Try again in {wait // 60 + 1} minute(s)."}, 429)
        with h.engine.connect() as c:
            u = c.execute(select(app_user).where(app_user.c.email == email)).mappings().first()
        if not verify_password(str(d.get("password") or ""), u["hash"] if u else "") or not u["active"]:
            h.logins.failed("u:" + email)
            h.logins.failed("i:" + ip)
            return JSONResponse({"error": "The e-mail or the password is not correct."}, 400)
        if h.sso is not None and not h.sso.local_login_allowed(u["emp_id"]):   # 23-Dec-2026: IntelliBI sign-in only (enforce mode)
            return JSONResponse({"error": "Please sign in with IntelliBI."}, 403)
        h.logins.reset("u:" + email)
        with h.lock, h.engine.begin() as c:
            c.execute(update(app_user).where(app_user.c.emp_id == u["emp_id"]).values(last_login=clock.stamp()))
        return h.sign_in(request, {"ok": True}, u["emp_id"])

    @app.post("/api/logout")
    def logout(request: Request):
        r = JSONResponse({"ok": True, "sso_logout": h.sso.client.logout_path(request) if h.sso is not None else ""})   # 23-Dec-2026: one logout for every application
        r.delete_cookie(h.cookie)
        return r

    @app.get("/api/sso/stats")
    def sso_stats(request: Request):
        """23-Dec-2026: what the shadow check has seen (Super Admin only)."""
        with h.engine.connect() as c:
            x = h.caller(c, request)
        if "Super Admin" not in x.roles:
            raise Forbidden("Only a Super Admin can see this.")
        return {"mode": (h.sso.cfg.mode if h.sso.cfg.enabled else "off") if h.sso is not None else "off",
                "stats": dict(h.sso.stats) if h.sso is not None else {}}

    @app.get("/api/sso/people")
    def sso_people(request: Request):
        """29-Dec-2026: where each person stands with the IntelliBI sign-in, for the Users page (the Director only)."""
        with h.engine.connect() as c:
            x = h.caller(c, request)
        x.need("users")
        if "Director" not in x.roles:
            raise Forbidden("Only the Director can see this.")
        if h.sso is None or not h.sso.cfg.enabled:
            return {"ok": False, "why": "off", "note": sso_glue.WHY["off"], "people": {}}
        r = h.sso.people_status(request, x.id)
        return {"ok": bool(r.get("ok")), "why": str(r.get("why") or ""), "note": sso_glue.why_text(r), "people": r.get("people", {}) if r.get("ok") else {}}

    def _sso_link(request, res: dict) -> dict:
        """29-Dec-2026: after "Create login" (or the Director's "Send IntelliBI setup link") is saved, ask the IntelliBI sign-in service
        for the person's one-time link. A network call, so it runs outside the lock; if it cannot be had, the login stays saved and
        the answer says why. The link is shown once to the Director and is stored nowhere in HRIntel."""
        want = res.pop("sso")
        res["ssoOn"] = True
        if not want:
            return res
        with h.engine.connect() as c:
            x = h.caller(c, request)
        if "Director" not in x.roles:
            res["ssoNote"] = sso_glue.WHY["not-director"]
            return res
        r = h.sso.setup_link(request, x.id, res["id"], reset=want == "reset")
        if not r.get("ok"):
            res["ssoNote"] = sso_glue.why_text(r)
            return res
        res["ssoEmail"], res["ssoNoApp"] = str(r.get("email") or ""), h.sso.cfg.app not in (r.get("apps") or [])
        if not r.get("token"):
            res["ssoState"] = "set"
            res["ssoNote"] = f"{res['name']} already has an IntelliBI password, so no link was needed. Use Reset IntelliBI Password if it is forgotten."
            return res
        res["link"] = str(r.get("url") or f"{h.sso.cfg.identity_url.rstrip('/')}/setup?token={r['token']}")
        res["linkUntil"] = int(r.get("until") or 0)
        with h.lock, h.engine.begin() as c:
            service.audit(h.caller(c, request), "Reset IntelliBI password" if want == "reset" else "Sent IntelliBI setup link", f"User {res.get('email', '')}", emp=res["id"])
        return res

    def _store(c, u, d) -> None:
        f, m = password_problem(str(d.get("new") or ""), str(d.get("confirm") or ""), u["email"])
        if m:
            raise Refuse(m, f)
        e = dict(c.execute(select(employee).where(employee.c.id == u["emp_id"])).mappings().one())
        import time
        c.execute(update(app_user).where(app_user.c.emp_id == u["emp_id"]).values(hash=hash_password(d["new"]), setup_hash="", setup_exp=0,
                                                                                  valid_from=int(time.time())))
        service.audit(Ctx(c, e, [], h.keys, h.cfg), "Set password", f"User {u['email']}", emp=e["id"])

    @app.post("/api/set-password")
    def set_password(request: Request, d: dict = Body(...)):
        """With the one-time link from a Super Admin."""
        with h.lock, h.engine.begin() as c:
            code = str(d.get("code") or "")
            u = c.execute(select(app_user).where(app_user.c.setup_hash == code_hash(code), app_user.c.active.is_(True))).mappings().first() if code else None
            if not u or u["setup_exp"] < clock.now().timestamp():
                raise Refuse("This link has expired or was already used. Ask a Super Admin for a new one.")
            if h.cfg["sso_mode"] != "off" and u["emp_id"] not in h.cfg["sso_keep"]:     # 29-Dec-2026: one password per person
                raise Refuse("Passwords are now set at the IntelliBI sign-in. Ask the Director for an IntelliBI setup link.")
            _store(c, u, d)
        return h.sign_in(request, {"ok": True}, u["emp_id"])

    @app.post("/api/change-password")
    def change_password(request: Request, d: dict = Body(...)):
        with h.lock, h.engine.begin() as c:
            x = h.caller(c, request)
            if h.demo:
                raise Refuse("There are no passwords in sample-data mode.")
            u, key = c.execute(select(app_user).where(app_user.c.emp_id == x.id)).mappings().one(), "p:" + x.id
            if not u["hash"]:                       # 29-Dec-2026: signed in through IntelliBI, no password of HRIntel's own
                raise Refuse("You sign in with IntelliBI, so your password is changed there: open the IntelliBI sign-in page and choose Account.", "old")
            if h.logins.wait(key):
                raise Refuse("Too many failed attempts. Try again later.", "old")
            if not verify_password(str(d.get("old") or ""), u["hash"]):
                h.logins.failed(key)
                raise Refuse("The current password is not correct.", "old")
            _store(c, u, d)
        return h.sign_in(request, {"ok": True, "message": "Password changed. Other devices are signed out."}, x.id)

    @app.post("/api/demo/as")
    def demo_as(request: Request, d: dict = Body(...)):
        if not h.demo or d.get("role") not in demo.PERSONAS:
            raise Forbidden("Not available.")
        return h.sign_in(request, {"ok": True}, demo.PERSONAS[d["role"]][1])

    # ── reading ─────────────────────────────────────────────────────────────
    @app.get("/api/snap")
    def snap(request: Request):
        return send_json(request, *h.snap_text(request))

    @app.get("/api/help")
    def help_topics(request: Request):
        """30-Dec-2026: the user manual as THIS person may read it (hrintel/help.py: articles by role and permission)."""
        with h.engine.connect() as c:
            return send_json(request, as_json(help_centre.for_ctx(h.caller(c, request))))

    @app.get("/api/att")
    def att(request: Request, month: str):
        service.date({"m": month + "-01"}, "m", "the month")
        with h.turn, h.engine.connect() as c:
            x = h.caller(c, request)
            return send_json(request, as_json(snapshot._own(x, service.month(x, month))))

    @app.get("/api/ledger")
    def ledger(request: Request, id: str):  # noqa: A002
        with h.engine.connect() as c:
            return service.ledger(h.caller(c, request), id)

    @app.get("/api/masked")
    def masked(request: Request, id: str):  # noqa: A002
        with h.engine.connect() as c:
            return service.masked(h.caller(c, request), id)

    @app.get("/api/employee-template")
    def template(request: Request):
        with h.engine.connect() as c:
            h.caller(c, request).need("empEdit")
        return Response(employee_import.template(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": 'attachment; filename="HRIntel Employee Import.xlsx"'})

    def _send(name: str, mime: str, data: bytes, down: bool) -> Response:
        from urllib.parse import quote
        kind = "attachment" if down or mime not in ("application/pdf", "image/png", "image/jpeg") else "inline"
        return Response(data, media_type=mime, headers={"Content-Disposition": f"{kind}; filename*=UTF-8''{quote(name)}", "Cache-Control": "no-store"})

    @app.get("/api/view/{kind}/{rec}")
    def view(request: Request, kind: str, rec: str):
        with h.engine.connect() as c:
            return documents.view(h.caller(c, request), kind, rec)

    @app.get("/api/pdf/{kind}/{rec}")
    def pdf(request: Request, kind: str, rec: str):
        with h.lock, h.engine.begin() as c:
            x = h.caller(c, request)
            name, data = documents.render(x, kind, rec)
            service.audit(x, "Downloaded document", f"{rec} · {name}")
        return _send(name, "application/pdf", data, True)

    @app.get("/api/file/{fid}")
    def file(request: Request, fid: int):
        with h.lock, h.engine.begin() as c:
            x = h.caller(c, request)
            name, mime, data = documents.get_file(x, fid)
            service.audit(x, "Opened file", name)
        return _send(name, mime, data, False)

    # ── actions ─────────────────────────────────────────────────────────────
    def _answer(request, res) -> Response:
        data = res if isinstance(res, dict) else {"message": res}
        raw = h.snap_text(request)[0]            # after the action was saved
        return send_json(request, b'{"message":' + as_json(data.get("message", "")) + b',"data":' + as_json(data) + b',"snap":' + raw + b"}")

    @app.post("/api/do/{action}")
    def do(action: str, request: Request, d: dict = Body(...)):
        if action == "att.refresh":
            with h.engine.connect() as c:
                h.caller(c, request).need("refresh")
            if h.demo:
                return _answer(request, "This is sample data. There is no device to read from.")
            try:
                r = h.refresh()
            except Exception as e:  # noqa: BLE001
                log.exception("Attendance refresh failed")
                raise Refuse(f"The attendance data could not be read: {e}") from e
            return _answer(request, "No attendance source is set yet. See Integration Status." if r.get("off") else
                           f"Attendance is up to date. {r['inserted']} new punch(es).")
        if action == "emp.import":
            with h.turn, h.lock, h.engine.connect() as c, c.begin() as tr:
                res = employee_import.run(h.caller(c, request), d, tr)
            return _answer(request, res)
        fn = modules.ACTIONS.get(action)
        if not fn:
            raise Forbidden("Unknown action.")
        with h.turn, h.lock, h.engine.begin() as c:      # 29-Dec-2026 (speed): calculations take turns (App.turn); waiting for a network answer does not
            res = fn(h.caller(c, request), d)
        if isinstance(res, dict) and "sso" in res:           # 29-Dec-2026: user.save / user.ssoLink while the IntelliBI sign-in is on
            res = _sso_link(request, res)
        return _answer(request, res)

    app.mount("/", StaticFiles(directory=WEB, html=True, check_dir=False), name="web")
    if worker and not h.demo:
        threading.Thread(target=h.work, name="hrintel-worker", daemon=True).start()
    return app
