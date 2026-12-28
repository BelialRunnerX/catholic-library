#!/usr/bin/env python3
"""Build readable searchable derivatives for verified public-domain editions.

Usage: python deploy/publish_pdf_editions.py --archive /path/to/private/archive --jobs 4
Install dependencies: reportlab, fonttools, pymupdf; Debian fonts-dejavu-core fonts-noto-core.
Never fetches network content; validates original manifest and preserves each source.
"""
import argparse, collections, concurrent.futures, contextlib, fcntl, functools
import hashlib, html, json, os, pathlib, re, shutil, sys, tempfile, time, unicodedata, resource
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont as RLTTFont
from fontTools.ttLib import TTFont
import fitz

REVISION = 2
WIDTH, HEIGHT = 540, 720
LEFT, RIGHT = 48, 48
BODY_TOP, BODY_BOTTOM = 657, 53
BODY_SIZE, LEADING, GAP = 11.0, 15.0, 5.0
INK, MUTED, GOLD = HexColor("#252a29"), HexColor("#5b615c"), HexColor("#8e7045")
MAX_SOURCE, MAX_PDF, MAX_PAGES = 30_000_000, 100_000_000, 15_000
FONT_DIR = pathlib.Path(os.environ.get("BCL_PDF_FONT_DIR", str(pathlib.Path(__file__).resolve().parent/"fonts")))
FONT_PATHS = [
    ("BCLSerif", FONT_DIR / "DejaVuSerif.ttf"),
    ("BCLSans", FONT_DIR / "DejaVuSans.ttf"),
    ("BCLHebrew", FONT_DIR / "NotoSerifHebrew-Regular.ttf"),
    ("BCLBold", FONT_DIR / "DejaVuSerif-Bold.ttf"),
]
COVERAGE={}
def fonts():
    if COVERAGE: return
    for name,path in FONT_PATHS:
        p=pathlib.Path(path)
        if not p.is_file(): raise RuntimeError(f"Required font missing: {p}; vendor supplied deploy/fonts files or set BCL_PDF_FONT_DIR")
        with TTFont(p) as f: COVERAGE[name]=set(f.getBestCmap())
        pdfmetrics.registerFont(RLTTFont(name,str(p)))
@functools.lru_cache(maxsize=65536)
def char_font(c):
    if c.isspace(): return "BCLSerif"
    if 0x0590 <= ord(c) <= 0x05ff and ord(c) in COVERAGE["BCLHebrew"]:return "BCLHebrew"
    for name in ("BCLSerif","BCLSans","BCLHebrew"):
        if ord(c) in COVERAGE[name]:return name
    raise ValueError(f"Source glyph not covered: U+{ord(c):04X}")
@functools.lru_cache(maxsize=65536)
def char_width(c): return pdfmetrics.stringWidth(c,char_font(c),BODY_SIZE)
@functools.lru_cache(maxsize=65536)
def word_width(word): return sum(map(char_width,word))
def runs(text):
    if not text:return
    start=0; prev=char_font(text[0])
    for i,c in enumerate(text[1:],1):
        curr=char_font(c)
        if curr!=prev:yield prev,text[start:i];start=i;prev=curr
    yield prev,text[start:]
def hebrew_visual(text):
    # Hebrew is a right-to-left script. Reverse grapheme-like clusters rather
    # than individual letters/combining marks to retain each diacritic visually.
    clusters=[]
    for ch in text:
        if unicodedata.combining(ch) and clusters:clusters[-1]+=ch
        else:clusters.append(ch)
    return "".join(reversed(clusters))
def draw_line(c,text,x,y,size=BODY_SIZE,preferred=None):
    # Use the primary font unless a glyph really needs fallback; do not replace unsupported characters.
    if preferred and all(ord(ch) in COVERAGE[preferred] or ch.isspace() for ch in text):
        c.setFont(preferred,size);c.drawString(x,y,text);return
    for face,run in runs(text):
        c.setFont(face,size);c.drawString(x,y,hebrew_visual(run) if face=="BCLHebrew" else run);x+=pdfmetrics.stringWidth(run,face,size)
