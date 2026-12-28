import hashlib,json,os,pathlib,sqlite3,tempfile,unittest
from unittest.mock import patch
import fitz
from fastapi.testclient import TestClient
_BOOT=tempfile.TemporaryDirectory()
os.environ.setdefault('BCL_DB_PATH',str(pathlib.Path(_BOOT.name)/'bootstrap.sqlite3'))
from app import create_app
from reading_room import Archive
from fulltext_search import INDEX_NAME,query_expression,search
from deploy.build_text_index import build,plan,CapacityError

ORIGIN='https://benedictscatholiclibrary.com'
class FullText(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=pathlib.Path(self.tmp.name)
        self.archive=self.root/'archive';self.archive.mkdir()
        for t in ('files','pdfs'):(self.archive/t).mkdir()
        self.reviewed=self.root/'reviewed.json'
        self.originals=[];self.derivatives=[]
        self.add('pg-45304','Alpha',('Apostolic succession and sacramental grace.','', 'The unmarked passage.'))
        self.add('pg-77576','Beta',('Apostolic order and a distant succession.','Apostolic succession in the second chapter.'))
        self.write()
        self.a=Archive(self.archive,True,self.reviewed)
        self.app=create_app(db_path=self.root/'db.sqlite3',origins=[ORIGIN],secure=True,archive_dir=self.archive,archive_approved=True,archive_reviewed_manifest=self.reviewed)
        self.client=TestClient(self.app,base_url=ORIGIN)
        self.index=self.archive/INDEX_NAME
    def tearDown(self):
        self.client.close();self.tmp.cleanup()
    def add(self,eid,title,pages):
        text=f'PROJECT GUTENBERG\n{title}\nLICENSE\n'.encode()
        file=f'files/{eid}.txt';(self.archive/file).write_bytes(text)
        original={'edition_id':eid,'title':title,'author':'Test Author','translator_editor':'Test translator','publication_year':1871,'publication':'Test historical edition','subjects':['Patristics'],'language':'en','format':'txt','file':file,'media_type':'text/plain; charset=utf-8','bytes':len(text),'sha256':hashlib.sha256(text).hexdigest(),'source_item':'https://www.gutenberg.org/ebooks/'+eid[3:],'source_download':'https://www.gutenberg.org/ebooks/'+eid[3:],'source_license':'https://www.gutenberg.org/policy/license','rights':'Public domain in USA','rights_evidence':'Test fixture','verified_at':'2026-12-27','status':'validated-file'}
        file=f'pdfs/{eid}.pdf'
        with fitz.open() as doc:
            for content in pages:
                p=doc.new_page()
                if content:p.insert_text((72,72),content)
            pdf=doc.tobytes()
        (self.archive/file).write_bytes(pdf)
        der={'edition_id':eid,'file':file,'bytes':len(pdf),'sha256':hashlib.sha256(pdf).hexdigest(),'format':'pdf','media_type':'application/pdf','source_sha256':original['sha256'],'kind':'typeset-historical-text','reading_note':'Test historical typeset edition.','pages':len(pages)}
        self.originals=[x for x in self.originals if x['edition_id']!=eid]+[original]
        self.derivatives=[x for x in self.derivatives if x['edition_id']!=eid]+[der]
    def write(self):
        for f,rows in ((self.archive/'manifest.json',self.originals),(self.reviewed,self.originals),(self.archive/'pdf-manifest.json',self.derivatives)):
            f.write_text(json.dumps({'schema':1,'records':rows}))
    def query(self,q,phrase=False,edition=None):
        params={'q':q,'phrase':str(phrase).lower()}
        if edition:params['edition']=edition
        r=self.client.get('/api/text-search',params=params)
        self.assertEqual(r.status_code,200,r.text)
        self.assertIn('no-store',r.headers['cache-control'])
        return r.json()
    def test_phrase_page_links_scope_and_blank(self):
        report=build(self.archive,self.a);self.assertEqual((report['editions'],report['total_pdf_pages'],report['indexed_pages'],report['skipped_pages']),(2,5,4,1))
        exact=self.query('apostolic succession',True)
        self.assertTrue(exact['available']);self.assertEqual((exact['indexed_editions'],exact['indexed_pages'],exact['total_pdf_pages']),(2,4,5))
        self.assertEqual({(r['edition_id'],r['page']) for r in exact['results']},{('pg-45304',1),('pg-77576',2)})
        self.assertEqual(len(self.query('apostolic succession')['results']),3)
        scoped=self.query('apostolic succession',True,'pg-77576')['results']
        self.assertEqual(len(scoped),1);self.assertEqual(scoped[0]['reader_url'],'/reading-room.html?edition=pg-77576&page=2')
        self.assertIn('Apostolic succession',scoped[0]['excerpt'])
        self.assertEqual(self.client.get(scoped[0]['reader_url']).status_code,200)
        self.assertEqual(self.query('nonsuch text',True)['results'],[])
    def test_stale_digest_and_missing_pdf_excluded_from_coverage(self):
        build(self.archive,self.a)
        self.add('pg-45304','Alpha changed',('New edition now unrelated.',));self.write()
        self.assertEqual(set(r['edition_id'] for r in self.query('apostolic succession',True)['results']),{'pg-77576'})
        result=self.query('apostolic succession',True);self.assertEqual((result['indexed_editions'],result['indexed_pages'],result['total_pdf_pages']),(1,2,3))
        (self.archive/'pdfs/pg-77576.pdf').unlink()
        result=self.query('apostolic succession',True);self.assertFalse(result['available']);self.assertEqual(result['results'],[])
    def test_noop_rebuild_does_not_change_file(self):
        build(self.archive,self.a);before=(self.index.stat().st_mtime_ns,self.index.read_bytes())
        report=build(self.archive,self.a);self.assertTrue(report['unchanged']);self.assertEqual(report['reused'],2)
        self.assertEqual(before,(self.index.stat().st_mtime_ns,self.index.read_bytes()))
    def test_atomic_capacity_failure_and_partial_stale_refresh(self):
        build(self.archive,self.a);before=self.index.read_bytes()
        self.add('pg-45304','Alpha revised',('The second edition includes a new anchor.',));self.write()
        with patch('deploy.build_text_index.capacity',side_effect=CapacityError('test reserve')):
            with self.assertRaises(CapacityError):build(self.archive,self.a)
        self.assertEqual(self.index.read_bytes(),before);self.assertFalse(list(self.archive.glob('.text-index-*')))
        self.assertFalse(plan(self.archive,10**14)['allowed'])
        self.assertEqual(self.index.read_bytes(),before)
        report=build(self.archive,self.a);self.assertEqual((report['added'],report['reused']),(1,1))
        self.assertEqual(len(self.query('new anchor',True)['results']),1)
        self.assertEqual(len(self.query('apostolic succession',True)['results']),1)
    def test_missing_corrupt_unapproved_and_invalid_inputs(self):
        self.assertFalse(self.query('apostolic')['available'])
        self.index.write_bytes(b'not sqlite');self.assertFalse(self.query('apostolic')['available'])
        self.index.unlink();build(self.archive,self.a)
        self.assertFalse(search(Archive(self.archive,False,self.reviewed),'apostolic')['available'])
        for q in ('','***','x'*161,'word '*13):
            self.assertEqual(self.client.get('/api/text-search',params={'q':q}).status_code,400,q[:25])
        self.assertEqual(self.client.get('/api/text-search',params={'q':'apostolic','edition':'../private'}).status_code,400)
        self.assertEqual(query_expression('apostolic OR succession*'),'"apostolic" AND "OR" AND "succession"')
        self.assertEqual(self.client.get('/pdf-text-index.sqlite3').status_code,404)
        self.assertEqual(self.client.get('/api/text-search',params={'q':'apostolic','edition':'not-a-book'}).json()['results'],[])
    def test_symlink_index_refused(self):
        build(self.archive,self.a);target=self.root/'elsewhere';self.index.rename(target);self.index.symlink_to(target)
        self.assertFalse(self.query('apostolic')['available'])
        with self.assertRaises(OSError):build(self.archive,self.a)

if __name__=='__main__':unittest.main()
