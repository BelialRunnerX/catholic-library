import hashlib,io,json,sys,tempfile,unittest
from pathlib import Path
import urllib.request
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'deploy'))
from fetch_archive import download,validate_url,validate_record,SafeRedirect,MANIFEST

class Stream(io.BytesIO):
    status=200
    def __init__(self,data,url):super().__init__(data);self.url=url
    def geturl(self):return self.url
class Opener:
    def __init__(self,data,url):self.data=data;self.url=url;self.calls=0
    def open(self,req,timeout=90):self.calls+=1;return Stream(self.data,self.url)

class TestFetcher(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
    self.data=b"PROJECT GUTENBERG\nTEST fixture\nLICENSE"
    self.r=next(r for r in json.loads(MANIFEST.read_text())['records'] if r['edition_id']=='pg-45304')
    self.r.update(bytes=len(self.data),sha256=hashlib.sha256(self.data).hexdigest())
 def tearDown(self):self.tmp.cleanup()
 def test_good_existing(self):
    opener=Opener(self.data,'https://gutenberg.pglaf.org/file')
    self.assertEqual(download(self.r,self.root,opener),'downloaded verified')
    self.assertEqual((self.root/self.r['file']).read_bytes(),self.data)
    self.assertEqual(download(self.r,self.root,opener),'existing verified')
    self.assertEqual(opener.calls,1)
    (self.root/self.r['file']).write_bytes(b"wrong")
    with self.assertRaises(ValueError):download(self.r,self.root,opener)
    self.assertEqual((self.root/self.r['file']).read_bytes(),b"wrong")
 def test_mismatch_and_redirect(self):
    with self.assertRaises(ValueError):download(self.r,self.root,Opener(b"wrong",'https://gutenberg.pglaf.org/file'))
    self.assertEqual(list((self.root/'files').iterdir()),[])
    with self.assertRaises(ValueError):download(self.r,self.root,Opener(self.data,'https://evil.example/file'))
    self.assertFalse((self.root/self.r['file']).exists())
    req=urllib.request.Request('https://archive.org/download/example')
    with self.assertRaises(ValueError):SafeRedirect().redirect_request(req,None,302,'',{},'https://evil.example/file')
    self.assertEqual(validate_url('https://ia801234.us.archive.org/1/items/x/y'),'https://ia801234.us.archive.org/1/items/x/y')
 def test_bad_paths_and_hosts(self):
    for url in ('http://archive.org/foo','https://archive.org.evil.test/file','https://user@archive.org/file','https://archive.org:1234/file','https://127.0.0.1/test'):
      with self.assertRaises(ValueError):validate_url(url)
    with self.assertRaises(ValueError):validate_record(dict(self.r,file='files/../bad.txt'))
    with self.assertRaises(ValueError):validate_record(dict(self.r,edition_id='made-up'))
    with self.assertRaises(ValueError):validate_record(dict(self.r,rights='Link only, not for redistribution'))
