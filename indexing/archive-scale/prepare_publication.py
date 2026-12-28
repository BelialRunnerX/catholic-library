"""Produce reviewed manifest + exact ID allowlist. Does not copy into live archive.
Operator's edition-level decisions are separate from source metadata and downloaded bytes.
"""
import argparse,hashlib,json,re
from pathlib import Path
from fetch import check_bytes
from review import save

def approve(staged,decision,root):
    if staged.get('status')!='file-verified-awaiting-publication':raise ValueError('unexpected stage')
    if decision.get('sha256')!=staged.get('sha256') or decision.get('edition_id')!=staged.get('edition_id'):raise ValueError('review does not bind file')
    if decision.get('approve') is not True or decision.get('hosting_jurisdiction')!='US':raise ValueError('not approved for US hosting')
    for key in ('title_page_evidence','completeness_evidence','rights_evidence'):
        if not isinstance(decision.get(key),str) or len(decision[key].strip())<20:raise ValueError('insufficient review evidence')
    fmt=staged.get('format')
    if fmt not in ('pdf','txt'):raise ValueError('invalid source format')
    relative='files/'+staged['edition_id']+'.'+fmt
    if staged.get('file')!=relative:raise ValueError('invalid file path')
    if root.is_symlink() or (root/'files').is_symlink():raise ValueError('symlink refused')
    sha256,meta=check_bytes(root/relative,staged)
    if sha256!=staged['sha256'] or (fmt=='pdf' and meta['pages']!=staged['pdf_pages']):raise ValueError('download changed')
    r=dict(staged)
    printed=decision.get('printed_publication_year',staged['publication_year'])
    if type(printed) is not int or not 1400<=printed<=1930:raise ValueError('printed edition date invalid')
    if printed!=staged['publication_year']:
        note=decision.get('bibliographic_date_note','')
        if not isinstance(note,str) or len(note.strip())<20:raise ValueError('printed date correction needs evidence')
        r['catalogue_publication_year']=staged['publication_year'];r['publication_year']=printed;r['bibliographic_date_note']=note
    printed_publisher=decision.get('printed_publication',staged.get('publication'))
    if printed_publisher!=staged.get('publication'):
        note=decision.get('bibliographic_edition_note','')
        if not isinstance(printed_publisher,str) or not printed_publisher.strip() or not isinstance(note,str) or len(note.strip())<20:raise ValueError('publisher correction needs evidence')
        r['catalogue_publication']=staged.get('publication');r['publication']=printed_publisher;r['bibliographic_edition_note']=note
    for key, dest in (('display_title','title'),('display_author','author'),('translator_editor','translator_editor'),('language_override','language')):
        if key in decision:
            value=decision[key]
            if not isinstance(value,str) or len(value)>500 or (dest in ('title','author','language') and not value.strip()):raise ValueError('invalid reviewed field')
            if dest in r and r[dest]!=value:r['catalogue_'+dest]=r[dest]
            r[dest]=value
    r['status']='validated-file'
    if fmt=='txt':r['pdf_required']=True
    r['rights']='Public domain in the United States: historical pre-1931 printed edition; institutional scan metadata and title-page evidence reviewed. Unmodified original source retained. US hosting scope only.'
    r['rights_evidence']=staged['rights_evidence']+' Operator review: '+decision['rights_evidence']+' Title-page evidence: '+decision['title_page_evidence']+' '+r.get('bibliographic_date_note','')+' '+r.get('bibliographic_edition_note','')
    r['hosting_review']='US historical publication reviewed; exact SHA-256 and edition completeness confirmed. '+decision['completeness_evidence']
    related=decision.get('related_catalogue_ids',[r['catalogue_id']])
    if not isinstance(related,list) or not 1<=len(related)<=5 or not all(isinstance(x,str) and re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,79}',x) for x in related):raise ValueError('invalid reviewed catalogue IDs')
    r['related_catalogue_ids']=related
    if 'reviewed_subjects' in decision:
        subjects=decision['reviewed_subjects']
        if not isinstance(subjects,list) or not 1<=len(subjects)<=30 or not all(isinstance(x,str) and 1<=len(x)<=120 for x in subjects):raise ValueError('invalid reviewed subjects')
        r['catalogue_subjects']=r.get('subjects',[]);r['subjects']=subjects
    if 'reading_note' in decision:
        note=decision['reading_note']
        if not isinstance(note,str) or len(note)>1200:raise ValueError('invalid reading note')
        r['reading_note']=note
    return r

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--staging',type=Path,required=True)
    p.add_argument('--decisions',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    byid={r['edition_id']:r for r in json.loads((a.staging/'staged-manifest.json').read_text())['records']}
    decisions=json.loads(a.decisions.read_text())['records']
    approved=[];seen=set()
    for d in decisions:
        if not d.get('approve'):continue
        eid=d.get('edition_id')
        if not isinstance(eid,str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,79}',eid) or eid in seen:raise SystemExit('invalid or duplicate review ID')
        r=approve(byid[eid],d,a.staging)
        approved.append(r);seen.add(eid)
    a.output.mkdir(parents=True,exist_ok=True)
    save(a.output/'approved-manifest.json',{'records':approved,'summary':{'approved_count':len(approved),'source':'operator-approved exact PDF sha256; US scope only'}})
    save(a.output/'approved-ids.json',sorted(seen))
    print('Prepared',len(approved),'exactly reviewed files; no live archive mutation.')
if __name__=='__main__':main()
