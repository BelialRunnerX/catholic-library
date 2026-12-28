import json,re,collections,hashlib,pathlib,urllib.parse,unicodedata
P=pathlib.Path('.')
def get(f):return json.load(open(f))
base=get('../../bcl-vps/public/catalog.json')
# same conservative canonical family comparator as prior batch; preserve baseline.
def norm(s):
 return ' '.join(re.findall(r'[a-z0-9]+',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()))
def urlkey(u):
 p=urllib.parse.urlsplit(u);return p.netloc.lower().removeprefix('www.')+p.path.rstrip('/').lower()
def author(a):
 l=a.lower()
 for pat,val in [('aquinas','aquinas'),('augustin','augustine'),('chrysostom','chrysostom'),('athanasius','athanasius'),('irenaeus','irenaeus'),('tertullian','tertullian'),('bonaventure','bonaventure'),('newman','newman'),('kempis','kempis'),('liguori','liguori'),('francis, de sales','sales'),('francis de sales','sales'),('anselm','anselm'),('jerome','jerome')]:
  if pat in l and not ('rogers' in l and pat=='newman'):return val
 l=norm(re.split(r',?\s+\d{3,4}|\s*\(\d{3,4}',a)[0]);return ' '.join(re.sub(r'\b(st|saint|pope|bishop|cardinal|blessed|rev|father|author|editor)\b',' ',l).split())
def title(t):
 s=norm(re.split(r'\s+[:;]\s+|\s+[—–]\s+|\s+or,\s+',t)[0])
 s=re.sub(r'\b(?:vol(?:ume)?|tome|band|part|v)\s*\d+.*$','',s)
 s=re.sub(r'^(the|a|an|le|la|les|el|il)\s+','',s).strip()
 for p,v in [(r'^(confessiones|confessions)(?:\b|$)','confessions'),(r'^(de civitate dei|city of god)(?:\b|$)','city of god'),(r'^(summa theologica|summa theologiae|summa theologicae)(?:\b|$)','summa theologiae'),(r'^summa contra gentiles','summa contra gentiles'),(r'^(imitation of christ|imitation de jesus christ|imitatio christi|following of christ|de imitatione christi)','imitation of christ'),(r'^(catena aurea|chaine d or|explication suivie des quatres evangiles)','catena aurea'),(r'^(opera omnia|complete works|collected works|all the works)','collected works')]:
  if re.search(p,s):return v
 return s
def key(r):return author(r['author']),title(r['title'])
keys={key(r) for r in base};urls={urlkey(r['url']) for r in base};ids={r['id'] for r in base};out=[];rejected=collections.Counter()
def add(r):
 u=urlkey(r['url']); k=key(r)
 if u in urls or k in keys or r['id'] in ids:rejected['duplicate']+=1;return False
 if not r['title'] or not r['author'] or len(k[1])<3 or not r['topics'] or not r['url'].startswith('https://'):return False
 keys.add(k);urls.add(u);ids.add(r['id']);out.append(r);return True
def tags(t,default):
 rules=[(r'patrist|church father|early church|apostolic|nicene|chrysostom|augustine|athanasius',['Patristics']),(r'council|nicaea|chalcedon|vatican i',['Councils']),(r'pope|papacy|papal|primacy|peter|successor',['Papacy']),(r'mary|virgin|marian|theotokos',['Mary']),(r'sacrament|eucharist|communion|mass|baptis|confirmation|confession|penance',['Sacraments']),(r'priest|diacon|deacon|bishop',['Priesthood']),(r'prayer|fasting|spiritual|retreat|devotion|lenten|holiness',['Spirituality']),(r'liturg|missal|divine office|worship|mass',['Liturgy']),(r'scripture|bible|gospel|epistle|psalm|genesis|testament|solomon|biblical',['Scripture']),(r'grace|salvation|predestin|redeem|eschatolog|purgatory',['Salvation']),(r'philosoph|scholastic|aquinas|nature|reason|wisdom|transcendental|nominalism',['Faith and reason']),(r'virtue|moral|ethic|dignity|abortion|contraception|marriage',['Morality']),(r'catholic social|social teaching|political|rights',['Social teaching']),(r'christology|incarnation|christ is one|christological',['Christology']),(r'saint|holy women|monastic',['Saints'])]
 o=[default]
 for p,a in rules:
  if re.search(p,t,re.I):o+=a
 return list(dict.fromkeys(o))[:5]
