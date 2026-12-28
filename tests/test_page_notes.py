import json
from test_reading_progress import ReadingProgress
from test_reading_room import ORIGIN
from app import create_app
from fastapi.testclient import TestClient

class PageNotes(ReadingProgress):
 def setUp(self):
    super().setUp()
 def write(self,c,method,csrf,page=2,text='Private historical note',sha=None,origin=ORIGIN):
    return c.request(method,'/api/page-notes',headers={'Origin':origin,'X-CSRF-Token':csrf},json={'edition_id':'pg-45304','pdf_sha':sha if sha is not None else self.sha,'page':page,'note':text})
 def notes(self,c):
    r=c.get('/api/page-notes');self.assertEqual(r.status_code,200,r.text);self.assertIn('private',r.headers['cache-control']);self.assertIn('no-store',r.headers['cache-control']);return r.json()['items']
 def test_notes_private_per_page_and_update(self):
    self.assertEqual(self.a.get('/api/page-notes').status_code,401)
    self.assertEqual(self.write(self.a,'POST','x').status_code,401)
    a=self.signup(self.a,'note_alpha');b=self.signup(self.b,'note_beta')
    literal='<img src=x onerror=alert(1)>\nΚύριε'
    self.assertEqual(self.write(self.a,'POST',a,page=2,text=literal).status_code,200)
    self.assertEqual(self.write(self.a,'POST',a,page=3,text='third').status_code,200)
    self.assertEqual(self.notes(self.b),[])
    self.assertEqual(self.write(self.b,'DELETE',b,page=2).status_code,200)
    self.assertEqual(len(self.notes(self.a)),2)
    self.assertEqual(self.write(self.b,'POST',b,page=2,text='B only').status_code,200)
    by_page={r['page']:r for r in self.notes(self.a)}
    self.assertEqual(by_page[2]['note'],literal);self.assertEqual(by_page[2]['reader_url'],'/reading-room.html?edition=pg-45304&page=2')
    self.assertEqual(self.notes(self.b)[0]['note'],'B only')
    self.assertEqual(self.write(self.a,'POST',a,page=3,text='Edited').status_code,200)
    self.assertEqual({x['page']:x['note'] for x in self.notes(self.a)},{2:literal,3:'Edited'})
    self.assertEqual(self.a.get('/api/page-notes?edition=pg-45304').json()['items'][0]['page'],3)
    self.assertEqual(self.a.get('/api/page-notes?edition=invalid').json()['items'],[])
    second=create_app(db_path=self.f.root/'db',origins=[ORIGIN],secure=True,archive_dir=self.f.archive,archive_approved=True,archive_reviewed_manifest=self.f.reviewed)
    with TestClient(second,base_url=ORIGIN,cookies=self.a.cookies) as c:self.assertEqual(len(self.notes(c)),2)
    self.assertEqual(self.write(self.a,'DELETE',a,page=3).status_code,200)
    self.assertEqual(len(self.notes(self.a)),1);self.assertEqual(len(self.notes(self.b)),1)
    self.assertEqual(self.a.post('/api/auth/logout',headers={'Origin':ORIGIN,'X-CSRF-Token':a},json={}).status_code,200)
    self.assertEqual(self.a.get('/api/page-notes').status_code,401)
 def test_note_validation_stale_revision_and_csrf(self):
    a=self.signup(self.a,'note_alpha');old=self.sha
    for page in [0,4,True,'2',2.2,None]:self.assertEqual(self.write(self.a,'POST',a,page=page).status_code,400,page)
    for note in ['', '   ','x'*2001,None,42,'bad\x00text']:self.assertEqual(self.write(self.a,'POST',a,text=note).status_code,400)
    self.assertEqual(self.write(self.a,'POST',a,sha='a'*64).status_code,409)
    self.assertEqual(self.write(self.a,'POST','x').status_code,403)
    self.assertEqual(self.write(self.a,'POST',a,origin='https://evil.example').status_code,403)
    self.assertEqual(self.a.get('/api/page-notes?edition=../private').status_code,400)
    self.assertEqual(self.notes(self.a),[])
    self.assertEqual(self.write(self.a,'POST',a,page=3,text='old revision').status_code,200)
    self.make_pdf('Changed edition',2)
    x=self.notes(self.a)[0];self.assertFalse(x['available']);self.assertIsNone(x['reader_url']);self.assertEqual(x['note'],'old revision')
    self.assertEqual(self.write(self.a,'POST',a,page=2,sha=old).status_code,409)
    self.assertEqual(self.write(self.a,'POST',a,page=2,text='new revision').status_code,200)
    self.assertEqual(len(self.notes(self.a)),2)
    self.assertEqual(self.write(self.a,'DELETE',a,page=3,sha=old).status_code,200)
    self.assertEqual(len(self.notes(self.a)),1)
 def test_note_count_limit_allows_edits_and_deletes(self):
    from unittest.mock import patch
    a=self.signup(self.a,'note_alpha')
    with patch('app.MAX_BOOKS',2):
     self.assertEqual(self.write(self.a,'POST',a,page=1).status_code,200)
     self.assertEqual(self.write(self.a,'POST',a,page=2).status_code,200)
     self.assertEqual(self.write(self.a,'POST',a,page=3).status_code,409)
     self.assertEqual(self.write(self.a,'POST',a,page=2,text='edit at limit').status_code,200)
     self.assertEqual(self.write(self.a,'DELETE',a,page=1).status_code,200)
     self.assertEqual(self.write(self.a,'POST',a,page=3).status_code,200)
     self.assertEqual(len(self.notes(self.a)),2)
 def test_notes_ui_plain_text_no_device_storage(self):
    h=self.a.get('/reading-room.html').text;j=self.a.get('/pdf-reader.mjs').text;sh=self.a.get('/bookshelf.html').text;sj=self.a.get('/bookshelf.js').text
    for id in ['rr-note-text','rr-note-save','rr-note-delete']:self.assertIn(id,h)
    self.assertIn('page-notes-panel',sh);self.assertIn('page_notes:noteItems',sj);self.assertIn('note.textContent=n.note',sj)
    self.assertIn('renderedPage!==page',j);self.assertNotIn('localStorage',j);self.assertNotIn('localStorage',sj)
