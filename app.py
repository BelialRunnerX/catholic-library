"""Benedict's Catholic Library: public catalogue and private SQLite bookshelf."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlencode

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from reading_room import Archive, text_page
import archivist
from fulltext_search import search as search_pdf_text
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

ROOT = Path(__file__).resolve().parent
STATUSES = {"to-read", "reading", "read", "reference"}
USERNAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{2,39}\Z")
ITEM_ID = re.compile(r"[A-Za-z0-9_-]{1,100}\Z")
TOKEN = re.compile(r"[A-Za-z0-9_-]{43}\Z")
SESSION_TTL = 7 * 86400
CSRF_TTL = 8 * 3600
MAX_BODY = 8192
MAX_BOOKS = 1000
PUBLIC_FILES = {
    "/": "index.html", "/index.html": "index.html",
    "/catalogue": "catalogue.html", "/catalogue/": "catalogue.html", "/catalogue.html": "catalogue.html",
    "/collections": "collections.html", "/collections/": "collections.html", "/collections.html": "collections.html",
    "/home.css": "home.css", "/home.js": "home.js", "/collections.js": "collections.js",
    "/support": "support.html", "/support.html": "support.html",
    "/archivist":"archivist.html", "/archivist.html":"archivist.html", "/archivist.js":"archivist.js", "/archivist.css":"archivist.css",
    "/reading-room": "reading-room.html", "/reading-room.html": "reading-room.html",
    "/reading-room.js": "reading-room.js", "/pdf-highlight.mjs":"pdf-highlight.mjs", "/pdf-reader.mjs":"pdf-reader.mjs", "/reading-room.css": "reading-room.css",
    "/bookshelf": "bookshelf.html", "/bookshelf/": "bookshelf.html",
    "/bookshelf.html": "bookshelf.html", "/catalog.json": "catalog.json",
    "/catalogue-status.json": "catalogue-status.json",
    "/coverage":"coverage.html", "/coverage.html":"coverage.html", "/coverage.css":"coverage.css", "/coverage.js":"coverage.js", "/catalogue-quality.json":"catalogue-quality.json",
    "/style.css": "style.css", "/app.js": "app.js",
    "/catalog-utils.js": "catalog-utils.js", "/citation.js":"citation.js", "/bookshelf.css": "bookshelf.css",
    "/bookshelf.js": "bookshelf.js", "/assets/emblem.jpg": "assets/emblem.jpg",
    "/assets/banner.jpg": "assets/banner.jpg",
}
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; "
        "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; "
        "base-uri 'self'; object-src 'none'; form-action 'self'"
    ),
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
    id INTEGER PRIMARY KEY, username TEXT NOT NULL,
    username_key TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
    created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions(
    token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    csrf_token TEXT NOT NULL, expires_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_expiry ON sessions(expires_at);
CREATE TABLE IF NOT EXISTS bookshelf(
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    item_id TEXT NOT NULL, title TEXT NOT NULL, author TEXT NOT NULL,
    url TEXT NOT NULL, isbn TEXT NOT NULL, owned INTEGER NOT NULL CHECK(owned IN (0,1)),
    reading_status TEXT NOT NULL CHECK(reading_status IN ('to-read','reading','read','reference')),
    notes TEXT NOT NULL, updated_at INTEGER NOT NULL, PRIMARY KEY(user_id,item_id)
);
CREATE TABLE IF NOT EXISTS reading_progress(
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    edition_id TEXT NOT NULL, pdf_sha TEXT NOT NULL, title TEXT NOT NULL, author TEXT NOT NULL,
    page INTEGER NOT NULL CHECK(page BETWEEN 1 AND 10000),
    pages INTEGER NOT NULL CHECK(pages BETWEEN page AND 10000),
    updated_at INTEGER NOT NULL, PRIMARY KEY(user_id,edition_id,pdf_sha)
);
CREATE INDEX IF NOT EXISTS reading_progress_recent ON reading_progress(user_id,updated_at DESC);
CREATE TABLE IF NOT EXISTS page_notes(
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    edition_id TEXT NOT NULL, pdf_sha TEXT NOT NULL, title TEXT NOT NULL, author TEXT NOT NULL,
    page INTEGER NOT NULL CHECK(page BETWEEN 1 AND 10000),
    pages INTEGER NOT NULL CHECK(pages BETWEEN page AND 10000),
    note TEXT NOT NULL CHECK(length(note) BETWEEN 1 AND 2000),
    updated_at INTEGER NOT NULL, PRIMARY KEY(user_id,edition_id,pdf_sha,page)
);
CREATE INDEX IF NOT EXISTS page_notes_recent ON page_notes(user_id,updated_at DESC);

CREATE TABLE IF NOT EXISTS page_highlights(
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    edition_id TEXT NOT NULL, pdf_sha TEXT NOT NULL, title TEXT NOT NULL, author TEXT NOT NULL,
    page INTEGER NOT NULL CHECK(page BETWEEN 1 AND 10000),
    pages INTEGER NOT NULL CHECK(pages BETWEEN page AND 10000),
    highlight_id TEXT NOT NULL,
    x0 INTEGER NOT NULL CHECK(x0 BETWEEN 0 AND 999999),
    y0 INTEGER NOT NULL CHECK(y0 BETWEEN 0 AND 999999),
    x1 INTEGER NOT NULL CHECK(x1 BETWEEN x0+1 AND 1000000),
    y1 INTEGER NOT NULL CHECK(y1 BETWEEN y0+1 AND 1000000),
    updated_at INTEGER NOT NULL, PRIMARY KEY(user_id,edition_id,pdf_sha,page,highlight_id)
);
CREATE INDEX IF NOT EXISTS page_highlights_recent ON page_highlights(user_id,updated_at DESC);
CREATE TABLE IF NOT EXISTS rate_limits(
    key TEXT PRIMARY KEY, hits INTEGER NOT NULL, expires_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS rate_expiry ON rate_limits(expires_at);
PRAGMA user_version=1;
"""

