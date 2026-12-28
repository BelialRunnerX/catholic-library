from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

_BOOTSTRAP = tempfile.TemporaryDirectory()
os.environ["BCL_DB_PATH"] = str(Path(_BOOTSTRAP.name)/"import.sqlite3")
from fastapi.testclient import TestClient
from app import create_app, scrypt_hash, password_matches

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://benedictscatholiclibrary.com"
PASSWORD = "NotARealPassword-534"

class TestLibrary(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name)/"library.sqlite3"
        self.app = create_app(db_path=self.db,public_dir=ROOT/"public",origins=[ORIGIN],secure=True)
        self.a = TestClient(self.app,base_url=ORIGIN)
        self.b = TestClient(self.app,base_url=ORIGIN)

    def tearDown(self):
        self.a.close()
        self.b.close()
        self.tmp.cleanup()

    def account(self, c):
        r=c.get("/api/account")
        self.assertEqual(r.status_code,200)
        self.assertIn("no-store",r.headers["cache-control"])
        return r

    def post(self,c,path,data,csrf=None,origin=ORIGIN,method="POST"):
        h={"Origin":origin}
        if csrf is None:
            csrf=self.account(c).json()["csrfToken"]
        if csrf is not False:
            h["X-CSRF-Token"]=csrf
        return c.request(method,path,json=data,headers=h)

    def signup(self,c,name):
        r=self.post(c,"/api/auth/signup",{"username":name,"password":PASSWORD})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()["username"],name)
        self.assertTrue(r.json()["signedIn"])
        self.assertIn("__Host-bcl_session=",r.headers["set-cookie"])
        self.assertIn("Secure",r.headers["set-cookie"])
        self.assertIn("HttpOnly",r.headers["set-cookie"])
        self.assertIn("SameSite=lax",r.headers["set-cookie"])
        return r.json()["csrfToken"]

    def book(self,id="book-1",title="Confessions",status="to-read",owned=False):
        return {"id":id,"title":title,"author":"St. Augustine","url":"https://www.newadvent.org/fathers/1101.htm","isbn":"","notes":"","owned":owned,"status":status}

    def test_support_page(self):
        for path in ("/support","/support.html"):
            r=self.a.get(path)
            self.assertEqual(r.status_code,200)
            self.assertIn("https://discord.gg/4A7JpSgNtY",r.text)
            self.assertIn("hosting the library costs money",r.text)
            self.assertIn("library owner",r.text)
        for path in ("/","/reading-room.html","/bookshelf.html"):
            self.assertIn('href="/support.html"',self.a.get(path).text)

    def test_public_catalogue_and_assets(self):
        r=self.a.get("/")
        self.assertEqual(r.status_code,200)
        self.assertIn("Benedict",r.text)
        self.assertIn("discord.gg/4A7JpSgNtY",r.text)
        self.assertIn("Other Sources",r.text)
        self.assertIn("frame-ancestors 'none'",r.headers["content-security-policy"])
        self.assertIn("max-age=",r.headers["strict-transport-security"])
        self.assertEqual(self.a.get("/catalog.json").status_code,200)
        rows=self.a.get("/catalog.json").json()
        self.assertGreaterEqual(len(rows),2886)
        status=self.a.get("/catalogue-status.json").json()
        self.assertEqual(status["public_records"],len(rows))
        self.assertEqual(status["pending_review"],389)
        self.assertGreaterEqual(status["index_confirmed_only"]+status["destination_checked"]+status.get("source_file_verified",0),2218)
        self.assertIn("Publisher index confirmed; destination unchecked",self.a.get("/app.js").text)
        self.assertEqual(self.a.get("/indexing/scraper/output/review-candidates.json").status_code,404)
        self.assertEqual(len(rows),len(set(x["id"] for x in rows)))
        self.assertEqual(self.a.head("/assets/banner.jpg").status_code,200)
        self.assertEqual(self.a.get("/bookshelf").status_code,200)
        self.assertIn("Create account",self.a.get("/bookshelf").text)
        self.assertNotIn("ChatGPT",self.a.get("/bookshelf").text)
        self.assertEqual(self.a.get("/app.py").status_code,404)
        self.assertEqual(self.a.get("/data/dev.sqlite3").status_code,404)
        self.assertEqual(self.a.get("/healthz").json(),{"ok":True})

    def test_anonymous_and_csrf(self):
        pre=self.account(self.a)
        self.assertFalse(pre.json()["signedIn"])
        self.assertIn("__Host-bcl_pre_csrf=",pre.headers["set-cookie"])
        self.assertEqual(self.a.get("/api/bookshelf").status_code,401)
        data={"username":"ReaderOne","password":PASSWORD}
        self.assertEqual(self.post(self.a,"/api/auth/signup",data,csrf=False).status_code,403)
        self.assertEqual(self.post(self.a,"/api/auth/signup",data,origin="https://evil.invalid").status_code,403)
        cb=self.account(self.b).json()["csrfToken"]
        self.assertNotEqual(pre.json()["csrfToken"],cb)
        self.assertEqual(self.post(self.b,"/api/auth/signup",data,csrf=pre.json()["csrfToken"]).status_code,403)
        self.assertEqual(self.post(self.a,"/api/auth/signup",data,csrf=pre.json()["csrfToken"]).status_code,200)
        csrf=self.account(self.a).json()["csrfToken"]
        self.assertNotEqual(csrf,pre.json()["csrfToken"])
        self.assertEqual(self.post(self.a,"/api/bookshelf",self.book(),csrf=pre.json()["csrfToken"]).status_code,403)
        self.assertEqual(self.post(self.a,"/api/bookshelf",self.book(),csrf=False).status_code,403)
        self.assertEqual(self.post(self.a,"/api/bookshelf",self.book(),csrf=csrf,origin="https://evil.invalid").status_code,403)
        self.assertEqual(self.post(self.a,"/api/bookshelf",self.book(),csrf=csrf).status_code,200)

    def test_dedicated_home_collections_and_legacy_links(self):
        home=self.a.get("/").text
        self.assertIn("Choose where to begin",home)
        self.assertNotIn('id="searchform"',home)
        self.assertIn('href="/collections.html"',home)
        self.assertIn('href="/catalogue"',home)
        self.assertIn('href="/reading-room.html"',home)
        self.assertIn('href="/bookshelf.html"',home)
        catalogue=self.a.get("/catalogue").text
        self.assertIn('id="searchform"',catalogue)
        self.assertIn('id="facet-groups"',catalogue)
        self.assertNotIn('Local shelf',catalogue)
        collections=self.a.get("/collections.html").text
        self.assertIn('id="collection-cards"',collections)
        self.assertIn('id="era-cards"',collections)
        for section in ('father-cards','doctor-cards','council-cards','author-directory','author-query','author-era'):
            self.assertIn(f'id="{section}"',collections)
        self.assertEqual(self.a.get('/home.js').status_code,200)
        self.assertEqual(self.a.get('/collections.js').status_code,200)
        self.assertEqual(self.a.get('/home.css').status_code,200)
        for path in ['/','/index.html']:
            r=self.a.get(path+'?author=St.+Augustine&topic=Grace&topic=Scripture',follow_redirects=False)
            self.assertEqual(r.status_code,307)
            self.assertEqual(r.headers['location'],'/catalogue?author=St.+Augustine&topic=Grace&topic=Scripture')
        r=self.a.get('/?resource=r193',follow_redirects=False)
        self.assertEqual(r.headers['location'],'/catalogue?resource=r193')
        self.assertEqual(self.a.get('/catalogue.html?q=Grace',follow_redirects=False).headers['location'],'/catalogue?q=Grace')

    def test_account_only_bookshelf_ui_and_custom_books(self):
        public=self.a.get("/catalogue").text
        script=self.a.get("/app.js").text
        self.assertNotIn('nav-saved',public)
        self.assertNotIn('data-save=',script)
        self.assertNotIn('localStorage',script)
        self.assertNotIn('add-dialog',public)
        self.assertIn('bookshelf.html?add=',script)
        self.assertIn('Sign in to keep a private',public)
        shelf=self.a.get("/bookshelf.html").text
        self.assertIn("isn't in the online catalogue",shelf)
        self.assertIn('id="shelfapp" hidden',shelf)
        self.assertNotIn('local bookmarks',shelf)
        self.assertEqual(self.a.get("/api/bookshelf").status_code,401)
        self.assertEqual(self.post(self.a,"/api/bookshelf",self.book(id="private-book",title="My private book" )).status_code,401)
        ca=self.signup(self.a,"ShelfReader")
        custom=dict(self.book(id="private-book",title="My private book",owned=True),url="",isbn="9781234567890",notes="Private reading notes")
        self.assertEqual(self.post(self.a,"/api/bookshelf",custom,csrf=ca).status_code,200)
        self.assertEqual(self.a.get("/api/bookshelf").json()["items"][0]["title"],"My private book")
        self.assertEqual(self.b.get("/api/bookshelf").status_code,401)
        self.assertNotIn("My private book",self.a.get("/catalog.json").text)

    def test_signup_login_logout_rotation_and_password_storage(self):
        c1=self.signup(self.a,"Sample_User")
        old=self.a.cookies.get("__Host-bcl_session")
        row=sqlite3.connect(self.db).execute("SELECT password_hash FROM users").fetchone()
        self.assertNotIn(PASSWORD,row[0])
        self.assertTrue(password_matches(PASSWORD,row[0]))
        self.assertNotEqual(scrypt_hash(PASSWORD),scrypt_hash(PASSWORD))
        self.assertEqual(self.post(self.b,"/api/auth/login",{"username":"Sample_User","password":"WrongPassword"}).status_code,401)
        self.assertEqual(self.post(self.a,"/api/auth/logout",{},csrf=False).status_code,403)
        self.assertEqual(self.post(self.a,"/api/auth/logout",{},csrf=c1).status_code,200)
        self.assertFalse(self.account(self.a).json()["signedIn"])
        self.assertEqual(self.a.get("/api/bookshelf",headers={"Cookie":"__Host-bcl_session="+old}).status_code,401)
        self.assertEqual(self.post(self.b,"/api/auth/login",{"username":"sample_user","password":PASSWORD}).status_code,200)
        self.assertNotEqual(old,self.b.cookies.get("__Host-bcl_session"))
        self.assertEqual(self.account(self.b).json()["username"],"Sample_User")

    def test_account_isolation_same_id_and_persistence(self):
        ca=self.signup(self.a,"FirstReader")
        cb=self.signup(self.b,"SecondReader")
        self.assertEqual(self.post(self.a,"/api/bookshelf",self.book(status="reading",owned=True),csrf=ca).status_code,200)
        self.assertEqual(self.b.get("/api/bookshelf").json(),{"items":[]})
        self.assertEqual(self.post(self.b,"/api/bookshelf",self.book(title="City of God",status="reference"),csrf=cb).status_code,200)
        self.assertEqual(self.a.get("/api/bookshelf").json()["items"][0]["title"],"Confessions")
        self.assertEqual(self.b.get("/api/bookshelf").json()["items"][0]["title"],"City of God")
        self.assertTrue(self.a.get("/api/bookshelf").json()["items"][0]["owned"])
        self.assertEqual(self.post(self.a,"/api/bookshelf",self.book(status="read",owned=True),csrf=ca).status_code,200)
        self.assertEqual(self.a.get("/api/bookshelf").json()["items"][0]["status"],"read")
        self.assertEqual(self.post(self.b,"/api/bookshelf",{"id":"book-1"},csrf=cb,method="DELETE").status_code,200)
        self.assertEqual(len(self.a.get("/api/bookshelf").json()["items"]),1)
        with TestClient(create_app(db_path=self.db,public_dir=ROOT/"public",origins=[ORIGIN],secure=True),base_url=ORIGIN) as more:
            self.assertEqual(self.post(more,"/api/auth/login",{"username":"FirstReader","password":PASSWORD}).status_code,200)
            self.assertEqual(more.get("/api/bookshelf").json()["items"][0]["status"],"read")
        self.assertEqual(self.post(self.a,"/api/bookshelf",{"id":"book-1"},csrf=ca,method="DELETE").status_code,200)
        self.assertEqual(self.a.get("/api/bookshelf").json()["items"],[])

    def test_input_validation_and_possible_injection(self):
        for bad in [{"username":"bad space","password":PASSWORD},
                    {"username":"Valid_Reader","password":"short"}]:
            self.assertEqual(self.post(self.a,"/api/auth/signup",bad).status_code,400)
        ca=self.signup(self.a,"ValidReader")
        good=self.book()
        bads=[dict(good,id="x'; DROP TABLE users;--"),dict(good,title=""),
              dict(good,title="x"*161),dict(good,url="javascript:alert(1)"),
              dict(good,url="https://a:password@example.com"),dict(good,url="https://bad host.invalid"),
              dict(good,status="unknown"),dict(good,status=[]),dict(good,owned="yes")]
        for bad in bads:
            self.assertEqual(self.post(self.a,"/api/bookshelf",bad,csrf=ca).status_code,400,bad)
        safe=dict(good,title="<b>my text</b>",url="",isbn="978-1010101010",notes="');DROP TABLE users;--")
        self.assertEqual(self.post(self.a,"/api/bookshelf",safe,csrf=ca).status_code,200)
        result=self.a.get("/api/bookshelf").json()["items"][0]
        self.assertEqual(result["title"],safe["title"])
        self.assertEqual(result["notes"],safe["notes"])
        self.assertEqual(self.a.post("/api/bookshelf",data="x"*9000,headers={"Origin":ORIGIN,"X-CSRF-Token":ca,"Content-Type":"application/json"}).status_code,413)
        self.assertEqual(self.a.post("/api/bookshelf",data="not-json",headers={"Origin":ORIGIN,"X-CSRF-Token":ca,"Content-Type":"application/json"}).status_code,400)
        self.assertEqual(self.a.post("/api/bookshelf",data="not-json",headers={"Origin":ORIGIN,"X-CSRF-Token":ca,"Content-Type":"text/plain"}).status_code,415)

    def test_rate_limited_login_and_duplicate_usernames(self):
        self.signup(self.a,"RateReader")
        self.assertEqual(self.post(self.b,"/api/auth/signup",{"username":"ratereader","password":PASSWORD}).status_code,409)
        data={"username":"RateReader","password":"NotThePassword"}
        t=self.account(self.b).json()["csrfToken"]
        for _ in range(8):
            self.assertEqual(self.post(self.b,"/api/auth/login",data,csrf=t).status_code,401)
        self.assertEqual(self.post(self.b,"/api/auth/login",data,csrf=t).status_code,429)

if __name__=="__main__":
    unittest.main()
