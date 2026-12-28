"""Read-only public catalogue and verified hosted editions; never user accounts."""
import hashlib
import json
import os
import re
import sqlite3
import stat
import subprocess
import sys
import threading
import time
import unicodedata
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, build_opener, HTTPRedirectHandler

SITE = "https://benedictscatholiclibrary.com"
ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,79}\Z")
SHA = re.compile(r"[0-9a-f]{64}\Z")
MAX_BYTES = 64 * 1024 * 1024
MAX_PAGES = 2000
MAX_TEXT = 24 * 1024 * 1024
PAGE = 12000
ALIASES = {
    "eucharist": ["communion", "mass", "real presence", "sacrament"],
    "papacy": ["pope", "papal", "primacy", "petrine", "rome", "roman"],
    "icons": ["icon", "icons", "image", "images", "veneration", "iconoclasm"],
    "salvation": ["justification", "grace", "merit", "faith and works", "redemption"],
    "aquinas": ["thomas", "thomism", "thomistic", "summa", "metaphysics"],
    "mary": ["marian", "theotokos", "virgin", "mother of god"],
}
def normal(s):
    return re.sub("[^a-z0-9]+", " ", re.sub("[\u0300-\u036f]", "", unicodedata.normalize("NFD", str(s or ""))).lower()).strip()

def query_terms(q):
    if not isinstance(q, str) or len(q) > 120:
        raise ValueError("Enter a search of 1–120 characters.")
    tokens = normal(q).split()
    if not 1 <= len(tokens) <= 12:
        raise ValueError("Enter between 1 and 12 words.")
    return tokens

def has_topic(row, q):
    return any(normal(t) == normal(q) for t in row.get("topics", []))

def catalogue_search(rows, q, limit=5):
    terms = query_terms(q)
    query = " ".join(terms)
    rows = [r for r in rows if isinstance(r, dict) and isinstance(r.get("id"), str) and ID.fullmatch(r["id"]) and isinstance(r.get("topics"), list)]
    subject = any(has_topic(r, query) for r in rows)
    def score(r):
        if subject:
            return (2 if r.get("featured") else 1) if has_topic(r, query) else 0
        title, author, topics = normal(r.get("title")), normal(r.get("author")), normal(" ".join(map(str, r["topics"])))
        desc = normal(" ".join(str(r.get(x) or "") for x in ("summary", "category", "kind", "source", "authority", "era", "language", "verification", "edition")))
        combined = " ".join((title, author, topics, desc))
        total = 0
        for token in terms:
            for field, weight in ((title,10),(author,7),(topics,5),(desc,2)):
                if token in field:
                    total += weight
                    break
            else:
                group = next(([k,*v] for k,v in ALIASES.items() if k==token or token in v), [])
                if not any(normal(t) in combined for t in group):
                    return 0
                total += 1
        return total + 25*(query in title) + 14*(query in author) + 9*(query in topics) + 0.5*bool(r.get("featured"))
    ranked = [(score(r), r) for r in rows]
    return [r for n,r in sorted(ranked, key=lambda v:(-v[0],-bool(v[1].get("featured")),normal(v[1].get("title")))) if n][:limit], subject

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def public_json(path, max_size=16*1024*1024):
    if path not in ("/catalog.json", "/api/reading-room"):
        raise ValueError("Only fixed public endpoints allowed")
    with build_opener(NoRedirect()).open(Request(SITE+path, headers={"User-Agent":"BCL-Discord-Search/1.0","Accept":"application/json"}), timeout=30) as response:
        data=response.read(max_size+1)
    if len(data)>max_size: raise ValueError("Public response oversized")
    return json.loads(data)

def edition_map(payload):
    editions = {}
    for r in payload.get("editions", []):
        if not isinstance(r, dict):continue
        eid=r.get("edition_id")
        if not isinstance(eid,str) or not ID.fullmatch(eid):continue
        if r.get("format") not in ("txt","pdf"):continue
        if type(r.get("bytes")) is not int or not 0<r["bytes"]<=MAX_BYTES:continue
        if not isinstance(r.get("sha256"),str) or not SHA.fullmatch(r["sha256"]):continue
        if type(r.get("publication_year")) is not int or r["publication_year"]>=1931:continue
        if not all(isinstance(r.get(k),str) and r[k] for k in ("title","author","publication","rights","rights_evidence","hosting_review")):continue
        rights=r["rights"].lower()
        if "public domain" not in rights or "not for redistribution" in rights or "link only" in rights:continue
        editions[eid]=r
    return editions

