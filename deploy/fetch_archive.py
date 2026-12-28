#!/usr/bin/env python3
"""Download only reviewed historical files directly from allowlisted publisher hosts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import urllib.error
import sys
import tempfile
import time
import urllib.request
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from reading_room import APPROVED_IDS, ID, SHA, MIMES, MAX_FILE, Archive

MANIFEST=Path(__file__).with_name("hosted-archive-manifest.json")
HOSTS={"gutenberg.pglaf.org","www.gutenberg.org","gutenberg.org","archive.org","www.archive.org"}
# Internet Archive redirects reviewed items to both iaNNNN and dnNNNN storage hosts.
IA_CDN=re.compile(r"(?:ia|dn)\d{4,8}(?:\.[a-z]{2,5})?\.archive\.org\Z")

def validate_url(url):
    p=urlsplit(url)
    if p.scheme!="https" or not p.hostname or p.username or p.password or p.port not in (None,443) or p.fragment:
        raise ValueError("Only HTTPS source URLs on the reviewed hosts are allowed")
    if p.hostname.lower() not in HOSTS and not IA_CDN.fullmatch(p.hostname.lower()):
        raise ValueError("Source/redirect host not allowlisted")
    return url

class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        validate_url(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def validate_record(r):
    if not isinstance(r,dict):raise ValueError("record")
    eid=r.get("edition_id");fmt=r.get("format")
    if not isinstance(eid,str) or not ID.fullmatch(eid) or eid not in APPROVED_IDS:raise ValueError("edition ID")
    if fmt not in MIMES or r.get("media_type")!=MIMES[fmt] or r.get("file")!=f"files/{eid}.{fmt}":raise ValueError("format/path")
    if r.get("status")!="validated-file" or type(r.get("publication_year")) is not int or not 0<r["publication_year"]<1931:raise ValueError("status/year")
    if not isinstance(r.get("rights_evidence"),str) or not r["rights_evidence"].strip() or "public domain" not in r.get("rights","").lower():raise ValueError("rights")
    if "not for redistribution" in r["rights"].lower() or "link only" in r["rights"].lower():raise ValueError("restricted")
    if type(r.get("bytes")) is not int or not 0<r["bytes"]<=MAX_FILE or not isinstance(r.get("sha256"),str) or not SHA.fullmatch(r["sha256"]):raise ValueError("size/checksum")
    validate_url(r["source_download"])
    validate_url(r["source_item"])

def require_safe_dir(p):
    if p.is_symlink():raise ValueError("archive folder is symbolic link")
    p.mkdir(parents=True,exist_ok=True)
    if not p.is_dir():raise ValueError("archive directory required")

def check_bytes(path,r):
    if path.is_symlink() or not path.is_file():return False
    h=hashlib.sha256()
    if path.stat().st_size!=r["bytes"]:return False
    with path.open("rb") as f:
        for block in iter(lambda:f.read(128*1024),b""):h.update(block)
    return h.hexdigest()==r["sha256"]

def download(r,root,opener=None):
    validate_record(r)
    root=Path(root)
    require_safe_dir(root);require_safe_dir(root/"files")
    dest=root/r["file"]
    if dest.exists() or dest.is_symlink():
        if check_bytes(dest,r):return "existing verified"
        raise ValueError("Existing file mismatch; left untouched for review.")
    usage=shutil.disk_usage(root)
    reserve=max(2*1024*1024*1024,usage.total//5)  # user: keep 20% free, minimum 2 GiB
    if usage.free < reserve+2*r["bytes"]:raise OSError("Archive capacity reserve would be exceeded; deferred")
    opener=opener or urllib.request.build_opener(SafeRedirect())
    req=urllib.request.Request(r["source_download"],headers={"User-Agent":"BenedictsCatholicLibrary archive transfer (historical public-domain preservation)","Accept-Encoding":"identity"})
    temp=None
    try:
        with opener.open(req,timeout=90) as stream:
            validate_url(stream.geturl())
            if getattr(stream,"status",200)!=200:raise ValueError("unsuccessful download")
            with tempfile.NamedTemporaryFile(dir=root/"files",prefix=".partial-",delete=False) as f:
                temp=Path(f.name);h=hashlib.sha256();n=0
                while True:
                    block=stream.read(128*1024)
                    if not block:break
                    n+=len(block)
                    if n>r["bytes"]:raise ValueError("download exceeded reviewed size")
                    h.update(block);f.write(block)
                f.flush();os.fsync(f.fileno())
            if n!=r["bytes"] or h.hexdigest()!=r["sha256"]:raise ValueError("download size or SHA256 mismatch")
        # Verify type and intact PG notices before publishing. Atomic no-clobber link
        # preserves existing files even if another fetch process completes first.
        data=temp.read_bytes()
        if r["format"]=="pdf" and not data.startswith(b"%PDF-"):raise ValueError("PDF magic")
        if r["format"]=="txt":
            t=data.decode("utf-8-sig")
            if "\x00" in t or (r["edition_id"].startswith("pg-") and ("PROJECT GUTENBERG" not in t.upper() or "LICENSE" not in t.upper())):raise ValueError("invalid text/license")
        os.chmod(temp,0o644)
        try:os.link(temp,dest)
        except FileExistsError:
            if not check_bytes(dest,r):raise ValueError("Concurrent file mismatch")
        return "downloaded verified"
    finally:
        if temp is not None:temp.unlink(missing_ok=True)

def publish_manifest(root,manifest):
    root=Path(root)
    require_safe_dir(root)
    p=root/"manifest.json"
    if p.is_symlink():raise ValueError("manifest symlink")
    data=json.dumps(manifest,ensure_ascii=False,indent=2).encode()+b"\n"
    with tempfile.NamedTemporaryFile(dir=root,prefix=".manifest-",delete=False) as f:
        tmp=Path(f.name);f.write(data);f.flush();os.fsync(f.fileno())
    try:
        os.chmod(tmp,0o644)
        os.replace(tmp,p)
    finally:tmp.unlink(missing_ok=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-dir",default="/srv/bcl-archive")
    parser.add_argument("--confirm-us-hosting",action="store_true",help="Confirm US-hosting and free redistribution rights review")
    args=parser.parse_args()
    if not args.confirm_us_hosting:parser.error("US-hosting/redistribution review must be confirmed.")
    root=Path(args.archive_dir)
    manifest=json.loads(MANIFEST.read_text())
    rows=manifest["records"]
    if len(rows)!=len(APPROVED_IDS) or {r["edition_id"] for r in rows}!=APPROVED_IDS:raise SystemExit("Reviewed manifest IDs do not match code allowlist")
    for r in rows:validate_record(r)
    require_safe_dir(root);require_safe_dir(root/"files")
    verified=[];failed=[]
    for r in rows:
        for attempt in range(2):
            try:
                outcome=download(r,root);print(r["edition_id"],outcome,flush=True)
                verified.append(r)
                if outcome=="downloaded verified":time.sleep(3.0)
                break
            except (OSError,ValueError,UnicodeError) as ex:
                # Provider denials/rate limits and capacity guards are not
                # retried immediately. A later reviewed run may retry.
                stop=isinstance(ex,urllib.error.HTTPError) and ex.code in (403,429,503)
                stop=stop or "capacity reserve" in str(ex)
                if attempt==0 and not stop:time.sleep(4)
                else:
                    failed.append((r["edition_id"],str(ex)));print(r["edition_id"],"FAILED",str(ex),flush=True);break
    # Only actual verified originals appear in the mounted source manifest;
    # a partial network failure cannot block publication of successful files.
    if not verified:
        print(json.dumps({"verified":0,"available":0,"expected":len(rows),"failures":failed}))
        return 1
    publish_manifest(root,{**manifest,"records":verified,"count":len(verified)})
    available=len(Archive(root,True).list())
    usage=shutil.disk_usage(root)
    print(json.dumps({"verified":len(verified),"available":available,"expected":len(rows),"failures":failed,"disk_free_bytes":usage.free,"disk_total_bytes":usage.total,"reserved_free_bytes":max(2*1024*1024*1024,usage.total//5)}))
    return 0 if available else 1

if __name__=="__main__":sys.exit(main())