def rec(title,author,url,source,index,cat,kind,authority,topics,summary,era='Contemporary',year=None,lang='English',access='Free online (publisher index)',ver='Live publisher index confirmed; destination not checked',edition='Publisher online edition'):
 return {'id':'ext-'+hashlib.sha256(urlkey(url).encode()).hexdigest()[:16],'title':title,'author':author,'url':url,'source':source,'source_index':index,'category':cat,'kind':kind,'authority':authority,'topics':topics,'summary':summary,'era':era,'year':year,'language':lang,'access':access,'featured':False,'metadata_verification':ver,'edition':edition,'review_required':False,'tagging_method':'Publisher index title, subject or work type'}
# User-supplied Church Fathers topical link collection.
a=get('churchfathers-probe.json')
for x in a['links']:
 u=urllib.parse.urljoin(a['url'],x['url']);t=x['title']
 if not x['url'].startswith('/') or x['url']=='/' or len(t)<5:continue
 add(rec(t,'Church Fathers (editorial collection)',u,'Church Fathers',a['url'],'Fathers','Topical reference','Catholic apologetics / selected quotations',tags(t,'Patristics'),'Topical Catholic apologetics reference with selected patristic quotations. Consult the original historical works for their full textual context.'))
# ICC public search index page metadata; lectures are free but account may be required; no signup.
# Choose one canonical slug across course/event/talk duplicates.
icc={}
for x in get('icc-search-records.json'):
 p=urllib.parse.urlsplit(x['url']).path.strip('/').split('/')
 if len(p)!=2 or p[1] in ['browse'] or p[0]=='share':continue
 if x['title'] in ['Browse','Courses','Live Events']:continue
 if x['title'].endswith(':'):x['title']=x['title'].rstrip(':')
 slug=p[1]
 if slug not in icc or p[0]=='courses':icc[slug]=x
for x in icc.values():
 t=x['title'];u=x['url'];topic=tags(t,'Education')
 cat='Fathers' if 'Patristics' in topic else 'Councils' if 'Councils' in topic else 'Spirituality' if 'Spirituality' in topic or 'Liturgy' in topic else 'Scripture' if 'Scripture' in topic else 'Doctors & theology'
 add(rec(t,'Institute of Catholic Culture',u,'Institute of Catholic Culture',x['source_index'],cat,'Course' if '/courses/' in u else 'Lecture / series','Catholic adult education',topic,'Catholic adult formation resource listed by the Institute of Catholic Culture. Course and recording access may require a free membership.',access='Free education; account may be required',ver=x['metadata_verification']))
# Official International Theological Commission study documents, not magisterial decrees.
a=get('itc-index.json')
for x in a['links']:
 if x['title'].strip()!='English' or not re.search(r'/documents/|/cti_documents/', x['url']):continue
 # both cti and cfaith document routes; parser may see original path containing cti_documents
 prev=re.sub(r'\s+',' ',x['previous']).strip()
 t=prev.rsplit(']',1)[-1].strip()
 m=re.search(r'(.+)\s+\((19\d{2}|20\d{2})\)\s*\[.*$',t)
 if not m:continue
 t=m[1].strip();year=int(m[2])
 if 'Caring for our Common Home' in t:t=t[t.index('Caring for our Common Home'):]
 if len(t)<10 or re.search(r'objectives and methods|�',t,re.I):continue
 add(rec(t,'International Theological Commission',x['url'].replace('http://','https://',1),'Vatican',a['index'],'Doctors & theology','Theological study','Official theological commission study (not itself magisterial teaching)',tags(t,'Theology'),'Study of the International Theological Commission, hosted by the Holy See. See approval and publication context in the document itself.',year=year))
