"""Read-only archive of separately mounted, rights-reviewed historical editions."""
from pathlib import Path
import hashlib
import json
import os
import re
import stat
from urllib.parse import urlsplit

MAX_FILE=64*1024*1024
MAX_PDF=128*1024*1024
MAX_MANIFEST=16*1024*1024
PAGE=12000
ID=re.compile(r"[a-z0-9][a-z0-9_-]{0,79}\Z")
SHA=re.compile(r"[a-f0-9]{64}\Z")
MIMES={"txt":"text/plain; charset=utf-8","pdf":"application/pdf"}
RELATED={
    "pg-45304":["r116"],"pg-45305":["r116"],"pg-77585":["r115"],
    "pg-8120":["ext-197349e470597b18"],"pg-22088":["ext-b11b76b43d25f5ad"],
    "ia-summatheologica07thomuoft":["r154"],"ia-summatheologica19thomuoft":["r154"],
    "ia-trent-waterworth-1848":["r191"],
    "ia-anc-07":["ext-cc779ac0f9cf6d89"],
    "ia-anc-19":["ext-6013a79831bad9ff"],
    "ia-anc-05":["r147"],
    "ia-anc-09":["r147"],
    "ia-anc-17":["ext-9ac2afa4a324b348"],
    "ia-npnf2-12":["ext-cbb93c102b69c3ca","ext-f718153e190f0aa7"],
}
# Explicit eligibility review of the initial manifest. This never grants rights in another
# jurisdiction. The operator must confirm hosting jurisdiction and free distribution terms.
APPROVED_IDS={
    'pg-77576',
    'pg-45304',
    'pg-45305',
    'pg-8120',
    'pg-22088',
    'pg-77585',
    'ia-summatheologica07thomuoft',
    'ia-trent-waterworth-1848',
    'pg-70790',
    'pg-73661',
    'ia-summatheologica19thomuoft',
    'ia-anc-02',
    'ia-anc-03',
    'ia-anc-05',
    'ia-anc-06',
    'ia-anc-07',
    'ia-anc-08',
    'ia-anc-09',
    'ia-anc-11',
    'ia-anc-13',
    'ia-anc-14',
    'ia-anc-15',
    'ia-anc-16',
    'ia-anc-17',
    'ia-anc-18',
    'ia-anc-19',
    'ia-anc-20',
    'ia-anc-21',
    'ia-anc-22',
    'ia-anc-24',
    'ia-npnf2-02',
    'ia-npnf2-04',
    'ia-npnf2-08',
    'ia-npnf2-10',
    'ia-npnf2-12',
    'ia-npnf2-14',
    'pg-71937',
    'pg-73020',
    'pg-70561',
    'pg-70693'
}
# A separately commit-pinned allowlist enables reviewed additive batches.
# Never use IDs supplied by the mutable archive manifest as trust authority.
_APPROVED_INDEX=Path(__file__).parent/"deploy/approved-ids.json"
if _APPROVED_INDEX.exists():
    a=json.loads(_APPROVED_INDEX.read_text("utf-8"))
    ids=a.get("ids")
    if (a.get("schema")!=1 or not isinstance(ids,list) or not 40<=len(ids)<=5000
        or not all(isinstance(x,str) and ID.fullmatch(x) for x in ids)
        or len(set(ids))!=len(ids) or not APPROVED_IDS.issubset(ids)):
        raise RuntimeError("Invalid pinned archive eligibility index")
    APPROVED_IDS=set(ids)
PUBLIC_FIELDS=("edition_id","title","author","translator_editor","publication_year",
 "publication","subjects","language","format","bytes","sha256","source_item",
 "source_download","source_license","rights","rights_evidence","verified_at","reading_note","hosting_review","source_sha256","kind","pages")

def https_url(value):
    try:
        u=urlsplit(value)
        return u.scheme=="https" and bool(u.hostname) and not u.username and not u.password
    except (TypeError,ValueError,AttributeError): return False

