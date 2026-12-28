"""Read bounded initial OCR from manually selected strong candidates.
Outputs source evidence, never approval. Full source hash/completeness pending.
"""
import argparse,json,re,time,urllib.request
from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED
from pathlib import Path
from fetch import safe_record,ArchiveRedirect
from review import save
from discover import normalize

LIMIT=32768
def inspect(r):
    if r.get('format')!='txt':raise ValueError('OCR evidence only')
    url=safe_record(r)
    req=urllib.request.Request(url,headers={'User-Agent':'BenedictsCatholicLibrary/1.0 (historical edition title-page review)','Range':f'bytes=0-{LIMIT-1}','Accept-Encoding':'identity'})
    with urllib.request.build_opener(ArchiveRedirect()).open(req,timeout=60) as response:
        code=response.status
        if code not in (200,206):raise ValueError('unexpected response')
        content_range=response.headers.get('Content-Range','')
        if code==206 and not content_range.startswith('bytes 0-'):raise ValueError('unexpected source range')
        data=response.read(LIMIT)
    text=data.decode('utf-8-sig',errors='replace')
    lines=[re.sub(r'\s+',' ',x).strip() for x in text.splitlines()]
    lines=[x for x in lines if x]
    # Highlight dates but never auto-approve or infer title matches from lexical similarity.
    expected=str(r['publication_year'])
    year_lines=[{'line':n+1,'text':x[:150]} for n,x in enumerate(lines[:600]) if expected in x][:12]
    excerpt='\n'.join(lines[:180])[:9000]
    return {'edition_id':r['edition_id'],'title':r['title'],'author':r['author'],'publication':r['publication'],'publication_year':r['publication_year'],'source_item':r['source_item'],'source_download':url,'provider_sha1':r['source_sha1'],'source_bytes':r['source_bytes'],'range_response':code,'bytes_examined':len(data),'expected_year_occurrences':year_lines,'ocr_front_matter_excerpt':excerpt,'status':'bounded-front-matter-retrieved; reviewer decision required'}
       
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--reviewed',type=Path,required=True)
    p.add_argument('--selected',type=Path,required=True,help='Explicit candidate IDs shortlist JSON array')
    p.add_argument('--out',type=Path,default=Path('title-page-evidence.json'))
    args=p.parse_args()
    byid={r['edition_id']:r for r in json.loads(args.reviewed.read_text())['records']}
    selection=json.loads(args.selected.read_text())
    if len(selection)>50 or len(set(selection))!=len(selection):raise SystemExit('maximum 50 unique explicit IDs')
    state=json.loads(args.out.read_text()) if args.out.exists() else {'records':[],'failures':[]}
    done={r['edition_id'] for r in state['records']}
    def collect(fs,futures):
        for f in fs:
            eid=futures.pop(f)
            try:
                r=f.result();state['records'].append(r)
                print('Title-page evidence',eid,'year occurrences',len(r['expected_year_occurrences']),flush=True)
            except Exception as e:
                state['failures'].append({'edition_id':eid,'reason':type(e).__name__});print('Temporary failure',eid,type(e).__name__,flush=True)
            save(args.out,state)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures={}
        for eid in selection:
            if eid in done:continue
            if len(futures)>=2:
                finished,_=wait(futures,return_when=FIRST_COMPLETED);collect(finished,futures)
            futures[pool.submit(inspect,byid[eid])]=eid
            time.sleep(3)
        while futures:
            finished,_=wait(futures,return_when=FIRST_COMPLETED);collect(finished,futures)
    print('Evidence retrieved',len(state['records']),'operator-approved 0',flush=True)
if __name__=='__main__':main()