# Historical Biblical Commission original rulings, not assumed current discipline.
a=get('pcb-index.json')
for x in a['links']:
 if x['title'].strip() not in ['English','Latin'] or '/documents/' not in x['url']:continue
 prev=re.sub(r'\s+',' ',x['previous']).strip()
 # recover English explanatory title before bibliographic citation and language list
 m=re.search(r'([^\[\]]{8,185})\s*\(([^()]*(?:19|20)\d{2})\)\s*\[.*?\]\s*\[[^\]]*$',prev)
 if not m:continue
 t=m[1].strip().split(', ')[-1];y=re.search(r'(19\d{2}|20\d{2})',m[2]);year=int(y[1]) if y else None
 if len(t)<8 or re.search(r'�|candidates|exam|academic titles|book |official body|courses|testing|conferences',t,re.I):continue
 u=x['url'].replace('http://','https://',1)
 add(rec(t,'Pontifical Biblical Commission',u,'Vatican',a['index'],'Scripture','Commission document','Official Biblical Commission source / historical context',['Scripture'],'Official historical commission document. Consult its date, authority, and subsequent magisterial sources before citing it as a current requirement.',year=year,era='Modern' if year and year<1960 else 'Contemporary',lang=x['title'].strip()))
# Explicit named Latin/English documents where the index supplies an English descriptive title.
a=get('pcb-index.json'); mapping=[
('20080511_bibbia-e-morale_en','The Bible and Morality: Biblical Roots of Christian Conduct',2008,'English'),
('20020212_popolo-ebraico_en','The Jewish People and Their Sacred Scriptures in the Christian Bible',2001,'English'),
('20090608_bibbia-cristologia_lt','Sacred Scripture and Christology',1984,'Latin'),
('19640421_verita-vangeli_lt','The Historicity of the Gospels',1964,'Latin'),
('19330701_falsa-interpr-testi_lt','On the False Interpretation of Two Biblical Texts',1933,'Latin'),
('19211117_vulgata_lt','The Addition of Variants in Editions of the Vulgate',1921,'Latin'),
('19150618_parusia-paolo_lt','The Parousia in the Letters of Saint Paul',1915,'Latin'),
('19140624_epistola-ebrei_lt','On the Letter to the Hebrews',1914,'Latin'),
('19130612_lettere-pastorali_lt','Questions Regarding the Pastoral Letters of the Apostle Paul',1913,'Latin'),
('19130612_atti-apostoli_lt','Questions Regarding the Acts of the Apostles',1913,'Latin'),
('19120626_questione-sinottica_lt','Concerning the Synoptic Question',1912,'Latin'),
('19120626_vangelo-marco_lt','On the Gospels According to Mark and Luke',1912,'Latin'),
('19110619_vangelo-matteo_lt','On the Gospel According to Matthew',1911,'Latin'),
('19100501_psalmorum_lt','Regarding the Authorship and Times of Composition of the Psalms',1910,'Latin'),
('19090630_genesi_lt','Historical Nature of the First Three Chapters of Genesis',1909,'Latin'),
('19080628_libri-isaiae_lt','On the Nature and Authorship of the Book of Isaiah',1908,'Latin'),
('19070529_quarto-evangelio_lt','On the Authorship and Historical Truth of the Fourth Gospel',1907,'Latin'),
('19060627_pentateuchi_lt','On the Authenticity of the Mosaic Authorship of the Pentateuch',1906,'Latin'),
('19050623_narrationibus_lt','Concerning Only Apparently Historical Narratives',1905,'Latin'),
('19050213_cit-implicitas_lt','On Implied Citations Contained in Sacred Scripture',1905,'Latin')]
for needle,t,year,lang in mapping:
 x=next((z for z in a['links'] if needle in z['url']),None)
 if not x:continue
 add(rec(t,'Pontifical Biblical Commission',x['url'].replace('http://','https://',1),'Vatican',a['index'],'Scripture','Commission document','Official Biblical Commission source / historical context',['Scripture'],'Official historical commission document. Consult its date, authority, and subsequent magisterial sources before citing it as a current requirement.',year=year,era='Modern' if year<1960 else 'Contemporary',lang=lang))
