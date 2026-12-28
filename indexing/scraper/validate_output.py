#!/usr/bin/env python3
import json, pathlib, collections, argparse, hashlib, urllib.parse
from ingest import BASE,ROOT,canon,semantic_key
p=argparse.ArgumentParser();p.add_argument("--base",type=pathlib.Path,default=BASE);p.add_argument("--output",type=pathlib.Path,default=ROOT/"output");a=p.parse_args()
base=json.loads(a.base.read_text())
eligible=json.loads((a.output/"index-confirmed.json").read_text())
strict=json.loads((a.output/"destination-verified.json").read_text())
review=json.loads((a.output/"review-candidates.json").read_text())
report=json.loads((a.output/"report.json").read_text())
required=set("id title author category kind source era authority url topics summary year featured access language source_index edition metadata_verification tagging_method review_required".split())
ids={r["id"] for r in base}
urls={canon(r["url"]) for r in base}
sems={semantic_key(r) for r in base}
for r in eligible+review:
    assert required<=r.keys(),f"Missing fields: {r}"
    assert r["id"] not in ids, f"Duplicate ID {r['id']}"
    assert r["url"].startswith(("https://","http://"))
    k=canon(r["url"])
    assert k not in urls, f"Duplicate URL {r['url']}"
    assert semantic_key(r) not in sems
    assert r["id"]=="ext-"+hashlib.sha256(k.encode()).hexdigest()[:16]
    assert r["title"].strip() and r["author"].strip()
    assert 1<=len(r["topics"])<=8 and len(r["topics"])==len(set(r["topics"]))
    ids.add(r["id"]);urls.add(k);sems.add(semantic_key(r))
assert all(not r["review_required"] for r in eligible), "review-only leaked into eligible"
assert all(r["review_required"] for r in review),"unflagged candidate"
assert {r["id"] for r in strict}<={r["id"] for r in eligible}
assert all(r["metadata_verification"].startswith("Live publisher index +") and r.get("target_title") for r in strict)
assert report["unique"]==len(eligible)+len(review)
assert report["index_confirmed_eligible"]==len(eligible)
assert report["destination_verified_eligible"]==len(strict)
print(f"PASS: {len(base)} base, {len(eligible)} eligible, {len(strict)} verified subset, {len(review)} review-only; schema, IDs, URL/semantic uniqueness, review separation, report counts.")