class ApiError(Exception):
    def __init__(self, status: int, message: str):
        self.status, self.message = status, message

def token() -> str:
    return secrets.token_urlsafe(32)

def digest(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()

def valid_token(s: Any) -> bool:
    return isinstance(s, str) and bool(TOKEN.fullmatch(s))

def scrypt_hash(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    h = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=32768, r=8, p=3,
                       dklen=32, maxmem=64 * 1024 * 1024)
    return "scrypt-v1$" + salt.hex() + "$" + h.hex()

def password_matches(p: str, saved: str) -> bool:
    try:
        version, salt, digest_hex = saved.split("$")
        if version != "scrypt-v1" or len(salt) != 32 or len(digest_hex) != 64:
            return False
        return hmac.compare_digest(scrypt_hash(p, bytes.fromhex(salt)), saved)
    except (ValueError, UnicodeError):
        return False

# The same scrypt cost is incurred for an unknown username, reducing timing leakage.
DUMMY_HASH = "scrypt-v1$00000000000000000000000000000000$" + "00" * 32

def canonical_origin(value: str) -> str:
    p = urlsplit(value)
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password or p.path not in ("", "/") or p.query or p.fragment:
        raise ValueError("BCL_ORIGINS must contain only HTTP(S) origins.")
    return p.scheme + "://" + p.netloc.lower()

class Library:
    def __init__(self, db_path: Path, public_dir: Path, origins: list[str], secure: bool = True):
        self.db_path = db_path
        self.public_dir = public_dir
        self.origins = frozenset(canonical_origin(s) for s in origins)
        if not self.origins:
            raise ValueError("BCL_ORIGINS must contain at least one allowed origin.")
        if secure and any(not s.startswith("https://") for s in self.origins):
            raise ValueError("Secure sessions require HTTPS origins.")
        self.secure = secure
        self.sid_cookie = "__Host-bcl_session" if secure else "bcl_session"
        self.csrf_cookie = "__Host-bcl_pre_csrf" if secure else "bcl_pre_csrf"
        self.db_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        # Precreate the database with owner-only access; the compose service uses a private directory.
        if not self.db_path.exists():
            fd = os.open(self.db_path, os.O_CREAT | os.O_RDWR, 0o600)
            os.close(fd)
        with self.db() as con:
            con.execute("PRAGMA journal_mode=WAL")
            con.executescript(SCHEMA)
            con.executescript(archivist.SCHEMA)
        os.chmod(self.db_path, 0o600)

    @contextmanager
    def db(self):
        c = sqlite3.connect(str(self.db_path), timeout=15)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA busy_timeout=15000")
        try:
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()

    def cookie(self, response, name, value, ttl):
        response.set_cookie(name, value, max_age=ttl, path="/", secure=self.secure,
                            httponly=True, samesite="lax")

    def delete_cookie(self, response, name):
        response.delete_cookie(name, path="/", secure=self.secure, httponly=True, samesite="lax")

    def get_session_on(self, con, request: Request):
        raw = request.cookies.get(self.sid_cookie, "")
        if not valid_token(raw):
            return None
        return con.execute("""
            SELECT s.token_hash,s.user_id,s.csrf_token,s.expires_at,u.username
            FROM sessions s JOIN users u ON u.id=s.user_id
            WHERE s.token_hash=? AND s.expires_at>?""",
            (digest(raw), int(time.time()))).fetchone()

    def get_session(self, request: Request):
        with self.db() as con:
            return self.get_session_on(con, request)

    def require_session(self, request: Request, con=None):
        sess = self.get_session(request) if con is None else self.get_session_on(con, request)
        if not sess:
            raise ApiError(401, "Sign in to access your bookshelf.")
        return sess

    def require_origin(self, request: Request):
        # Never trust Host/X-Forwarded-Host to derive CSRF origin.
        if request.headers.get("origin", "") not in self.origins:
            raise ApiError(403, "Same-origin request required.")
        if request.headers.get("sec-fetch-site") == "cross-site":
            raise ApiError(403, "Same-origin request required.")

    def require_csrf(self, request: Request, sess=None):
        self.require_origin(request)
        expected = sess["csrf_token"] if sess else request.cookies.get(self.csrf_cookie, "")
        actual = request.headers.get("x-csrf-token", "")
        if not valid_token(expected) or not valid_token(actual) or not hmac.compare_digest(expected, actual):
            raise ApiError(403, "Request verification failed. Reload the page and try again.")

    def account(self, request: Request):
        sess = self.get_session(request)
        if sess:
            return private_json({"signedIn": True, "username": sess["username"],
                                 "csrfToken": sess["csrf_token"]})
        # Pre-auth double-submit cookie, protected by __Host scope in production.
        # No anonymous DB row is necessary; exact origin is checked on all mutations.
        csrf = request.cookies.get(self.csrf_cookie, "")
        if not valid_token(csrf):
            csrf = token()
        res = private_json({"signedIn": False, "csrfToken": csrf})
        self.cookie(res, self.csrf_cookie, csrf, CSRF_TTL)
        return res

    def rate(self, keys: list[tuple[str, int, int]]):
        now = int(time.time())
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")
            c.execute("DELETE FROM rate_limits WHERE expires_at<=?", (now,))
            for key, limit, seconds in keys:
                key = digest(key)
                row = c.execute("SELECT hits FROM rate_limits WHERE key=?", (key,)).fetchone()
                if row and row["hits"] >= limit:
                    raise ApiError(429, "Too many attempts. Please try again later.")
            for key, limit, seconds in keys:
                c.execute("""
                    INSERT INTO rate_limits(key,hits,expires_at)VALUES(?,1,?)
                    ON CONFLICT(key)DO UPDATE SET hits=rate_limits.hits+1
                    """, (digest(key), now + seconds))

    @staticmethod
    def client_key(request: Request):
        # Uvicorn supplies client from its trusted proxy configuration, not a raw header.
        return request.client.host if request.client else "unknown"

    def new_session(self, user_id, request):
        now = int(time.time())
        raw, csrf = token(), token()
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")
            c.execute("DELETE FROM sessions WHERE expires_at<=?", (now,))
            old = request.cookies.get(self.sid_cookie, "")
            if valid_token(old):
                c.execute("DELETE FROM sessions WHERE token_hash=?", (digest(old),))
            # Bound a user's concurrent sessions. Most recent sessions are retained.
            old_rows = c.execute("SELECT token_hash FROM sessions WHERE user_id=? ORDER BY rowid DESC LIMIT -1 OFFSET 9", (user_id,)).fetchall()
            c.executemany("DELETE FROM sessions WHERE token_hash=?", [(x["token_hash"],) for x in old_rows])
            c.execute("INSERT INTO sessions(token_hash,user_id,csrf_token,expires_at) VALUES(?,?,?,?)",
                      (digest(raw), user_id, csrf, now + SESSION_TTL))
            name = c.execute("SELECT username FROM users WHERE id=?", (user_id,)).fetchone()["username"]
        res = private_json({"signedIn": True, "username": name, "csrfToken": csrf})
        self.cookie(res, self.sid_cookie, raw, SESSION_TTL)
        self.delete_cookie(res, self.csrf_cookie)
        return res

    def signup(self, request: Request, data: dict):
        sess = self.get_session(request)
        self.require_csrf(request, sess)
        if sess:
            raise ApiError(409, "Sign out before creating another account.")
        uname, pwd = credentials(data)
        key = uname.lower()
        self.rate([("signup-ip:" + self.client_key(request), 5, 600),
                   ("signup-global", 60, 60)])
        if len(pwd) < 12:
            raise ApiError(400, "Choose a password of at least 12 characters.")
        ph = scrypt_hash(pwd)
        try:
            with self.db() as c:
                r = c.execute("INSERT INTO users(username,username_key,password_hash,created_at) VALUES(?,?,?,?)",
                              (uname, key, ph, int(time.time())))
                user_id = r.lastrowid
        except sqlite3.IntegrityError:
            raise ApiError(409, "That username is already taken.")
        return self.new_session(user_id, request)

    def login(self, request: Request, data: dict):
        sess = self.get_session(request)
        self.require_csrf(request, sess)
        if sess:
            raise ApiError(409, "Sign out before switching accounts.")
        uname, pwd = credentials(data)
        key = uname.lower()
        ip = self.client_key(request)
        self.rate([("login-ip:" + ip, 18, 300),
                   ("login-account:" + key, 8, 300),
                   ("login-global", 120, 60)])
        with self.db() as c:
            u = c.execute("SELECT id,password_hash FROM users WHERE username_key=?", (key,)).fetchone()
        if not password_matches(pwd, u["password_hash"] if u else DUMMY_HASH) or not u:
            raise ApiError(401, "Incorrect username or password.")
        return self.new_session(u["id"], request)

    def logout(self, request: Request):
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")
            sess = self.require_session(request, c)
            self.require_csrf(request, sess)
            c.execute("DELETE FROM sessions WHERE token_hash=?", (sess["token_hash"],))
        res = private_json({"signedIn": False})
        self.delete_cookie(res, self.sid_cookie)
        self.delete_cookie(res, self.csrf_cookie)
        return res

    def shelf_get(self, request: Request):
        with self.db() as c:
            sess = self.require_session(request, c)
            records = c.execute("""SELECT item_id AS id,title,author,url,isbn,notes,owned,
                reading_status AS status,updated_at FROM bookshelf
                WHERE user_id=? ORDER BY updated_at DESC,item_id ASC LIMIT ?""",
                (sess["user_id"], MAX_BOOKS)).fetchall()
        items = [dict(row, owned=bool(row["owned"])) for row in records]
        return private_json({"items": items})

    def shelf_write(self, request: Request, data: dict, delete=False):
        # Auth is checked a second time inside the write transaction; revoked sessions cannot write.
        sess = self.require_session(request)
        self.require_csrf(request, sess)
        self.rate([("shelf-write:" + str(sess["user_id"]), 180, 300)])
        if delete:
            item_id = data.get("id")
            if not isinstance(item_id, str) or not ITEM_ID.fullmatch(item_id):
                raise ApiError(400, "Invalid book identifier.")
        else:
            item = normalize_book(data)
            item_id = item["id"]
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")
            sess = self.require_session(request, c)
            self.require_csrf(request, sess)
            uid = sess["user_id"]
            if delete:
                c.execute("DELETE FROM bookshelf WHERE user_id=? AND item_id=?", (uid,item_id))
            else:
                exists = c.execute("SELECT 1 FROM bookshelf WHERE user_id=? AND item_id=?", (uid,item_id)).fetchone()
                count = c.execute("SELECT COUNT(*) FROM bookshelf WHERE user_id=?", (uid,)).fetchone()[0]
                if not exists and count >= MAX_BOOKS:
                    raise ApiError(409, "Bookshelf limit reached (1,000 items).")
                c.execute("""
                  INSERT INTO bookshelf(user_id,item_id,title,author,url,isbn,owned,reading_status,notes,updated_at)
                  VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(user_id,item_id) DO UPDATE SET
                    title=excluded.title,author=excluded.author,url=excluded.url,isbn=excluded.isbn,
                    owned=excluded.owned,reading_status=excluded.reading_status,notes=excluded.notes,
                    updated_at=excluded.updated_at
                  """, (uid,item_id,item["title"],item["author"],item["url"],item["isbn"],
                        int(item["owned"]),item["status"],item["notes"],int(time.time()*1000)))
        return private_json({"ok": True})


    def progress_get(self, request: Request, archive: Archive, edition=None):
        if edition is not None and (not isinstance(edition,str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}",edition)):
            raise ApiError(400,"Invalid edition identifier.")
        with self.db() as c:
            sess=self.require_session(request,c)
            query="SELECT edition_id,pdf_sha,title,author,page,pages,updated_at FROM reading_progress WHERE user_id=?"
            params=[sess["user_id"]]
            if edition is not None:query+=" AND edition_id=?";params.append(edition)
            rows=c.execute(query+" ORDER BY updated_at DESC,edition_id,pdf_sha LIMIT ?",(*params,MAX_BOOKS)).fetchall()
        records=archive.pdf_records(only=edition) if rows else {}
        result=[]
        for row in rows:
            item=dict(row); current=records.get(item["edition_id"])
            available=bool(current and current["sha256"]==item["pdf_sha"] and current.get("pages")==item["pages"] and 1<=item["page"]<=item["pages"])
            item["available"]=available
            item["resume_url"]=f'/reading-room.html?edition={item["edition_id"]}&page={item["page"]}' if available else None
            result.append(item)
        return private_json({"items":result})

    def progress_write(self,request: Request, data:dict, archive:Archive, delete=False):
        sess=self.require_session(request);self.require_csrf(request,sess)
        eid,sha256=data.get("edition_id"),data.get("pdf_sha")
        if not isinstance(eid,str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}",eid) or not isinstance(sha256,str) or not re.fullmatch(r"[0-9a-f]{64}",sha256):
            raise ApiError(400,"Invalid edition or file digest.")
        self.rate([("progress-write:"+str(sess["user_id"]),180,300)])
        if not delete:
            current=archive.pdf_record(eid)
            if not current:raise ApiError(404,"Edition unavailable.")
            if current["sha256"]!=sha256:raise ApiError(409,"This PDF edition has changed. Open it again before saving.")
            total=current.get("pages");page=data.get("page")
            if type(total) is not int or not 1<=total<=10000:raise ApiError(409,"Verified page metadata is temporarily unavailable.")
            if type(page) is not int or not 1<=page<=total:raise ApiError(400,"Page is outside this exact PDF edition.")
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE");sess=self.require_session(request,c);self.require_csrf(request,sess);uid=sess["user_id"]
            if delete:
                c.execute("DELETE FROM reading_progress WHERE user_id=? AND edition_id=? AND pdf_sha=?",(uid,eid,sha256))
            else:
                existing=c.execute("SELECT 1 FROM reading_progress WHERE user_id=? AND edition_id=? AND pdf_sha=?",(uid,eid,sha256)).fetchone()
                count=c.execute("SELECT COUNT(*) FROM reading_progress WHERE user_id=?",(uid,)).fetchone()[0]
                if not existing and count>=MAX_BOOKS:raise ApiError(409,"Saved page limit reached. Remove a marker first.")
                updated=int(time.time()*1000)
                c.execute("""INSERT INTO reading_progress(user_id,edition_id,pdf_sha,title,author,page,pages,updated_at)
                    VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(user_id,edition_id,pdf_sha) DO UPDATE SET
                    title=excluded.title,author=excluded.author,page=excluded.page,pages=excluded.pages,updated_at=excluded.updated_at""",
                    (uid,eid,sha256,current["title"],current["author"],page,total,updated))
        return private_json({"ok":True})

    def page_notes_get(self, request: Request, archive: Archive, edition=None):
        if edition is not None and (not isinstance(edition,str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}",edition)):
            raise ApiError(400,"Invalid edition identifier.")
        with self.db() as c:
            sess=self.require_session(request,c)
            query="SELECT edition_id,pdf_sha,title,author,page,pages,note,updated_at FROM page_notes WHERE user_id=?"
            params=[sess["user_id"]]
            if edition is not None:query+=" AND edition_id=?";params.append(edition)
            rows=c.execute(query+" ORDER BY updated_at DESC,edition_id,pdf_sha,page LIMIT ?",(*params,MAX_BOOKS)).fetchall()
        records=archive.pdf_records(only=edition) if rows else {}
        result=[]
        for row in rows:
            item=dict(row); current=records.get(item["edition_id"])
            item["available"]=bool(current and current["sha256"]==item["pdf_sha"] and current.get("pages")==item["pages"])
            item["reader_url"]=f'/reading-room.html?edition={item["edition_id"]}&page={item["page"]}' if item["available"] else None
            result.append(item)
        return private_json({"items":result})

    def page_notes_write(self, request: Request, data:dict, archive:Archive, delete=False):
        sess=self.require_session(request);self.require_csrf(request,sess)
        eid,sha256,page=data.get("edition_id"),data.get("pdf_sha"),data.get("page")
        if not isinstance(eid,str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}",eid) or not isinstance(sha256,str) or not re.fullmatch(r"[0-9a-f]{64}",sha256) or type(page) is not int or not 1<=page<=10000:
            raise ApiError(400,"Invalid edition, file digest or page.")
        self.rate([("note-write:"+str(sess["user_id"]),180,300)])
        if not delete:
            note=data.get("note")
            if not isinstance(note,str) or not 1<=len(note.strip())<=2000 or len(note)>2000 or "\x00" in note:
                raise ApiError(400,"Enter a plain-text note of 1–2,000 characters.")
            try:note.encode("utf-8")
            except UnicodeError:raise ApiError(400,"Invalid note text.")
            note=note.strip()
            current=archive.pdf_record(eid)
            if not current:raise ApiError(404,"Edition unavailable.")
            if current["sha256"]!=sha256:raise ApiError(409,"This exact PDF edition has changed. Open it again before writing.")
            total=current.get("pages")
            if type(total) is not int or not 1<=total<=10000:raise ApiError(409,"Verified page metadata is temporarily unavailable.")
            if page>total:raise ApiError(400,"Page is outside this exact PDF edition.")
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE");sess=self.require_session(request,c);self.require_csrf(request,sess);uid=sess["user_id"]
            if delete:
                c.execute("DELETE FROM page_notes WHERE user_id=? AND edition_id=? AND pdf_sha=? AND page=?",(uid,eid,sha256,page))
            else:
                existing=c.execute("SELECT 1 FROM page_notes WHERE user_id=? AND edition_id=? AND pdf_sha=? AND page=?",(uid,eid,sha256,page)).fetchone()
                count=c.execute("SELECT COUNT(*) FROM page_notes WHERE user_id=?",(uid,)).fetchone()[0]
                if not existing and count>=MAX_BOOKS:raise ApiError(409,"Page note limit reached. Remove a note first.")
                c.execute("""INSERT INTO page_notes(user_id,edition_id,pdf_sha,title,author,page,pages,note,updated_at)
                    VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(user_id,edition_id,pdf_sha,page) DO UPDATE SET
                    title=excluded.title,author=excluded.author,pages=excluded.pages,note=excluded.note,updated_at=excluded.updated_at""",
                    (uid,eid,sha256,current["title"],current["author"],page,total,note,int(time.time()*1000)))
        return private_json({"ok":True})

    def highlights_get(self, request: Request, archive: Archive, edition=None):
        if edition is not None and (not isinstance(edition,str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}",edition)):
            raise ApiError(400,"Invalid edition identifier.")
        with self.db() as c:
            sess=self.require_session(request,c)
            query="SELECT edition_id,pdf_sha,title,author,page,pages,highlight_id,x0,y0,x1,y1,updated_at FROM page_highlights WHERE user_id=?"
            params=[sess["user_id"]]
            if edition is not None:query+=" AND edition_id=?";params.append(edition)
            rows=c.execute(query+" ORDER BY updated_at DESC,edition_id,pdf_sha,page,highlight_id LIMIT ?",(*params,MAX_BOOKS)).fetchall()
        records=archive.pdf_records(only=edition) if rows else {}
        result=[]
        for row in rows:
            item=dict(row); current=records.get(item["edition_id"])
            item["available"]=bool(current and current["sha256"]==item["pdf_sha"] and current.get("pages")==item["pages"])
            item["reader_url"]=f'/reading-room.html?edition={item["edition_id"]}&page={item["page"]}' if item["available"] else None
            result.append(item)
        return private_json({"items":result})

    def highlights_write(self, request: Request, data:dict, archive:Archive, delete=False):
        sess=self.require_session(request);self.require_csrf(request,sess)
        eid,sha256,page,hid=(data.get(k) for k in ("edition_id","pdf_sha","page","highlight_id"))
        if not isinstance(eid,str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}",eid) or not isinstance(sha256,str) or not re.fullmatch(r"[0-9a-f]{64}",sha256) or type(page) is not int or not 1<=page<=10000 or not isinstance(hid,str) or not re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}",hid):
            raise ApiError(400,"Invalid edition, file digest, page or highlight identifier.")
        self.rate([("highlight-write:"+str(sess["user_id"]),180,300)])
        if not delete:
            x0,y0,x1,y1=(data.get(k) for k in ("x0","y0","x1","y1"))
            # Millionths of the exact PDF page's intrinsic displayed orientation.
            if any(type(n) is not int for n in (x0,y0,x1,y1)) or not (0<=x0<x1<=1000000 and 0<=y0<y1<=1000000 and x1-x0>=1000 and y1-y0>=1000):
                raise ApiError(400,"Highlight rectangle must lie inside the PDF page.")
            current=archive.pdf_record(eid)
            if not current:raise ApiError(404,"Edition unavailable.")
            if current["sha256"]!=sha256:raise ApiError(409,"This exact PDF edition has changed. Open it again before highlighting.")
            total=current.get("pages")
            if type(total) is not int or not 1<=total<=10000:raise ApiError(409,"Verified page metadata is temporarily unavailable.")
            if page>total:raise ApiError(400,"Page is outside this exact PDF edition.")
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE");sess=self.require_session(request,c);self.require_csrf(request,sess);uid=sess["user_id"]
            key=(uid,eid,sha256,page,hid)
            if delete:
                c.execute("DELETE FROM page_highlights WHERE user_id=? AND edition_id=? AND pdf_sha=? AND page=? AND highlight_id=?",key)
            else:
                existing=c.execute("SELECT x0,y0,x1,y1 FROM page_highlights WHERE user_id=? AND edition_id=? AND pdf_sha=? AND page=? AND highlight_id=?",key).fetchone()
                if existing:
                    if tuple(existing)!=(x0,y0,x1,y1):raise ApiError(409,"Highlight identifier already used for a different rectangle.")
                else:
                    count=c.execute("SELECT COUNT(*) FROM page_highlights WHERE user_id=?",(uid,)).fetchone()[0]
                    page_count=c.execute("SELECT COUNT(*) FROM page_highlights WHERE user_id=? AND edition_id=? AND pdf_sha=? AND page=?",key[:4]).fetchone()[0]
                    if count>=MAX_BOOKS or page_count>=50:raise ApiError(409,"Highlight limit reached. Remove a highlight first.")
                    c.execute("""INSERT INTO page_highlights(user_id,edition_id,pdf_sha,page,highlight_id,title,author,pages,x0,y0,x1,y1,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",(*key,current["title"],current["author"],total,x0,y0,x1,y1,int(time.time()*1000)))
        return private_json({"ok":True})




def credentials(data):
    username, password = data.get("username"), data.get("password")
    if not isinstance(username, str) or not USERNAME.fullmatch(username):
        raise ApiError(400, "Use a username of 3–40 letters, digits, dots, hyphens or underscores.")
    if not isinstance(password, str) or not password or len(password) > 128:
        raise ApiError(400, "Invalid password.")
    try:
        password.encode("utf-8")
    except UnicodeError:
        raise ApiError(400, "Invalid password.")
    return username, password

def normalize_book(data):
    field = {}
    for key, maxlen in (("id",100),("title",160),("author",120),("url",600),("isbn",32),("notes",1600)):
        value = data.get(key, "")
        if not isinstance(value, str) or len(value) > maxlen or "\x00" in value:
            raise ApiError(400, f"Invalid {key}.")
        try:
            value.encode("utf-8")
        except UnicodeError:
            raise ApiError(400, f"Invalid {key}.")
        field[key] = value.strip()
    if not ITEM_ID.fullmatch(field["id"]) or not field["title"]:
        raise ApiError(400, "Enter a book title and valid identifier.")
    status = data.get("status")
    if not isinstance(status, str) or status not in STATUSES or not isinstance(data.get("owned"), bool):
        raise ApiError(400, "Choose a valid reading status and ownership value.")
    if field["url"]:
        try:
            p = urlsplit(field["url"])
            if p.scheme != "https" or not p.hostname or p.username or p.password or any(ch.isspace() or ord(ch)<32 for ch in field["url"]):
                raise ValueError()
            _ = p.port
        except (ValueError, UnicodeError):
            raise ApiError(400, "Optional links must be valid HTTPS addresses.")
    return dict(field, status=status, owned=data["owned"])

def private_json(payload, status=200):
    return JSONResponse(payload, status_code=status, headers={"Cache-Control": "private, no-store", "Vary": "Cookie"})

async def read_json(request: Request):
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        raise ApiError(415, "Use application/json.")
    try:
        n = int(request.headers.get("content-length", ""))
    except ValueError:
        raise ApiError(411, "A bounded Content-Length is required.")
    if n < 0 or n > MAX_BODY:
        raise ApiError(413, "Request is too large.")
    body = await request.body()
    if len(body) > MAX_BODY:
        raise ApiError(413, "Request is too large.")
    try:
        obj = json.loads(body)
    except (json.JSONDecodeError, UnicodeError, RecursionError):
        raise ApiError(400, "Invalid JSON.")
    if not isinstance(obj, dict):
        raise ApiError(400, "Expected a JSON object.")
    return obj

def create_app(db_path=None, public_dir=None, origins=None, secure=None, archive_dir=None, archive_approved=None, archive_reviewed_manifest=None):
    if secure is None:
        secure = os.getenv("BCL_INSECURE_DEV", "0") != "1"
    if origins is None:
        origins = [s.strip() for s in os.getenv("BCL_ORIGINS", "https://benedictscatholiclibrary.com,https://www.benedictscatholiclibrary.com").split(",") if s.strip()]
    library = Library(Path(db_path or os.getenv("BCL_DB_PATH", str(ROOT/"data/library.sqlite3"))),
                      Path(public_dir or ROOT/"public"), origins, secure)
    web = FastAPI(title="Benedict's Catholic Library", docs_url=None, redoc_url=None, openapi_url=None)
    web.state.library = library
    archive=Archive(archive_dir or os.getenv("BCL_ARCHIVE_DIR","/srv/bcl-archive"),
                    archive_approved if archive_approved is not None else os.getenv("BCL_ARCHIVE_RIGHTS_APPROVED","0")=="1",archive_reviewed_manifest)
    hosts = [urlsplit(x).hostname for x in library.origins]
    web.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts + ["127.0.0.1", "localhost"], www_redirect=False)

    @web.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        for key, value in SECURITY_HEADERS.items():
            response.headers[key] = value
        if request.url.path in ("/reading-room","/reading-room.html") or request.url.path.startswith("/pdfjs/"):
            response.headers["Content-Security-Policy"] = (
                SECURITY_HEADERS["Content-Security-Policy"] + "; worker-src 'self'; frame-src 'self'"
            ).replace("script-src 'self'","script-src 'self' 'wasm-unsafe-eval'")
        if request.url.path.startswith("/archive/pdf/") and response.headers.get("content-type")=="application/pdf":
            response.headers["X-Frame-Options"]="SAMEORIGIN"
            response.headers["Content-Security-Policy"]="default-src 'none'; frame-ancestors 'self'"
        if library.secure:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "private, no-store"
            response.headers["Vary"] = "Cookie"
        return response

    @web.exception_handler(ApiError)
    async def api_error(_request, exc):
        return private_json({"error": exc.message}, exc.status)

    @web.exception_handler(archivist.ReviewError)
    async def review_error(_request, exc):
        return private_json({"error": exc.message}, exc.status)

    @web.exception_handler(sqlite3.Error)
    async def db_error(_request, _exc):
        return private_json({"error":"The library is temporarily unavailable."},503)

    @web.get("/healthz")
    def health():
        with library.db() as c:
            c.execute("SELECT 1 FROM users LIMIT 1").fetchone()
        return private_json({"ok":True})

    @web.get("/api/archivist")
    def archivist_own(request:Request):
        with library.db() as c:
            sess=library.require_session(request,c); uid=sess["user_id"]
            return private_json({"role":archivist.role_for(c,uid),"items":archivist.own(c,uid)})

    @web.post("/api/archivist")
    async def archivist_submit(request:Request):
        data=await read_json(request)
        def change():
            sess=library.require_session(request);library.require_csrf(request,sess)
            uid=sess["user_id"]
            library.rate([("archivist-submit:"+str(uid),10,3600),("archivist-submit-global",120,60)])
            with library.db() as c:
                c.execute("BEGIN IMMEDIATE");sess=library.require_session(request,c);library.require_csrf(request,sess)
                return private_json({"id":archivist.submit(c,sess["user_id"],data)},201)
        return await run_in_threadpool(change)

    @web.get("/api/archivist/review")
    def archivist_review(request:Request,status:str="pending",offset:int=0):
        with library.db() as c:
            sess=library.require_session(request,c)
            return private_json(archivist.review_queue(c,sess["user_id"],status,offset))

    @web.post("/api/archivist/review")
    @web.post("/api/archivist/merge")
    async def archivist_review_write(request:Request):
        data=await read_json(request)
        def change():
            with library.db() as c:
                c.execute("BEGIN IMMEDIATE");sess=library.require_session(request,c);library.require_csrf(request,sess)
                action=archivist.merge if request.url.path.endswith("/merge") else archivist.edit
                action(c,sess["user_id"],data)
                return private_json({"ok":True})
        return await run_in_threadpool(change)

    @web.get("/api/account")
    def account(request: Request):
        return library.account(request)

    @web.post("/api/auth/signup")
    async def signup(request: Request):
        library.require_origin(request)
        data = await read_json(request)
        return await run_in_threadpool(library.signup, request, data)

    @web.post("/api/auth/login")
    async def login(request: Request):
        library.require_origin(request)
        data = await read_json(request)
        return await run_in_threadpool(library.login, request, data)

    @web.post("/api/auth/logout")
    async def logout(request: Request):
        library.require_origin(request)
        await read_json(request)
        return await run_in_threadpool(library.logout, request)

    @web.get("/api/bookshelf")
    def list_books(request: Request):
        return library.shelf_get(request)

    @web.post("/api/bookshelf")
    async def save_book(request: Request):
        library.require_origin(request)
        data = await read_json(request)
        return await run_in_threadpool(library.shelf_write, request, data, False)

    @web.delete("/api/bookshelf")
    async def delete_book(request: Request):
        library.require_origin(request)
        data = await read_json(request)
        return await run_in_threadpool(library.shelf_write, request, data, True)

    @web.get("/api/reading-progress")
    def reading_progress(request:Request, edition:str|None=None):
        return library.progress_get(request,archive,edition)

    @web.post("/api/reading-progress")
    async def save_reading_progress(request:Request):
        library.require_origin(request);data=await read_json(request)
        return await run_in_threadpool(library.progress_write,request,data,archive,False)

    @web.delete("/api/reading-progress")
    async def delete_reading_progress(request:Request):
        library.require_origin(request);data=await read_json(request)
        return await run_in_threadpool(library.progress_write,request,data,archive,True)

    @web.get("/api/page-notes")
    def page_notes(request: Request, edition: str | None = None):
        return library.page_notes_get(request,archive,edition)

    @web.post("/api/page-notes")
    async def save_page_note(request:Request):
        library.require_origin(request);data=await read_json(request)
        return await run_in_threadpool(library.page_notes_write,request,data,archive)

    @web.delete("/api/page-notes")
    async def delete_page_note(request:Request):
        library.require_origin(request);data=await read_json(request)
        return await run_in_threadpool(library.page_notes_write,request,data,archive,True)

    @web.get("/api/page-highlights")
    def page_highlights(request: Request, edition: str | None = None):
        return library.highlights_get(request,archive,edition)

    @web.post("/api/page-highlights")
    async def save_page_highlight(request:Request):
        library.require_origin(request);data=await read_json(request)
        return await run_in_threadpool(library.highlights_write,request,data,archive)

    @web.delete("/api/page-highlights")
    async def delete_page_highlight(request:Request):
        library.require_origin(request);data=await read_json(request)
        return await run_in_threadpool(library.highlights_write,request,data,archive,True)

    @web.get("/api/text-search")
    def text_search(request: Request, q: str, phrase: bool = False, edition: str | None = None):
        # Query strings are not stored; existing bounded rate-limit keys are hashed.
        library.rate([("fulltext:" + library.client_key(request), 90, 60)])
        try:
            return private_json(search_pdf_text(archive,q,phrase,edition))
        except ValueError as ex:
            raise ApiError(400,str(ex))

    @web.get("/api/reading-room")
    def reading_list():
        return private_json({"editions":archive.pdf_list()})

    @web.get("/api/reading-room/{edition}")
    def reading_metadata(edition: str):
        result=archive.pdf_record(edition)
        if not result:raise ApiError(404,"Edition unavailable.")
        return private_json(archive.metadata(result))

    def archive_response(edition,request,inline=False):
        result=archive.opened_pdf(edition)
        if not result:raise ApiError(404,"Edition unavailable.")
        r,f=result
        size=r["bytes"]
        filename=edition+".pdf"
        hdr={"Content-Disposition":("inline" if inline else "attachment")+'; filename="'+filename+'"',
             "Cache-Control":"no-cache","Accept-Ranges":"bytes","ETag":'"'+r["sha256"]+'"'}
        raw=request.headers.get("range")
        status=200;start=0;end=size-1
        if raw:
            m=re.fullmatch(r"bytes=(\d{0,12})-(\d{0,12})",raw)
            if not m or not (m[1] or m[2]):
                f.close();return Response(status_code=416,headers={"Content-Range":f"bytes */{size}"})
            if m[1]:
                start=int(m[1]);end=min(int(m[2]),size-1) if m[2] else size-1
            else:
                start=max(0,size-int(m[2]));end=size-1
            if start>=size or end<start:
                f.close();return Response(status_code=416,headers={"Content-Range":f"bytes */{size}"})
            hdr["Content-Range"]=f"bytes {start}-{end}/{size}"
            status=206
        length=end-start+1
        hdr["Content-Length"]=str(length)
        if request.method=="HEAD":
            f.close()
            return Response(status_code=status,media_type="application/pdf",headers=hdr)
        def chunks():
            try:
                f.seek(start);remaining=length
                while remaining:
                    block=f.read(min(256*1024,remaining))
                    if not block:break
                    remaining-=len(block)
                    yield block
            finally:f.close()
        return StreamingResponse(chunks(),status_code=status,media_type="application/pdf",headers=hdr)

    @web.api_route("/archive/download/{edition}",methods=["GET","HEAD"])
    def download_edition(edition: str,request: Request):
        return archive_response(edition,request)

    @web.api_route("/archive/pdf/{edition}",methods=["GET","HEAD"])
    def inline_pdf(edition: str,request: Request):
        return archive_response(edition,request,True)

    @web.api_route("/pdfjs/{asset:path}",methods=["GET","HEAD"], include_in_schema=False)
    def pdfjs_asset(asset: str):
        allowed=re.fullmatch(r"(?:pdf\.min\.mjs|pdf\.worker\.min\.mjs|LICENSE|VERSION\.txt|(?:cmaps|standard_fonts|wasm|iccs)/[A-Za-z0-9_.-]{1,120})",asset)
        p=library.public_dir/"pdfjs"/asset
        if not allowed or p.is_symlink() or p.parent.is_symlink() or not p.is_file():
            return private_json({"error":"Not found."},404)
        typ="application/javascript" if asset.endswith(".mjs") else "application/wasm" if asset.endswith(".wasm") else None
        return FileResponse(p,media_type=typ,headers={"Cache-Control":"public,max-age=86400"})

    @web.api_route("/{path:path}", methods=["GET","HEAD"], include_in_schema=False)
    def public_files(path: str, request: Request):
        # Existing shared catalogue query and record links remain valid when the home page changes.
        old_query={"q","resource","category","topic","author","source","kind","era","role","authority","language","access","date","featured","saved","sort","view","page","mode"}
        if path in ("", "index.html") and old_query.intersection(request.query_params.keys()):
            return RedirectResponse("/catalogue?"+urlencode(list(request.query_params.multi_items())),status_code=307)
        if path in ("catalogue/", "catalogue.html"):
            query=urlencode(list(request.query_params.multi_items()))
            return RedirectResponse("/catalogue"+("?"+query if query else ""),status_code=307)
        if path=="collections/":
            query=urlencode(list(request.query_params.multi_items()))
            return RedirectResponse("/collections.html"+("?"+query if query else ""),status_code=307)
        file = PUBLIC_FILES.get("/"+path)
        if not file:
            return private_json({"error":"Not found."},404)
        p = library.public_dir/file
        if not p.is_file():
            return private_json({"error":"Not found."},404)
        cache = "no-cache" if file.endswith((".html",".json")) else "public, max-age=300"
        return FileResponse(p,media_type="application/javascript" if file.endswith(".mjs") else None,headers={"Cache-Control": cache})
    return web

# Instantiate only when deployed/imported by ASGI server. Tests use create_app.
app = create_app()
