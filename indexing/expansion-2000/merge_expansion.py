import json,re,unicodedata,collections,pathlib,urllib.parse,hashlib,datetime
D=pathlib.Path('.')
base=json.load(open('../../bcl-vps/public/catalog.json'))
def get(f):return json.load(open(f))
def norm(s):
 s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()
 return ' '.join(re.findall(r'[a-z0-9]+',s))
def urlkey(u):
 p=urllib.parse.urlsplit(u);return p.netloc.lower().removeprefix('www.')+p.path.rstrip('/').lower()
aliases={'aquinas':'aquinas','augustin':'augustine','chrysostom':'chrysostom','athanasius':'athanasius','irenaeus':'irenaeus','tertullian':'tertullian','bonaventure':'bonaventure','newman':'newman','kempis':'kempis','liguori':'liguori','francis de sales':'sales','francis of sales':'sales','francis, de sales':'sales','gregory the great':'gregory great','gregory i, pope':'gregory great','catherine of siena':'catherine siena','catherine, of siena':'catherine siena','teresa of avila':'teresa avila','teresa, of avila':'teresa avila','john of the cross':'john cross','john, of the cross':'john cross','bernard of clairvaux':'bernard clairvaux','bernard, of clairvaux':'bernard clairvaux','anselm':'anselm','jerome':'jerome'}
def author(a):
 l=a.lower()
 # Newman is not every author with his name
 for pat,val in aliases.items():
  if pat in l and not (pat=='newman' and 'rogers' in l):return val
 l=norm(re.split(r',?\s+\d{3,4}|\s*\(\d{3,4}',a)[0])
 l=re.sub(r'\b(st|saint|pope|bishop|cardinal|blessed|rev|father|author|editor)\b',' ',l)
 return ' '.join(l.split())
def title(t):
 t=re.split(r'\s+[:;]\s+|\s+[—–]\s+|\s+or,\s+',t)[0]
 s=norm(t)
 s=re.sub(r'\b(?:vol(?:ume)?|tome|band|part|v)\s*\d+.*$','',s)
 s=re.sub(r'^(the|a|an|le|la|les|el|il)\s+','',s).strip()
 canon=[(r'^(confessiones|confessions)(?:\b|$)','confessions'),(r'^(de civitate dei|city of god)(?:\b|$)','city of god'),(r'^(summa theologica|summa theologiae|summa theologicae)(?:\b|$)','summa theologiae'),(r'^summa contra gentiles','summa contra gentiles'),(r'^(imitation of christ|imitation de jesus christ|imitatio christi|following of christ|de imitatione christi)','imitation of christ'),(r'^(catena aurea|chaine d or|explication suivie des quatres evangiles)','catena aurea'),(r'^(opera omnia|complete works|collected works|all the works)','collected works')]
 for p,v in canon:
  if re.search(p,s):return v
 s=re.sub(r'^(?:st |saint )?augustine s treatise on (?:the )?city of god.*$', 'city of god', s)
 return s
keys=set();urls=set();ids=set()
def k(r):return (author(r['author']),title(r['title']))
for r in base: keys.add(k(r));urls.add(urlkey(r['url']));ids.add(r['id'])
out=[]; rejects=collections.Counter()
def add(r):
 ky=k(r);u=urlkey(r['url'])
 if ky in keys or u in urls or r['id'] in ids:rejects['duplicate']+=1;return False
 if not r.get('title') or not r.get('author') or len(ky[1])<3:return False
 keys.add(ky);urls.add(u);ids.add(r['id']);out.append(r);return True