# Named standalone patristic texts actually indexed in Tertullian Project.
a=get('tert2-index.json');by_name={x['url'].rsplit('/',1)[-1].lower():x for x in a['links']}
pairs=[
('eusebius_encomium.htm','Eusebius of Caesarea','Encomium on the Martyrs'),
('basil_litterature01.htm','St. Basil the Great','Address to Young Men on the Right Use of Greek Literature'),
('basil_sermon_13_baptism_02_trans.htm','St. Basil the Great','Sermon 13: On Holy Baptism'),
('gregory_macrina_1_life.htm','St. Gregory of Nyssa','Life of St. Macrina'),
('macarius_apocriticus.htm','Macarius Magnes','Apocriticus'),
('passion_of_st_saturninus_02_text.htm','Anonymous','Passion of St. Saturninus'),
('epiphanius_weights_03_text.htm','St. Epiphanius of Salamis','Weights and Measures'),
('possidius_life_of_augustine_02_text.htm','St. Possidius','Life of St. Augustine'),
('marutha_nicaea_02_text.htm','Marutha of Maiperqat','On the Council of Nicaea'),
('cyril_christ_is_one_01_text.htm','St. Cyril of Alexandria','That Christ is One'),
('cyril_scholia_incarnation_01_text.htm','St. Cyril of Alexandria','Scholia on the Incarnation of the Only-Begotten'),
('palladius_lausiac_02_text.htm','Palladius of Galatia','The Lausiac History'),
('palladius_dialogus_02_text.htm','Palladius of Galatia','Dialogue on the Life of St. John Chrysostom'),
('rabbula_some_early_rules.htm','Rabbula of Edessa','Admonitions to the Monks'),
('severinus_02_text.htm','Eugippius','Life of St. Severinus'),
('joshua_the_stylite_02_trans.htm','Joshua the Stylite','Chronicle Composed in Syriac'),
('gildas_02_ruin_of_britain.htm','St. Gildas','The Ruin of Britain'),
('gildas_06_penitential.htm','St. Gildas','Penitential'),
('gildas_08_lorica.htm','St. Gildas','Lorica'),
('leontius_byzantinus_adversus_fraudes_apollinistarum_02_text.htm','Leontius of Byzantium','Against the Frauds of the Apollinarists'),
('chronicle_of_edessa.htm','Anonymous','Chronicle of Edessa'),
('gregory_whitby_life.htm','Anonymous (Whitby)','Whitby Life of St. Gregory'),
('simeon_stylites_letters_01_trans.htm','St. Simeon Stylites','Letters'),
('antiochus_strategos_capture.htm','Antiochus Strategos','The Capture of Jerusalem by the Persians in 614'),
('theodore_syncellus_01_homily.htm','Theodore Syncellus','Homily on the Siege of Constantinople in 626'),
('isidore_chronicon_01_trans.htm','St. Isidore of Seville','Chronicon'),
('nikiu2_chronicle.htm','John of Nikiu','Chronicle'),
('timothy_i_apology_01_text.htm','Timothy I of the Church of the East','Apology for Christianity to the Caliph Al-Mahdi'),
('addai_2_text.htm','Anonymous','The Doctrine of Addai'),
('pionius_life_of_polycarp_01_text.htm','Pseudo-Pionius','Life of Polycarp (traditional attribution)'),
('nestorius_two_letters_01.htm','Nestorius','Two Letters to Pope Celestine'),
('theodore_of_mopsuestia_nicene_02_text.htm','Theodore of Mopsuestia','Commentary on the Nicene Creed'),
('theodore_of_mopsuestia_lordsprayer_02_text.htm','Theodore of Mopsuestia','Commentary on the Lord’s Prayer, Baptism and the Eucharist'),
('philostorgius.htm','Philostorgius (epitomized by Photius)','Epitome of the Ecclesiastical History'),
('eunomius_apology01.htm','Eunomius of Cyzicus','The First Apology')]
for f,auth,t in pairs:
 x=by_name.get(f.lower())
 if not x:continue
 controversial=re.search(r'Nestorius|Theodore of Mopsuestia|Philostorgius|Eunomius|Church of the East|Pseudo-',auth,re.I)
 add(rec(t,auth,x['url'],'Tertullian Project',a['index'],'Fathers','Historical text','Historical witness / disputed or non-Catholic theological source' if controversial else 'Historical primary text',tags(t,'Patristics'),'English historical source from the Tertullian Project’s additional texts index. '+('Historically relevant, not authoritative Catholic doctrine.' if controversial else 'See the linked edition’s translator and introduction.'),era='Patristic'))
