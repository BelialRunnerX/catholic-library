"""Enrich selected bibliographic candidates with exact public PDF derivative facts.
Metadata-only. A second explicit approval gate is required before downloading.
"""
import argparse,hashlib,json,re,time,urllib.parse
from pathlib import Path
from discover import get_json, normalize, ID, array

MAX_PDF=64*1024*1024
MIN_PDF=20*1024
MAX_TXT=16*1024*1024
ECONOMICAL_PDF=20*1024*1024
MAX_PUBLISHER_PDF=30_000_000
HASH1=re.compile(r'[0-9a-f]{40}\Z')
HASHMD5=re.compile(r'[0-9a-f]{32}\Z')
NEGATIVE=re.compile(r'all rights reserved|in copyright|copyrighted|permission required|not for redistribution|no redistribution|non-commercial only|noncommercial only|educational use only',re.I)
INST=('university of toronto','kelly','princeton theological seminary','princeton university')
ALLOWED_COLLECTIONS={'kellylibrary','university_of_toronto','Princeton'}

def metadata_review(c,d):
    m=d.get('metadata',{})
    eid=c['source_identifier']
    if not ID.fullmatch(eid) or d.get('is_dark') or m.get('identifier')!=eid:raise ValueError('identifier/restricted')
    if m.get('mediatype')!='texts' or m.get('possible-copyright-status')!='NOT_IN_COPYRIGHT':raise ValueError('copyright not explicit')
    if str(m.get('access-restricted-item','false')).lower()!='false' or m.get('noindex')=='true':raise ValueError('access restricted')
    coll=set(array(m.get('collection')))
    contributor=str(m.get('contributor',''))
    if not coll.intersection(ALLOWED_COLLECTIONS) or not any(s in contributor.lower() for s in INST):raise ValueError('institutional provenance absent')
    date=re.fullmatch(r'([1-2]\d{3})(?:-([1-2]\d{3}))?',str(m.get('date','')))
    if not date or int(date[1])!=c['publication_year'] or int(date[2] or date[1])>1930:raise ValueError('edition date mismatch')
    if normalize(str(m.get('title','')))!=normalize(c['title']) or normalize(str(m.get('publisher','')))!=normalize(c['publication']):raise ValueError('edition bibliographic mismatch')
    if NEGATIVE.search(str(m.get('rights',''))+' '+str(m.get('licenseurl',''))+' '+str(m.get('copyright',''))):raise ValueError('restricted rights')
    files=[]; texts=[]
    for f in d.get('files',[]):
        name=f.get('name','')
        if not isinstance(name,str):continue
        pdf=name==eid+'.pdf' and f.get('format') in ('Text PDF','Image Container PDF','PDF')
        txt=name==eid+'_djvu.txt' and f.get('format')=='DjVuTXT' and f.get('source')=='derivative' and f.get('original')==eid+'_djvu.xml'
        if not pdf and not txt:continue
        if f.get('private') in ('true',True) or str(f.get('viruscheck','')).lower()=='infected':continue
        try:size=int(f.get('size',0))
        except (TypeError,ValueError):continue
        if not MIN_PDF<=size<=(MAX_PDF if pdf else MAX_TXT):continue
        if not HASH1.fullmatch(str(f.get('sha1',''))) or not HASHMD5.fullmatch(str(f.get('md5',''))):continue
        (files if pdf else texts).append(f)
    # Prefer source-specific institution scan, searchable derivative, complete PDF named after item.
    if not files and not texts:raise ValueError('no public bounded checksum-bearing PDF or complete OCR derivative')
    if files and int(files[0]['size'])>MAX_PUBLISHER_PDF and not texts:raise ValueError('original PDF exceeds renderer source bound and no complete OCR')
    files.sort(key=lambda f:(f['name']!=eid+'.pdf',f['format']!='Text PDF',-int(f['size'])))
    f=files[0] if files and (int(files[0]['size'])<=ECONOMICAL_PDF or not texts) else texts[0]
    fmt='pdf' if f['name']==eid+'.pdf' else 'txt'
    public_source={k:m.get(k) for k in ('identifier','title','creator','date','publisher','contributor','scanningcenter','sponsor','rights','licenseurl','possible-copyright-status','description','volume','language','ppi','imagecount')}
    source_file={k:f.get(k) for k in ('name','format','size','sha1','md5','source','original')}
    out=dict(c);out.update({
        'source_download':f'https://archive.org/download/{urllib.parse.quote(eid)}/{urllib.parse.quote(f["name"])}',
        'source_file':source_file,'source_facts':public_source,'source_bytes':int(f['size']),
        'source_sha1':f['sha1'],'source_md5':f['md5'],'source_format':fmt,'format':fmt,'media_type':'application/pdf' if fmt=='pdf' else 'text/plain; charset=utf-8',
        'planned_pdf_kind':'source-original' if fmt=='pdf' else 'searchable-ocr-typeset-derivative',
        'available_original_pdf':({k:files[0].get(k) for k in ('name','format','size','sha1','md5')} if files else None),
        'rights':'Public-domain printed edition in the United States on pre-1931 publication basis; institution metadata explicitly NOT_IN_COPYRIGHT. No restricted license or access flags found. Actual scan review and file validation pending.',
        'rights_evidence':f"Internet Archive item metadata: {m['date']}, {m['publisher']}, {contributor}, copyright marker NOT_IN_COPYRIGHT, exact canonical {'PDF' if fmt=='pdf' else 'whole-book OCR text'} derivative {f['name']} ({f['size']} bytes).",
        'verified_at':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
        'status':'item-metadata-screened-awaiting-file-and-operator-review',
        'hosting_review':'US only; do not publish until operator approves exact metadata manifest and file is validated. No claim of worldwide public domain.'
    })
    return out