bad=re.compile(r'\b(chiniquy|achilli|taxil|fresenborg|corvin|sparrow.simpson|faber, george stanley|nolan, laurence|reilly, joseph|daunou|mccabe, joseph|noel, baptist|bower, archibald|connellan|watson, thomas|grafton, charles|gilbart|rosarius|pitrat|arthur, william|let[ií], gregorio|henning, friedrich|sinclair, john|mayow|stone, george|miller, john c|feuerbach|tyrrell, george|pfeiderer|pfeifferer|daill[eé], jean|con ybeare|conybeare, william|gibbon, edward|bo.hringer, georg friedrich)\b',re.I)
badtitle=re.compile(r'anti(these|thesis).*pap|power of the popes|abuse of their spiritual authority|church of rome exposed|errors of rome|romish|popish|popery|roman catholic opposition|history of the movement to make|priest, the woman|reasons for leaving|dealings with the inquisition|inevitable crimes|plain statement of the doctrines objected|pagan origin|por[nm]ograph|alvira|sketches from eastern history|turris babel|an appendix containing|^lecture[s]? and essays$|^vetera et nova|^new things & old|^a practical arrangement of ecclesiastical law|^an irish precursor|^journal in france|^the maid of orleans|^au pays des pardons|demoniality|d[eé]monialit[eé]|^epistola ad coroticum|^s. patricii confessio|casper hauser|kaspar hauser|through scylla and charybdis|^primitive christianity|^the works of cardinal newman|^the works of st|^the works of saint|^select treatises of st. athanasius|^st. augustine.s treatise on the city of god|patrologiae cursus completus|^seventeen short treatises',re.I)
for r in get('papal-raw.json'):
 kind=r['kind'];t=r['title'];lang=r['language']
 if '�' in t:continue
 if r['url'].startswith('http://www.vatican.va/'):r['url']=r['url'].replace('http://','https://',1)
 if kind not in ['Encyclical','Apostolic exhortation','General audience','Declaration','Doctrinal response','Doctrinal note','Instruction','Church document','Apostolic letter','Apostolic constitution','Motu proprio']:continue
 if kind not in ['Encyclical','Apostolic exhortation'] and lang!='English':continue
 if kind in ['Apostolic constitution','Motu proprio','Apostolic letter'] and re.search(r'erection|erect|dioces|appoint|nomination|administration|statute|financial|office of|curia|chirograph|tribunal|secretariat|commission|restructur|canonization|beatification|jubilee|archdioc|eparchy|personal prelature|personnel|salary|budget',t,re.I):continue
 if kind=='General audience' and (len(t)<10 or re.search(r'world youth day|apostolic journey|pilgrimage to|^audience|^\d|visit to',t,re.I)):continue
 if re.search(r'^[\d\s.\-]+$',t) or len(t)<5:continue
 if kind=='Church document' and re.search(r'index|audience|appointment|list of|contents|press release|annual report',t,re.I):continue
 # Authority label does not imply each document has defined dogmatic status.
 if kind=='General audience':r['authority']='Papal catechesis / address'
 if kind in ['Apostolic constitution','Motu proprio']:r['authority']='Official Church document'
 if r.get('year') is None:
  for d in re.findall(r'(?<!\d)(?:19|20)\d{6}(?!\d)|(?<!\d)\d{4}(?:19|20)\d{2}(?!\d)',r['url']):
   for fmt in ('%Y%m%d','%d%m%Y'):
    try:
     y=datetime.datetime.strptime(d,fmt).year
     if 1800<y<2028:r['year']=y
    except ValueError:pass
 add(r)
for r in get('newman-raw.json'):add(r)
for r in get('gutenberg-eligible.json'):
 if bad.search(r['author']) or badtitle.search(r['title']):continue
 # safer classification; general historical texts are not magisterial
 if r['authority']!='Historical primary text':r['authority']='Reference / scholarship'
 add(r)
# Source-index confirmed specific patristic and Thomistic works (exact index hrefs).
def specific(file, pairs, source, era, category, topic):
 raw=get(file); m={urllib.parse.urlsplit(x['url']).path.rsplit('/',1)[-1].lower():x for x in raw['links']}
 for name,auth,t in pairs:
  if name.lower() not in m:continue
  x=m[name.lower()]
  u=x['url'];r={'id':'ext-'+hashlib.sha256(urlkey(u).encode()).hexdigest()[:16],'title':t,'author':auth,'category':category,'kind':'Treatise','source':source,'era':era,'authority':'Historical primary text','url':u,'topics':topic,'summary':f'Historical primary work indexed in {source}; consult the linked edition for translator and textual notes.','year':None,'featured':False,'access':'Free online (publisher index)','language':'English','source_index':raw['index'],'edition':'English online edition; translator and print source on linked text','metadata_verification':'Live source index confirmed; destination not checked','review_required':False,'tagging_method':'Work title and author'}
  add(r)
auth='St. Thomas Aquinas'
specific('aquinas2-index.json',[(a,auth,b) for a,b in [('Sentences.htm','Commentary on the Sentences'),('SubstSepar.htm','On Separate Substances'),('Principium.htm','Commendation and Division of Sacred Scripture'),('ContraRetrahentes.htm','Against Those Who Deter Religious Vocation'),('PerfectVitaeSpir.htm','On the Perfection of Spiritual Life'),('ContraImpugnantes.htm','Against Those Attacking the Religious Life'),('ToBernardAbbot.htm','Letter to Bernard, Abbot'),('ToDuchessFlanders.htm','Letter to the Duchess of Brabant'),('Emptio.htm','On Buying and Selling on Credit'),('MixtioElementorum.htm','On the Mixture of Elements'),('DeMotuCordis.htm','On the Movement of the Heart'),('OperatOccult.htm','On the Occult Operations of Nature'),('Sortibus.htm','On Casting Lots'),('DeRegno.htm','On Kingship'),('PeriHermeneias.htm','Commentary on Aristotle’s On Interpretation'),('PostAnalytica.htm','Commentary on Posterior Analytics'),('Physics.htm','Commentary on Aristotle’s Physics'),('DeCoelo.htm','Commentary on Aristotle’s On the Heavens'),('GenCorrup.htm','Commentary on Generation and Corruption'),('Meteora.htm','Commentary on Aristotle’s Meteorology'),('DeAnima.htm','Commentary on Aristotle’s On the Soul'),('SensuSensato.htm','Commentary on Sense and Sensibilia'),('MemoriaReminiscentia.htm','Commentary on Memory and Recollection'),('Ethics.htm','Commentary on the Nicomachean Ethics'),('Metaphysics.htm','Commentary on Aristotle’s Metaphysics'),('BoethiusDeTr.htm','Commentary on Boethius’s On the Trinity')]],'Aquinas English Archive','Medieval','Doctors & theology',['Scholasticism'])
specific('tert2-index.json',[
 ('irenaeus_02_proof.htm','St. Irenaeus','Proof of the Apostolic Preaching'),('hermias_1_satire.htm','Hermias','Derision of Gentile Philosophers'),('origen_on_prayer_02_text.htm','Origen','On Prayer'),('origen_philocalia_02_text.htm','Origen','Philocalia'),('dionysius_alexandria_letters.htm','St. Dionysius of Alexandria','Letters to Popes Stephen and Xystus'),('eusebius_against_hierocles.htm','Eusebius of Caesarea','Against Hierocles'),('eusebius_on_easter.htm','Eusebius of Caesarea','On Easter'),('eusebius_martyrs.htm','Eusebius of Caesarea','Martyrs of Palestine'),('eusebius_letter_to_carpianus.htm','Eusebius of Caesarea','Letter to Carpianus'),('eusebius_onomasticon_02_trans.htm','Eusebius of Caesarea','Onomasticon')],'Tertullian Project','Patristic','Fathers',['Patristics'])
