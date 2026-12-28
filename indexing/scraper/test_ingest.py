import unittest, urllib.robotparser
import ingest

class IngestTests(unittest.TestCase):
    def test_new_advent(self):
        text='''<p><a href="../cathen/x.htm"><strong>Ambrose (340-397)</strong></a> [SAINT]
        <br>- <a href="../fathers/3401.htm">On the Duties of the Clergy</a>
        <br>- <a href="../fathers/3499.htm">Heretical attributed work</a> [SPURIOUS]</p>
        <p><strong>Apocrypha</strong><br><a href="/fathers/9999.htm">Noncanonical Acts</a> [GNOSTIC]</p>
        <p><strong>Miscellaneous</strong><br><a href="https://malicious.test/fathers/0000.htm">Cross host</a></p>'''
        rows=ingest.parse_newadvent("https://www.newadvent.org/fathers/",text)
        self.assertEqual(len(rows),3)
        self.assertEqual(rows[0]["author"],"St. Ambrose")
        self.assertEqual(rows[0]["author_dates"],"(340-397)")
        self.assertEqual(rows[0]["url"],"https://www.newadvent.org/fathers/3401.htm")
        self.assertFalse(rows[0]["review_required"])
        self.assertTrue(rows[1]["review_required"]);self.assertTrue(rows[2]["review_required"])
    def test_ccel(self):
        index="https://www.ccel.org/fathers"
        rows=ingest.parse_ccel(index,'<p><a href="/ccel/schaff/anf01.html">Volume I.</a> The Apostolic Fathers, Justin Martyr and Irenaeus</p><p><a href="/ccel/schaff/npnf214.html">Volume XIV.</a> Seven Ecumenical Councils.</p>')
        self.assertEqual(len(rows),2);self.assertIn("Ante-Nicene Fathers",rows[0]['title'])
        self.assertIn("Series II",rows[1]['title'])
        self.assertIn("The Apostolic Fathers", rows[0]["summary"])
        self.assertEqual(rows[0]["kind"],"Archive")
    def test_ecw_review(self):
        i="https://www.earlychristianwritings.com/"
        rows=ingest.parse_ecw(i, '<table><tr><td>80-150</td><td><a href="ignatius.html">Ignatius of Antioch</a></td></tr><tr><td>50-120</td><td><a href="unknown.html">Unknown Document</a></td></tr></table>')
        self.assertEqual(len(rows),2);self.assertFalse(rows[0]["review_required"])
        self.assertTrue(rows[1]["review_required"])
        self.assertIn("index estimate",rows[1]["date_label"])
    def test_dedupe(self):
        row=lambda u,title,author,id:{"url":u,"title":title,"author":author,"id":id}
        base=[row("https://www.newadvent.org/fathers/1234.htm","First","A","r01")]
        additions=[row("https://newadvent.org/fathers/1234.htm/","Other","B","ext01"),row("https://other.test/4","First","A","ext02"),row("https://other.test/5","Second","B","ext03")]
        accepted,rejected=ingest.dedupe(additions,base)
        self.assertEqual(len(accepted),1);self.assertEqual(len(rejected),2)
    def test_robots_and_safety(self):
        self.assertIsNone(ingest.safe_link("https://www.newadvent.org/fathers/","https://evil.test/fathers/1.htm"))
        self.assertIsNone(ingest.safe_link("https://www.newadvent.org/fathers/","javascript:alert(1)"))
        self.assertIsNone(ingest.safe_link("https://www.newadvent.org/fathers/","/fathers/1.htm?q=secret"))
        p=urllib.robotparser.RobotFileParser();p.parse(["User-agent: *","Disallow: /private/","Crawl-delay: 10"])
        self.assertFalse(p.can_fetch(ingest.AGENT,"https://example.test/private/abc"));self.assertEqual(p.crawl_delay(ingest.AGENT),10)
    def test_robots_unavailable_failclosed(self):
        class T(ingest.Transport):
            def __init__(self):super().__init__();self.calls=[]
            def _get(self,u,*args,**kw):self.calls.append(u);raise ingest.Blocked("robots unavailable")
        t=T()
        with self.assertRaises(ingest.Blocked):t.fetch("https://example.test/index")
        self.assertEqual(t.calls,["https://example.test/robots.txt"])
    def test_crawl_delay_and_disallow_before_index_request(self):
        class T(ingest.Transport):
            def __init__(self):super().__init__(delay=3);self.calls=[]
            def _get(self,u,delay,*args,**kw):
                self.calls.append((u,delay))
                if u.endswith("/robots.txt"):return u,200,b"User-agent: *\nDisallow: /private/\nCrawl-delay: 10","utf-8",False,"text/plain"
                return u,200,b"<title>OK</title>","utf-8",False,"text/html"
        t=T()
        t.fetch("https://example.test/index")
        self.assertEqual(t.calls[-1],("https://example.test/index",10))
        with self.assertRaises(ingest.Blocked):t.fetch("https://example.test/private/crawl")
        self.assertEqual(len(t.calls),2)
    def test_tertullian_stays_review_only(self):
        rows=ingest.parse_tertullian("https://www.tertullian.org/fathers/",'<h3>St. Example</h3><a href="/fathers/01_example.htm">English Translation</a>')
        self.assertEqual(len(rows),1);self.assertTrue(rows[0]["review_required"])
    def test_failed_destination_not_eligible(self):
        class T:
            def fetch(self,*args,**kwargs):raise ingest.Blocked("test blocked")
        row={"url":"https://example.test/failure","review_required":False}
        self.assertFalse(ingest.verify_target(T(),row));self.assertTrue(row["review_required"])
if __name__=="__main__":unittest.main()
