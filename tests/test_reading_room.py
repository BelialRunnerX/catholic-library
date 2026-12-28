import hashlib,json,os,tempfile,unittest
from pathlib import Path
from fastapi.testclient import TestClient
_BOOT=tempfile.TemporaryDirectory()
os.environ.setdefault("BCL_DB_PATH",str(Path(_BOOT.name)/"bootstrap.db"))
from app import create_app
from reading_room import Archive,text_page
ROOT=Path(__file__).resolve().parents[1]
ORIGIN="https://benedictscatholiclibrary.com"

class TestReadingRoom(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory()
    self.root=Path(self.tmp.name)
    self.archive=self.root/"archive"
    self.archive.mkdir()
    (self.archive/"files").mkdir()
    self.text=b"PROJECT GUTENBERG\nHistorical fixture\n<script>alert(1)</script>\nLICENSE\n"+b"word\n"*6000
    self.record={"edition_id":"pg-45304","title":"City of God test","author":"Augustine","translator_editor":"Historical translator","publication_year":1871,"publication":"Historical edition test","subjects":["Patristics","Grace"],"language":"en","format":"txt","file":"files/pg-45304.txt","media_type":"text/plain; charset=utf-8","bytes":len(self.text),"sha256":hashlib.sha256(self.text).hexdigest(),"source_item":"https://www.gutenberg.org/ebooks/45304","source_download":"https://www.gutenberg.org/cache/epub/45304/pg45304.txt","source_license":"https://www.gutenberg.org/policy/license","rights":"Public domain in USA; free redistribution subject to license","rights_evidence":"Test evidence","verified_at":"2026-12-27","status":"validated-file"}
    self.file=self.archive/self.record["file"]
    self.file.write_bytes(self.text)
    self.manifest=[self.record]
    self.write()
    self.app=create_app(db_path=self.root/"db",origins=[ORIGIN],secure=True,archive_dir=self.archive,archive_approved=True)
    self.c=TestClient(self.app,base_url=ORIGIN)
 def tearDown(self):
    self.c.close();self.tmp.cleanup()
 def write(self):
    (self.archive/"manifest.json").write_text(json.dumps({"records":self.manifest}))
 def test_read_download_exact_bytes_and_metadata(self):
    rows=self.c.get("/api/reading-room").json()["editions"]
    self.assertEqual(len(rows),1)
    self.assertEqual(rows[0]["related_catalogue_ids"],["r116"])
    self.assertEqual(rows[0]["sha256"],self.record["sha256"])
    self.assertEqual(rows[0]["translator_editor"],self.record["translator_editor"])
    self.assertNotIn("file",rows[0])
    d=self.c.get("/archive/download/pg-45304")
    self.assertEqual(d.content,self.text)
    self.assertIn('attachment; filename="pg-45304.txt"',d.headers["content-disposition"])
    self.assertIn("nosniff",d.headers["x-content-type-options"])
    self.assertEqual(self.c.get("/archive/download/pg-45304",headers={"Range":"bytes=0-9"}).content,self.text[:10])
    self.assertEqual(self.c.get("/archive/download/pg-45304",headers={"Range":"bytes=9999999-"}).status_code,416)
    p=self.c.get("/api/reading-room/pg-45304/text?page=1")
    self.assertIn("<script>alert(1)</script>",p.json()["text"])
    self.assertTrue(p.headers["content-type"].startswith("application/json"))
    self.assertGreater(p.json()["pages"],1)
    self.assertEqual(self.c.get("/api/reading-room/pg-45304/text?page=0").status_code,404)
    # Rendering uses textContent rather than HTML; no injection sink.
    js=self.c.get("/reading-room.js").text
    self.assertIn("$('rr-text').textContent=data.text",js)
    self.assertNotIn("innerHTML",js)
 def test_disabled_or_missing_archive(self):
    a=Archive(self.archive,False)
    self.assertEqual(a.list(),[])
    self.file.unlink()
    self.assertEqual(self.c.get("/api/reading-room").json()["editions"],[])
    self.assertEqual(self.c.get("/archive/download/pg-45304").status_code,404)
 def test_mismatch_and_traversal(self):
    self.file.write_bytes(self.text.replace(b"word",b"xxxx"))
    self.assertEqual(self.c.get("/api/reading-room").json()["editions"],[])
    self.assertEqual(self.c.get("/archive/download/pg-45304").status_code,404)
    self.record["file"]="../db";self.write()
    self.assertEqual(self.c.get("/archive/download/pg-45304").status_code,404)
    for path in ["/archive/download/..%2Fdb","/archive/download/%2e%2e%2fdb","/files/pg-45304.txt","/manifest.json","/api/reading-room/..%2Fdb"]:
      self.assertEqual(self.c.get(path).status_code,404,path)
 def test_symlink_wrong_type_and_rights(self):
    self.file.unlink()
    (self.root/"foreign.txt").write_bytes(self.text)
    self.file.symlink_to(self.root/"foreign.txt")
    self.assertEqual(self.c.get("/api/reading-room").json()["editions"],[])
    self.file.unlink();self.file.write_bytes(self.text)
    self.record["rights"]="Link only, not for redistribution";self.write()
    self.assertEqual(self.c.get("/api/reading-room").json()["editions"],[])
 def test_pdf_range_and_frame_scope(self):
    pdf=b"%PDF-1.4\nfixture\n%%EOF"
    r=dict(self.record,edition_id="ia-trent-waterworth-1848",file="files/ia-trent-waterworth-1848.pdf",format="pdf",media_type="application/pdf",bytes=len(pdf),sha256=hashlib.sha256(pdf).hexdigest())
    (self.archive/r["file"]).write_bytes(pdf)
    self.manifest.append(r);self.write()
    v=self.c.get("/archive/pdf/ia-trent-waterworth-1848",headers={"Range":"bytes=0-3"})
    self.assertEqual(v.status_code,206);self.assertEqual(v.content,b"%PDF")
    self.assertEqual(v.headers["x-frame-options"],"SAMEORIGIN")
    self.assertIn("frame-ancestors 'self'",v.headers["content-security-policy"])
    d=self.c.get("/archive/download/ia-trent-waterworth-1848")
    self.assertIn("attachment",d.headers["content-disposition"])
    self.assertEqual(d.headers["x-frame-options"],"DENY")
    self.assertEqual(self.c.get("/archive/pdf/pg-45304").status_code,404)