def wrapped(text,maxwidth=WIDTH-LEFT-RIGHT):
    buf=[];width=0.;sw=char_width(" ")
    for word in text.split():
        w=word_width(word)
        if buf and width+sw+w>maxwidth:
            yield " ".join(buf);buf=[];width=0.
        if w>maxwidth:
            # An exceptionally long token (URL or damaged OCR) must wrap, never clip.
            chunk=[];cw=0.
            for ch in word:
                ch_w=char_width(ch)
                if chunk and cw+ch_w>maxwidth:
                    yield "".join(chunk);chunk=[];cw=0.
                chunk.append(ch);cw+=ch_w
            if chunk:buf=["".join(chunk)];width=cw
        else:
            width+=(sw if buf else 0)+w;buf.append(word)
    if buf:yield " ".join(buf)
def canonical(text):
    return re.sub(r"\s+","",text)
def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def safe_child(root,rel,prefix):
    if not isinstance(rel,str):raise ValueError("file path must be string")
    pure=pathlib.PurePosixPath(rel)
    if pure.is_absolute() or not pure.parts or pure.parts[0]!=prefix or ".." in pure.parts:raise ValueError(f"unsafe path {rel}")
    out=(root/pathlib.Path(rel)).resolve()
    if root not in out.parents:raise ValueError(f"path escapes archive {rel}")
    return out
def validate_source(root,r):
    eid=r.get("edition_id","")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}",eid):raise ValueError(f"Invalid edition ID {eid!r}")
    path=safe_child(root,r["file"],"files")
    if not path.is_file():raise ValueError(f"Missing source {eid}: {path}")
    limit=MAX_PDF if r.get("format")=="pdf" else MAX_SOURCE
    if r.get("format") not in ("pdf","txt") or path.stat().st_size!=r["bytes"] or path.stat().st_size>limit or sha(path)!=r["sha256"]:raise ValueError(f"Source integrity check failed: {eid}")
    return path
def pdf_pages(path):
    if path.stat().st_size>MAX_PDF:raise ValueError(f"PDF exceeds bounded output size {path}")
    with fitz.open(path) as d:
        if not d.is_pdf or d.needs_pass or not 0<len(d)<=MAX_PAGES:raise ValueError(f"Invalid/unreadable PDF {path}")
        return len(d)
def cover(c,r,note):
    c.setFillColor(GOLD);c.rect(LEFT,HEIGHT-80,48,2,fill=1,stroke=0)
    c.setFillColor(MUTED);draw_line(c,"BENEDICT'S CATHOLIC LIBRARY",LEFT,HEIGHT-65,10,"BCLBold")
    title=str(r["title"]); words=title.split(); y=HEIGHT-130; line=""
    for w in words:
        nxt=(line+" "+w).strip()
        width=sum(pdfmetrics.stringWidth(run,face,25) for face,run in runs(nxt))
        if line and width>WIDTH-LEFT-RIGHT:
            c.setFillColor(INK);draw_line(c,line,LEFT,y,25,"BCLBold");y-=32;line=w
        else:line=nxt
    if line:c.setFillColor(INK);draw_line(c,line,LEFT,y,25,"BCLBold");y-=50
    blocks=[("Author",r.get("author","")),("Translator / editor",r.get("translator_editor","")),("Historical edition",f"{r.get('publication_year','')} · {r.get('publication','')}"),("Original digital source",r.get("source_item","")),("Rights / reading note",note)]
    for label,value in blocks:
        c.setFillColor(GOLD);draw_line(c,label.upper(),LEFT,y,9,"BCLBold");y-=17
        c.setFillColor(INK)
        for line in wrapped(str(value)):
            draw_line(c,line,LEFT,y,10.2);y-=14
        y-=14
    if y<80:raise ValueError(f"Front matter overflow {r['edition_id']}")
    c.setStrokeColor(GOLD);c.line(LEFT,68,WIDTH-RIGHT,68)
    c.setFillColor(MUTED);draw_line(c,"Historical source text · Book reader edition",LEFT,49,9)
    c.showPage()
