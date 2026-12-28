"""Bounded, restartable acquisition of operator-reviewed institutional public-domain PDFs.
Writes a staging directory, not the live archive. Refuses unreviewed manifests.
"""
import argparse,hashlib,json,os,re,shutil,stat,subprocess,sys,time,urllib.parse,urllib.request
from pathlib import Path
from review import MAX_PDF,MAX_TXT,MIN_PDF,HASH1,HASHMD5,save
from discover import ID,edition_id

MAX_BATCH=100
ALLOWED_REDIRECT=re.compile(r'(?:[a-z0-9-]+\.)*archive\.org\Z',re.I)

class ArchiveRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        u=urllib.parse.urlsplit(newurl)
        if u.scheme!='https' or not u.hostname or not ALLOWED_REDIRECT.fullmatch(u.hostname) or u.username or u.password or u.port not in (None,443):raise ValueError('unexpected redirect destination')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def safe_record(r):
    eid=r.get('source_identifier','')
    if not isinstance(eid,str) or not ID.fullmatch(eid) or r.get('edition_id')!=edition_id(eid):raise ValueError('invalid ID')
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,79}',r['edition_id']):raise ValueError('invalid record ID')
    if r.get('status')!='item-metadata-screened-awaiting-file-and-operator-review' or type(r.get('publication_year')) is not int or not 1400<=r['publication_year']<=1930:raise ValueError('not rights-screened')
    fmt=r.get('source_format',r.get('format'))
    if fmt not in ('pdf','txt'):raise ValueError('invalid source format')
    if type(r.get('source_bytes')) is not int or not MIN_PDF<=r['source_bytes']<=(MAX_PDF if fmt=='pdf' else MAX_TXT):raise ValueError('invalid size')
    if not HASH1.fullmatch(str(r.get('source_sha1',''))) or not HASHMD5.fullmatch(str(r.get('source_md5',''))):raise ValueError('missing provider checksums')
    facts=r.get('source_facts',{})
    if facts.get('identifier')!=eid or facts.get('possible-copyright-status')!='NOT_IN_COPYRIGHT' or not re.fullmatch(str(r['publication_year'])+r'(?:-[1-2]\d{3})?',str(facts.get('date'))):raise ValueError('rights evidence mismatch')
    if int(str(facts['date']).split('-')[-1])>1930:raise ValueError('late edition')
    f=r.get('source_file',{})
    name=eid+'.pdf' if fmt=='pdf' else eid+'_djvu.txt'
    if fmt=='txt' and (f.get('format')!='DjVuTXT' or f.get('original')!=eid+'_djvu.xml' or f.get('source')!='derivative'):raise ValueError('not whole-book OCR text')
    if f.get('name')!=name or str(f.get('size'))!=str(r['source_bytes']) or f.get('sha1')!=r['source_sha1'] or f.get('md5')!=r['source_md5']:raise ValueError('source file evidence mismatch')
    exact='https://archive.org/download/'+urllib.parse.quote(eid)+'/'+urllib.parse.quote(name)
    if r.get('source_download')!=exact:raise ValueError('source URL mismatch')
    return exact

def hash_file(path):
    h1=hashlib.sha1();md5=hashlib.md5(usedforsecurity=False);h256=hashlib.sha256();n=0
    with path.open('rb') as f:
        while block:=f.read(1024*1024):
            n+=len(block);h1.update(block);md5.update(block);h256.update(block)
            if n>MAX_PDF:raise ValueError('file too large')
    return n,h1.hexdigest(),md5.hexdigest(),h256.hexdigest()

def check_bytes(path,r):
    if path.is_symlink() or not path.is_file():raise ValueError('not a regular file')
    if path.stat().st_size!=r['source_bytes']:raise ValueError('size mismatch')
    fmt=r.get('source_format',r.get('format','pdf'))
    n,sha1,md5,sha256=hash_file(path)
    if (n,sha1,md5)!=(r['source_bytes'],r['source_sha1'],r['source_md5']):raise ValueError('provider checksum mismatch')
    if fmt=='txt':
        if n>MAX_TXT:raise ValueError('OCR source too large')
        text=path.read_bytes().decode('utf-8-sig')
        if '\x00' in text or len(text.split())<300:raise ValueError('invalid or too short OCR')
        meta={'word_count':len(text.split()),'characters':len(text),'note':'Complete provider OCR derivative transferred; historical text OCR quality and title-page/completeness require review.'}
    else:
        with path.open('rb') as f:
            if not f.read(5)==b'%PDF-':raise ValueError('bad PDF magic')
            f.seek(max(0,path.stat().st_size-4096));tail=f.read()
            if b'%%EOF' not in tail:raise ValueError('PDF appears truncated')
        proc=subprocess.run([sys.executable,str(Path(__file__).with_name('validate_pdf.py')),str(path)],capture_output=True,text=True,timeout=120,check=True)
        meta=json.loads(proc.stdout)
        if type(meta.get('pages')) is not int or meta['pages']<1:raise ValueError('invalid PDF page catalog')
    return sha256,meta

