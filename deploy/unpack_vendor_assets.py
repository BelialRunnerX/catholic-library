#!/usr/bin/env python3
"""Restore pinned redistributable local PDF.js and font assets; no network."""
import hashlib, io, json, os, pathlib, tarfile, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
VENDOR = ROOT / "deploy/vendor-assets"
MAX_COMPRESSED = 12 * 1024 * 1024
MAX_EXPANDED = 24 * 1024 * 1024

def sha(b): return hashlib.sha256(b).hexdigest()
def exact(b, obj):
    if len(b) != obj["bytes"] or sha(b) != obj["sha256"]:
        raise ValueError("Vendor asset digest/length mismatch")

def allowed(name):
    p = pathlib.PurePosixPath(name)
    return not p.is_absolute() and ".." not in p.parts and len(p.parts) >= 3 and (
        p.parts[:2] == ("public", "pdfjs") or p.parts[:2] == ("deploy", "fonts"))

def main():
    m = json.loads((VENDOR / "manifest.json").read_text())
    if m.get("schema") != 1 or not 0 < m["archive"]["bytes"] <= MAX_COMPRESSED:
        raise ValueError("Vendor manifest")
    parts = []
    names = set()
    for part in m["parts"]:
        name = part["name"]
        if pathlib.Path(name).name != name or name in names or not name.startswith("vendor-assets.part-"):
            raise ValueError("Invalid part")
        names.add(name)
        p = VENDOR / name
        if p.is_symlink() or not p.is_file(): raise ValueError("Vendor part not regular")
        data = p.read_bytes(); exact(data, part); parts.append(data)
        if sum(map(len, parts)) > MAX_COMPRESSED: raise ValueError("Vendor package too large")
    data = b"".join(parts); exact(data, m["archive"])
    files = m["files"]
    expected = {x["path"]: x for x in files}
    if len(expected) != len(files) or not all(allowed(x) for x in expected) or sum(x["bytes"] for x in files)>MAX_EXPANDED:
        raise ValueError("Invalid asset manifest")
    verified = {}
    with tarfile.open(fileobj=io.BytesIO(data),mode="r:gz") as t:
        for member in t:
            if member.isdir():
                if member.name not in ("public/pdfjs","deploy/fonts") and not allowed(member.name): raise ValueError("Unexpected directory")
                continue
            if not member.isfile() or member.name not in expected or member.name in verified:
                raise ValueError("Unexpected tar member")
            obj = expected[member.name]
            if member.size != obj["bytes"]: raise ValueError("Unexpected member length")
            content = t.extractfile(member).read()
            exact(content, obj); verified[member.name] = content
    if set(verified) != set(expected): raise ValueError("Missing vendor assets")
    for name, content in verified.items():
        dest = ROOT / name
        # Reject symlink components; release source is owner-controlled and pinned.
        if any(p.is_symlink() for p in [dest, *dest.parents] if p == ROOT or ROOT in p.parents):
            raise ValueError("Symlink component in vendor path")
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            if not dest.is_file() or dest.read_bytes() != content: raise ValueError("Unexpected existing vendor file")
            continue
        with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as f:
            tmp = pathlib.Path(f.name); f.write(content); f.flush(); os.fsync(f.fileno())
        try:
            os.chmod(tmp, 0o644)
            os.link(tmp, dest)
        finally: tmp.unlink(missing_ok=True)
    print(f"Verified and restored {len(verified)} licensed vendor files.")

if __name__ == "__main__": main()
