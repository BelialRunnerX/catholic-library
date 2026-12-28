from __future__ import annotations
import json,unittest,tempfile
from pathlib import Path
from indexing.quality_audit import coverage,groups,urlkey,edition_key,inspect
ROOT=Path(__file__).resolve().parents[1]
class QualityTest(unittest.TestCase):
 def test_exact_current_dataset(self):
  raw=(ROOT/'public/catalog.json').read_bytes();r=json.loads(raw); m=json.loads((ROOT/'deploy/hosted-archive-manifest.json').read_text())['records'];s=json.loads((ROOT/'public/catalogue-status.json').read_text());a,b=coverage(r,m,s,raw)
  self.assertEqual(a['record_count'],len(r));self.assertEqual(a['approved_manifest_editions'],len(m));self.assertEqual(sum(a['by_source'].values()),len(r));self.assertEqual(a['exact_url_duplicate_records'],sum(map(len,b['exact_url_groups'])));self.assertEqual(a['similar_bibliographic_records'],sum(map(len,b['similar_bibliographic_groups'])));self.assertGreaterEqual(a['tag_count'],100)
 def test_live_route_and_private_report_not_served(self):
  from app import create_app
  from fastapi.testclient import TestClient
  with tempfile.TemporaryDirectory() as d:
   a=create_app(db_path=Path(d)/'test.sqlite',public_dir=ROOT/'public',origins=['https://benedictscatholiclibrary.com'],secure=True)
   with TestClient(a,base_url='https://benedictscatholiclibrary.com') as c:
    self.assertEqual(c.get('/coverage').status_code,200);self.assertIn('Dated Audit',c.get('/coverage').text.title());self.assertIn('href="/coverage"',c.get('/').text);self.assertEqual(c.get('/catalogue-quality.json').status_code,200);self.assertEqual(c.get('/indexing/quality_audit.py').status_code,404);self.assertEqual(c.get('/bcl-quality-private-v28.json').status_code,404)
    j=c.get('/catalogue-quality.json').json();self.assertNotIn('similar_bibliographic_groups',j.get('details',{}));self.assertNotIn('url',j['link_sample'])
 def test_never_guess_url_or_edition_equivalence(self):
  rows=[{'id':'1','title':'First Clement','author':'Clement','year':1899,'language':'en','url':'https://example.org/book#chapter1'},{'id':'2','title':'First Clement','author':'Clement','year':1899,'language':'en','url':'https://example.org/book#chapter2'},{'id':'3','title':'First Clement','author':'Clement','year':1920,'language':'en','url':'https://example.org/book?edition=2'},{'id':'4','title':'First Clement','author':'Clement','year':1899,'language':'grc','url':'https://example.org/book'}]
  self.assertEqual(groups(rows,lambda r:urlkey(r['url'])),[]);self.assertEqual(groups(rows,edition_key),[['1','2']]);self.assertIsNone(urlkey('javascript:alert(1)'));self.assertIsNone(urlkey('https://user:pass@example.org/'));self.assertNotEqual(urlkey('https://example.org/book'),urlkey('http://example.org/book'))
  self.assertEqual(inspect({'id':'1','source':'Untrusted','url':'https://127.0.0.1/'},None,'127.0.0.1')['status'],'not-checked')
  self.assertEqual(inspect({'id':'1','source':'Vatican','url':'https://www.vatican.va/'},None,'www.vatican.va')['status'],'robots-unavailable')
if __name__=='__main__': unittest.main()
