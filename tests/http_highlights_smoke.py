from pathlib import Path
import os, tempfile,json,hashlib,fitz,subprocess,sys,time,httpx
from contextlib import closing
with tempfile.TemporaryDirectory(prefix='bcl-highlights-http-') as temp:
 p=Path(temp); archive=p/'archive'; (archive/'files').mkdir(parents=True); (archive/'pdfs').mkdir()
 eid='pg-45304';text=b'PROJECT GUTENBERG\nSynthetic test book\nLICENSE'
 (archive/'files'/f'{eid}.txt').write_bytes(text)
 r={'edition_id':eid,'title':'Synthetic QA Book','author':'QA fixture','publication_year':1871,'publication':'Test fixture','subjects':['Patristics'],'language':'en','format':'txt','file':f'files/{eid}.txt','media_type':'text/plain; charset=utf-8','bytes':len(text),'sha256':hashlib.sha256(text).hexdigest(),'source_item':'https://www.gutenberg.org/ebooks/45304','source_download':'https://www.gutenberg.org/cache/epub/45304/pg45304.txt','source_license':'https://www.gutenberg.org/policy/license','rights':'US public domain test fixture','rights_evidence':'Synthetic QA','verified_at':'2026-12-28','status':'validated-file'}
 with fitz.open() as doc:
  for i in range(4):doc.new_page().insert_text((72,72),f'Example page {i+1}')
  pdf=doc.tobytes()
 (archive/'pdfs'/f'{eid}.pdf').write_bytes(pdf);sha=hashlib.sha256(pdf).hexdigest()
 der={'edition_id':eid,'file':f'pdfs/{eid}.pdf','bytes':len(pdf),'sha256':sha,'format':'pdf','media_type':'application/pdf','source_sha256':r['sha256'],'kind':'typeset-historical-text','reading_note':'Historical QA fixture','pages':4}
 for name,records in [('manifest.json',[r]),('pdf-manifest.json',[der])]: (archive/name).write_text(json.dumps({'schema':1,'records':records}))
 reviewed=p/'reviewed.json';reviewed.write_text(json.dumps({'records':[r]}))
 (p/'launch.py').write_text("from app import create_app\nweb=create_app(db_path="+repr(str(p/'db.sqlite3'))+",public_dir="+repr(str(Path.cwd()/'public'))+",origins=['http://127.0.0.1:18765'],secure=False,archive_dir="+repr(str(archive))+",archive_approved=True,archive_reviewed_manifest="+repr(str(reviewed))+")\n")
 env={**os.environ,'PYTHONPATH':str(Path.cwd())+':'+str(p),'BCL_DB_PATH':str(p/'bootstrap.sqlite3'),'BCL_INSECURE_DEV':'1'}
 proc=subprocess.Popen([sys.executable,'-m','uvicorn','launch:web','--host','127.0.0.1','--port','18765','--log-level','warning'],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 base='http://127.0.0.1:18765'
 try:
  for _ in range(60):
   try:
    if httpx.get(base+'/healthz',timeout=1,trust_env=False).status_code==200:break
   except httpx.RequestError:time.sleep(.1)
  else:raise RuntimeError('HTTP test server unavailable')
  a=httpx.Client(trust_env=False);b=httpx.Client(trust_env=False)
  assert a.get(base+'/api/page-highlights').status_code==401
  def account(s,name):
   token=s.get(base+'/api/account').json()['csrfToken']
   res=s.post(base+'/api/auth/signup',headers={'Origin':base,'X-CSRF-Token':token},json={'username':name,'password':'NotARealPassword-534'})
   assert res.status_code==200,res.text
   return {'Origin':base,'X-CSRF-Token':res.json()['csrfToken']}
  ca=account(a,'alpha_test');cb=account(b,'beta_test');payload={'edition_id':eid,'pdf_sha':sha,'page':3,'highlight_id':'8e3eb979-685c-4a1a-91e0-f086469ee05d','x0':100000,'y0':200000,'x1':600000,'y1':260000}
  assert a.post(base+'/api/page-highlights',headers=ca,json=payload).status_code==200
  assert b.get(base+'/api/page-highlights').json()['items']==[]
  assert a.get(base+'/api/page-highlights').json()['items'][0]['reader_url']==f'/reading-room.html?edition={eid}&page=3'
  assert a.get(base+'/api/page-highlights').headers['Cache-Control']=='private, no-store'
  assert a.get(base+'/api/page-highlights').json()['items'][0]['x0']==100000
  assert b.get(base+'/api/page-highlights').json()['items']==[]
  assert b.post(base+'/api/page-highlights',headers=cb,json={**payload,'page':2}).status_code==200
  assert a.get(base+'/api/page-highlights').json()['items'][0]['page']==3
  assert a.post(base+'/api/page-highlights',headers={**ca,'Origin':'http://evil.example'},json=payload).status_code==403
  assert a.get(base+'/archive/pdf/'+eid,headers={'Range':'bytes=0-7'}).content.startswith(b'%PDF-')
  assert 'rr-highlight-save' in a.get(base+'/reading-room.html').text
  assert a.request('DELETE',base+'/api/page-highlights',headers=ca,json=payload).status_code==200
  assert a.get(base+'/api/page-highlights').json()['items']==[]
  assert b.get(base+'/api/page-highlights').json()['items'][0]['page']==2
  print('LIVE LOCAL UVICORN HTTP PASS: two isolated accounts, exact PDF page, saved/removed private region highlight, CSRF, real PDF range, guest denied private data.')
 finally:
  proc.terminate()
  try:proc.wait(timeout=8)
  except subprocess.TimeoutExpired:proc.kill();proc.wait()
