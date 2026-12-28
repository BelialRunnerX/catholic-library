#!/usr/bin/env python3
"""Index embedded text from exact rights-reviewed local PDFs; never downloads or OCRs."""
from __future__ import annotations
import argparse, contextlib, fcntl, json, os, pathlib, shutil, sqlite3, stat, sys, tempfile, time, unicodedata
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import fitz
from reading_room import Archive
from fulltext_search import INDEX_NAME,SCHEMA,SCHEMA_VERSION,MAX_INDEX_BYTES,MAX_PAGE_CHARS,readonly_index

GiB=1024**3; MiB=1024**2
class CapacityError(RuntimeError):pass

def capacity(root,needed=0):
    use=shutil.disk_usage(root);reserve=max(2*GiB,use.total//5)
    if use.free<reserve+needed:raise CapacityError('Disk capacity reserve would be exceeded; index unchanged')
    return use,reserve

def plan(root,oversize=0):
    old=root/INDEX_NAME
    prior=old.stat().st_size if old.is_file() and not old.is_symlink() else 0
    # Include simultaneous previous and new index sizes, temporary journals,
    # conversion headroom and a minimum scratch allowance; old already consumes disk.
    use=shutil.disk_usage(root);reserve=max(2*GiB,use.total//5)
    needed=max(128*MiB,2*prior+128*MiB)+oversize
    return {'disk_free_bytes':use.free,'disk_total_bytes':use.total,'reserved_free_bytes':reserve,'requested_temporary_bytes':needed,'allowed':use.free>=reserve+needed}

@contextlib.contextmanager
def exclusive(root):
    p=root/'.text-index.lock'
    fd=os.open(p,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):raise OSError('Unsafe index lock')
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
    finally:os.close(fd)

def cleaned(page):
    s=unicodedata.normalize('NFKC',page.get_text('text',sort=True)).replace('\u00ad','')
    s=' '.join(s.replace('\x00',' ').split())
    if len(s)>MAX_PAGE_CHARS:raise ValueError('Page exceeds text bound')
    return s

def build(root,archive):
    root=pathlib.Path(root)
    if root.is_symlink() or not root.is_dir():raise OSError('Unsafe or missing archive directory')
    with exclusive(root):
        records=archive.pdf_records()
        if not records:raise RuntimeError('No verified hosted PDFs; previous text index unchanged')
        old=root/INDEX_NAME
        if old.is_symlink():raise OSError('Unsafe prior index')
        # No-op if every current verified edition already has the exact same
        # published index row. Do not duplicate or rewrite a live index on every deployment.
        if old.is_file():
            try:
                with readonly_index(root) as prior:
                    rows=list(prior.execute('SELECT edition_id,pdf_sha,pages,indexed_pages,skipped_pages FROM editions'))
                    if len(rows)==len(records) and all(r[0] in records and r[1]==records[r[0]]['sha256'] and (records[r[0]].get('pages') is None or r[2]==records[r[0]]['pages']) and 0<=r[3]<=r[2] for r in rows) and prior.execute('PRAGMA quick_check').fetchone()[0]=='ok':
                        use=shutil.disk_usage(root)
                        return {'editions':len(rows),'total_pdf_pages':sum(r[2] for r in rows),'indexed_pages':sum(r[3] for r in rows),'skipped_pages':sum(r[2]-r[3] for r in rows),'added':0,'reused':len(rows),'bytes':old.stat().st_size,'failures':[],'disk_free_bytes':use.free,'disk_total_bytes':use.total,'reserved_free_bytes':max(2*GiB,use.total//5),'seconds':0,'unchanged':True}
            except (sqlite3.Error,OSError):pass
        p=plan(root)
        if not p['allowed']:raise CapacityError('Disk capacity reserve would be exceeded; index unchanged')
        stage=None;start=time.monotonic()
        try:
            with tempfile.NamedTemporaryFile(dir=root,prefix='.text-index-',delete=False) as f:stage=pathlib.Path(f.name)
            # Reuse exact validated edition hash rows; invalid prior index is
            # never used. Work is always done on a separate staging file.
            reused_db=False
            if old.is_file():
                try:
                    with readonly_index(root) as prior:
                        if prior.execute('PRAGMA quick_check').fetchone()[0]=='ok':
                            shutil.copyfile(old,stage);reused_db=True
                except (sqlite3.Error,OSError):pass
            if not reused_db:stage.write_bytes(b'')
            conn=sqlite3.connect(stage)
            failures=[];added=0;reused=0
            try:
                conn.execute('PRAGMA journal_mode=DELETE');conn.execute('PRAGMA synchronous=FULL');conn.execute('PRAGMA temp_store=MEMORY')
                conn.execute('PRAGMA max_page_count='+str(MAX_INDEX_BYTES//conn.execute('PRAGMA page_size').fetchone()[0]))
                if not reused_db:conn.executescript(SCHEMA)
                prior={r[0]:(r[1],r[2]) for r in conn.execute('SELECT edition_id,pdf_sha,pages FROM editions')}
                # Purge only the staging search index for records not currently approved and accessible. Never delete a PDF.
                for eid,(digest,pages) in list(prior.items()):
                    if eid not in records or records[eid]['sha256']!=digest or (records[eid].get('pages') is not None and records[eid]['pages']!=pages):
                        conn.execute('DELETE FROM page_text WHERE edition_id=?',(eid,));conn.execute('DELETE FROM editions WHERE edition_id=?',(eid,));prior.pop(eid,None)
                conn.commit()
                for eid,r in records.items():
                    if eid in prior:reused+=1;continue
                    capacity(root,max(64*MiB,2*r['bytes']))
                    opened=archive.opened_pdf(eid)
                    if not opened:failures.append([eid,'verified file unavailable']);continue
                    metadata,f=opened
                    try:
                        with f,fitz.open(stream=f.read(),filetype='pdf') as doc:
                            if metadata['sha256']!=r['sha256'] or not 0<doc.page_count<=15000:raise ValueError('Invalid PDF identity/page count')
                            if r.get('pages') is not None and r['pages']!=doc.page_count:raise ValueError('Invalid PDF page count')
                            indexed=skipped=0
                            for n,page in enumerate(doc,1):
                                if n%50==1:capacity(root,32*MiB)
                                try:content=cleaned(page)
                                except (ValueError,RuntimeError):skipped+=1;continue
                                if content:
                                    conn.execute('INSERT INTO page_text(edition_id,page,content) VALUES(?,?,?)',(eid,n,content));indexed+=1
                                else:skipped+=1
                            conn.execute('INSERT INTO editions VALUES(?,?,?,?,?)',(eid,r['sha256'],doc.page_count,indexed,skipped));conn.commit();added+=1
                            print(eid,'pages',doc.page_count,'indexed',indexed,'skipped',skipped,flush=True)
                    except CapacityError:raise
                    except (OSError,ValueError,RuntimeError) as ex:
                        conn.rollback();failures.append([eid,str(ex)]);print(eid,'INDEX FAILED',str(ex),flush=True)
                coverage=conn.execute('SELECT COUNT(*),COALESCE(SUM(pages),0),COALESCE(SUM(indexed_pages),0),COALESCE(SUM(pages-indexed_pages),0) FROM editions').fetchone()
                if not coverage[0]:raise RuntimeError('No indexed PDF metadata; previous index unchanged')
                if conn.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise sqlite3.DatabaseError('Invalid index integrity')
                conn.commit()
            finally:conn.close()
            capacity(root,0)
            if stage.stat().st_size>MAX_INDEX_BYTES:raise CapacityError('Index size exceeded')
            os.chmod(stage,0o644)
            with stage.open('rb') as f:os.fsync(f.fileno())
            os.replace(stage,old);stage=None
            after=shutil.disk_usage(root)
            return {'editions':coverage[0],'total_pdf_pages':coverage[1],'indexed_pages':coverage[2],'skipped_pages':coverage[3],'added':added,'reused':reused,'bytes':old.stat().st_size,'failures':failures,'disk_free_bytes':after.free,'disk_total_bytes':after.total,'reserved_free_bytes':p['reserved_free_bytes'],'seconds':round(time.monotonic()-start,2)}
        finally:
            if stage is not None:
                stage.unlink(missing_ok=True)
                pathlib.Path(str(stage)+'-journal').unlink(missing_ok=True)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--archive',default='/srv/bcl-archive');ap.add_argument('--capacity-only',action='store_true');ap.add_argument('--additional-bytes',type=int,default=0);a=ap.parse_args();root=pathlib.Path(a.archive)
    if a.additional_bytes<0:ap.error('additional bytes must be nonnegative')
    if a.capacity_only:
        # Dry run never creates a lock, staging file, query DB, or network request.
        report=plan(root,a.additional_bytes);print(json.dumps(report));return 0 if report['allowed'] else 2
    if a.additional_bytes:ap.error('additional bytes are for capacity-only tests')
    try:print(json.dumps(build(root,Archive(root,True))));return 0
    except (CapacityError,RuntimeError,OSError,sqlite3.Error) as ex:print('Text index deferred:',ex,flush=True);return 1
if __name__=='__main__':sys.exit(main())
