from transport import Transport,IndexParser,clean,safe_link,canon
import json,re,hashlib,pathlib,urllib.parse,time
ROOT="https://www.vatican.va"
POPE={"pius-ix":"Pius IX","leo-xiii":"Leo XIII","pius-x":"St. Pius X","benedict-xv":"Benedict XV","pius-xi":"Pius XI","pius-xii":"Pius XII","john-xxiii":"St. John XXIII","paul-vi":"St. Paul VI","john-paul-i":"John Paul I","john-paul-ii":"St. John Paul II","benedict-xvi":"Benedict XVI","francesco":"Pope Francis","leo-xiv":"Leo XIV"}
LANG={"en":"English","la":"Latin","it":"Italian","fr":"French","de":"German","es":"Spanish","pt":"Portuguese","pl":"Polish"}
DOCS={"encyclicals":"Encyclical","apost_exhortations":"Apostolic exhortation","apost_constitutions":"Apostolic constitution","apost_letters":"Apostolic letter","motu_proprio":"Motu proprio","audiences":"General audience"}
def tags(title,kind):
 s=title.lower()
 groups=[
  (r"holy spirit|spiritu|pneuma",["Holy Spirit","Trinity"]),
  (r"christ|incarnation|nativity|resurrect|easter|passion|redeem",["Christology"]),
  (r"eucharist|sacrament|communion|mysterium fidei",["Sacraments"]),
  (r"baptism|baptiz",["Baptism"]),
  (r"priesthood|priest|clergy|bishop|episcop|ordination",["Priesthood","Church governance"]),
  (r"council|synod",["Councils"]),
  (r"mary|marian|theotokos|virgin mary|rosary|mari(ae|am)",["Mary","Devotion"]),
  (r"scripture|bible|psalm|gospel|word of god|inspiration",["Scripture"]),
  (r"apostle|father of the church|church father|saint (?:jerome|augustine|athanasius|ephrem|ambrose|gregory|hilary|cyril|chrysostom|basil|maximus|irenaeus|papias|ignatius|cyprian)|aphra",["Patristics","Church history"]),
  (r"saint|blessed|holy men|holy women|holiness",["Saints","Spirituality"]),
  (r"prayer|contempl|spiritual|meditat|monastic",["Prayer","Spirituality"]),
  (r"faith|reason|truth|theolog|doctrin",["Faith and reason"]),
  (r"justice|peace|dignity|work|social|solidarity|development|poverty|econom",["Social teaching"]),
  (r"marriage|family|life|procreation|child",["Family","Human dignity"]),
  (r"church|ecclesial|ecclesia|ecumen",["Church"]),
  (r"catholic education|university|formation|education",["Education"]),
  (r"liberty|freedom|conscience",["Morality"]),
 ]
 out=[{"Encyclical":"Encyclicals","Apostolic exhortation":"Apostolic exhortations","Apostolic constitution":"Apostolic constitutions","Apostolic letter":"Apostolic letters","Motu proprio":"Canon law","General audience":"Catechesis"}.get(kind,"Doctrinal documents")]
 for pattern,labels in groups:
  if re.search(pattern,s):out.extend(labels)
 return list(dict.fromkeys(out))[:5]
def record(title,author,url,index,kind,year=None,language="English",doc_authority=None):
 category="Canon law" if kind=="Motu proprio" else "Magisterium"
 authority=doc_authority or ("Official papal catechesis" if kind=="General audience" else "Official Church law" if kind=="Motu proprio" else "Official Church source" if kind in ("Apostolic letter","Apostolic constitution") else "Official Church teaching")
 summary=f"{kind} by {author}, indexed in the Holy See’s official document archive."
 if kind=="General audience":summary+=" A separately delivered catechesis; not a formal dogmatic definition."
 if kind=="Motu proprio":summary+=" Historical law or governance document; consult current provisions and later revisions."
 return {"id":"ext-"+hashlib.sha256(canon(url).encode()).hexdigest()[:16],"title":title,"author":author,"category":category,"kind":kind,"source":"Vatican","era":"Modern" if year and year<1960 else "Contemporary","authority":authority,"url":url,"topics":tags(title,kind),"summary":summary,"year":year,"featured":False,"access":"Free online (publisher index)","language":language,"source_index":index,"edition":"Official Holy See online document edition","metadata_verification":"Official live index confirmed; destination not checked","review_required":False,"tagging_method":"Document type and title"}
