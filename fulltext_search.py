"""Read-only FTS5 search of verified, page-addressable public archive PDFs."""
from __future__ import annotations
import contextlib, os, re, sqlite3, stat, time, unicodedata
from pathlib import Path
from reading_room import ID, SHA

INDEX_NAME='pdf-text-index.sqlite3'
SCHEMA_VERSION=1
MAX_INDEX_BYTES=2*1024**3
MAX_PAGE_CHARS=96_000
MAX_QUERY=160
MAX_RESULTS=25
SCHEMA='''
CREATE TABLE editions(edition_id TEXT PRIMARY KEY,pdf_sha TEXT NOT NULL,pages INTEGER NOT NULL,indexed_pages INTEGER NOT NULL,skipped_pages INTEGER NOT NULL);
CREATE VIRTUAL TABLE page_text USING fts5(edition_id UNINDEXED,page UNINDEXED,content,tokenize='unicode61 remove_diacritics 2');
PRAGMA user_version=1;
'''

def query_expression(q, phrase=False):
    if not isinstance(q,str) or len(q)>MAX_QUERY:raise ValueError('Search must be at most 160 characters.')
    tokens=re.findall(r'[^\W_]+',unicodedata.normalize('NFKC',q),flags=re.UNICODE)
    if not 1<=len(tokens)<=12 or any(len(t)>80 for t in tokens):raise ValueError('Enter between 1 and 12 search words.')
    # No user-supplied FTS expressions, wildcard, operators, or column syntax.
    return '"'+' '.join(tokens)+'"' if phrase else ' AND '.join('"'+t+'"' for t in tokens)

@contextlib.contextmanager
def readonly_index(root):
    root=Path(root);p=root/INDEX_NAME
    if root.is_symlink() or p.is_symlink():raise OSError('Unsafe index location')
    st=p.stat()
    if not stat.S_ISREG(st.st_mode) or not 0<st.st_size<=MAX_INDEX_BYTES:raise OSError('Invalid index size')
    # A new connection to a safely atomically replaced index sees a consistent
    # immutable snapshot; no journal, lock file, or writes on the web volume.
    c=sqlite3.connect(p.resolve().as_uri()+'?mode=ro&immutable=1',uri=True,timeout=2)
    try:
        c.row_factory=sqlite3.Row;c.execute('PRAGMA query_only=ON');c.execute('PRAGMA trusted_schema=OFF')
        if c.execute('PRAGMA user_version').fetchone()[0]!=SCHEMA_VERSION:raise sqlite3.DatabaseError('Unsupported index schema')
        yield c
    finally:c.close()

def search(archive,q,phrase=False,edition=None,limit=MAX_RESULTS):
    expr=query_expression(q,phrase)
    if edition is not None and (not isinstance(edition,str) or not ID.fullmatch(edition)):raise ValueError('Invalid edition identifier.')
    if not archive.approved:return {'available':False,'results':[],'indexed_editions':0,'indexed_pages':0,'total_pdf_pages':0}
    limit=max(1,min(MAX_RESULTS,int(limit)))
    # Establish the exact currently verified PDF set, including when an index
    # remains from an earlier release. Never report stale coverage or snippets.
    records=archive.pdf_records()
    total=sum(r.get('pages') or 0 for r in records.values())
    unavailable={'available':False,'results':[],'indexed_editions':0,'indexed_pages':0,'total_pdf_pages':total}
    if not records:return unavailable
    try:
        with readonly_index(archive.path) as c:
            deadline=time.monotonic()+1.5
            c.set_progress_handler(lambda: int(time.monotonic()>deadline),1000)
            valid={}
            for r in c.execute('SELECT edition_id,pdf_sha,pages,indexed_pages FROM editions'):
                current=records.get(r['edition_id'])
                if not current or current['sha256']!=r['pdf_sha'] or (current.get('pages') is not None and current['pages']!=r['pages']):continue
                if type(r['pages']) is not int or type(r['indexed_pages']) is not int or not 0<=r['indexed_pages']<=r['pages']<=15000:continue
                valid[r['edition_id']]=r
            if not valid:return unavailable
            searchable=sum(r['indexed_pages'] for r in valid.values())
            # When a reviewed scan is served before the publisher emits page metadata,
            # the exact current SHA-matched index may supply its real page count.
            total+=sum(r['pages'] for eid,r in valid.items() if records[eid].get('pages') is None)
            allowed=[eid for eid in valid if edition is None or eid==edition]
            candidates=[]
            if allowed:
                # SQL parameters, not interpolated input: stale records cannot
                # displace relevant current matches in the bounded ranked list.
                sql="""SELECT page_text.edition_id,page_text.page,editions.pdf_sha,editions.pages,
                    snippet(page_text,2,'','',' … ',24) AS excerpt,bm25(page_text) AS rank
                    FROM page_text JOIN editions ON editions.edition_id=page_text.edition_id
                    WHERE page_text MATCH ? AND page_text.edition_id IN ("""+','.join('?' for _ in allowed)+") ORDER BY rank,page_text.edition_id,page_text.page LIMIT ?"
                candidates=c.execute(sql,[expr,*allowed,limit*3]).fetchall()
    except (OSError,sqlite3.Error):return unavailable
    results=[]
    for row in candidates:
        eid=row['edition_id'];digest=row['pdf_sha'];page=row['page']
        if not isinstance(eid,str) or not ID.fullmatch(eid) or not isinstance(digest,str) or not SHA.fullmatch(digest) or type(page) is not int or not 1<=page<=row['pages']:continue
        r=records.get(eid)
        if eid not in valid or not r or r['sha256']!=digest or (r.get('pages') is not None and page>r['pages']):continue
        excerpt=' '.join(str(row['excerpt']).split())[:800]
        results.append({'edition_id':eid,'title':r['title'],'author':r['author'],'publication_year':r['publication_year'],'edition_kind':r['kind'],'page':page,'excerpt':excerpt,'sha256':digest,'reader_url':f'/reading-room.html?edition={eid}&page={page}'})
        if len(results)>=limit:break
    return {'available':True,'results':results,'indexed_editions':len(valid),'indexed_pages':searchable,'total_pdf_pages':total,'result_limit':limit}
