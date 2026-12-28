"""Fetch bounded institutional catalogue searches; no copyrighted bytes or download work."""
import json,re,time,urllib.request,urllib.parse,hashlib,unicodedata
from pathlib import Path
FIELDS=['identifier','title','creator','date','publisher','collection','subject','language','rights','licenseurl','possible-copyright-status','access-restricted-item','volume']
QUERIES=[
('kelly-theology', 'collection:kellylibrary AND mediatype:texts AND year:[1400 TO 1930] AND (subject:"Catholic Church" OR subject:theology OR subject:patristics OR subject:"Fathers of the church") AND language:eng'),
('kelly-spirituality','collection:kellylibrary AND mediatype:texts AND year:[1400 TO 1930] AND (subject:"Spiritual life" OR subject:saints OR subject:prayer OR subject:"Christian ethics" OR subject:"Christian life" OR subject:"Devotional literature") AND language:eng'),
('toronto-patristic','collection:university_of_toronto AND mediatype:texts AND year:[1400 TO 1930] AND (subject:"Fathers of the church" OR subject:patristics OR title:"patrologia" OR title:"ante-nicene" OR title:"nicene and post-nicene" OR subject:"Church history")'),
('toronto-catholic','collection:university_of_toronto AND mediatype:texts AND year:[1400 TO 1930] AND subject:"Catholic Church" AND language:eng'),
('toronto-doctors','collection:university_of_toronto AND mediatype:texts AND year:[1400 TO 1930] AND (creator:"Thomas Aquinas" OR creator:Augustine OR creator:Chrysostom OR creator:Bellarmine OR creator:Bonaventure OR creator:"Francis de Sales" OR creator:Liguori OR creator:Newman OR creator:Anselm OR creator:"Teresa of Avila" OR creator:"John of the Cross" OR creator:"Pope Leo XIII" OR creator:"Pope Gregory" OR creator:"Pope Pius" OR creator:"Bernard of Clairvaux")'),
('princeton','collection:Princeton AND mediatype:texts AND year:[1400 TO 1930] AND (subject:"Catholic Church" OR subject:"Fathers of the church" OR subject:patristics OR subject:"Theology, Doctrinal") AND language:eng'),
]
ID=re.compile(r'[A-Za-z0-9_.-]{1,120}\Z')
def get_json(url, maxsize=32*1024*1024):
    req=urllib.request.Request(url,headers={'User-Agent':'BenedictsCatholicLibrary/1.0 (public-domain bibliographic discovery; no bulk scrape)'})
    with urllib.request.urlopen(req,timeout=60) as r:data=r.read(maxsize+1)
    if len(data)>maxsize:raise ValueError('metadata too large')
    return json.loads(data)
def query(q,page=1,rows=500):
    base='https://archive.org/advancedsearch.php?'
    params=urllib.parse.urlencode({'q':q,'fl[]':FIELDS,'rows':rows,'output':'json','page':page,'sort[]':'identifier asc'},doseq=True)
    return get_json(base+params)['response']
def array(value):
    return value if isinstance(value,list) else [value] if value else []
def normalize(s):
    return re.sub(r'[^a-z0-9]+',' ',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()).strip()
def edition_id(eid):
    direct='ia-'+eid.lower()
    return direct if re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,79}',direct) else 'ia-scan-'+hashlib.sha256(eid.encode()).hexdigest()[:32]
def catalogue_id(eid):
    return 'ext-'+hashlib.sha256(('https://archive.org/details/'+urllib.parse.quote(eid)).encode()).hexdigest()[:16]