def verified_bytes(root, r):
    if not ID.fullmatch(r["edition_id"]) or r["format"] not in ("pdf","txt"):
        raise ValueError("Invalid edition ID or format")
    root = Path(root)
    if root.is_symlink() or (root/"files").is_symlink():raise ValueError("Symlink rejected")
    path=root/"files"/(r["edition_id"]+"."+r["format"])
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        st=os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_size!=r["bytes"] or st.st_size>MAX_BYTES:raise ValueError("Invalid size or type")
        data=f.read(st.st_size+1)
    if len(data)!=r["bytes"] or hashlib.sha256(data).hexdigest()!=r["sha256"]:raise ValueError("Digest mismatch")
    return data

def text_chunks(data):
    text=data.decode("utf-8-sig")
    if "\x00" in text or len(text)>MAX_TEXT:raise ValueError("Unsupported text")
    start=0
    while start<len(text):
        end=min(start+PAGE,len(text))
        if end<len(text):
            newline=text.rfind("\n",start+PAGE//2,end)
            if newline>=0:end=newline+1
        yield text[start:end]
        start=end

def extract_pages(data, fmt):
    if fmt=="txt":
        return list(text_chunks(data))
    if not data.startswith(b"%PDF-"):raise ValueError("Invalid PDF")
    # Separate process; finite wall time and CPU/address/file limits enforced in worker.
    worker_env={"PYTHONPATH":os.environ.get("PYTHONPATH",""),"PYTHONDONTWRITEBYTECODE":"1","LC_ALL":"C.UTF-8"}
    p=subprocess.run([sys.executable,str(Path(__file__).with_name("pdf_worker.py"))],input=data,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=90,check=True,env=worker_env)
    if len(p.stdout)>MAX_TEXT*2:raise ValueError("Oversized PDF extraction")
    pages=json.loads(p.stdout)
    if len(pages)>MAX_PAGES:raise ValueError("Too many pages")
    return pages

class TextIndex:
    def __init__(self, db, archive):
        self.db=Path(db)
        self.archive=Path(archive)
        self.lock=threading.Lock()
        with self.connect() as c:
            c.execute("CREATE TABLE IF NOT EXISTS editions(id TEXT PRIMARY KEY, hash TEXT, title TEXT, author TEXT, publication TEXT, format TEXT)")
            c.execute("CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(edition UNINDEXED, page UNINDEXED, content, tokenize='unicode61 remove_diacritics 2')")
    def connect(self):
        c=sqlite3.connect(self.db,timeout=15)
        c.execute("PRAGMA busy_timeout=15000")
        return c
    def refresh(self, editions):
        failures=0
        with self.lock, self.connect() as c:
            previous=dict(c.execute("SELECT id,hash FROM editions"))
            for eid,h in previous.items():
                if eid not in editions or editions[eid]["sha256"]!=h:
                    c.execute("DELETE FROM chunks WHERE edition=?",(eid,))
                    c.execute("DELETE FROM editions WHERE id=?",(eid,))
            for eid,r in editions.items():
                if previous.get(eid)==r["sha256"]:continue
                try:
                    pages=extract_pages(verified_bytes(self.archive,r),r["format"])
                    if len(pages)>MAX_PAGES or not any(p.strip() for p in pages):raise ValueError("No searchable text")
                except (OSError,ValueError,UnicodeError,subprocess.SubprocessError):
                    failures+=1
                    continue
                c.execute("INSERT INTO editions VALUES(?,?,?,?,?,?)",(eid,r["sha256"],r["title"],r["author"],r["publication"],r["format"]))
                c.executemany("INSERT INTO chunks VALUES(?,?,?)",((eid,n,p) for n,p in enumerate(pages,1) if p.strip()))
            count=c.execute("SELECT count(*) FROM editions").fetchone()[0]
        return count, failures
    def search(self, q, editions, limit=5):
        tokens=query_terms(q)
        expr=" AND ".join('"'+t+'"' for t in tokens)
        with self.connect() as c:
            rows=c.execute("""SELECT e.id,e.hash,e.title,e.author,e.publication,e.format,chunks.page,
                 snippet(chunks,2,'','',' … ',35)
                 FROM chunks JOIN editions e ON e.id=chunks.edition
                 WHERE chunks MATCH ? ORDER BY bm25(chunks) LIMIT 50""",(expr,)).fetchall()
        return [r for r in rows if editions.get(r[0],{}).get("sha256")==r[1]][:limit]