def body_header(c,r,number):
    c.setFillColor(MUTED)
    title=str(r["title"])
    while sum(pdfmetrics.stringWidth(run,face,9) for face,run in runs(title))>WIDTH-LEFT-RIGHT:title=title[:-2].rstrip()+"…"
    draw_line(c,title,LEFT,690,9)
    c.setStrokeColor(GOLD);c.setLineWidth(.45);c.line(LEFT,680,WIDTH-RIGHT,680)
    c.line(LEFT,36,WIDTH-RIGHT,36)
    draw_line(c,"Benedict's Catholic Library",LEFT,23,8.5)
    c.setFont("BCLSerif",8.5);c.drawRightString(WIDTH-RIGHT,23,str(number))
    c.setFillColor(INK)
def convert_text(root,r,stage):
    fonts(); source=validate_source(root,r); eid=r["edition_id"]
    raw=source.read_bytes()
    text=raw.decode("utf-8")
    # Universal newlines/whitespace are reflowed only, no lexical substitution.
    text=text.replace("\r\n","\n").replace("\r","\n")
    nonwhite=set(c for c in text if not c.isspace())
    for ch in nonwhite:char_font(ch)
    is_ocr=eid.startswith("ia-") or "OCR" in str(r.get("rights_evidence","")) or "OCR" in str(r.get("rights",""))
    note=("Searchable typeset edition from the original uncorrected archival OCR. Whitespace reflowed; OCR errors retained. Confirm exact quotations and original pagination against the source scan." if is_ocr else "Searchable typeset edition from the original public-domain digital text. Whitespace reflowed for reading; original notices and full source text retained.")
    note+=" U.S. public domain historical edition; local copyright rules may differ."
    out=stage/(eid+".pdf")
    c=canvas.Canvas(str(out),pagesize=(WIDTH,HEIGHT),pageCompression=1,invariant=1)
    c.setTitle(str(r["title"]));c.setAuthor(str(r.get("author","")));c.setSubject("Historical text; "+str(r.get("publication_year","")));c.setCreator("Benedict's Catholic Library PDF typesetter")
    cover(c,r,note)
    number=2; y=BODY_TOP;body_header(c,r,number)
    # Preserve blank-line paragraph boundaries and every non-whitespace code point in original order.
    # Printed edition original page numbers and PG license remain where present in source.
    expected=hashlib.sha256(); expected_counts=collections.Counter(); emitted_chars=0
    for p in re.split(r"\n[ \t]*\n(?:[ \t]*\n)*",text):
        if not p.strip():continue
        if y<BODY_BOTTOM+LEADING:
            c.showPage();number+=1;body_header(c,r,number);y=BODY_TOP
        for line in wrapped(p):
            if y<BODY_BOTTOM:
                c.showPage();number+=1
                if number>MAX_PAGES:raise ValueError(f"Too many pages {eid}")
                body_header(c,r,number);y=BODY_TOP
            draw_line(c,line,LEFT,y); stripped=canonical(line)
            expected.update(stripped.encode());expected_counts.update(stripped);emitted_chars+=len(stripped);y-=LEADING
        y-=GAP
    c.showPage();c.save()
    original=canonical(text)
    if expected.hexdigest()!=hashlib.sha256(original.encode()).hexdigest() or emitted_chars!=len(original):raise ValueError(f"Typesetter content loss before export {eid}")
    # Read every rendered body page back, remove only reflowed whitespace and compare
    # against source. RTL runs may be extracted in visual order rather than logical;
    # in that case require exact total per-character accounting, not silent glyph loss.
    extracted=hashlib.sha256(); read_counts=collections.Counter(); extraction_parts=[]
    with fitz.open(out) as d:
        if len(d)!=number:raise ValueError(f"Page count mismatch {eid}")
        if d.needs_pass:raise ValueError(f"Encrypted derivative {eid}")
        for pg in d:
            if pg.number==0:continue
            # Clip excludes running titles/footer, body baseline y>=53.
            body=pg.get_text("text",clip=fitz.Rect(LEFT-4, HEIGHT-BODY_TOP-18, WIDTH-RIGHT+4, HEIGHT-BODY_BOTTOM+6),flags=fitz.TEXTFLAGS_TEXT)
            canon=canonical(body)
            extracted.update(canon.encode());read_counts.update(canon);extraction_parts.append(canon)
    if extracted.hexdigest()!=expected.hexdigest():
        if expected_counts!=read_counts:
            lost=expected_counts-read_counts; extra=read_counts-expected_counts
            raise ValueError(f"PDF extraction mismatch {eid}: missing {lost.most_common(10)}, extra {extra.most_common(10)}")
        # Only reorderings WITHIN an individual Hebrew run are permissible.
        # All surrounding Latin, Greek, punctuation and other content must stay
        # in exact original order, with no reordering across Hebrew runs.
        def rtl_canon(v):
            return re.sub(r"[\u0590-\u05ff]+",lambda m:"".join(sorted(m.group())),v)
        if rtl_canon(original)!=rtl_canon("".join(extraction_parts)):
            raise ValueError(f"Unexpected extracted text ordering outside a Hebrew run: {eid}")
        integrity="exact non-whitespace extraction outside individually verified Hebrew RTL runs"
    else:integrity="exact non-whitespace text extraction"
    pages=pdf_pages(out)
    rec=dict(edition_id=eid,file=f"pdfs/{eid}.pdf",bytes=out.stat().st_size,sha256=sha(out),format="pdf",media_type="application/pdf",source_sha256=r["sha256"],kind="typeset-historical-text",reading_note=note,pages=pages,renderer_revision=REVISION,extraction_integrity=integrity)
    return rec
