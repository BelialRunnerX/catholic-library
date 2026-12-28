import json,pathlib,re,unicodedata,hashlib,collections
from transport import canon
BASE=pathlib.Path('../../bcl-vps/public/catalog.json')
base=json.load(open(BASE))
raw=json.load(open('ia-metadata.json'))
def arr(v):
 if v is None:return []
 return list(v) if isinstance(v,(tuple,list)) else [str(v)]
def norm(s):
 s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()
 return re.sub(r'[^a-z0-9 ]',' ',s)
def words(s):return " ".join(norm(s).split())
def titlecore(s):
 s=norm(s)
 # Keep substantive subtitles when unique, but group scans/volumes and half-title changes.
 s=re.split(r'\b(?:volume|vol|tome|tomus|part|book|v)\s+[ivxlcdm0-9]+\b',s)[0]
 s=re.sub(r'^(the|a|an|la|le|les|der|die|das|il|lo|i)\s+','',s)
 return " ".join(s.split())
def authorcore(s):
 v=words(s)
 if re.search(r'\baugustin(us|e|)\b|augustinus|augustine',v):return 'augustine'
 if re.search(r'\bthomas\b.*\baquinas\b|aquinas.*thomas',v):return 'aquinas'
 if 'newman' in v and ('john' in v or 'henry' in v):return 'newman'
 if 'kempis' in v:return 'kempis'
 if 'chrysostom' in v:return 'chrysostom'
 if 'de sales' in v:return 'francis de sales'
 if 'clairevaux' in v or 'clairvaux' in v:return 'bernard clairvaux'
 if 'bellarmin' in v:return 'bellarmine'
 if 'catholic church' in v:return 'catholic church'
 if 'teres' in v and 'avila' in v:return 'teresa avila'
 if 'francis' in v and 'assisi' in v:return 'francis assisi'
 # use the principal author's family name, avoiding date qualifiers 
 v=re.split(r'\b(?:1[0-9]{3}|20[0-9]{2}|saint|st)\b',v)[0].strip()
 return v.split()[0] if v else ''
