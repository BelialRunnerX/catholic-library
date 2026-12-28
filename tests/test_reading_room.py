import hashlib,json,os,tempfile,unittest
from pathlib import Path
from fastapi.testclient import TestClient
_BOOT=tempfile.TemporaryDirectory()
os.environ.setdefault("BCL_DB_PATH",str(Path(_BOOT.name)/"bootstrap.db"))
from app import create_app
from reading_room import Archive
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
    self.reviewed=self.root/"reviewed.json"
    self.reviewed.write_text(json.dumps({"records":self.manifest}))
    (self.archive/"pdfs").mkdir()
    self.pdf=b"%PDF-1.4\nfixture contents; <script>alert(1)</script>\n%%EOF"
    self.derivative={"edition_id":"pg-45304","file":"pdfs/pg-45304.pdf","bytes":len(self.pdf),"sha256":hashlib.sha256(self.pdf).hexdigest(),"format":"pdf","media_type":"application/pdf","source_sha256":self.record["sha256"],"kind":"typeset-historical-text","reading_note":"New typeset historical text, not facsimile.","pages":1}
    (self.archive/self.derivative["file"]).write_bytes(self.pdf)
    self.write_pdf()
    self.app=create_app(db_path=self.root/"db",origins=[ORIGIN],secure=True,archive_dir=self.archive,archive_approved=True,archive_reviewed_manifest=self.reviewed)
    self.c=TestClient(self.app,base_url=ORIGIN)
 def tearDown(self):
    self.c.close();self.tmp.cleanup()
 def write(self):
    (self.archive/"manifest.json").write_text(json.dumps({"records":self.manifest}))
  # Test fixtures explicitly anchor original and derivative hashes.
 def write_pdf(self):
    (self.archive/"pdf-manifest.json").write_text(json.dumps({"schema":1,"records":[self.derivative]}))
 def test_read_download_exact_bytes_and_metadata(self):
    rows=self.c.get("/api/reading-room").json()["editions"]
    self.assertEqual(len(rows),1)
    self.assertEqual(rows[0]["related_catalogue_ids"],["r116"])
    self.assertEqual(rows[0]["sha256"],self.derivative["sha256"])
    self.assertEqual(rows[0]["source_sha256"],self.record["sha256"])
    self.assertEqual(rows[0]["kind"],"typeset-historical-text")
    self.assertEqual(rows[0]["translator_editor"],self.record["translator_editor"])
    self.assertNotIn("file",rows[0])
    d=self.c.get("/archive/download/pg-45304")
    self.assertEqual(d.content,self.pdf)
    self.assertIn('attachment; filename="pg-45304.pdf"',d.headers["content-disposition"])
    self.assertIn("nosniff",d.headers["x-content-type-options"])
    h=self.c.head("/archive/pdf/pg-45304")
    self.assertEqual(h.status_code,200)
    self.assertEqual(int(h.headers["content-length"]),len(self.pdf))
    self.assertEqual(h.content,b"")
    self.assertEqual(self.c.get("/archive/pdf/pg-45304",headers={"Range":"bytes=-5"}).content,self.pdf[-5:])
    self.assertEqual(self.c.get("/archive/download/pg-45304",headers={"Range":"bytes=0-9"}).content,self.pdf[:10])
    self.assertEqual(self.c.get("/archive/download/pg-45304",headers={"Range":"bytes=9999999-"}).status_code,416)
    self.assertEqual(self.c.get("/api/reading-room/pg-45304/text?page=1").status_code,404)
    self.assertEqual(self.c.get("/archive/pdf/pg-45304").status_code,200)
    self.assertEqual(self.c.get("/pdfjs/pdf.min.mjs").headers["content-type"],"application/javascript")
    self.assertEqual(self.c.get("/pdf-reader.mjs").headers["content-type"],"application/javascript")
    self.assertEqual(self.c.get("/pdfjs/%2e%2e/app.py").status_code,404)
    js=self.c.get("/pdf-reader.mjs").text
    self.assertNotIn("innerHTML",js)
 def test_invalid_derivatives_omitted(self):
    for key,value in [("source_sha256","0"*64),("file","pdfs/../db"),("sha256","1"*64),("bytes",1),("format","txt"),("pages",0),("kind","original-scan")]:
      original=self.derivative[key];self.derivative[key]=value;self.write_pdf()
      self.assertEqual(self.c.get("/api/reading-room").json()["editions"],[],key)
      self.assertEqual(self.c.get("/archive/download/pg-45304").status_code,404,key)
      self.derivative[key]=original;self.write_pdf()
    (self.archive/self.derivative["file"]).unlink()
    self.assertEqual(self.c.get("/api/reading-room").json()["editions"],[])
 def test_original_manifest_untrusted(self):
    self.record["rights"]="Public domain in USA; modified rights assertion";self.write()
    self.assertEqual(self.c.get("/api/reading-room").json()["editions"],[])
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
    self.manifest.append(r);self.write();self.reviewed.write_text(json.dumps({"records":self.manifest}))
    v=self.c.get("/archive/pdf/ia-trent-waterworth-1848",headers={"Range":"bytes=0-3"})
    self.assertEqual(v.status_code,206);self.assertEqual(v.content,b"%PDF")
    self.assertEqual(v.headers["x-frame-options"],"SAMEORIGIN")
    self.assertIn("frame-ancestors 'self'",v.headers["content-security-policy"])
    d=self.c.get("/archive/download/ia-trent-waterworth-1848")
    self.assertIn("attachment",d.headers["content-disposition"])
    self.assertEqual(d.headers["x-frame-options"],"DENY")
    self.assertEqual(self.c.get("/archive/pdf/pg-45304").status_code,200)