def candidate(r, source):
    eid=r.get('identifier','')
    if not isinstance(eid,str) or not ID.fullmatch(eid):return None
    # Catalogue-level rights screen; actual file and title page still pending.
    if r.get('possible-copyright-status')!='NOT_IN_COPYRIGHT':return None
    if str(r.get('access-restricted-item','false')).lower()!='false':return None
    yearmatch=re.match(r'^([1-2]\d{3})(?:-01-01T00:00:00Z)?$',str(r.get('date','')))
    if not yearmatch or not 1400<=int(yearmatch[1])<=1930:return None
    if not all(isinstance(r.get(k),str) and r[k].strip() for k in ('title','publisher')):return None
    creator='; '.join(array(r.get('creator')))
    if not creator:return None
    title=r['title']
    # Exclude obvious serial/ephemera/duplicate padding. Keep complete multi-volume monographs.
    if re.search(r'\b(directory|almanac|catalogue|catalog|journal|review|gazette|newspaper|register|bulletin|transactions|minutes|circular|newsletter|periodical|periodicals|obituaries|annual report|diocesan report|handbook of the diocese|proceedings)\b',normalize(title)):return None
    if any('genealog' in normalize(x) for x in array(r.get('subject'))):return None
    subjects=array(r.get('subject'))
    coll=[v for v in array(r.get('collection')) if not v.startswith('fav-')]
    return {'edition_id':edition_id(eid), 'catalogue_id':catalogue_id(eid), 'source_identifier':eid,'title':title,'author':creator,
            'publication_year':int(yearmatch[1]),'publication':r['publisher'],
            'volume':r.get('volume'),'subjects':subjects,'language':array(r.get('language')),
            'source_item':'https://archive.org/details/'+urllib.parse.quote(eid),
            'metadata_url':'https://archive.org/metadata/'+urllib.parse.quote(eid),
            'source_collection':coll,'source_discovery':source,
            'rights':'Catalogue flags NOT_IN_COPYRIGHT; historical edition dated before 1931. US public-domain candidate only.',
            'rights_evidence':f"Institutional search entry: publisher {r['publisher']}; contributor(s) {creator}; publication date {r['date']}; possible-copyright-status NOT_IN_COPYRIGHT.",
            'status':'catalogue-screened-not-file-verified'}
def key(r):
    # Different complete volumes legitimate; identical titles volume and author count once, even across historical reprints.
    return normalize(r['title']),normalize(r['author'].split(';')[0]),normalize(str(r.get('volume') or ''))
def build(raw):
    good={}
    for src,path in raw:
        for r in json.loads(path.read_text())['docs']:
            c=candidate(r,src)
            if c:good.setdefault(key(c),c)
    return sorted(good.values(),key=lambda r:(r['source_discovery'],r['title'].lower(),r['edition_id']))
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--pages',type=int,default=1,choices=range(1,9))
    p.add_argument('--rows',type=int,default=500,choices=range(50,1001))
    p.add_argument('--cache',type=Path,default=Path('metadata-cache'))
    p.add_argument('--output',type=Path,default=Path('candidates.json'))
    args=p.parse_args();args.cache.mkdir(exist_ok=True); raw=[]
    for src,q in QUERIES:
        for page in range(1,args.pages+1):
            f=args.cache/f'{src}-{args.rows}-{page}.json'
            if not f.exists():
                try:
                    d=query(q,page,args.rows)
                    # Never archive unrelated favorite collections/user associations.
                    for record in d['docs']:
                        record['collection']=[v for v in array(record.get('collection')) if not v.startswith('fav-')]
                    tmp=f.with_suffix('.tmp');tmp.write_text(json.dumps(d,ensure_ascii=False));tmp.replace(f)
                    time.sleep(2)
                except Exception as e:print('Query failed:',src,page,type(e).__name__,flush=True);break
            d=json.loads(f.read_text());print(src,page,d.get('numFound'),len(d.get('docs',[])),flush=True)
            raw.append((src,f))
            if len(d['docs'])<args.rows:break
            # A partial run remains useful; update candidate file atomically after every page.
            rows=build(raw);tmp=args.output.with_suffix('.tmp');tmp.write_text(json.dumps({'records':rows,'count':len(rows),'status':'rights metadata screened; no files yet approved or fetched'},ensure_ascii=False,indent=2));tmp.replace(args.output)
    rows=build(raw);tmp=args.output.with_suffix('.tmp');tmp.write_text(json.dumps({'records':rows,'count':len(rows),'status':'rights metadata screened; no files yet approved or fetched'},ensure_ascii=False,indent=2));tmp.replace(args.output)
    print('Candidate distinct works/volumes:',len(rows),flush=True)
