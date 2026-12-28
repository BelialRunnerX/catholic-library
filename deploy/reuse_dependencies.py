#!/usr/bin/env python3
"""Reuse an exact prior dependency layer on the same persistent VPS volume.
No existing release, user data, or archive files are deleted or overwritten.
"""
import argparse, hashlib, os, pathlib, shutil, subprocess, sys, tempfile

REQS=(("requirements.txt","deps",("fastapi","uvicorn")),("requirements-pdf.txt","pdf-deps",("reportlab","fontTools","pymupdf")))

def digest(p):return hashlib.sha256(p.read_bytes()).digest()
def valid_layer(p,needs,releases):
    try:
        resolved=p.resolve(strict=True)
        return resolved.is_dir() and releases in resolved.parents and all((resolved/n).is_dir() for n in needs)
    except OSError:return False

def matching(source,releases,target,req,needs):
    wanted=digest(source/req)
    for old in sorted(releases.iterdir(),key=lambda p:p.stat().st_mtime,reverse=True):
        if old==source.parent or not old.is_dir() or old.is_symlink() or not (old/".ready").is_file():continue
        prior=old/("catholic-library-"+old.name)/req
        layer=old/target
        if prior.is_file() and digest(prior)==wanted and valid_layer(layer,needs,releases):return layer.resolve(strict=True)
    return None

def ensure(source,releases,req,target,needs,installer=None):
    dest=source.parent/target
    if (dest.exists() or dest.is_symlink()):
        if valid_layer(dest,needs,releases):return "already present"
        raise RuntimeError("Unexpected incomplete dependency layer, left untouched")
    prior=matching(source,releases,target,req,needs)
    if prior:
        # Relative within the persistent release volume; never external paths.
        dest.symlink_to(os.path.relpath(prior,dest.parent),target_is_directory=True)
        return "reused exact dependency requirements from "+prior.parent.name
    usage=shutil.disk_usage(releases);reserve=max(2*1024**3,usage.total//5)
    if usage.free<reserve+512*1024**2:raise OSError("Insufficient VPS headroom to install dependencies")
    ap=pathlib.Path(tempfile.mkdtemp(prefix=".dependency-install-",dir=dest.parent))
    try:
        if installer:installer(ap)
        else:subprocess.run([sys.executable,"-m","pip","install","--disable-pip-version-check","--no-cache-dir","--target",str(ap),"-r",str(source/req)],check=True)
        if not valid_layer(ap,needs,releases):raise RuntimeError("Incomplete dependency installation")
        os.rename(ap,dest)
    finally:
        if ap.exists():shutil.rmtree(ap) # own temporary install directory only
    return "installed exact requirement layer"

def main():
    p=argparse.ArgumentParser();p.add_argument("--source",type=pathlib.Path,default=pathlib.Path.cwd());a=p.parse_args()
    source=a.source.resolve(strict=True);releases=source.parent.parent.resolve(strict=True)
    if source.name!="catholic-library-"+source.parent.name or releases.name!="releases":raise SystemExit("Unexpected pinned release location")
    for req,target,needs in REQS:print(target,ensure(source,releases,req,target,needs),flush=True)
    u=shutil.disk_usage(releases);print("VPS filesystem free",u.free,"total",u.total,"reserved",max(2*1024**3,u.total//5),flush=True)

if __name__=="__main__":main()
