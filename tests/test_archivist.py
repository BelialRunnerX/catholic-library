from __future__ import annotations
import hashlib, os, tempfile, unittest
from pathlib import Path
from fastapi.testclient import TestClient
_BOOTSTRAP=tempfile.TemporaryDirectory()
os.environ['BCL_DB_PATH']=str(Path(_BOOTSTRAP.name)/'import.sqlite3')
from app import create_app
from archivist import set_role, ReviewError
ROOT=Path(__file__).resolve().parents[1]; ORIGIN='https://benedictscatholiclibrary.com'
SCAN='https://distantreader.org/stacks/pamphlets/pdf/005197443.pdf'; FIND='https://archives.nd.edu/findaids/ead/index/retired/MRH056.HTM'
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.app=create_app(db_path=Path(self.tmp.name)/'db.sqlite',public_dir=ROOT/'public',origins=[ORIGIN],secure=True)
  self.clients=[TestClient(self.app,base_url=ORIGIN) for _ in range(4)]
  self.guest,self.a,self.b,self.pub=self.clients
  self.catalogue=self.a.get('/catalog.json').content
  for c,n in [(self.a,'SubmitterA'),(self.b,'CuratorB'),(self.pub,'PublisherC')]:
   self.assertEqual(self.post(c,'/api/auth/signup',{'username':n,'password':'not-real-test-password'}).status_code,200)
  with self.app.state.library.db() as db:
   for n,role in [('CuratorB','curator'),('PublisherC','publisher')]:
    uid=db.execute('SELECT id FROM users WHERE username=?',(n,)).fetchone()[0];set_role(db,uid,n,role)
 def tearDown(self):
  for c in self.clients:c.close()
  self.tmp.cleanup()
 def post(self,c,path,data,origin=ORIGIN,csrf=True):
  token=c.get('/api/account').json()['csrfToken'] if csrf else 'bad'
  return c.post(path,json=data,headers={'Origin':origin,'X-CSRF-Token':token})
 def suggest(self,c,url,title='Riquet 1929 edition'):
  r=self.post(c,'/api/archivist',{'title':title,'url':url,'note':'Review lead only.'}); self.assertEqual(r.status_code,201,r.text);return r
 def review(self,c,x,key='Riquet | 1929 | exact edition',status='pending',rights='unknown',ev='Original source and reuse details to verify'):
  return self.post(c,'/api/archivist/review',{'id':x['id'],'revision':x['revision'],'edition_key':key,'rights':rights,'evidence':ev,'subjects':'Catholic pamphlets','status':status})
 def test_private_review_workflow(self):
  self.assertEqual(self.guest.get('/api/archivist').status_code,401)
  self.assertEqual(self.guest.get('/api/archivist/review').status_code,401)
  self.assertEqual(self.a.get('/api/archivist/review').status_code,403)
  self.assertEqual(self.guest.get('/archivist').status_code,200)
  self.assertIn('Archivist desk',self.guest.get('/archivist').text)
  self.suggest(self.a,SCAN);self.suggest(self.b,FIND);self.suggest(self.b,'https://archive.org/details/other-translation','Different translation 1930')
  self.assertEqual(len(self.a.get('/api/archivist').json()['items']),1)
  self.assertEqual(len(self.b.get('/api/archivist').json()['items']),2)
  self.assertNotIn(FIND,self.a.get('/api/archivist').text)
  r=self.pub.get('/api/archivist/review');self.assertIn('no-store',r.headers['cache-control']); self.assertEqual(r.json()['count'],3)
  items=r.json()['items']; scan=next(x for x in items if x['sources'][0]['url']==SCAN); find=next(x for x in items if x['sources'][0]['url']==FIND); other=next(x for x in items if 'Different translation' in x['title'])
  self.assertNotIn('user_id',str(items));self.assertNotIn('SubmitterA',str(items))
  self.assertEqual(self.review(self.a,scan).status_code,403)
  self.assertEqual(self.review(self.b,scan,status='linked-only').status_code,403)
  self.assertEqual(self.review(self.b,scan).status_code,200);self.assertEqual(self.review(self.b,find).status_code,200);self.assertEqual(self.review(self.b,other,key='Other | 1930 | different translation').status_code,200)
  self.assertEqual(self.review(self.pub,scan).status_code,409)
  items=self.pub.get('/api/archivist/review').json()['items'];scan=next(x for x in items if x['id']==scan['id']);find=next(x for x in items if x['id']==find['id']);other=next(x for x in items if x['id']==other['id'])
  def merge(c,src,dst):return self.post(c,'/api/archivist/merge',{'id':src['id'],'revision':src['revision'],'target_id':dst['id'],'target_revision':dst['revision']})
  self.assertEqual(merge(self.b,find,scan).status_code,403)
  self.assertEqual(merge(self.pub,other,scan).status_code,409)
  self.assertEqual(merge(self.pub,find,scan).status_code,200)
  rows=self.pub.get('/api/archivist/review').json()['items'];self.assertEqual(len(rows),2)
  scan=next(x for x in rows if x['id']==scan['id']); self.assertEqual({x['url'] for x in scan['sources']},{SCAN,FIND})
  self.assertEqual(self.review(self.pub,scan,status='eligible-hosting',rights='unknown').status_code,400)
  self.assertEqual(self.review(self.pub,scan,status='linked-only',rights='unknown').status_code,200)
  self.assertEqual(self.a.get('/api/archivist').json()['items'][0]['status'],'linked-only')
  self.assertNotIn(FIND,self.a.get('/api/archivist').text)
  self.assertEqual(self.pub.get('/api/archivist/review?status=linked-only').json()['count'],1)
  self.assertEqual(self.pub.get('/api/archivist/review?status=duplicate').json()['count'],1)
  self.assertEqual(self.guest.get('/catalog.json').content,self.catalogue)
  self.assertNotIn(SCAN,self.guest.get('/catalog.json').text);self.assertNotIn('Riquet 1929 edition',self.guest.get('/api/reading-room').text)
  self.assertNotIn(FIND,self.guest.get('/api/archivist').text)
 def test_input_and_role_security(self):
  for url in ['http://example.com','https://localhost/foo','https://127.0.0.1/foo','https://169.254.169.254/','https://example.com:444/','https://reader@example.org/','https://example.org\\@evil.org','javascript:alert(1)','https://example.local/']:
   self.assertEqual(self.post(self.a,'/api/archivist',{'title':'bad URL','url':url}).status_code,400,url)
  for opts in [{'csrf':False},{'origin':'https://evil.example'}]:
   self.assertEqual(self.post(self.a,'/api/archivist',{'title':'Riquet','url':SCAN},**opts).status_code,403)
  self.assertEqual(self.post(self.a,'/api/archivist',{'title':'Riquet','url':SCAN,'role':'publisher'}).status_code,400)
  self.assertEqual(self.post(self.a,'/api/archivist',{'title':'Riquet','url':SCAN}).status_code,429)
  self.suggest(self.b,SCAN)
  self.assertEqual(self.post(self.b,'/api/archivist',{'title':'Riquet','url':SCAN}).status_code,409)
  with self.app.state.library.db() as c:
   uid=c.execute('SELECT id FROM users WHERE username=?',('SubmitterA',)).fetchone()[0]
   with self.assertRaises(ReviewError):set_role(c,uid,'wrong name','publisher')
  self.assertEqual(self.a.get('/api/archivist').json()['role'],'contributor')
  self.assertEqual(self.a.get('/archivist.py').status_code,404)
  self.assertEqual(self.a.get('/api/archivist/review').status_code,403)
if __name__=='__main__': unittest.main()
