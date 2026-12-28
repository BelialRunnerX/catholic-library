"""Flag probable overlap with existing archive and variant titles; never inflate counts."""
import argparse,collections,json,re
from pathlib import Path
from discover import normalize

PATTERNS=('ante nicene','nicene and post nicene','apostolic fathers','summa theolog','city of god','confessions of','writings of methodius','writings of tatian','writings of irenaeus','writings of hippolytus','writings of cyprian','writings of tertullian','writings of clement','writings of origen','canons and decrees','apologia pro vita sua','spiritual exercises','life of st teresa')
def flag(r,existing):
    reasons=[]
    normalized=normalize(r['title']);author=normalize(r['author'].split(';')[0])
    for old in existing:
        if r['source_item'].rstrip('/')==old.get('source_item','').rstrip('/'):reasons.append('same source: '+old['edition_id'])
        ot=normalize(old.get('title',''))
        if normalized==ot:reasons.append('same title: '+old['edition_id'])
        elif len(ot)>24 and (ot in normalized or normalized in ot):reasons.append('possible variant title: '+old['edition_id'])
    for p in PATTERNS:
        if p in normalized:
            reasons.append('possible existing collection/work overlap: '+p)
    return reasons
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--reviewed',type=Path,required=True)
    p.add_argument('--existing',type=Path,required=True)
    p.add_argument('--output',type=Path,default=Path('uniqueness-review.json'))
    a=p.parse_args()
    rows=json.loads(a.reviewed.read_text())['records'];existing=json.loads(a.existing.read_text())['records']
    result=[]
    for r in rows:
        reasons=flag(r,existing)
        result.append({'edition_id':r['edition_id'],'title':r['title'],'source_item':r['source_item'],'volume':r.get('volume'),'possible_overlap':bool(reasons),'review_reasons':reasons})
    out={'item_level_qualified':len(rows),'requires_overlap_review':sum(r['possible_overlap'] for r in result),'records':result,'warning':'No result here establishes unique work count; exact content/edition and publication checks are still required.'}
    a.output.write_text(json.dumps(out,ensure_ascii=False,indent=2));print({k:v for k,v in out.items() if k!='records'})
if __name__=='__main__':main()
