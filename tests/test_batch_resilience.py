import hashlib, importlib.util, io, json, os, pathlib, subprocess, sys, tempfile, unittest
from unittest.mock import patch
import urllib.error
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'deploy'))
import fetch_archive as fetch
from reading_room import Archive

class TestBatchResilience(unittest.TestCase):
 def test_partial_download_preserves_verified(self):
    with tempfile.TemporaryDirectory() as d:
        root=pathlib.Path(d); (root/'files').mkdir()
        all_rows=json.loads(fetch.MANIFEST.read_text())['records']
        rows=[next(x for x in all_rows if x['edition_id']==eid).copy() for eid in ('pg-45304','pg-45305')]
        data=b"PROJECT GUTENBERG\nSynthetic unit test only.\nLICENSE"
        rows[0].update(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
        (root/rows[0]['file']).write_bytes(data)
        manifest=root/'reviewed.json';manifest.write_text(json.dumps({'records':rows}))
        def outcome(r,*args,**kwargs):
            if r['edition_id']==rows[0]['edition_id']:return 'existing verified'
            raise urllib.error.HTTPError(r['source_download'],429,'Rate limited',{},io.BytesIO(b''))
        with patch.object(fetch,'MANIFEST',manifest),patch.object(fetch,'APPROVED_IDS',{r['edition_id'] for r in rows}),patch.object(fetch,'download',outcome),patch.object(sys,'argv',['fetch','--archive-dir',str(root),'--confirm-us-hosting']):
            self.assertEqual(fetch.main(),0)
        mounted=json.loads((root/'manifest.json').read_text())['records']
        self.assertEqual([r['edition_id'] for r in mounted],[rows[0]['edition_id']])
        self.assertEqual((root/rows[0]['file']).read_bytes(),data)

 def test_capacity_denies_new_download(self):
    with tempfile.TemporaryDirectory() as d:
        root=pathlib.Path(d)
        r=next(x for x in json.loads(fetch.MANIFEST.read_text())['records'] if x['edition_id']=='pg-45304')
        class Space:total=100*1024**3;free=19*1024**3
        with patch.object(fetch.shutil,'disk_usage',return_value=Space()),patch.object(fetch.urllib.request,'build_opener') as opener:
            with self.assertRaisesRegex(OSError,'capacity reserve'):fetch.download(r,root)
            opener.assert_not_called()

 @unittest.skipUnless(all(importlib.util.find_spec(x) for x in ('reportlab','fontTools','fitz')),'PDF worker dependencies optional in app environment')
 def test_one_bad_glyph_does_not_block_good_sibling(self):
    root_dir=pathlib.Path(__file__).resolve().parents[1]
    if not (root_dir/'deploy/fonts/DejaVuSerif.ttf').is_file():self.skipTest('Pinned vendor assets not unpacked')
    with tempfile.TemporaryDirectory() as d:
        root=pathlib.Path(d);(root/'files').mkdir()
        base=next(x for x in json.loads(fetch.MANIFEST.read_text())['records'] if x['edition_id']=='pg-45304')
        data=[b"PROJECT GUTENBERG\nSynthetic PDF pipeline exercise, not actual book.\nLICENSE", "An unsupported glyph \U0010FFFF\n".encode()]
        rows=[]
        for i,txt in enumerate(data):
            e='test-fixture-'+str(i);r={**base,'edition_id':e,'file':'files/'+e+'.txt','bytes':len(txt),'sha256':hashlib.sha256(txt).hexdigest()}
            (root/r['file']).write_bytes(txt);rows.append(r)
        (root/'manifest.json').write_text(json.dumps({'records':rows}))
        proc=subprocess.run([sys.executable,str(root_dir/'deploy/publish_pdf_editions.py'),'--archive',str(root),'--jobs','1'],capture_output=True,text=True,timeout=45)
        self.assertEqual(proc.returncode,0,proc.stdout+'\n'+proc.stderr)
        out=json.loads((root/'pdf-manifest.json').read_text())['records']
        self.assertEqual([r['edition_id'] for r in out],['test-fixture-0'])
        self.assertFalse((root/'pdfs/test-fixture-1.pdf').exists())
        self.assertTrue((root/'pdfs/test-fixture-0.pdf').read_bytes().startswith(b'%PDF-'))
