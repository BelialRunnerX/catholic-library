from test_reading_progress import ReadingProgress
from test_reading_room import ORIGIN
from app import create_app
from fastapi.testclient import TestClient
from uuid import uuid4

class PageHighlights(ReadingProgress):
 def payload(self,**updates):
    return dict(edition_id='pg-45304',pdf_sha=self.sha,page=2,highlight_id='8e3eb979-685c-4a1a-91e0-f086469ee05d',x0=123456,y0=200000,x1=567890,y1=250000,**{})|updates
 def write(self,c,method,csrf,origin=ORIGIN,**updates):
    return c.request(method,'/api/page-highlights',headers={'Origin':origin,'X-CSRF-Token':csrf},json=self.payload(**updates))
 def rows(self,c):
    r=c.get('/api/page-highlights');self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.headers['cache-control'],'private, no-store');return r.json()['items']
 def test_private_exact_geometry_and_idempotency(self):
    self.assertEqual(self.a.get('/api/page-highlights').status_code,401)
    a=self.signup(self.a,'high_alpha');b=self.signup(self.b,'high_beta')
    self.assertEqual(self.write(self.a,'POST',a).status_code,200)
    self.assertEqual(self.write(self.a,'POST',a).status_code,200)
    self.assertEqual(self.write(self.a,'POST',a,x1=600000).status_code,409)
    self.assertEqual(self.rows(self.b),[])
    self.assertEqual(self.write(self.b,'DELETE',b).status_code,200)
    item=self.rows(self.a)[0];self.assertEqual(len(self.rows(self.a)),1)
    self.assertEqual([item[k] for k in ['x0','y0','x1','y1']],[123456,200000,567890,250000])
    self.assertEqual(item['reader_url'],'/reading-room.html?edition=pg-45304&page=2')
    self.assertEqual(self.write(self.b,'POST',b,x1=600000).status_code,200)
    self.assertEqual(self.rows(self.b)[0]['x1'],600000)
    second=create_app(db_path=self.f.root/'db',origins=[ORIGIN],secure=True,archive_dir=self.f.archive,archive_approved=True,archive_reviewed_manifest=self.f.reviewed)
    with TestClient(second,base_url=ORIGIN,cookies=self.a.cookies) as c:self.assertEqual(self.rows(c)[0]['x1'],567890)
    self.assertEqual(self.write(self.a,'DELETE',a).status_code,200)
    self.assertEqual(self.rows(self.a),[]);self.assertEqual(len(self.rows(self.b)),1)
 def test_stale_revision_and_validation(self):
    a=self.signup(self.a,'high_alpha');old=self.sha
    for bad in [dict(page=0),dict(page=4),dict(page=True),dict(x0=-1),dict(x1=1000001),dict(y1=200001),dict(x0=123456.5),dict(x0=True),dict(x0=600000),dict(highlight_id='bad')]:
      self.assertEqual(self.write(self.a,'POST',a,**bad).status_code,400,bad)
    self.assertEqual(self.write(self.a,'POST','bad').status_code,403)
    self.assertEqual(self.write(self.a,'POST',a,origin='https://evil.example').status_code,403)
    self.assertEqual(self.write(self.a,'POST',a,pdf_sha='a'*64).status_code,409)
    self.assertEqual(self.write(self.a,'POST',a).status_code,200)
    self.make_pdf('Changed edition',2)
    self.assertFalse(self.rows(self.a)[0]['available']);self.assertIsNone(self.rows(self.a)[0]['reader_url'])
    self.assertEqual(self.write(self.a,'POST',a,pdf_sha=old).status_code,409)
    self.assertEqual(self.write(self.a,'POST',a).status_code,200)
    self.assertEqual(self.write(self.a,'DELETE',a,pdf_sha=old).status_code,200)
    self.assertEqual(len(self.rows(self.a)),1);self.assertTrue(self.rows(self.a)[0]['available'])
 def test_limits(self):
    from unittest.mock import patch
    a=self.signup(self.a,'high_alpha')
    with patch('app.MAX_BOOKS',2):
      self.assertEqual(self.write(self.a,'POST',a).status_code,200)
      self.assertEqual(self.write(self.a,'POST',a,highlight_id=str(uuid4())).status_code,200)
      self.assertEqual(self.write(self.a,'POST',a,highlight_id=str(uuid4())).status_code,409)
      self.assertEqual(self.write(self.a,'POST',a).status_code,200)
      self.assertEqual(self.write(self.a,'DELETE',a).status_code,200)
      self.assertEqual(self.write(self.a,'POST',a,highlight_id=str(uuid4())).status_code,200)
 def test_ui_public_assets(self):
    self.assertIn('rr-highlight-save',self.a.get('/reading-room.html').text)
    self.assertEqual(self.a.get('/pdf-highlight.mjs').status_code,200)
    self.assertIn('page-highlights-panel',self.a.get('/bookshelf.html').text)
    self.assertIn('page_highlights:highlightItems',self.a.get('/bookshelf.js').text)
