"""Bounded catalogue coverage/duplicate assessment with optional public link sample.
No catalogue edits, deletion, merging, rights determination, or arbitrary URL fetch.
Run from repository root. Public output contains aggregates only; detailed findings stay private.
"""
from __future__ import annotations
import argparse,collections,datetime,hashlib,json,re,time,unicodedata,urllib.parse as P,urllib.request as U,urllib.error as E,urllib.robotparser as RP
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
ALLOWED={'www.vatican.va','www.newadvent.org','www.ccel.org','ccel.org'}
AGENT='BenedictsCatholicLibrary/1.0 (catalogue maintenance)'
SAMPLE_LIMIT=12

def normal(v):
 return ' '.join(unicodedata.normalize('NFKC',str(v or '')).casefold().split())

def urlkey(v):
 try:
  u=P.urlsplit(v)
  if u.scheme not in ('https','http') or not u.hostname or u.username or u.password:return None
  return (u.scheme.lower(),u.netloc.lower(),u.path,u.query,u.fragment) # retain query/fragment and scheme, don't guess aliases
 except (TypeError,ValueError):return None

def groups(rows, key):
 d=collections.defaultdict(list)
 for r in rows:
  k=key(r)
  if k is not None:d[k].append(r['id'])
 return [v for v in d.values() if len(v)>1]

def edition_key(r):
 # Title, author, year and language only flags candidates; exact edition metadata still requires human review.
 t=normal(r.get('title')); a=normal(r.get('author')); y=r.get('year'); l=normal(r.get('language'))
 return (t,a,y,l) if t and a and isinstance(y,int) and l else None

def coverage(rows,manifest,status,raw):
 if len({x['id'] for x in rows})!=len(rows) or len(rows)!=status['public_records']:raise ValueError('catalogue identity/status mismatch')
 if len({x['edition_id'] for x in manifest})!=len(manifest):raise ValueError('duplicate archive edition IDs')
 d=groups(rows,lambda r:urlkey(r['url']));e=groups(rows,edition_key)
 missing={f:sum(not r.get(f) for r in rows) for f in ('year','edition','metadata_verification')}
 hosts=collections.Counter(r.get('source','Unknown') for r in rows)
 result={'schema':1,'catalogue_sha256':hashlib.sha256(raw).hexdigest(),'record_count':len(rows),'approved_manifest_editions':len(manifest),'sources':len(hosts),'by_source':dict(hosts.most_common()),'tag_count':len({t for r in rows for t in r.get('topics',[])}),'missing_metadata':missing,'invalid_url_records':sum(urlkey(r.get('url')) is None for r in rows),'exact_url_duplicate_groups':len(d),'exact_url_duplicate_records':sum(map(len,d)),'similar_bibliographic_groups':len(e),'similar_bibliographic_records':sum(map(len,e)),'coverage_status':{k:status[k] for k in ('index_confirmed_only','destination_checked','source_file_verified','pending_review')}}
 return result,{'exact_url_groups':d,'similar_bibliographic_groups':e}

class NoRedirect(U.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  # Even a same-host target may have a different robots rule. Hold all redirects for review.
  raise E.HTTPError(req.full_url,code,'Redirect held for manual review',headers,fp)

OPENER=U.build_opener(NoRedirect())

def robot(host):
 url='https://'+host+'/robots.txt'; rp=RP.RobotFileParser(url)
 try:
  with OPENER.open(U.Request(url,headers={'User-Agent':AGENT}),timeout=8) as r:
   body=r.read(131073)
   if len(body)>131072:return None
   rp.parse(body.decode('utf-8','replace').splitlines());return rp
 except E.HTTPError as ex:
  if ex.code in (404,410):rp.parse([]);return rp
  return None
 except Exception:return None

def inspect(r,rp,host):
 url=r['url']; u=P.urlsplit(url); row={'id':r['id'],'source':r['source'],'url':url}
 if u.scheme!='https' or u.hostname!=host or host not in ALLOWED or u.username or u.password:return {**row,'status':'not-checked'}
 if rp is None:return {**row,'status':'robots-unavailable'}
 if not rp.can_fetch(AGENT,url):return {**row,'status':'robots-disallowed'}
 try:
  req=U.Request(url,headers={'User-Agent':AGENT,'Range':'bytes=0-4095','Accept':'text/html,application/pdf;q=0.8,*/*;q=0.1'})
  with OPENER.open(req,timeout=10) as response:
   data=response.read(4096);code=response.status
   return {**row,'status':'reachable' if code in (200,206) and data else 'needs-review','http':code,'final_url':response.geturl()}
 except E.HTTPError as ex:
  return {**row,'status':'observed-not-found' if ex.code in (404,410) else 'access-limited' if ex.code in (401,403,429) else 'redirect-review' if 300<=ex.code<400 else 'temporary-error' if ex.code>=500 else 'needs-review','http':ex.code}
 except Exception:return {**row,'status':'temporary-error'}

def sample(rows):
 # Fixed trust scope and deterministic records across three source families; not a full sweep.
 chosen=[]
 for host in ('www.vatican.va','www.newadvent.org','www.ccel.org'):
  cand=[r for r in rows if P.urlsplit(r['url']).scheme=='https' and P.urlsplit(r['url']).hostname==host]
  # Old seeded plus publisher-derived entries, distributed by sorted stable IDs.
  cand.sort(key=lambda r:r['id']); use=[cand[i] for i in sorted({0,len(cand)//3,2*len(cand)//3,len(cand)-1})] if cand else []
  rp=robot(host);delay=max(2,(rp.crawl_delay(AGENT) or rp.crawl_delay('*') or 0) if rp else 2)
  if delay>30:
   chosen.extend({'id':r['id'],'source':r['source'],'url':r['url'],'status':'crawl-delay-deferred'} for r in use[:4]);continue
  time.sleep(delay)
  for r in use[:4]:
   chosen.append(inspect(r,rp,host));time.sleep(delay)
 assert len(chosen)<=SAMPLE_LIMIT
 return chosen

def main():
 p=argparse.ArgumentParser();p.add_argument('--check-links',action='store_true');p.add_argument('--private-output',type=Path,required=True);p.add_argument('--public-output',type=Path,required=True);a=p.parse_args()
 raw=(ROOT/'public/catalog.json').read_bytes();rows=json.loads(raw);manifest=json.loads((ROOT/'deploy/hosted-archive-manifest.json').read_text())['records'];stat=json.loads((ROOT/'public/catalogue-status.json').read_text())
 result,details=coverage(rows,manifest,stat,raw); result['checked_at']=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'); checks=sample(rows) if a.check_links else []
 result['link_sample']={'sample_size':len(checks),'outcomes':dict(collections.Counter(x['status'] for x in checks)),'sources':sorted(set(x['source'] for x in checks)),'limit':SAMPLE_LIMIT,'note':'Bounded sample, not a full link audit; a one-time HTTP response is not proof of content, bad links or rights. No automated changes.'}
 details['link_sample']=checks;details['summary']=result
 a.private_output.write_text(json.dumps(details,ensure_ascii=False,indent=2)+'\n');a.public_output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps({k:v for k,v in result.items() if k!='by_source'},ensure_ascii=False))
if __name__=='__main__':main()