def original_pdf(root,r):
    path=validate_source(root,r); pages=pdf_pages(path)
    return dict(edition_id=r["edition_id"],file=r["file"],bytes=r["bytes"],sha256=r["sha256"],format="pdf",media_type="application/pdf",source_sha256=r["sha256"],kind="original-scan",reading_note="Original historical scan; unchanged source file. Read or quote using original pagination. U.S. public domain historical edition; check local rights.",pages=pages,renderer_revision=REVISION,extraction_integrity="original source hash verified")
def atomic_json(path,data):
    fd,tmp=tempfile.mkstemp(prefix=".pdf-manifest-",dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(data,f,ensure_ascii=False,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
        os.chmod(tmp,0o644)  # public manifest, reader runs as separate unprivileged UID
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def limit_worker_output():
    # Prevent even a malformed OCR layout from writing an unbounded PDF.
    resource.setrlimit(resource.RLIMIT_FSIZE,(MAX_PDF,MAX_PDF))

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--archive",required=True,type=pathlib.Path);ap.add_argument("--manifest",type=pathlib.Path);ap.add_argument("--jobs",type=int,default=2);ap.add_argument("--rebuild",action="store_true")
    args=ap.parse_args(); root=args.archive.resolve()
    if not root.is_dir():raise RuntimeError("archive directory does not exist")
    mf=args.manifest or root/"manifest.json"; obj=json.loads(mf.read_text(encoding='utf-8')); rows=obj["records"]
    if not rows or len(rows)>5000:raise ValueError("Invalid record count")
    pdf_dir=root/"pdfs";pdf_dir.mkdir(exist_ok=True)
    if pdf_dir.resolve()!=pdf_dir:raise ValueError("PDF directory must not be symlink")
    with open(root/".pdf-publish.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        # Unique reviewed IDs are mandatory. Invalid individual sources do
        # not prevent publication of complete verified siblings.
        ids=set();valid=[];failed=[]
        for r in rows:
            eid=r.get("edition_id")
            if eid in ids:raise ValueError(f"Duplicate edition ID {eid}")
            ids.add(eid)
            try:
                validate_source(root,r)
                if r["format"] not in ("txt","pdf"):raise ValueError("Unsupported source format")
                valid.append(r)
            except (OSError,ValueError,UnicodeError,KeyError,TypeError) as exc:
                failed.append([eid,str(exc)]);print(eid,"SOURCE FAILED",str(exc),flush=True)
        old={}
        pm=root/"pdf-manifest.json"
        if pm.is_file() and not args.rebuild:
            try:old={r["edition_id"]:r for r in json.loads(pm.read_text())["records"]}
            except Exception:old={}
        result={};todo=[]
        for r in valid:
            eid=r["edition_id"]
            try:
                if r["format"]=="pdf":result[eid]=original_pdf(root,r);continue
                prev=old.get(eid)
                if prev and prev.get("kind")=="typeset-historical-text" and prev.get("renderer_revision")==REVISION and prev.get("source_sha256")==r["sha256"] and prev.get("file")==f"pdfs/{eid}.pdf":
                    path=safe_child(root,prev["file"],"pdfs")
                    if path.is_file() and path.stat().st_size==prev["bytes"] and sha(path)==prev["sha256"] and pdf_pages(path)==prev["pages"]:
                        result[eid]=prev;continue
                todo.append(r)
            except (OSError,ValueError,UnicodeError,KeyError,TypeError) as exc:
                failed.append([eid,str(exc)]);print(eid,"PDF SOURCE FAILED",str(exc),flush=True)
        usage=shutil.disk_usage(root)
        reserve=max(2*1024*1024*1024,usage.total//5)  # user: keep 20% free, minimum 2 GiB
        requested=sum(r["bytes"] for r in todo)
        workers=max(1,min(args.jobs,6))
        if todo and usage.free < reserve+max(workers*MAX_PDF,requested*3):
            failed.extend([[r["edition_id"],"Capacity reserve; deferred"] for r in todo])
            todo=[]
        start=time.monotonic();generated=[]
        with tempfile.TemporaryDirectory(prefix=".publish-",dir=pdf_dir) as stage_str:
            stage=pathlib.Path(stage_str)
            with concurrent.futures.ProcessPoolExecutor(max_workers=workers,initializer=limit_worker_output) as pool:
                pending={};queue=iter(todo)
                def enqueue():
                    try:r=next(queue)
                    except StopIteration:return False
                    if shutil.disk_usage(root).free < reserve+workers*MAX_PDF+2*r["bytes"]:
                        failed.append([r["edition_id"],"Capacity reserve; deferred"])
                        failed.extend([[x["edition_id"],"Capacity reserve; deferred"] for x in queue])
                        return False
                    pending[pool.submit(convert_text,root,r,stage)]=r
                    return True
                for _ in range(workers):
                    if not enqueue():break
                while pending:
                    finished,_=concurrent.futures.wait(pending,return_when=concurrent.futures.FIRST_COMPLETED)
                    for future in finished:
                        eid=pending.pop(future)["edition_id"]
                        try:
                            rec=future.result();result[eid]=rec;generated.append(eid)
                            print(f"{eid}: {rec['pages']} pages, {rec['bytes']} bytes, {rec['extraction_integrity']}",flush=True)
                        except Exception as exc:
                            failed.append([eid,str(exc)]);print(eid,"PDF CONVERSION FAILED",str(exc),flush=True)
                    for _ in range(workers-len(pending)):
                        if not enqueue():break
            # Publish only derivatives that completed whole-text extraction
            # verification. Existing valid derivative files remain untouched.
            for eid in generated:
                os.chmod(stage/(eid+".pdf"),0o644);os.replace(stage/(eid+".pdf"),pdf_dir/(eid+".pdf"))
            records=[result[r["edition_id"]] for r in rows if r["edition_id"] in result]
            if not records:raise RuntimeError("No verified PDF editions; prior manifest left untouched")
            atomic_json(pm,{"schema":1,"records":records})
        usage=shutil.disk_usage(root)
        print(json.dumps({"files":len(records),"expected":len(rows),"generated":len(generated),"bytes":sum(r["bytes"] for r in records),"pages":sum(r["pages"] for r in records),"failures":failed,"disk_free_bytes":usage.free,"disk_total_bytes":usage.total,"reserved_free_bytes":reserve,"duration_seconds":round(time.monotonic()-start,2)}))

if __name__=="__main__":main()