langmap={'eng':'English','en':'English','english':'English','lat':'Latin','la':'Latin','latin':'Latin','fre':'French','fra':'French','fr':'French','french':'French','ger':'German','deu':'German','de':'German','german':'German','ita':'Italian','it':'Italian','italian':'Italian','spa':'Spanish','es':'Spanish','spanish':'Spanish','grc':'Ancient Greek','gre':'Greek','el':'Greek','gr':'Greek','por':'Portuguese','pt':'Portuguese'}
bad_title=re.compile(r'\b(directory|directories|almanac|obituaries|register of|genealogy|census|yearbook|year-book|annual report|report of the|minutes of|proceedings of the|newsletter|newspaper|palimpsest|bibliography of theses|inaugural dissertation|exhibition catalogue|catalogue of|catalog of|promotional|magazine|periodical|the two babylons|papal worship proved|against popery|anti popery|preached against popery|romanism exposed|romanism refuted|romish superstition|papal imposture|popish|systematic theology by|protestant denominations|presbyterian church|methodist church|lutheran church|reformation in the netherlands|the rise of the dutch republic)\b',re.I)
bad_subject=re.compile(r'\b(fiction|genealogy|juvenile fiction|satire|drama|novels|serial publications|periodicals|directories|newspapers)\b',re.I)
noncath_author=re.compile(r'\b(calvin|luther, martin|melanchthon|hodge, charles|rauschenbusch|hislop|spurgeon|bunyan|schleiermacher|bavinck|wesley|arminius|mohammed|swami|swedenborg|foxe, john|baxter, richard|perkins, william|darby, john nelson|owen, john|knox, john)\b',re.I)
strong_subject=re.compile(r'Catholic Church\s*--\s*(?:Doctrines|Catechisms|Prayers|Prayer-books|Sermons|History|Liturgy|Bishops|Apologetics|Controversial literature)|Spiritual life\s*--\s*Catholic Church|Christian life\s*--\s*Catholic authors|Catholic devotional|Catholic Church\. Liturgy|Christian saints|Fathers of the church|Church fathers|Christian literature, Early|Patrology|Scholasticism|Councils and synods|Canon law|Papacy|Popes\s*--\s*Biography',re.I)
strong_title=re.compile(r'\b(catholic|catechism|sacrament|eucharist|rosary|vatican|papacy|pope|popes|papal|jesuit|carmel|franciscan|dominican|benedictine|monastic|monastery|theology|dogmatic|patrology|church fathers|council|canon law|confession|saint|liturgy|missal|breviary|marian|mary|sacred heart|divine providence|spiritual life|devotion|prayer|prayers|holy mass|imitation of christ|church history|christian faith|mystical|mysticism|theological|christian doctrine|christian life|christian worship|christian religion|sacred scripture|the catholic religion)\b',re.I)
cath_auth=re.compile(r"\b(aquinas|augustin|chrysostom|athanasius|jerome|irenaeus|ambrose|tertullian|origen|basil|cyril|gregory|ignatius|justin|polycarp|ephrem|ephraem|anselm|bellarmin|bonaventure|scotus|suarez|albertus|lallemant|louis de granada|newman|manning|faber|scheeben|gasquet|benson|caussade|pollien|liguori|sales|chateaubriand|pascal|kempis|bernard|therese|teresa|thomas a kempis|deharbe|deconcilio|de concilio|spirago|hurter|tixeront|bardenhewer|allies|moehler|m[oö]hler|d[öo]llinger|dollinger|duchesne|garrigou|sullivan|gibbons|keating|murphy|st\.|saint|pope|catholic church|catholic university|society of jesus|jesuit|order of|congregation|vatican|holy see)\b",re.I)
def choose(x):
 title=str(x.get('title') or '').strip()
 authors=arr(x.get('creator')); author=authors[0].strip() if authors else ''
 subj='; '.join(arr(x.get('subject')))
 groups=x['_query_group']
 year=x.get('year'); year=int(year) if str(year).isdigit() else None
 if not year or not (1450<=year<=1929) or len(title)<8 or len(title)>300: return None
 if bad_title.search(title) and not re.search(r'catechism|liturgy|patrology|council|canon law',title,re.I):return None
 if re.search(r'genealogy|directories|newspapers|periodicals|juvenile fiction|novels|fiction',subj,re.I):return None
 if bad_subject.search(subj) and not strong_subject.search(subj):return None
 if noncath_author.search(author) or re.search(r'chiniquy|hislop|fresenborg|achilli|taxil|corvin|coleman, john noble|faber, george stanley|watson, thomas e|nolan, laurence|reilly, joseph',author,re.I):return None
 if re.search(r'foredoomed apostasy|anathema[tiz].*papal|church of rome exposed|errors of (the church of )?rome|roman.*apostasy|vices of convents|inevitable crimes of celibacy|dealings with the inquisition|from darkness to light|reasons for leaving the church|plain statement.*doctrines objected|church of rome refuted|the priest, the woman|the incubi of rome|incubi of rome and venice|papal tyranny|hostile.*rome|unmasked.*(rome|catholic)|romish|popery|popish|papist',title,re.I):return None
 if re.search(r'ante[ -]nicene fathers|select library.*nicene|nicene and post.nicene fathers',title,re.I):return None
 if re.search(r'^(opera omnia|collected works|works|letters)$',title,re.I) and not cath_auth.search(author):return None
 if re.search(r'\b(catholic church -- fictional works|roman catholicism exposed|roman catholic church exposed|errors of (rome|catholicism)|popery|popish|romish|papist)\b',title,re.I):return None
 if not author:
  # recognized anonymous liturgical/prayer texts only
  if re.search(r'catechism|manual of prayer|breviary|missal|rituale|sacramentary|prayer[s]?',title,re.I) and strong_subject.search(subj):author="Anonymous / unattributed"
  else:return None
 if not re.fullmatch(r'[A-Za-z0-9._-]+',x.get('identifier','')):return None
 try: pages=int(x.get('imagecount') or 0)
 except:pages=0
 if pages<35:return None
 langs=[langmap.get(str(l).lower()) for l in arr(x.get('language'))];langs=[l for l in langs if l]
 if not langs:return None
 # Explicit Catholic/doctrinal subjects warrant inclusion. Broader dogmatic studies must
 # have a clear Catholic title/creator. Historical patristic studies are reference, not dogma.
 if groups=='theology' and not (strong_subject.search(subj) or strong_title.search(title) and cath_auth.search(author)):return None
 if groups=='general' and not (strong_subject.search(subj) or strong_title.search(title) and cath_auth.search(author)):return None
 if groups=='councils' and not strong_subject.search(subj):return None
 if groups in ('general','councils') and not (strong_title.search(title) or re.search(r'canon|concili|concil|kirchen|kirche|eccles|pap[aeiuo]|liturg|theolog|missal|monast|cathol|catechis|sacrament|acta |decretal|decretum|iuris|iure|santo|santa|sanct|sancti|sainte|saint|christian|christentum|christianisme|religi|pontif|pontific|pontife|brevi|christ|oraci|meditat|piedad|maria|mari[en]|geistlich|gebet|bischof|präla',title,re.I) or cath_auth.search(author) and strong_subject.search(subj)):return None
 if re.search(r'canon law',subj,re.I) and not re.search(r'canon|decret|eccles|kirchen|canonico|catholic|church|marriage|matrimon|bishop|synod|concili|constitution|pontific|cler|council|sacrament|iuris|iure|rite|litur|religious order|congreg|vatican|pap|benefic|parish',title,re.I):return None
 if groups=='catechesis' and not (strong_title.search(title) or strong_subject.search(subj) or cath_auth.search(author)):return None
 if groups=='patristics' and not (strong_subject.search(subj) or cath_auth.search(author)):return None
 # exclude anti-Catholic/other denominational subject works even if catalogued alongside a Catholic topic
 if re.search(r'\b(Lutheran Church -- Doctrines|Reformed Church -- Doctrinal|Presbyterian Church -- Doctrines|Methodist Church -- Doctrines|Mormon Church|Church of England -- Doctrines)\b',subj,re.I) and not strong_subject.search(subj):return None
 return title,author,subj,year,langs,pages
