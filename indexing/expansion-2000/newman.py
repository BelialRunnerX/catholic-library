from transport import Transport,IndexParser,clean,safe_link,canon
import json,re,hashlib,pathlib,urllib.parse
ROOT="https://www.newmanreader.org/works/"
jobs=[(f"parochial/volume{i}/index.html",f"Parochial and Plain Sermons, volume {i}","Anglican",None) for i in range(1,9)]
jobs += [('oxford/index.html','Oxford University Sermons','Anglican',None),('subjects/index.html','Sermons on Subjects of the Day','Anglican',None),('ninesermons/index.html','Faith and Prejudice and Other Sermons','Catholic',None),('discourses/index.html','Discourses to Mixed Congregations','Catholic',1849),('occasions/index.html','Sermons Preached on Various Occasions','Catholic',None)]
t=Transport(timeout=25,delay=5);rows=[];report=[]
def tags(title):
 out=['Sermons']
 for pat,label in [(r'holy\s+spirit','Holy Spirit'),(r'christ|incarnation|redemption','Christology'),(r'prayer|worship|devotion','Prayer'),(r'faith|belie[fv]|truth|reason','Faith and reason'),(r'church|bishop|apostle','Church'),(r'grace|sin|salvation|justification','Grace'),(r'virtue|holiness|moral|conscience|obedien','Morality'),(r'death|judg[e]?ment|heaven|hell|resurrection','Eschatology'),(r'sacrament|mass|eucharist','Sacraments'),(r'scriptur|gospel|bible|prophe','Scripture'),(r'mary|blessed virgin','Mary'),(r'easter|lent|advent|christmas','Liturgy')]:
  if re.search(pat,title,re.I):out.append(label)
 return list(dict.fromkeys(out))[:5]
for rel,collection,period,year in jobs:
 u=ROOT+rel
 try:
  final,txt=t.fetch(u,index=True);p=IndexParser();p.feed(txt);p.finish()
  found=[]
  for a in p.links:
   href=safe_link(final,a.href)
   if not href:continue
   # Independently titled sermon links only. Avoid indexes, forewords, footnotes, chapter fragments and outlines.
   path=urllib.parse.urlsplit(href).path
   if not re.search(r"/sermon\d+[a-z]?\.html?$",path,re.I):continue
   title=clean(a.title)
   if len(title)<6 or re.fullmatch(r"\d+",title):continue
   num=re.search(r"sermon(\d+[a-z]?)",path,re.I)[1]
   summary=f"Separate sermon by John Henry Newman, published in {collection}. From his {period.lower()} period; historical theological witness, not magisterial teaching."
   found.append({"id":"ext-"+hashlib.sha256(canon(href).encode()).hexdigest()[:16],"title":title,"author":"St. John Henry Newman","category":"Spirituality","kind":"Sermon","source":"Newman Reader","era":"Modern","authority":"Historical primary text (Anglican period)" if period=="Anglican" else "Historical primary text","url":href,"topics":tags(title),"summary":summary,"year":year,"featured":False,"access":"Free online (publisher index)","language":"English","source_index":final,"edition":collection+"; Newman Reader English text","metadata_verification":"Live publisher collection index confirmed; destination not checked","review_required":False,"tagging_method":"Sermon title","sermon_number":num,"author_period":period})
  rows.extend(found);report.append({"index":final,"count":len(found)})
  print(collection,len(found),"total",len(rows),flush=True)
  pathlib.Path('newman-raw.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
 except Exception as e:print(collection,"ERROR",str(e),flush=True);report.append({"index":u,"error":str(e)})
pathlib.Path('newman-report.json').write_text(json.dumps(report,indent=2));pathlib.Path('newman-transport.json').write_text(json.dumps(t.logs,indent=2))