def parse_pope(text,url,slug,kind):
 p=IndexParser();p.feed(text);p.finish(); groups={}
 for a in p.links:
  u=safe_link(url,a.href)
  if not u:continue
  m=re.search(r"/content/"+re.escape(slug)+r"/([a-z]{2})/[^/]+/(?:\d{4}/)?documents/([^/]+)\.html?$",urllib.parse.urlsplit(u).path,re.I)
  if not m:continue
  lang=m[1];fname=m[2]
  title=clean(a.title)
  # Languages list anchors inherit nearby displayed heading, never use EN/IT as titles.
  if len(title)<5 or title.upper() in LANG:
   h=[x for x in p.headings if x[0]<a.start and a.start-x[0]<400 and x[3] in ('h2','h3','h4')]
   if h:title=h[-1][2]
  if len(title)<8 or re.fullmatch(r"[A-Za-z]{2,3}",title):continue
  # For audiences only retain titled substantive catecheses, not date-only headings or travel logs.
  if kind=="General audience":
   if not ":" in title or re.search(r"apostolic (journey|visit|voyage)|trip to|vacation",title,re.I):continue
   title=title.split(":",1)[1].strip()
   if len(title)<4:continue
  dateys=re.findall(r"\b(1[4-9]\d{2}|20[0-2]\d)\b",a.title+" "+fname)
  yr=int(dateys[-1]) if dateys else None
  # Strip trailing dates only when title actually includes a date.
  if kind!="General audience":
   title=re.sub(r"\s*\((?:[A-Za-z]+\s+)?\d{1,2}[, ]+(?:[A-Za-z]+\s+)?(?:1[4-9]\d{2}|20[0-2]\d)\)\s*$","",title).strip()
  if not title or re.fullmatch(r"\d{1,2}\s+[A-Za-z]+\s+\d{4}",title):continue
  key=re.sub(r"_(?:en|la|it|de|fr|es|pt|pl)$","",fname)
  priority={"en":0,"la":1,"it":2,"fr":3,"es":4,"de":5,"pt":6,"pl":7}.get(lang,9)
  if lang not in LANG:continue
  if key not in groups or priority<groups[key][0]:groups[key]=(priority,record(title,POPE[slug],u,url,kind,yr,LANG[lang]))
 return [x[1] for x in groups.values()]
def parse_cdf(text,url):
 p=IndexParser();p.feed(text);p.finish(); rows=[]
 for a in p.links:
  u=safe_link(url,a.href)
  if not u or not re.search(r"/congregations/cfaith/documents/|/dicastero-dottrina-fede/documenti/",u):continue
  if not re.search(r"_en\.html?$|/en/[^?]+\.html?$",u):continue
  title=clean(a.title)
  if len(title)<22 or title.casefold() in ("english","presentation","commentary"):continue
  if re.search(r"press conference|interview|video|presentation of|article of commentary",title,re.I):continue
  ys=re.findall(r"\b(19\d{2}|20[0-2]\d)\b",title)
  if not ys:
   m=re.search(r"_(19\d{2}|20[0-2]\d)\d{4}_",u)
   ys=[m[1]] if m else []
  year=int(ys[-1]) if ys else None
  author="Dicastery for the Doctrine of the Faith" if year and year>=2022 else "Congregation for the Doctrine of the Faith"
  kind="Doctrinal note" if re.search(r"\bnote\b",title,re.I) else "Instruction" if re.search(r"\bInstruction\b",title,re.I) else "Declaration" if re.search(r"\bdeclaration\b",title,re.I) else "Doctrinal response" if re.search(r"responsum|response|reply|answers",title,re.I) else "Church document"
  rows.append(record(title,author,u,url,kind,year,doc_authority="Official Church source"))
 return rows
# One host, serial, minimum six seconds. Curated index list, not recursive crawl.
jobs=[]
for slug in ["pius-ix","leo-xiii","pius-x","benedict-xv","pius-xi","pius-xii","john-xxiii","paul-vi","john-paul-i","john-paul-ii","benedict-xvi","francesco","leo-xiv"]:
 jobs.append((f"{ROOT}/content/{slug}/en/encyclicals.index.html",slug,"Encyclical"))
for slug in ["paul-vi","john-paul-ii","benedict-xvi","francesco","leo-xiv"]:
 for key in ["apost_exhortations","apost_constitutions","apost_letters","motu_proprio"]:
  jobs.append((f"{ROOT}/content/{slug}/en/{key}.index.html",slug,DOCS[key]))
jobs.append((ROOT+"/roman_curia/congregations/cfaith/doc_doc_index.htm","cdf","Church document"))
for y in range(2005,2014):jobs.append((f"{ROOT}/content/benedict-xvi/en/audiences/{y}.index.html","benedict-xvi","General audience"))
t=Transport(timeout=22,delay=5);allrows=[];report=[]
# Save after each source. Use existing vetted public URL list as configured.
for u,slug,kind in jobs:
 try:
  final,txt=t.fetch(u,index=True)
  found=parse_cdf(txt,final) if slug=="cdf" else parse_pope(txt,final,slug,kind)
  allrows.extend(found);report.append({"index":final,"records":len(found),"status":"ok"})
  print(slug,kind,u.rsplit("/",1)[-1],len(found),"running",len(allrows),flush=True)
  pathlib.Path('papal-raw.json').write_text(json.dumps(allrows,ensure_ascii=False,indent=2))
 except Exception as e:
  print(slug,kind,"ERROR",str(e)[:100],flush=True);report.append({"index":u,"status":"skipped","reason":str(e)})
  if "HTTP 429" in str(e) or "HTTP 403" in str(e):break
 pathlib.Path('papal-report.json').write_text(json.dumps(report,indent=2))
pathlib.Path('papal-transport.json').write_text(json.dumps(t.logs,indent=2))