# group scans by author/title core; prefer English and a substantial scan; avoid repeated volumes of series
picked={}; reason=collections.Counter()
for x in raw:
 c=choose(x)
 if not c:reason['filtered']+=1;continue
 title,author,subj,year,langs,pages=c
 # bibliographic main-title core; punctuation subtitles often differ between scans
 main=re.split(r'\s+[:;]\s+|\s*;\s+or,?\s+',title,maxsplit=1)[0]
 core=titlecore(main); key=(authorcore(author),core)
 if not key[0] or len(core)<6:reason['weak_key']+=1;continue
 # prioritize verified relevant subjects and English; more pages only minor tie-break.
 score=(bool(strong_subject.search(subj)),bool(cath_auth.search(author)), 'English' in langs, min(pages,1000), x.get('downloads',0) or 0)
 if key in picked and score<=picked[key][0]:reason['duplicate_scan']+=1;continue
 picked[key]=(score,x,c)
print('accepted families before base dedup',len(picked),'reasons',reason)
# compare normalized base work-author and title variations including exact titles
basekeys=set()
for r in base:
 a=authorcore(r['author']); title=r['title'];main=re.split(r'\s+[:;]\s+|\s*[—–]\s*|\s*;\s+or,?\s+',title,maxsplit=1)[0]
 for k in [titlecore(title),titlecore(main)]:basekeys.add((a,k))