print('curated',len(out),collections.Counter(x['source'] for x in out))
rank_cat={'Fathers':20,'Doctors & theology':15,'Spirituality':12,'Councils':10,'Canon law':3,'Research & archives':2}
def rank(r):
 title=r['title'];a=r['author'];s='; '.join(r.get('bibliographic_subjects',[]))
 return ((30 if r['authority']=='Historical primary text' else 0)+rank_cat.get(r['category'],0)+(8 if r['language']=='English' else 0)+(5 if 'Latin' in r['language'] else 0)+(7 if re.search(r'catholic church|catholicism|christian literature, early|fathers of the church|patrology|scholastic|theology, doctrinal',s,re.I) else 0)+(4 if re.search(r'catechis|sacrament|spiritual|sacred|doctrin|theolog|patrolog|patrist|church fathers|concil|canon|missal|breviary|homil|sermon|oraci|meditat',title,re.I) else 0))
for r in sorted(get('ia-eligible.json'),key=rank,reverse=True):
 if len(out)>=2000:break
 if bad.search(r['author']) or badtitle.search(r['title']):continue
 if re.search(r'^\s*(works|collected works|opera omnia|complete works|letters|sermons)\s*$',r['title'],re.I):continue
 if re.search(r'\b(protestant episcopal|church of england|anglican church|presbyterian church|methodist church|baptist church|lutheran church)\b',r['author'],re.I):continue
 if re.search(r'\b(fiction|novel|juvenile literature|biography of a criminal|criminals|law reports|economics|business|banking)\b', '; '.join(r.get('bibliographic_subjects',[])),re.I):continue
 if re.search(r'anti.catholic|catholic.*fiction|popery|romish|anti.papal', '; '.join(r.get('bibliographic_subjects',[])),re.I):continue
 # label library scholarship distinctly. Avoid broad co-subjects unsupported by a word boundary.
 r['summary']+= ' Catalog metadata, not a doctrinal endorsement.'
 if r['authority']=='Historical primary text' and re.search(r'pope|catholic church|gregory|justin|basil|cyril|ambrose|jerome',r['author'],re.I):
  # No presumed magisterial status from a personal name.
  r['authority']='Historical text / edition'
 if re.search(r'canon law',r['category'],re.I):r['authority']='Historical legal text / commentary'
 add(r)
assert len(out)==2000, len(out)
assert len({r['id'] for r in base+out})==len(base)+len(out)
assert len({urlkey(r['url']) for r in out})==len(out)
print([(r['title'],r['url'],r.get('source_index'),r.get('topics')) for r in out if not (r.get('metadata_verification') and r.get('source_index') and r.get('topics') and r['url'].startswith('https://'))][:15])
assert all(r.get('metadata_verification') and r.get('source_index') and r.get('topics') and r['url'].startswith('https://') for r in out)
# Keep source rows unchanged.
pathlib.Path('extra-catalog-2000.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
pathlib.Path('merged-catalog-2886.json').write_text(json.dumps(base+out,ensure_ascii=False,indent=2))
report={'base':len(base),'added':len(out),'total':len(base)+len(out),'sources':dict(collections.Counter(x['source'] for x in out)),'categories':dict(collections.Counter(x['category'] for x in out)),'kind':dict(collections.Counter(x['kind'] for x in out)),'authority':dict(collections.Counter(x['authority'] for x in out)),'language':dict(collections.Counter(x['language'] for x in out)),'rejects':dict(rejects),'base_unchanged':get('merged-catalog-2886.json')[:len(base)]==base}
pathlib.Path('expansion-report.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
