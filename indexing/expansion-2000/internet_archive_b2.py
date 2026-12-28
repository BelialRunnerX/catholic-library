from transport import Transport
from urllib.parse import urlencode
import json,pathlib,re
t=Transport(timeout=45,delay=6)
BASE="https://archive.org/advancedsearch.php"
FILTER='mediatype:texts AND year:[1450 TO 1929] AND NOT access-restricted-item:true AND (collection:americana OR collection:toronto OR collection:europeanlibraries OR collection:robarts OR collection:bostonpubliclibrary OR collection:university_of_illinois_urbana_champaign OR collection:princeton OR collection:library_of_congress OR collection:university_of_alberta_libraries)'
SUBJECTS=[
 ('patristics','(subject:"Church fathers" OR subject:"Christian literature, Early" OR subject:"Fathers of the church" OR subject:"Scholasticism" OR subject:"Patrology")'),
 ('theology','(subject:"Catholic Church -- Doctrines" OR subject:"Catholic Church -- Controversial literature" OR subject:"Theology, Doctrinal" OR subject:"Dogmatic theology" OR subject:"Christian dogmatics")'),
 ('spiritual','(subject:"Spiritual life -- Catholic Church" OR subject:"Catholic Church -- Prayers and devotions" OR subject:"Christian saints -- Biography" OR subject:"Catholic devotional literature" OR subject:"Christian life -- Catholic authors")'),
 ('councils','(subject:"Councils and synods" OR subject:"Canon law" OR subject:"Papacy" OR subject:"Catholic Church -- History" OR subject:"Popes -- Biography")'),
 ('catechesis','(subject:"Catechisms, English" OR subject:"Catholic Church -- Catechisms" OR subject:"Catholic Church -- Sermons" OR subject:"Sermons, English" AND subject:"Catholic Church")'),
 ('general','subject:"Catholic Church"'),
]
fields=['identifier','title','creator','year','date','subject','language','publisher','collection','contributor','access-restricted-item','imagecount','mediatype','licenseurl','rights','downloads']
output=json.load(open('ia-metadata.json'))
jobs=[(label,q,page) for label,q in SUBJECTS if label in ('patristics','theology','councils','general') for page in ([2,3] if label in ('theology','councils','general') else [2])]
jobs += [
 ('spiritual','(subject:"Catholic Church" AND (subject:"Spiritual life" OR subject:"Meditations" OR subject:"Prayer" OR subject:"Devotional literature" OR subject:"Christian life"))',1),
 ('theology','(subject:"Catholic Church" AND (subject:"Theology" OR subject:"Theology, Doctrinal" OR subject:"Apologetics" OR subject:"Christian ethics" OR subject:"Moral theology"))',1),
 ('patristics','(creator:"Augustine" OR creator:"Aquinas" OR creator:"Chrysostom" OR creator:"Athanasius" OR creator:"Gregory of Nyssa" OR creator:"John of Damascus" OR creator:"Bonaventure" OR creator:"Anselm")',1),
 ('catechesis','subject:"Catholic Church" AND (subject:"Catechisms" OR subject:"Religious education" OR subject:"Christian education")',1),
]
for label,q,page in jobs:
 query=FILTER+' AND '+q
 params=[('q',query)]+[('fl[]',x) for x in fields]+[('sort[]','downloads desc'),('rows','1000'),('page',str(page)),('output','json')]
 u=BASE+'?'+urlencode(params)
 try:
  rp,d=t.rules(u)
  if not rp.can_fetch(t.agent,u):raise ValueError("robots disallows metadata API")
  final,status,b,enc,cut,ctype=t._get(u,d,15_000_000,policy=rp)
  if cut or status!=200:raise ValueError("API incomplete result")
  data=json.loads(b);resp=data.get('response',{});docs=resp.get('docs',[])
  if not isinstance(docs,list):raise ValueError('invalid API response')
  print(label,page,resp.get('numFound'),len(docs),flush=True)
  for item in docs:
   item['_query_group']=label;item['_query']=u
   output.append(item)
  pathlib.Path('ia-metadata.json').write_text(json.dumps(output,ensure_ascii=False,indent=2))
 except Exception as e:print(label,'ERROR',str(e)[:200],flush=True)
pathlib.Path('ia-transport-b2.json').write_text(json.dumps(t.logs,ensure_ascii=False,indent=2))