def priority(c):
    # Patristics and Catholic theology first; wider church history after.
    text=normalize(c['title']+' '+c['author']+' '+' '.join(c['subjects']))
    patristic=['augustine','aquinas','ambrose','athanasius','chrysostom','jerome','gregory','cyril','basil','patristic','fathers of the church','patrologia','irenaeus','tertullian','origen','clement','ignatius of antioch','eusebius','cyprian','nicene','justin martyr','maximus','john damascene']
    catholic=['catholic','council','dogmatic','theology','encyclical','sacrament','papal','mass','eucharist','thomistic','theological','catechism','canon law','church history','pope','liturgy','liturgical','saint','prayer']
    return (-sum(x in text for x in patristic),-sum(x in text for x in catholic),c['title'])
def save(path,data):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2));tmp.replace(path)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--candidates',type=Path,default=Path('candidates.json'))
    p.add_argument('--reviewed',type=Path,default=Path('reviewed.json'))
    p.add_argument('--limit',type=int,default=120,choices=range(1,501))
    p.add_argument('--delay',type=float,default=2)
    p.add_argument('--metadata-cache',type=Path,default=Path('item-cache'))
    p.add_argument('--exclude-existing',type=Path,help='Existing hosted manifest; source IDs not reacquired')
    args=p.parse_args();args.metadata_cache.mkdir(exist_ok=True)
    rows=json.loads(args.candidates.read_text())['records']
    state=json.loads(args.reviewed.read_text()) if args.reviewed.exists() else {'records':[],'rejected':[]}
    visited={x['edition_id'] for x in state['records']+state['rejected']}
    existing=set()
    if args.exclude_existing:
        existing={x.get('source_item','').rstrip('/') for x in json.loads(args.exclude_existing.read_text())['records']}
    rows=[c for c in rows if c['source_item'].rstrip('/') not in existing]
    from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED
    # Interleave major authors/series so the first batch isn't all volumes of one set.
    groups={}
    for c in sorted(rows,key=priority):
        if c['edition_id'] in visited:continue
        k=normalize(c['author'].split(';')[0])
        groups.setdefault(k,[]).append(c)
    order=[]
    while groups and len(order)<args.limit:
        for k in list(groups):
            order.append(groups[k].pop(0))
            if not groups[k]:del groups[k]
            if len(order)>=args.limit:break
    def inspect(c):
        cache=args.metadata_cache/(c['edition_id']+'.json')
        if cache.exists():d=json.loads(cache.read_text())
        else:
            d=get_json(c['metadata_url'],maxsize=8*1024*1024)
            m=d.get('metadata',{});m['collection']=[x for x in array(m.get('collection')) if not x.startswith('fav-')]
            keep=('identifier','mediatype','title','creator','date','publisher','contributor','scanningcenter','sponsor','rights','licenseurl','copyright','possible-copyright-status','description','volume','language','ppi','imagecount','collection','access-restricted-item','noindex')
            d={'metadata':{k:m[k] for k in keep if k in m},'is_dark':d.get('is_dark',False),'files':[f for f in d.get('files',[]) if f.get('format') in ('Text PDF','Image Container PDF','PDF','DjVuTXT')]}
            save(cache,d)
        return metadata_review(c,d)
    def collect(done,futures):
        for f in done:
            c=futures.pop(f)
            try:
                r=f.result();state['records'].append(r)
                print('Metadata-qualified',r['edition_id'],r['format'],round(r['source_bytes']/1024**2,2),'MiB',flush=True)
            except ValueError as e:state['rejected'].append({'edition_id':c['edition_id'],'reason':str(e)})
            except Exception as e:
                print('Temporary provider failure:',type(e).__name__,'retry later',flush=True)
                time.sleep(10)
            state['count']=len(state['records']);state['total_source_bytes']=sum(r['source_bytes'] for r in state['records'])
            save(args.reviewed,state)
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures={}
        for c in order:
            if len(futures)>=3:
                done,_=wait(futures,return_when=FIRST_COMPLETED);collect(done,futures)
            futures[pool.submit(inspect,c)]=c
            # Rate bound: at most one new API request every two seconds, max 3 outstanding.
            time.sleep(max(2,args.delay))
        while futures:
            done,_=wait(futures,return_when=FIRST_COMPLETED);collect(done,futures)
    print('Qualified',len(state['records']),'Rejected',len(state['rejected']),flush=True)
