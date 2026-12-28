#!/usr/bin/env python3
"""Reapply deterministic metadata-screen rules to output without refreshing network."""
import argparse, json, pathlib, collections
from ingest import BASE,ROOT,dedupe,editorial_screen,atomic_json
p=argparse.ArgumentParser();p.add_argument("--base",type=pathlib.Path,default=BASE);p.add_argument("--output",type=pathlib.Path,default=ROOT/"output");a=p.parse_args()
o=a.output;base=json.loads(a.base.read_text())
old_eligible=json.loads((o/"index-confirmed.json").read_text());old_review=json.loads((o/"review-candidates.json").read_text())
rows=[editorial_screen(r) for r in old_eligible+old_review]
seen,duplicates=dedupe(rows,base)
case={x.casefold():x for r in base for x in r.get("topics",[])}
for r in seen:r["topics"]=list(dict.fromkeys(case.setdefault(x.casefold(),x) for x in r["topics"]))
eligible=[r for r in seen if not r["review_required"]];review=[r for r in seen if r["review_required"]]
strict=[r for r in eligible if r["metadata_verification"].startswith("Live publisher index +")]
report=json.loads((o/"report.json").read_text())
dupes=json.loads((o/"duplicate-log.json").read_text())+duplicates
report.update(base_count=len(base),deduplicated=len(dupes),unique=len(seen),index_confirmed_eligible=len(eligible),destination_verified_eligible=len(strict),review_only=len(review),
             by_source=dict(collections.Counter(r["source"] for r in eligible)),review_by_source=dict(collections.Counter(r["source"] for r in review)))
report["editorial_rescreen"]=True
atomic_json(o/"index-confirmed.json",eligible);atomic_json(o/"destination-verified.json",strict);atomic_json(o/"review-candidates.json",review);atomic_json(o/"duplicate-log.json",dupes);atomic_json(o/"report.json",report)
print("Re-screened:",len(eligible),"eligible",len(strict),"strict",len(review),"review",len(duplicates),"new duplicates")
