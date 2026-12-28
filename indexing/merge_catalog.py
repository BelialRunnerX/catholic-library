"""Merge only the scraper's reviewed, index-confirmed catalogue records."""
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit
import unicodedata
ROOT = Path(__file__).resolve().parents[1]
public = ROOT / "public"
output = ROOT / "indexing" / "scraper" / "output"
catalog = json.loads((public/"catalog.json").read_text())
report = json.loads((output/"report.json").read_text())
confirmed = json.loads((output/"index-confirmed.json").read_text())
pending = json.loads((output/"review-candidates.json").read_text())
assert isinstance(confirmed,list) and isinstance(pending,list)
assert len(confirmed) == report["index_confirmed_eligible"]
assert len(pending) == report["review_only"]
required = {"id","title","author","category","kind","source","era","authority","url","topics","summary","language","access","featured","year"}
def normal(s):
    return re.sub(r"[^a-z0-9]+"," ",unicodedata.normalize("NFKD",s).encode("ascii","ignore").decode().lower()).strip()
def urlkey(s):
    p=urlsplit(s)
    assert p.scheme=="https" and p.hostname and not p.username and not p.password
    return p.netloc.lower().removeprefix("www.")+p.path.rstrip("/") + ("?"+p.query if p.query else "")
def titlekey(x):
    return normal(x["author"]),normal(x["title"])
seen_url={urlkey(x["url"]) for x in catalog}
seen_id={x["id"] for x in catalog}
seen_title={titlekey(x) for x in catalog}
pending_ids={x["id"] for x in pending}
added=0
for x in confirmed:
    assert required <= x.keys()
    assert x["id"] not in pending_ids
    assert x["review_required"] is False
    assert x.get("source_index") and x.get("edition") and x.get("metadata_verification")
    assert x["metadata_verification"] in {
        "Live publisher index + destination HTTP 200 and HTML title",
        "Live publisher index confirmed; destination not yet checked",
    }
    u=urlkey(x["url"]); k=titlekey(x)
    if u in seen_url or x["id"] in seen_id or k in seen_title:
        continue
    catalog.append(x)
    seen_url.add(u);seen_id.add(x["id"]);seen_title.add(k);added+=1
assert len(catalog)==len(set(x["id"] for x in catalog))
# Record review status for the current published corpus; pending candidates not exported.
counts=Counter(x.get("metadata_verification") for x in catalog)
status={
    "public_records":len(catalog),
    "index_confirmed_only":counts["Live publisher index confirmed; destination not yet checked"],
    "destination_checked":counts["Live publisher index + destination HTTP 200 and HTML title"],
    "pending_review":len(pending),
    "index_run_utc": report["utc"],
}
for path, data in [(public/"catalog.json",catalog),(public/"catalogue-status.json",status)]:
    temp=path.with_suffix(".new")
    temp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
    temp.replace(path)
print("Added:",added,"Total:",len(catalog),"Public verification counts:",status)
