import tempfile,unittest,os,hashlib,json,pathlib
import fitz
from fastapi.testclient import TestClient
from unittest.mock import patch
from test_reading_room import ORIGIN
from app import create_app
from deploy import publish_pdf_editions as publisher

class ReadingProgress(unittest.TestCase):
 def setUp(self):
    from test_reading_room import TestReadingRoom as Fixture
    self.f=Fixture();self.f.setUp();self.app=self.f.app;self.a=self.f.c;self.b=TestClient(self.app,base_url=ORIGIN)
    self.make_pdf("First",3)
 def tearDown(self):
    self.b.close();self.f.tearDown()
 def make_pdf(self,text,pages):
    with fitz.open() as doc:
        for i in range(pages):doc.new_page().insert_text((50,72),f"{text} page {i+1}")
        data=doc.tobytes()
    digest=hashlib.sha256(data).hexdigest()
    (self.f.archive/self.f.derivative['file']).write_bytes(data)
    self.f.derivative.update(bytes=len(data),sha256=digest,pages=pages);self.f.write_pdf()
    self.sha=digest
 def signup(self,c,name):
    csrf=c.get('/api/account').json()['csrfToken']
    r=c.post('/api/auth/signup',headers={'Origin':ORIGIN,'X-CSRF-Token':csrf},json={'username':name,'password':'NotARealPassword-534'})
    self.assertEqual(r.status_code,200,r.text);return r.json()['csrfToken']
 def req(self,c,method,token,page=2,sha=None,origin=ORIGIN):
    return c.request(method,'/api/reading-progress',headers={'Origin':origin,'X-CSRF-Token':token},json={'edition_id':'pg-45304','pdf_sha':sha if sha is not None else self.sha,'page':page})
 def items(self,c):
    r=c.get('/api/reading-progress');self.assertEqual(r.status_code,200,r.text);self.assertIn('no-store',r.headers['cache-control']);return r.json()['items']
 def test_account_isolation_update_restart_and_logout(self):
    self.assertEqual(self.a.get('/api/reading-progress').status_code,401)
    self.assertEqual(self.req(self.a,'POST','x').status_code,401)
    ca=self.signup(self.a,'alpha_reader');cb=self.signup(self.b,'beta_reader')
    self.assertEqual(self.req(self.a,'POST',ca,page=2).status_code,200)
    self.assertEqual(self.items(self.a)[0]['resume_url'],'/reading-room.html?edition=pg-45304&page=2')
    self.assertEqual(self.items(self.b),[])
    self.assertEqual(self.req(self.b,'POST',cb,page=1).status_code,200)
    self.assertEqual(self.req(self.a,'POST',ca,page=3).status_code,200)
    self.assertEqual(len(self.items(self.a)),1);self.assertEqual(self.items(self.a)[0]['page'],3);self.assertEqual(self.items(self.b)[0]['page'],1)
    self.assertEqual(self.a.get('/api/reading-progress?edition=pg-45304').json()['items'][0]['page'],3)
    second=create_app(db_path=self.f.root/'db',origins=[ORIGIN],secure=True,archive_dir=self.f.archive,archive_approved=True,archive_reviewed_manifest=self.f.reviewed)
    with TestClient(second,base_url=ORIGIN,cookies=self.a.cookies) as c:
        self.assertEqual(self.items(c)[0]['page'],3)
    self.assertEqual(self.a.post('/api/auth/logout',headers={'Origin':ORIGIN,'X-CSRF-Token':ca},json={}).status_code,200)
    self.assertEqual(self.a.get('/api/reading-progress').status_code,401)
    self.assertEqual(self.req(self.a,'POST',ca).status_code,401)
 def test_invalid_inputs_and_csrf(self):
    ca=self.signup(self.a,'alpha_reader')
    for page in [0,4,True,'2',2.2,None]:self.assertEqual(self.req(self.a,'POST',ca,page=page).status_code,400,page)
    self.assertEqual(self.req(self.a,'POST',ca,sha='a'*64).status_code,409)
    self.assertEqual(self.req(self.a,'POST',ca,sha='../x').status_code,400)
    self.assertEqual(self.req(self.a,'POST','x').status_code,403)
    self.assertEqual(self.req(self.a,'POST',ca,origin='https://evil.example').status_code,403)
    self.assertEqual(self.a.get('/api/reading-progress?edition=../private').status_code,400)
    self.assertEqual(self.items(self.a),[])
 def test_changed_digest_does_not_resume_or_overwrite(self):
    ca=self.signup(self.a,'alpha_reader');cb=self.signup(self.b,'beta_reader');old=self.sha
    self.assertEqual(self.req(self.a,'POST',ca,page=3).status_code,200)
    self.assertEqual(self.req(self.b,'POST',cb,page=1).status_code,200)
    self.make_pdf('Changed edition',2)
    item=self.items(self.a)[0];self.assertFalse(item['available']);self.assertIsNone(item['resume_url']);self.assertEqual(item['page'],3)
    self.assertEqual(self.req(self.a,'POST',ca,page=2,sha=old).status_code,409)
    self.assertEqual(self.req(self.a,'POST',ca,page=2).status_code,200)
    rows=self.items(self.a);self.assertEqual(len(rows),2);self.assertEqual(sum(p['available'] for p in rows),1)
    self.assertEqual(self.req(self.a,'DELETE',ca,sha=old).status_code,200)
    self.assertEqual(len(self.items(self.a)),1);self.assertEqual(len(self.items(self.b)),1)
    self.assertFalse(self.items(self.b)[0]['available'])
 def test_missing_pagination_refuses_save_not_read(self):
    ca=self.signup(self.a,'alpha_reader')
    self.f.derivative['pages']=None;self.f.write_pdf()
    self.assertEqual(self.req(self.a,'POST',ca).status_code,404)
    self.assertEqual(self.items(self.a),[])
 def test_reader_no_device_local_progress(self):
    html=self.a.get('/reading-room.html').text;js=self.a.get('/pdf-reader.mjs').text;shelf=self.a.get('/bookshelf.html').text
    self.assertIn('rr-progress-save',html);self.assertIn('rr-progress-resume',html);self.assertIn('reading-progress-panel',shelf)
    self.assertNotIn('localStorage',js);self.assertIn('renderedPage!==page',js)
 def test_existing_large_original_pdf_limit_is_format_specific(self):
    # Tiny real PDF under the normal PDF bound but above a deliberately small text-source bound.
    pdf=(self.f.archive/self.f.derivative['file']).read_bytes();p=self.f.archive/'files/large.pdf';p.write_bytes(pdf)
    rec={'edition_id':'large','file':'files/large.pdf','bytes':len(pdf),'sha256':hashlib.sha256(pdf).hexdigest(),'format':'pdf'}
    with patch.object(publisher,'MAX_SOURCE',len(pdf)-1):
        self.assertEqual(publisher.validate_source(self.f.archive,rec),p)
        self.assertEqual(publisher.original_pdf(self.f.archive,rec)['pages'],3)
        with self.assertRaises(ValueError):publisher.validate_source(self.f.archive,{**rec,'format':'txt'})
        with self.assertRaises(ValueError):publisher.validate_source(self.f.archive,{**rec,'sha256':'0'*64})
 def test_exact_hash_index_supplies_missing_scan_pagination(self):
    # Original PDF is verified and readable before its publisher metadata arrives.
    import sqlite3
    from reading_room import Archive
    from fulltext_search import search,SCHEMA,INDEX_NAME
    data=(self.f.archive/self.f.derivative['file']).read_bytes()
    r={**self.f.record,'format':'pdf','media_type':'application/pdf','file':'files/pg-45304.pdf','bytes':len(data),'sha256':self.sha}
    (self.f.archive/r['file']).write_bytes(data)
    (self.f.archive/'manifest.json').write_text(json.dumps({'records':[r]}))
    self.f.reviewed.write_text(json.dumps({'records':[r]}))
    (self.f.archive/'pdf-manifest.json').unlink()
    archive=Archive(self.f.archive,True,self.f.reviewed)
    self.assertIsNone(archive.pdf_records()['pg-45304']['pages'])
    with sqlite3.connect(self.f.archive/INDEX_NAME) as db:
        db.executescript(SCHEMA)
        db.execute('INSERT INTO editions VALUES(?,?,?,?,?)',('pg-45304',self.sha,3,3,0))
        with fitz.open(stream=data,filetype='pdf') as doc:
            db.executemany('INSERT INTO page_text VALUES(?,?,?)',[('pg-45304',n+1,doc[n].get_text()) for n in range(3)])
    result=search(archive,'First')
    self.assertEqual((result['indexed_pages'],result['total_pdf_pages']),(3,3))
    self.assertEqual(len(result['results']),3)