class Archive:
    def __init__(self,path,approved=False,reviewed_manifest=None):
        self.path=Path(path)
        self.approved=approved
        self.reviewed_manifest=Path(reviewed_manifest or Path(__file__).parent/"deploy/hosted-archive-manifest.json")
        self._proofs={}

    def _read(self, name, limit):
        # File name never comes directly from HTTP; only known manifest and flat files.
        p=self.path/name
        if self.path.is_symlink() or p.parent.is_symlink() or p.is_symlink(): raise ValueError("symlink")
        fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,"rb") as f:
            st=os.fstat(f.fileno())
            if not stat.S_ISREG(st.st_mode) or st.st_size>limit: raise ValueError("invalid size/type")
            data=f.read(limit+1)
            if len(data)>limit: raise ValueError("size")
            return data

    def records(self):
        if not self.approved:return {}
        try:
            container=json.loads(self._read("manifest.json",MAX_MANIFEST))
            rows=container["records"]
            if not isinstance(rows,list): return {}
        except (OSError,ValueError,KeyError,TypeError):return {}
        valid={}
        for r in rows:
            if not isinstance(r,dict):continue
            eid=r.get("edition_id")
            if not isinstance(eid,str) or not ID.fullmatch(eid) or eid not in APPROVED_IDS:continue
            fmt=r.get("format")
            if fmt not in MIMES or r.get("media_type")!=MIMES[fmt]:continue
            if r.get("file")!=f"files/{eid}.{fmt}" or r.get("status")!="validated-file":continue
            n=r.get("bytes")
            if type(n) is not int or not 0<n<=MAX_FILE:continue
            h=r.get("sha256")
            if not isinstance(h,str) or not SHA.fullmatch(h):continue
            year=r.get("publication_year")
            if type(year) is not int or year>=1931:continue
            if not all(isinstance(r.get(k),str) and r[k].strip() for k in ("title","author","rights","rights_evidence","publication","verified_at")):continue
            if not isinstance(r.get("subjects"),list) or not all(isinstance(t,str) for t in r["subjects"]):continue
            rights=r["rights"].lower()
            if "public domain" not in rights or "not for redistribution" in rights or "link only" in rights:continue
            if not https_url(r.get("source_item")) or not https_url(r.get("source_download")):continue
            if r.get("source_license") and not https_url(r["source_license"]):continue
            if eid in valid:continue
            valid[eid]=r
        return valid

    def verified(self,r):
        try:
            data=self._read(r["file"],r["bytes"])
            if len(data)!=r["bytes"] or hashlib.sha256(data).hexdigest()!=r["sha256"]:return None
            if r["format"]=="pdf":
                if not data.startswith(b"%PDF-"):return None
            else:
                text=data.decode("utf-8-sig")
                if "\x00" in text:return None
                if r["edition_id"].startswith("pg-") and ("PROJECT GUTENBERG" not in text.upper() or "LICENSE" not in text.upper()):return None
            return data
        except (OSError,ValueError,UnicodeError):return None

    def approved_sources(self):
        """Trust exactly the original editions approved and packaged with the app."""
        try:
            m=json.loads(self.reviewed_manifest.read_text("utf-8"))
            return {r["edition_id"]:r for r in m["records"] if r["edition_id"] in APPROVED_IDS}
        except (OSError,ValueError,KeyError,TypeError):return {}

    def checked(self,r):
        """Cache only verification proof on a read-only mount; never cache book bytes."""
        try:
            path=self.path/r["file"]
            if path.is_symlink() or path.parent.is_symlink():return False
            st=path.stat()
            sig=(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns,r["sha256"])
            key=r["file"]
            if self._proofs.get(key)==sig:return True
            if self.verified(r) is None:return False
            self._proofs[key]=sig
            return True
        except (OSError,ValueError):return False

    def pdf_records(self,only=None):
        if not self.approved:return {}
        approved=self.approved_sources()
        originals={}
        for eid,r in self.records().items():
            if only is not None and eid!=only:continue
            trusted=approved.get(eid)
            if not trusted or any(r.get(k)!=trusted.get(k) for k in ("sha256","bytes","format","file","source_item","source_download","title","publication_year","rights","related_catalogue_ids")):continue
            if self.checked(r):originals[eid]=r
        candidates={}
        try:
            doc=json.loads(self._read("pdf-manifest.json",MAX_MANIFEST))
            if doc.get("schema")==1 and isinstance(doc.get("records"),list):
                for p in doc["records"]:
                    if not isinstance(p,dict):continue
                    eid=p.get("edition_id")
                    if not isinstance(eid,str) or eid not in originals or eid in candidates:continue
                    r=originals[eid]
                    if p.get("format")!="pdf" or p.get("media_type")!="application/pdf" or p.get("source_sha256")!=r["sha256"]:continue
                    kind=p.get("kind")
                    if kind=="original-scan":
                        if r["format"]!="pdf" or p.get("file")!=r["file"] or p.get("sha256")!=r["sha256"] or p.get("bytes")!=r["bytes"]:continue
                    elif kind=="typeset-historical-text":
                        if r["format"]!="txt" or p.get("file")!=f"pdfs/{eid}.pdf":continue
                    else:continue
                    n=p.get("bytes");h=p.get("sha256");pages=p.get("pages");note=p.get("reading_note")
                    if type(n) is not int or not 0<n<=MAX_PDF or not isinstance(h,str) or not SHA.fullmatch(h):continue
                    if type(pages) is not int or not 0<pages<=10000 or not isinstance(note,str) or not 0<len(note)<=1200:continue
                    c={**r,"file":p["file"],"format":"pdf","media_type":"application/pdf","bytes":n,"sha256":h,
                       "source_sha256":r["sha256"],"kind":kind,"pages":pages,
                       "reading_note":note}
                    if self.checked(c):candidates[eid]=c
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            pass
        # Preserve actual vetted scans even when conversion manifest is missing.
        for eid,r in originals.items():
            if r["format"]=="pdf" and eid not in candidates:
                candidates[eid]={**r,"source_sha256":r["sha256"],"kind":"original-scan","pages":None,
                    "reading_note":"Original historical scan. Preserves source pages and print pagination."}
        return candidates

    def pdf_list(self):
        return [self.metadata(r) for r in self.pdf_records().values()]

    def pdf_record(self,eid):
        if not isinstance(eid,str) or not ID.fullmatch(eid):return None
        return self.pdf_records(only=eid).get(eid)

    def opened_pdf(self,eid):
        """Open the exact validated immutable file; range serving reads only requested bytes."""
        r=self.pdf_record(eid)
        if not r:return None
        p=self.path/r["file"]
        fd=None
        try:
            if self.path.is_symlink() or p.parent.is_symlink() or p.is_symlink():return None
            fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            st=os.fstat(fd)
            sig=(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns,r["sha256"])
            if not stat.S_ISREG(st.st_mode) or st.st_size!=r["bytes"] or self._proofs.get(r["file"])!=sig:
                return None
            f=os.fdopen(fd,"rb")
            fd=None
            return r,f
        except OSError:return None
        finally:
            if fd is not None:os.close(fd)

    def pdf_get(self,eid):
        if not isinstance(eid,str) or not ID.fullmatch(eid):return None
        r=self.pdf_record(eid)
        if not r:return None
        data=self.verified(r)
        if data is None:return None
        return r,data

    def metadata(self,r):
        out={k:r.get(k) for k in PUBLIC_FIELDS}
        eid=r["edition_id"]
        linked=r.get("related_catalogue_ids",RELATED.get(eid,[]))
        linked=[x for x in linked if isinstance(x,str) and ID.fullmatch(x)] if isinstance(linked,list) else []
        out.update(related_catalogue_ids=linked,
                   reader_url=f"/reading-room.html?edition={eid}",
                   download_url=f"/archive/download/{eid}",
                   inline_url=f"/archive/pdf/{eid}" if r["format"]=="pdf" else None)
        return out

    def list(self):
        return [self.metadata(r) for r in self.records().values() if self.verified(r) is not None]

    def get(self,eid):
        if not isinstance(eid,str) or not ID.fullmatch(eid):return None
        r=self.records().get(eid)
        if r is None:return None
        data=self.verified(r)
        if data is None:return None
        return r,data

def text_page(data,page):
    text=data.decode("utf-8-sig")
    chunks=[]
    start=0
    while start<len(text):
        end=min(start+PAGE,len(text))
        if end<len(text):
            newline=text.rfind("\n",start+PAGE//2,end)
            if newline>=0:end=newline+1
        chunks.append(text[start:end])
        start=end
    if page<1 or page>len(chunks):return None
    return {"page":page,"pages":len(chunks),"text":chunks[page-1]}
