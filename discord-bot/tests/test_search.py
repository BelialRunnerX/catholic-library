import hashlib
import json
import tempfile
import unittest
from unittest.mock import patch
import os
from pathlib import Path
from search import catalogue_search,edition_map,verified_bytes,text_chunks,TextIndex,public_json,extract_pages

def record(id,title,topics):
    return {"id":id,"title":title,"topics":topics,"author":"Author"}
def edition(data,eid="sample"):
    return dict(edition_id=eid, format="txt",bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),
                publication_year=1800,title="Sample",author="Author",publication="1800 edition",
                rights="Public domain",rights_evidence="Reviewed",hosting_review="US approved")

class SearchTest(unittest.TestCase):
    def test_exact_tag(self):
        rows=[record("r1","Papal Primacy",["History"]),record("r2","Council",["Papal Primacy"])]
        result,exact=catalogue_search(rows,"PAPAL primacy")
        self.assertTrue(exact)
        self.assertEqual([r["id"] for r in result],["r2"])
        self.assertEqual(catalogue_search(rows,"council")[0][0]["id"],"r2")
    def test_path_and_bounds(self):
        with self.assertRaises(ValueError):public_json("/api/me")
        self.assertFalse(edition_map({"editions":[edition(b"hello","../../../secret")]}))
        self.assertFalse(edition_map({"editions":[dict(edition(b"hello"),rights="Link only")]}))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/"files").mkdir()
            (root/"files/sample.txt").symlink_to("/etc/passwd")
            with self.assertRaises(OSError):verified_bytes(root,edition(b"hello"))
            with self.assertRaises(ValueError):verified_bytes(root,edition(b"hello","../secret"))
        with self.assertRaises(ValueError):catalogue_search([],"a"*121)
    def test_empty_fts_and_removal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/"files").mkdir()
            index=TextIndex(root/"search.sqlite",root)
            self.assertEqual(index.search("Peter",{}),[])
            data=b"The chair of Peter was mentioned in this historical edition."
            r=edition(data); (root/"files/sample.txt").write_bytes(data)
            self.assertEqual(index.refresh({"sample":r}),(1,0))
            result=index.search("chair Peter",{"sample":r})
            self.assertEqual(result[0][6],1)
            self.assertIn("chair of Peter",result[0][7])
            self.assertEqual(index.search("chair OR bogus",{"sample":r}),[])
            self.assertEqual(index.search("chair",{}),[])
            self.assertEqual(index.refresh({}),(0,0))
    def test_chunk_reconstruction(self):
        source=("abc\n"*9000).encode()
        self.assertEqual("".join(text_chunks(source)).encode(),source)
    def test_worker_secret_isolation(self):
        with patch.dict(os.environ, {"DISCORD_BOT_TOKEN":"not-a-real-token"}), patch("search.subprocess.run") as runner:
            runner.return_value.stdout=b'["text"]'
            self.assertEqual(extract_pages(b"%PDF-example","pdf"),["text"])
            self.assertNotIn("DISCORD_BOT_TOKEN",runner.call_args.kwargs["env"])
    def test_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/"files").mkdir();(p/"files/sample.txt").write_bytes(b"wrong")
            with self.assertRaises(ValueError):verified_bytes(p,edition(b"hello"))
    def test_real_site_primacy_regression(self):
        source=Path(__file__).parents[2]/"bcl-vps/public/catalog.json"
        if not source.exists():self.skipTest("Site source unavailable")
        rows=json.loads(source.read_text())
        matches,exact=catalogue_search(rows,"papal primacy",limit=10000)
        self.assertTrue(exact)
        self.assertGreater(len(matches),1)
        self.assertTrue(all("papal primacy" in [t.casefold() for t in r["topics"]] for r in matches))

if __name__=="__main__":unittest.main()