def download(r,root):
    url=safe_record(r)
    fmt=r.get('source_format',r.get('format'))
    path=root/'files'/(r['edition_id']+'.'+fmt)
    if path.is_symlink():raise ValueError('symlink refused')
    if path.exists():
        sha256,meta=check_bytes(path,r)
        return path,sha256,meta
    tmp=path.with_suffix('.part')
    if tmp.exists():
        if tmp.is_symlink():raise ValueError('symlink refused')
        tmp.unlink()
    opener=urllib.request.build_opener(ArchiveRedirect())
    req=urllib.request.Request(url,headers={'User-Agent':'BenedictsCatholicLibrary/1.0 (public-domain archival preservation)','Accept':'application/pdf' if fmt=='pdf' else 'text/plain','Accept-Encoding':'identity'})
    deadline=time.monotonic()+360
    try:
        with opener.open(req,timeout=60) as resp,tmp.open('xb') as f:
            if resp.headers.get('Content-Length') and int(resp.headers['Content-Length'])!=r['source_bytes']:raise ValueError('provider size changed')
            n=0
            while block:=resp.read(1024*1024):
                n+=len(block)
                if n>r['source_bytes'] or time.monotonic()>deadline:raise ValueError('download limit')
                f.write(block)
            f.flush();os.fsync(f.fileno())
        sha256,meta=check_bytes(tmp,r)
        tmp.replace(path);os.chmod(path,0o644)
        return path,sha256,meta
    finally:
        if tmp.exists():tmp.unlink()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--reviewed',type=Path,required=True)
    p.add_argument('--reviewed-sha256',required=True,help='SHA256 of exact operator-reviewed JSON manifest')
    p.add_argument('--staging',type=Path,required=True)
    p.add_argument('--limit',type=int,default=25,choices=range(1,MAX_BATCH+1))
    p.add_argument('--max-download-mib',type=int,default=1000,choices=range(1,8193))
    p.add_argument('--confirm-us-hosting',action='store_true',required=True)
    p.add_argument('--delay',type=float,default=3)
    a=p.parse_args()
    raw=a.reviewed.read_bytes()
    if len(raw)>32*1024*1024 or hashlib.sha256(raw).hexdigest()!=a.reviewed_sha256:raise SystemExit('reviewed manifest digest mismatch')
    if a.staging.is_symlink() or (a.staging/'files').is_symlink():raise SystemExit('staging location cannot be a symlink')
    a.staging.mkdir(parents=True,exist_ok=True);(a.staging/'files').mkdir(exist_ok=True)
    path=a.staging/'staged-manifest.json'
    state=json.loads(path.read_text()) if path.exists() else {'records':[]}
    completed={r['edition_id'] for r in state['records']};n=0;total=0
    for r in json.loads(raw)['records']:
        if r['edition_id'] in completed:continue
        if n>=a.limit:break
        expected=r['source_bytes']
        if total+expected>a.max_download_mib*1024**2:break
        if shutil.disk_usage(a.staging).free<expected+512*1024**2:raise SystemExit('insufficient free storage; staging stopped')
        try:
            file,sha256,meta=download(r,a.staging)
            out=dict(r)
            fmt=r.get('source_format',r.get('format'))
            out.update({'file':'files/'+file.name,'bytes':expected,'sha256':sha256,'format':fmt,'media_type':'application/pdf' if fmt=='pdf' else 'text/plain; charset=utf-8','source_validation':meta,'status':'file-verified-awaiting-publication','reading_note':'Original historical institutional digitization. PDF pagination may differ from print pagination. No AI reconstruction.' if fmt=='pdf' else 'Unmodified provider whole-book OCR text. Searchable typeset PDF derivative will be clearly labeled; historical print pagination and OCR errors may differ.','verified_at':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'hosting_review':'Exact manifest reviewed for US hosting; downloaded bytes validated with provider size, MD5/SHA1 plus locally computed SHA256; final publication/edition review pending.'})
            if fmt=='pdf':out['pdf_pages']=meta['pages']
            state['records'].append(out);save(path,state);print('staged',r['edition_id'],fmt,meta.get('pages',meta.get('word_count')),sha256,flush=True)
        except (OSError,ValueError,subprocess.SubprocessError) as e:
            print('failed',r['edition_id'],type(e).__name__,flush=True)
        n+=1;total+=expected;time.sleep(max(3,a.delay))
    print('Staged',len(state['records']),'total editions; attempted',n,'this run. No live publication performed.',flush=True)
if __name__=='__main__':main()