# Reserve archival institutional scans: strong relevant source metadata, exclude risky or generic titles.
bad=re.compile(r'chiniquy|achilli|taxil|fresenborg|corvin|sparrow.simpson|faber, george stanley|nolan, laurence|reilly, joseph|daunou|mccabe, joseph|noel, baptist|bower, archibald|connellan|watson, thomas|grafton, charles|gilbart|rosarius|pitrat|arthur, william|let[ií], gregorio|henning, friedrich|sinclair, john|mayow|stone, george|miller, john c|feuerbach|tyrrell, george|pfeiderer|daill[eé], jean|conybeare, william|gibbon, edward|bo.hringer, georg friedrich',re.I)
badtitle=re.compile(r'anti(these|thesis).*pap|power of the popes|abuse of their spiritual authority|church of rome exposed|errors of rome|romish|popish|popery|roman catholic opposition|history of the movement to make|priest, the woman|reasons for leaving|dealings with the inquisition|inevitable crimes|plain statement of the doctrines objected|pagan origin|por[nm]ograph|alvira|sketches from eastern history|turris babel|an appendix containing|^lecture[s]? and essays$|^vetera et nova|^new things & old|^a practical arrangement of ecclesiastical law|^an irish precursor|^journal in france|^the maid of orleans|^au pays des pardons|demoniality|d[eé]monialit[eé]|casper hauser|kaspar hauser|through scylla and charybdis|^primitive christianity|^the works of cardinal newman|^the works of st|^the works of saint|^select treatises of st. athanasius|^st. augustine.s treatise on the city of god|patrologiae cursus completus|^seventeen short treatises|^\s*(works|collected works|opera omnia|complete works|letters|sermons)\s*$',re.I)
def archive_rank(r):
 t=r['title'];s='; '.join(r.get('bibliographic_subjects',[]))
 return (25 if r['category']=='Fathers' else 20 if r['category']=='Doctors & theology' else 18 if r['category']=='Spirituality' else 15 if r['category']=='Councils' else 0)+(8 if r['authority']=='Historical primary text' else 0)+(4 if r['language']=='English' else 0)+(2 if 'Latin' in r['language'] else 0)+(5 if re.search(r'catholic church|fathers of the church|scholastic|patrology|theology, doctrinal|devotional',s,re.I) else 0)
for r in sorted(get('ia-eligible.json'), key=archive_rank, reverse=True):
 if len(out)>=350:break
 s='; '.join(r.get('bibliographic_subjects',[]))
 if bad.search(r['author']) or badtitle.search(r['title']):continue
 if r['category']=='Canon law' and sum(x['category']=='Canon law' for x in out)>=35:continue
 if re.search(r'taxe de la chancellerie|banque du pape|the pope and the council|a review of|indian good book|defence of constantine|medico.legal|archiv f.r katholisches|^dictionnaire de droit canonique',r['title'],re.I):continue
 if re.search(r'\b(fiction|novel|juvenile literature|business|banking|economics|criminals|anti.catholic|popery|romish)\b',s,re.I):continue
 if not re.search(r'catholic church|catholicism|christian literature, early|fathers of the church|patrology|scholastic|theology, doctrinal|devotional|prayer|spiritual|councils|ecclesiastical law|canon law',s,re.I):continue
 if r['category'] not in ['Fathers','Doctors & theology','Spirituality','Councils','Canon law']:continue
 if re.search(r'\b(protestant episcopal|church of england|anglican church|presbyterian church|methodist church|baptist church|lutheran church)\b',r['author'],re.I):continue
 if r['authority']=='Historical primary text' and re.search(r'pope|catholic church|gregory|justin|basil|cyril|ambrose|jerome',r['author'],re.I):r['authority']='Historical text / edition'
 r['summary']+=' Catalogue metadata, not a doctrinal endorsement.'
 add(r)
print('new',len(out),'source',collections.Counter(r['source'] for r in out),'duplicates',rejected)
assert len({urlkey(r['url']) for r in out})==len(out)
assert len({r['id'] for r in out+base})==len(base)+len(out)
assert not {urlkey(r['url']) for r in out}&{urlkey(r['url']) for r in base}
assert all(r['metadata_verification'] and r['source_index'] and r['topics'] and r['url'].startswith('https://') for r in out)
pathlib.Path('next-delta.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
pathlib.Path('next-report.json').write_text(json.dumps({'base':len(base),'added':len(out),'sources':dict(collections.Counter(r['source'] for r in out)),'kind':dict(collections.Counter(r['kind'] for r in out)),'categories':dict(collections.Counter(r['category'] for r in out)),'verification':dict(collections.Counter(r['metadata_verification'] for r in out)),'duplicate_rejections':dict(rejected)},indent=2))
