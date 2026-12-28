from transport import Transport,IndexParser,clean,safe_link,canon
import json,re,pathlib,hashlib,urllib.parse,concurrent.futures
sources=[('Corpus Thomisticum','https://www.corpusthomisticum.org/iopera.html'),('Aquinas English Archive','https://isidore.co/aquinas/'),('Tertullian Project','https://www.tertullian.org/fathers/')]
def run(pair):
 name,u=pair;t=Transport(timeout=30,delay=5)
 try:
  final,txt=t.fetch(u,index=True);p=IndexParser();p.feed(txt);p.finish()
  out=[]
  for a in p.links:
   if not a.title:continue
   url=safe_link(final,a.href)
   if not url:continue
   previous=clean(p.slice(max(0,a.start-200),a.start));following=clean(p.slice(a.end,min(a.end+120,p.pos)))
   heading=[x for x in p.headings if x[0]<a.start and a.start-x[0]<1500]
   out.append({"url":url,"title":a.title,"previous":previous,"following":following,"heading":heading[-1][2] if heading else ""})
  key={'Corpus Thomisticum':'corpus','Aquinas English Archive':'aquinas2','Tertullian Project':'tert2'}[name]
  pathlib.Path(key+'-index.json').write_text(json.dumps({"source":name,"index":final,"links":out,"transport":t.logs},ensure_ascii=False,indent=2))
  print(name,len(out),flush=True)
 except Exception as e:print(name,'ERROR',str(e),flush=True)
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as e:list(e.map(run,sources))