records=[]
for key,(score,x,c) in picked.items():
 if key in basekeys:reason['base_work_duplicate']+=1;continue
 title,author,subj,year,langs,pages=c
 # Topic labels are grounded in the catalogued subjects; explicit primary themes only.
 both=title+'; '+subj
 tests=[
 (r'church fathers|fathers of the church|early christian|christian literature, early|patrolog|patristic',["Patristics","Church history"]),
 (r'scholastic|aquinas|scholasticism',["Scholasticism","Theology"]),
 (r'canon law|decretal|decretum|canonical',["Canon law"]),
 (r'council|synod',["Councils"]),
 (r'pope|papacy|papal|pontiff',["Papacy"]),
 (r'catechism|catechesis|catechetic',["Catechesis"]),
 (r'doctrine|dogmatic|theolog',["Theology","Doctrine"]),
 (r'prayer|devotion|spiritual|mystic|contemplat',["Spirituality"]),
 (r'rosary|mary|marian',["Mary"]),
 (r'sacred heart',["Sacred Heart"]),
 (r'priest|clergy|bishop',["Priesthood"]),
 (r'monastic|monastery|religious orders|jesuit|dominican|franciscan|benedictine|carmelite',["Monasticism"]),
 (r'liturgy|missal|breviary|mass|ritual|worship|liturgical',["Liturgy"]),
 (r'eucharist|communion|sacrament',["Sacraments"]),
 (r'baptism|baptismal',["Baptism"]),
 (r'scripture|bible|gospel|psalm|biblical',["Scripture"]),
 (r'saints|saint\b|hagiograph',["Saints"]),
 (r'church history|catholic church\s*--\s*history|ecclesiastical history|history of the church',["Church history"]),
 (r'apologetic|controversial literature',["Apologetics"]),
 (r'sermon|homil',["Sermons"]),
 (r'ethics|moral|morality|virtue',["Morality"]),
 ]
 tags=[]
 for pat,b in tests:
  if re.search(pat,both,re.I):tags.extend(b)
 # no broad irrelevant tags; only directly supported labels.
 tags=list(dict.fromkeys(tags))[:7] or ["Church history" if x['_query_group'] in ('councils','general') else "Theology"]
 category="Fathers" if "Patristics" in tags else "Canon law" if "Canon law" in tags else "Councils" if "Councils" in tags else "Spirituality" if "Spirituality" in tags or "Liturgy" in tags or "Sermons" in tags else "Doctors & theology" if "Theology" in tags or "Catechesis" in tags else "History & scholarship" 
 if category=="History & scholarship":category="Research & archives"
 kind="Book"
 if re.search(r'\b(catechism|catechismu)\b',title,re.I):kind="Catechism"
 if re.search(r'\bsermons?\b',title,re.I):kind="Sermon collection"
 if re.search(r'\b(council|synod)\b',title,re.I) and re.search(r'\bacts|canons|decrees|documents\b',title,re.I):kind="Council collection"
 canonical_author=re.search(r'augustin|aquinas|chrysostom|athanasius|jerome|irenaeus|ambrose|tertullian|origen|basil|cyril|gregory|ignatius|justin|polycarp|ephrem|ephraem|anselm|bellarmin|bonaventure|scotus|suarez|newman|manning|faber, frederick|scheeben|gasquet|benson|caussade|liguori|francis, de sales|kempis|bernard, of clairvaux|teresa, of avila|john, of the cross|catherine, of siena|catholic church|vatican|pope',author,re.I)
 authority="Historical primary text" if canonical_author else "Reference / scholarship" 
 # Historical collection metadata alone cannot warrant doctrinal classification.
 if ("Patristics" in tags and re.search(r'\b(history|criticism|handbook|study|bibliography)\b',title+' '+subj,re.I)) or re.search(r'\b(history|criticism|handbook|study|bibliography|commentary)\b',title,re.I):authority="Reference / scholarship"
 if category=="Canon law":authority="Historical legal text / commentary"
 # Print date is separate from composition epoch where the named original author is recognizable.
 historic_era="Modern" if year>=1800 else "Early modern"
 if authority=="Historical primary text" and re.search(r'augustin|chrysostom|athanasius|jerome|irenaeus|ambrose|tertullian|origen|basil|cyril|gregory, of|ignatius, of antioch|justin|polycarp|ephrem|ephraem',author,re.I):historic_era="Patristic"
 if authority=="Historical primary text" and re.search(r'aquinas|anselm|bonaventure|scotus|bernard, of clairvaux|catherine, of siena|kempis',author,re.I):historic_era="Medieval"
 if not tags:continue
 identifier=x['identifier'];url="https://archive.org/details/"+identifier
 publisher=x.get('publisher') or '';publisher='; '.join(arr(publisher))[:200]
 edition=f"Institutional archive scan, print edition {year}"+(f"; {publisher}" if publisher else "")
 summary=f"Historical print resource catalogued by Internet Archive ({year}); source metadata lists {pages} scanned images. Verify the edition and doctrinal context before citation."
 if category=="Canon law":summary+=" Historical canon law may be superseded."
 if len(author)>200:author=author[:200]
 fields={"id":"ext-"+hashlib.sha256(canon(url).encode()).hexdigest()[:16],"title":title,"author":author,"category":category,"kind":kind,"source":"Internet Archive","era":historic_era,"authority":authority,"url":url,"topics":tags,"summary":summary,"year":year,"featured":False,"access":"Free public archive item (index; not independently tested)","language":" / ".join(dict.fromkeys(langs)),"source_index":x['_query'],"edition":edition,"metadata_verification":"Internet Archive public metadata index; access-restricted items excluded by query; destination not checked","review_required":False,"tagging_method":"Publisher bibliographic subjects and title","bibliographic_subjects":arr(x.get('subject'))[:12],"archive_identifier":identifier,"archive_collection":arr(x.get('collection'))[:8],"scan_image_count":pages,"rights_note":"Linked source only. Historical publication year is not an independent rights certification."}
 records.append((score,fields))
records.sort(key=lambda x:x[0],reverse=True)
out=[r for _,r in records]
print("FINAL",len(out),collections.Counter(x['category'] for x in out), 'accum reasons',reason)
pathlib.Path('ia-eligible.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
