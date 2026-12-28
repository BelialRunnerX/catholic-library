import json,re,collections,hashlib,pathlib,unicodedata
from transport import canon
base=json.load(open('../../bcl-vps/public/catalog.json')); rows=json.load(open('gutenberg-metadata-candidates.json'))
known=r'newman|de sales|liguori|bellarmin|bellarmine|bonaventure|aquinas|augustine|augustinus|chrysostom|irenaeus|athanasius|anselm|st\. ?jerome|cyril|basil|gregory|kempis|caussade|bernard|pascal|de granada|granada|faber|gasquet|benson|manning|mac caffrey|maccaffrey|allies|bardenhewer|chateaubriand|chesterton|bollandist|paulist fathers|catholic church|pope|teresa|thérèse|therese|francis|saint|st\. '
direct=r'Catholic Church\s*--\s*(?:Doctrines|Catechisms|History|Prayers|Prayer-books|Spirituality|Liturgy|Sermons|Apologetics|Controversial literature)|Spiritual life\s*--\s*Catholic Church|Christian life\s*--\s*Catholic authors|Christian saints|Fathers of the church|Church Fathers|Christian literature, Early|Scholasticism|Patrology|Papacy|Popes -- Biography|Catholic devotional'
bad=r'\b(fiction|novels|drama|poetry|satire|novel|romances|love stories|juvenile fiction|historical fiction|directory|almanac|genealogy|periodical|magazine|newspaper|the two babylons|popery|popish|romish|anti-catholic|papal imposture|church of england -- doctrines|lutheran church -- doctrines|reformed church -- doctrines|presbyterian church -- doctrines|methodist church -- doctrines|calvin|melanchthon|luther, martin|spurgeon|bavinck|bunyan|rauschenbusch|hodge, charles|swami|swedenborg)\b'
language={'en':'English','la':'Latin','fr':'French','de':'German','it':'Italian','es':'Spanish','pt':'Portuguese','el':'Greek'}
def normalize(x):return re.sub(r'[^a-z0-9]+',' ',unicodedata.normalize('NFKD',str(x)).encode('ascii','ignore').decode().lower()).strip()
def core(x):
 s=re.split(r'\s*[—–]\s*|\s*[:;]\s+|\b(?:Volume|Vol\.|Tome|Part)\s+[IVXLC\d]+\b',x,maxsplit=1,flags=re.I)[0]
 return re.sub(r'^(the|a|an|le|la|l|il|der|die|das)\s+','',normalize(s))
def akey(x):
 a=normalize(x)
 for pat,k in [(r'augustin','augustine'),(r'aquinas','aquinas'),(r'newman','newman'),(r'kempis','kempis'),(r'bellarmin','bellarmine'),(r'de sales','francis sales'),(r'bernard.*clairvaux','bernard'),(r'catholic church','catholic church')]:
  if re.search(pat,a):return k
 return a.split()[0] if a else ''
old={(akey(r['author']),core(r['title'])) for r in base}
families={};filters=collections.Counter()
for x in rows:
 t=" ".join(x['Title'].split()); subj=x['Subjects']; au=x['Authors'].split(';')[0].strip()
 langs=[language[l.strip()] for l in x['Language'].split(';') if l.strip() in language]
 if x['Type']!='Text' or not langs or not au or len(t)<6 or len(t)>240:filters['basic']+=1;continue
 if re.search(bad,subj+' '+t+' '+au,re.I):filters['nonrelevant']+=1;continue
 if not re.search(direct,subj,re.I) and not (re.search(known,au,re.I) and re.search(r'theolog|church history|spiritual|christian ethics|mystic|doctrine',subj,re.I)):filters['weak relevance']+=1;continue
 k=(akey(au),core(t));score=('English' in langs,'complete' in t.lower(),not re.search(r'volume|part|tome',t,re.I),len(t))
 if k in old:filters['base duplicate']+=1;continue
 if k in families and score<=families[k][0]:filters['edition/volume duplicate']+=1;continue
 families[k]=(score,x,t,au,subj,langs)
out=[]
for score,x,t,au,subj,langs in families.values():
 both=t+'; '+subj
 tags=[]
 for p,b in [(r'fathers of the church|church fathers|christian literature, early|patrolog',['Patristics','Church history']),(r'scholastic|aquinas',['Scholasticism','Theology']),(r'papacy|pope|papal',['Papacy']),(r'council|synod',['Councils']),(r'catechism|catechet',['Catechesis']),(r'theology|doctrine',['Theology','Doctrine']),(r'prayer|devotion|spiritual|mystic',['Spirituality']),(r'mary|marian|rosary',['Mary']),(r'canon law',['Canon law']),(r'liturgy|missal|breviary|worship|ritual',['Liturgy']),(r'saint|hagiograph',['Saints']),(r'history',['Church history']),(r'apologet|controversial literature',['Apologetics']),(r'sermon|homil',['Sermons']),(r'ethics|morality|moral',['Morality'])]:
  if re.search(p,both,re.I):tags.extend(b)
 tags=list(dict.fromkeys(tags))[:6] or ['Theology']
 category='Fathers' if 'Patristics' in tags else 'Canon law' if 'Canon law' in tags else 'Councils' if 'Councils' in tags else 'Spirituality' if 'Spirituality' in tags or 'Sermons' in tags or 'Liturgy' in tags else 'Doctors & theology' if 'Theology' in tags or 'Catechesis' in tags else 'Research & archives'
 authority='Historical primary text' if re.search(known,au,re.I) else 'Reference / scholarship'
 if re.search(r'history|criticism|a study|biography',t,re.I):authority='Reference / scholarship'
 u="https://www.gutenberg.org/ebooks/"+x['Text#']
 dates=re.findall(r'(?<!\d)(\d{3,4})(?!\d)',au);death=int(dates[-1]) if len(dates)>=2 else None
 era='Patristic' if death and death<800 else 'Medieval' if death and death<1500 else 'Early modern' if death and death<1800 else 'Modern'
 out.append({"id":"ext-"+hashlib.sha256(canon(u).encode()).hexdigest()[:16],"title":t,"author":au,"category":category,"kind":"Book","source":"Project Gutenberg","era":era,"authority":authority,"url":u,"topics":tags,"summary":"Historical ebook listed in Project Gutenberg's machine-readable bibliographic catalogue. The original print publication date is not supplied by this metadata feed.","year":None,"featured":False,"access":"Free online (publisher catalogue)","language":" / ".join(dict.fromkeys(langs)),"source_index":"https://www.gutenberg.org/cache/epub/feeds/pg_catalog.csv","edition":"Project Gutenberg ebook edition; print edition unspecified","metadata_verification":"Publisher catalog feed confirmed; destination not checked","review_required":False,"tagging_method":"Library subject metadata and title","bibliographic_subjects":subj.split(';')[:12],"ebook_release":x['Issued'],"rights_note":"Linked source only; consult individual ebook license for reuse rights."})
print('Gutenberg',len(out),collections.Counter(x['category'] for x in out),filters)
pathlib.Path('gutenberg-eligible.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
