#!/usr/bin/env python3
"""Public bibliographic-index ingester; no body text is stored or reproduced."""
from __future__ import annotations
import argparse, collections, dataclasses, datetime as dt, hashlib, html, json, pathlib, re, sys, time, urllib.error, urllib.parse, urllib.request, urllib.robotparser
from html.parser import HTMLParser

AGENT = "BenedictsCatholicLibraryIndexer"
UA = AGENT+"/1.0 (bibliographic links and metadata only)"
DEFAULT_DELAY = 3.0
SOURCES = {
    "New Advent": "https://www.newadvent.org/fathers/",
    "CCEL": "https://www.ccel.org/fathers",
    "Tertullian Project": "https://www.tertullian.org/fathers/",
    "Early Christian Writings": "https://www.earlychristianwritings.com/",
}
ROOT=pathlib.Path(__file__).resolve().parent
PORTABLE_BASE=ROOT.parents[1]/"bcl-github-pages"/"docs"/"catalog.json"
BASE=PORTABLE_BASE if PORTABLE_BASE.exists() else ROOT.parents[1]/"apostolic-scriptorium"/"worker-src"/"catalog.json"

def clean(s): return " ".join(html.unescape(s or "").replace("\u00a0"," ").split())
def host(u): return re.sub(r"^www\.", "", urllib.parse.urlsplit(u).hostname or "").lower()
def canon(u):
    s=urllib.parse.urlsplit(u)
    return host(u)+urllib.parse.unquote(s.path).rstrip("/")
def safe_link(origin, href):
    try:
        u=urllib.parse.urljoin(origin,href)
        p=urllib.parse.urlsplit(u)
        if p.scheme not in ("http","https") or host(u)!=host(origin) or p.username or p.password or p.query: return None
        if not p.path or ".." in p.path.replace("%2e",".").split("/"):return None
        # HTTPS index may link to an older HTTP edition; do not upgrade or crawl
        # outside the explicitly allowed TLS origin. Keep as a review candidate.
        return urllib.parse.urlunsplit((p.scheme,p.netloc,p.path,"",""))
    except ValueError:return None

class Blocked(Exception): pass
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

class Transport:
    """Conservative robots compliance, per-host pacing, transport limits."""
    def __init__(self, *, timeout=20, delay=DEFAULT_DELAY, agent=AGENT):
        self.timeout=timeout; self.delay=max(1., delay); self.agent=agent
        self.robots={}; self.last={}; self.logs=[]
        self.opener=urllib.request.build_opener(NoRedirect())
    def log(self,**kw):
        self.logs.append({"utc":dt.datetime.now(dt.timezone.utc).isoformat(),**kw})
    def _pace(self,u,delay):
        h=host(u); wait=max(0,self.last.get(h,-1e9)+max(delay,self.delay)-time.monotonic())
        if wait:time.sleep(wait)
        self.last[h]=time.monotonic()
    def _get(self,u,delay,limit,attempts=1,policy=None):
        for attempt in range(attempts):
            cur=u
            try:
                for _ in range(4):
                    if urllib.parse.urlsplit(cur).scheme!="https": raise Blocked("non-TLS destination")
                    if policy is not None and not policy.can_fetch(self.agent,cur):raise Blocked("robots disallows path")
                    self._pace(cur,delay)
                    req=urllib.request.Request(cur,headers={"User-Agent":UA,"Accept":"text/html,text/plain,application/xhtml+xml"})
                    try:
                        with self.opener.open(req,timeout=self.timeout) as f:
                            status=getattr(f,"status",200); contenttype=f.headers.get("Content-Type","")
                            enc=f.headers.get_content_charset() or "utf-8"
                            raw=f.read(limit+1)
                            self.log(url=cur,event="http",status=status,bytes_read=min(len(raw),limit),content_type=contenttype)
                            return cur,status,raw[:limit],enc,len(raw)>limit,contenttype
                    except urllib.error.HTTPError as e:
                        self.log(url=cur,event="http",status=e.code)
                        if e.code in (301,302,303,307,308):
                            nxt=urllib.parse.urljoin(cur,e.headers.get("Location",""))
                            if host(nxt)!=host(u) or urllib.parse.urlsplit(nxt).scheme!="https":
                                raise Blocked("cross-host or non-TLS redirect")
                            cur=nxt; continue
                        if e.code==404:return cur,404,b"","utf-8",False,""
                        if e.code in (401,403,429): raise Blocked(f"HTTP {e.code}; stop")
                        raise
                raise Blocked("redirect limit")
            except (TimeoutError,urllib.error.URLError) as e:
                self.log(url=u,event="transport_error",error=str(e)[:200])
                if attempt+1==attempts: raise
        raise RuntimeError("unreachable")
    def rules(self,u):
        h=host(u)
        if h not in self.robots:
            p=urllib.parse.urlsplit(u); roboturl=urllib.parse.urlunsplit((p.scheme,p.netloc,"/robots.txt","",""))
            p=urllib.robotparser.RobotFileParser(roboturl)
            try:
                _,status,raw,enc,cut,_=self._get(roboturl,self.delay,128000,attempts=2)
                if cut:raise Blocked("robots exceeds byte limit")
                if status==404:
                    p.parse(["User-agent: *","Disallow:"])
                    self.log(url=roboturl,event="robots",status="not_found_allow");
                elif status==200:
                    txt=raw.decode(enc,errors="replace")
                    if not any(re.match(r"\s*user-agent\s*:",x,re.I) for x in txt.splitlines()) and clean(txt):
                        raise Blocked("robots not recognizably valid")
                    p.parse(txt.splitlines())
                    self.log(url=roboturl,event="robots",status="parsed",crawl_delay=p.crawl_delay(self.agent))
                else:raise Blocked(f"unexpected robots status {status}")
                delay=max(self.delay,float(p.crawl_delay(self.agent) or p.crawl_delay("*") or 0))
                rr=p.request_rate(self.agent) or p.request_rate("*")
                if rr and rr.requests:delay=max(delay,rr.seconds/rr.requests)
                self.robots[h]=(p,delay)
            except Exception as e:
                self.log(url=roboturl,event="robots",status="blocked",error=str(e)[:200])
                self.robots[h]=None
        if self.robots[h] is None:raise Blocked("robots unavailable or denied")
        return self.robots[h]
    def fetch(self,u,limit=1_500_000,index=False):
        policy,delay=self.rules(u)
        if not policy.can_fetch(self.agent,u):raise Blocked("robots disallows path")
        final,status,raw,enc,cut,ctype=self._get(u,delay,limit,policy=policy)
        if status!=200:raise Blocked(f"HTTP {status}")
        if index and cut:raise Blocked("index exceeds byte limit")
        if not any(x in ctype.lower() for x in ("text/html","application/xhtml+xml","text/plain")):
            raise Blocked(f"unexpected content type {ctype}")
        text=raw.decode(enc,errors="replace")
        if re.search(r"<title[^>]*>[^<]*(access denied|forbidden|just a moment|not found|captcha)",text,re.I):
            raise Blocked("page title signals blocked/error content")
        return final,text

@dataclasses.dataclass
class Anchor:
    href:str
    title:str
    start:int
    end:int
    line:int

class IndexParser(HTMLParser):
    """Extract only anchors, surrounding heading labels, and rows."""
    def __init__(self):
        super().__init__(convert_charrefs=True); self.text=[]; self.pos=0;self.links=[];self.paras=[];self.rows=[];self.headings=[];self.p=None;self.r=None;self.a=None;self.strong=None;self.line=0;self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style"):
            self.skip+=1;return
        if self.skip:return
        attrs=dict(attrs)
        if tag=="br":self.line+=1; self._text("\n"); return
        if tag=="p":
            if self.p:self.paras.append(self.p)
            self.p={"start":self.pos,"head":None,"links":[],"line":self.line,"end":None}
        if tag=="tr":
            if self.r:self._close_row()
            self.r={"start":self.pos,"links":[],"end":None}
        if tag in ("strong","b","h1","h2","h3","h4"):
            self.strong=(tag,self.pos,self.line)
        if tag=="a" and attrs.get("href"):self.a=(attrs["href"],self.pos,self.line)
    def handle_endtag(self,tag):
        if tag in ("script","style"):
            if self.skip:self.skip-=1
            return
        if self.skip:return
        if tag=="a" and self.a:
            href,start,line=self.a
            item=Anchor(href,clean(self.slice(start,self.pos)),start,self.pos,line)
            self.links.append(item)
            if self.p:self.p["links"].append(item)
            if self.r:self.r["links"].append(item)
            self.a=None
        if self.strong and self.strong[0]==tag:
            _,start,line=self.strong;s=clean(self.slice(start,self.pos))
            if s:
                self.headings.append((start,self.pos,s,tag))
                if self.p and self.p["head"] is None and self.p["line"]==line:
                    self.p["head"]=(s,self.pos)
            self.strong=None
        if tag=="p" and self.p:
            self.p["end"]=self.pos;self.paras.append(self.p);self.p=None
        if tag=="tr" and self.r:self._close_row()
        if tag in ("p","tr","td","th","li","div","h1","h2","h3","h4"):self._text("\n")
    def _text(self,s): self.text.append(s);self.pos+=len(s)
    def handle_data(self,s):
        if not self.skip:self._text(s)
    def _close_row(self):
        self.r["end"]=self.pos;self.rows.append(self.r);self.r=None
    def slice(self,a,b):return "".join(self.text)[a:b]
    def finish(self):
        self.close()
        if self.p:self.p["end"]=self.pos;self.paras.append(self.p);self.p=None
        if self.r:self._close_row()
        return self

AUTHOR_MAP={
"Ambrose":"St. Ambrose","Athanasius":"St. Athanasius","Augustine of Hippo":"St. Augustine",
"Basil the Great":"St. Basil the Great","Clement of Alexandria":"Clement of Alexandria","Clement of Rome":"St. Clement of Rome",
"Cyprian of Carthage":"St. Cyprian of Carthage","Cyril of Jerusalem":"St. Cyril of Jerusalem",
"Dionysius of Rome":"Pope St. Dionysius","Ephraim the Syrian":"St. Ephrem the Syrian",
"Gregory the Great, Pope":"Pope St. Gregory the Great","Gregory Nazianzen":"St. Gregory Nazianzen",
"Gregory of Nyssa":"St. Gregory of Nyssa","Ignatius of Antioch":"St. Ignatius of Antioch",
"Irenaeus of Lyons":"St. Irenaeus of Lyons","Jerome":"St. Jerome","John of Damascus":"St. John of Damascus",
"John Cassian":"St. John Cassian","John Chrysostom":"St. John Chrysostom","Justin Martyr":"St. Justin Martyr",
"Leo the Great, Pope":"Pope St. Leo the Great","Methodius":"St. Methodius of Olympus",
"Polycarp":"St. Polycarp of Smyrna","Papias":"St. Papias of Hierapolis",
"Vincent of Lérins":"St. Vincent of Lérins","Theophilus":"St. Theophilus of Antioch",
"Mathetes":"Anonymous (Mathetes)"
}
SPECIAL={"Liturgies","Councils","Apocrypha","Miscellaneous"}

KEYWORDS=[
(r"\b(trinity|trinit|godhead|sabelli|praxeas|arian|eunom)",["Trinity","Doctrine","Christology"]),
(r"\b(christ|incarnation|nestor|flesh|atonement)",["Christology","Salvation"]),
(r"\b(holy spirit|spiritu sancto)",["Holy Spirit","Trinity"]),
(r"\b(bapt\w+|catech\w+)",["Baptism","Catechesis","Sacraments"]),
(r"\b(eucharist|communion|mass|sacrifice|mysteries|liturgy)",["Eucharist","Liturgy","Sacraments"]),
(r"\b(penance|repent\w+|forgiveness|sin|pelagian|grace|predestin)",["Grace","Sin","Salvation"]),
(r"\b(mary|blessed virgin|virgin mary|theotokos)\b",["Mary","Devotion","Christology"]),
(r"\b(martyr|perpetua|persecut)",["Martyrdom","Church history"]),
(r"\b(council|synod|nic(ae|e)a|chalcedon|canons|bishops|episcopal)",["Councils","Church governance"]),
(r"\b(pope|papacy|rome|peter|apostol)",["Apostolic tradition","Church"]),
(r"\b(psalms?|gospel|scripture|matthew|luke|acts of the apostles|corinthians|galatians|romans|ephesians|timothy|titus|thessalonians|philippians|philemon|colossians|hebrews|epistle of john|epistle to john)\b",["Scripture","Hermeneutics"]),
(r"\b(prayer|sermon|ascetic|monk|monastic|virginity|widow|continence|devotion)",["Spirituality","Prayer","Virtue"]),
(r"\b(apolog|heres|heathen|pagans|celsus|manichae|gnostic|idolatry)",["Apologetics","Doctrine"]),
(r"\b(history|life|letters?|epistle|memoir|chronicle)",["Church history"]),
(r"\b(soul|creation|resurrection|world|nature|intellect|philosoph)",["Anthropology","Theology"]),
(r"\b(virtue|morals?|patience|work|marriage|chastity|law|charity|love)",["Morality","Virtue"])
]

def tags_for(title,extra=()):
    tags=["Patristics",*extra]
    for pattern,labels in KEYWORDS:
        if re.search(pattern,title,re.I):
            tags.extend(labels)
    # broad, transparent, deliberately limited
    return list(dict.fromkeys(tags))[:8]
def make_record(title,author,u,source,index,*,category="Fathers",kind="Book",authority="Historical primary text",editorial="",group="",date_label=None,author_dates=None,summary=None,topics=None,review=False,review_reason=None):
    return {"id":"ext-"+hashlib.sha256(canon(u).encode()).hexdigest()[:16],"title":clean(title),"author":clean(author),"category":category,"kind":kind,"source":source,"era":"Patristic","authority":authority,"url":u,"topics":topics or tags_for(title),"summary":summary or (f"Publisher-indexed English historical text attributed to {author}. A historical witness, not official Church teaching."),
      "year":None,"featured":False,"access":"Free online (publisher index)","language":"English","source_index":index,"edition":editorial,"date_label":date_label,"author_dates":author_dates,"source_group":group,"metadata_verification":"Live publisher index confirmed; destination not yet checked","tagging_method":"Conservative title/collection keywords","review_required":review,"review_reason":review_reason}

def parse_newadvent(index,text):
    p=IndexParser();p.feed(text);p.finish();rows=[]
    for par in p.paras:
        h=par["head"]
        if not h:continue
        label,heading_end=h
        body=p.slice(par["start"],par["end"] or p.pos)
        if not any(a.start>=heading_end and re.search(r"/fathers/\d+\.htm$", urllib.parse.urljoin(index,a.href)) for a in par["links"]):
            continue
        dates=re.search(r"\s*\((?:c\.\s*)?\d{2,4}[^)]*\)\s*$",label)
        bare=label[:dates.start()].strip() if dates else label
        author=AUTHOR_MAP.get(bare,bare)
        date_label=dates.group(0).strip() if dates else None
        # Only authors/recognized Other Works sections produce records; no navigation.
        if len(author)>110 or author.lower() in ("new advent","church fathers","the fathers of the church"):continue
        for a in par["links"]:
            if a.start<heading_end or len(a.title)<3:continue
            u=safe_link(index,a.href)
            if not u or not re.search(r"/fathers/\d+\.htm$",urllib.parse.urlsplit(u).path):continue
            # only inspect text on this index line; retain flags not full context
            tail=p.slice(a.end, min(par["end"] or p.pos,a.end+200)).split("\n")[0]
            flag=clean(tail+(" "+a.title))
            title=a.title
            uncertain=bool(re.search(r"spurious|pseudonym|dubious|\[gnostic\]|\[docetic\]|\[nestorian\]|\[ebionitic\]|\[judaistic\]|\[abyssinian\]",flag,re.I))
            reasons=[]
            if uncertain:reasons.append("Publisher flags disputed attribution or noncanonical/nonorthodox character")
            if bare=="Apocrypha":reasons.append("Noncanonical/apocryphal literature")
            if bare=="Miscellaneous":reasons.append("Authorship not stated by index heading")
            if title.lower() in ("genuine","dubious","letters","fragments","writings"):
                title=f"{title} — {author}"
            if len(title)>220:continue
            local=bare=="Councils"
            category="Councils" if local else "Spirituality" if bare=="Liturgies" else "Research & archives" if reasons else "Fathers"
            auth="Conciliar text (historical edition)" if local else "Historical text (attribution or status requires review)" if reasons else "Historical primary text collection" if re.search(r"\bletters\b|\bfragments\b|\bcollection\b",title,re.I) else "Historical primary text"
            summary=f"Historical English text indexed by New Advent under {bare}. Not itself official Church teaching."
            if local:summary="Historical English translation indexed under New Advent’s councils; consult ecclesial status and historical edition."
            if reasons:summary+=" "+"; ".join(reasons)+"."
            if local:record_author=re.sub(r"\s*\([^)]*\).*$","",a.title)
            elif bare in SPECIAL:record_author="Traditional or unattributed text" if not local else title
            else:record_author=author
            rows.append(make_record(title,record_author,u,"New Advent",index,category=category,kind="Council" if local else "Book",authority=auth,editorial="Historical English Fathers collection, New Advent; editor/translator varies",group=bare,author_dates=date_label,summary=summary,topics=tags_for(title,["Councils"] if local else ["Liturgy"] if bare=="Liturgies" else []),review=bool(reasons),review_reason="; ".join(reasons) or None))
    return rows

SERIES = {"anf":"Ante-Nicene Fathers","npnf1":"Nicene and Post-Nicene Fathers, Series I","npnf2":"Nicene and Post-Nicene Fathers, Series II"}
ED = {"anf":"Alexander Roberts & James Donaldson (editors)","npnf1":"Philip Schaff (editor)","npnf2":"Philip Schaff and Henry Wace (editors)"}
def parse_ccel(index,text):
    p=IndexParser();p.feed(text);p.finish();volumes=[]
    for a in p.links:
        u=safe_link(index,a.href)
        if not u:continue
        m=re.fullmatch(r"/ccel/schaff/(anf|npnf[12])(\d{2})\.html",urllib.parse.urlsplit(u).path)
        if not m:continue
        volumes.append((a,u,*m.groups()))
    rows=[]
    for i,(a,u,series,num) in enumerate(volumes):
        nxt=volumes[i+1][0].start if i+1<len(volumes) else min(p.pos,a.end+400)
        details=clean(p.slice(a.end,min(nxt,a.end+400)))
        details=re.split(r"Nicene and Post-Nicene Fathers|St\. Chrysostom Volumes|St\. Augustine Volumes|Sign Up|About CCEL",details)[0].strip(" .-")
        label=f"{SERIES[series]} — Volume {int(num)}"
        # Subtitle and names only, never record arbitrary page paragraphs.
        if len(details)>180: details=""
        subtitle=details[:180] if details else ""
        summary=f"English translation collection, {SERIES[series]}, volume {int(num)}."
        if subtitle:summary+=f" Index contents: {subtitle}."
        summary+=" Historical edition; editorial interpretations are not magisterial teaching."
        rows.append(make_record(label,ED[series],u,"CCEL",index,category="Fathers",kind="Archive",authority="Historical primary text collection",editorial=f"CCEL historical series: {SERIES[series]}, volume {int(num)}",group=series,summary=summary,topics=tags_for(subtitle,["Church history","Reference"])))
    return rows

# Only clear author-level pages are suitable for broad discovery publication.
# Other ECW dated entries are retained for human review, not quietly labelled Catholic works.
ECW_AUTHORS={"Clement of Rome","Papias","Polycarp","Ignatius of Antioch","Justin Martyr","Irenaeus of Lyons","Athenagoras of Athens","Aristides of Athens","Clement of Alexandria","Melito of Sardis","Theophilus of Antioch","Tatian","Hegesippus","Bardesanes","Hippolytus of Rome","Tertullian","Origen","Cyprian of Carthage","Eusebius of Caesarea","Lactantius","Aphrahat","Peter of Alexandria","Arnobius of Sicca","Gregory Thaumaturgus"}
def parse_ecw(index,text):
    p=IndexParser();p.feed(text);p.finish();rows=[]
    for tr in p.rows:
        a_candidates=[a for a in tr["links"] if safe_link(index,a.href) and a.title]
        body=clean(p.slice(tr["start"],tr["end"]))
        date=re.match(r"^(\d{2,3})\s*[-–]\s*(\d{2,3})\b",body)
        if not date or not a_candidates:continue
        a=a_candidates[0]
        u=safe_link(index,a.href)
        if not u or not urllib.parse.urlsplit(u).path.endswith(".html"):continue
        dates="c. "+date.group(1)+"–"+date.group(2)+" CE (index estimate)"
        authorpage=a.title in ECW_AUTHORS
        title=f"{a.title} — historical research index" if authorpage else a.title
        summary=f"Independent historical research entry with linked translations and commentary. Dating listed by the index: {dates}. Not a Catholic doctrinal source."
        rows.append(make_record(title,a.title if authorpage else "Unspecified in index",u,"Early Christian Writings",index,category="Research & archives",kind="Archive" if authorpage else "Reference",authority="Reference / scholarship",editorial="Independent historical source index; contains diverse Christian and noncanonical texts",group="Dated early Christian materials",date_label=dates,summary=summary,topics=tags_for(a.title,["Church history","Reference"]),review=not authorpage,review_reason=None if authorpage else "Index includes canonical, apocryphal, disputed and other materials; verify work identity/attribution and status before publication"))
    return rows

def parse_tertullian(index,text):
    p=IndexParser();p.feed(text);p.finish();rows=[]
    # The site's author headings vary in markup. Use only proximate headings and links marked translation;
    # retain every result as a human-review candidate rather than making uncertain author/work claims.
    for a in p.links:
        if not re.search(r"translation|english text",a.title,re.I):continue
        u=safe_link(index,a.href)
        if not u or not re.search(r"/fathers/[^/]+\.htm[l]?$",urllib.parse.urlsplit(u).path,re.I):continue
        preceding=[h for h in p.headings if h[0]<a.start and a.start-h[0]<3000]
        nearby=preceding[-1][2] if preceding else ""
        if not nearby or len(nearby)>160:continue
        title=f"{nearby} — {a.title}" if nearby.casefold()!=a.title.casefold() else a.title
        rows.append(make_record(title,"Attribution requires review",u,"Tertullian Project",index,category="Research & archives",kind="Book",authority="Historical text (attribution or status requires review)",editorial="Additional historical English translations edited by Roger Pearse; exact edition varies",group=nearby,summary="English historical translation linked by the Tertullian Project. Verify author, work title, edition and context before publication.",topics=tags_for(nearby,["Church history"]),review=True,review_reason="Work label/context needs editorial review"))
    return rows

PARSERS={"New Advent":parse_newadvent,"CCEL":parse_ccel,"Tertullian Project":parse_tertullian,"Early Christian Writings":parse_ecw}

def editorial_screen(row):
    """Never turn uncertain publisher grouping into confident authorship."""
    def hold(reason):
        row["review_required"]=True
        prior=row.get("review_reason") or ""
        if reason not in prior:row["review_reason"]=(prior+"; "+reason).strip("; ")
    if not row["url"].startswith("https://"):
        hold("Publisher link is not HTTPS; do not publish without secure destination confirmation")
    if row["source"]=="New Advent":
        title=row["title"]; group=row.get("source_group","")
        lower=title.casefold()
        row["authorship_note"]="Name is the publisher's heading unless the work is explicitly credited otherwise."
        if re.search(r"life and passion of cyprian",lower):
            row["author"]="Pontius the Deacon"
            row["authorship_note"]="Publisher index explicitly credits Pontius the Deacon."
        if lower.startswith("africanus to origen"):
            row["author"]="Julius Africanus";row["authorship_note"]="Correspondent is explicitly identified in the index title."
        if ("martyrdom of" in lower and group.casefold().split()[0] in lower) or lower in ("the genuine acts","genuine","dubious") or "spurious" in lower or "pseudonymous" in lower:
            hold("Narrative may concern the author named by the index rather than be written by that person")
        if group=="Barnabas" and "epistle" in lower:
            row["author"]="Anonymous (traditionally associated with Barnabas)"
            row["authorship_note"]="Traditional attribution; not a work of canonical Scripture."
            row["summary"]="Early Christian noncanonical letter traditionally associated with Barnabas, indexed by New Advent. Historical witness, not official Church teaching."
        disputed = {
            "Athanasius": ["historia acephala"],
            "Eusebius of Caesarea": ["oration of constantine"],
            "Gregory Thaumaturgus": ["sectional confession", "on the trinity", "twelve topics", "on the subject of the soul", "four homilies", "on all the saints", "on matthew"],
            "Justin Martyr": ["hortatory address", "on the sole government", "discourse to the greeks", "fragments of the lost work on the resurrection"],
            "Hippolytus": ["against plato", "against the jews"],
            "Tertullian": ["appendix (against all heresies)"],
            "Theodotus": ["excerpts"],
            "Origen": ["letter of origen to gregory"]
        }
        if any(x in lower for x in disputed.get(group,[])):
            hold("Authorship, canonical context or variant-edition relationship warrants bibliographic review")
        if group=="Theodotus":
            row["category"]="Research & archives"
            row["authority"]="Historical text (attribution or status requires review)"
        if group=="Liturgies":row["kind"]="Prayers & liturgy"
        if group=="Councils":
            date=re.search(r"\((\d{3,4})(?:[-–]\d{2,4})?\)",title)
            if date:
                row["year"]=int(date.group(1));row["date_label"]=date.group(0).strip("()")+" (publisher index)"
        # Recompute only New Advent tags with refined, narrower title rules.
        row["topics"]=tags_for(title,["Councils"] if group=="Councils" else ["Liturgy"] if group=="Liturgies" else [])
    if row["source"]=="CCEL":
        row["summary"]=row["summary"].replace(" VIEWNAME is Node","")
        if row["title"]=="Ante-Nicene Fathers — Volume 10":
            row["category"]="Research & archives";row["authority"]="Reference / scholarship"
            row["summary"]="Bibliographic and general-index volume of the historical Ante-Nicene Fathers series."
        if row["title"]=="Nicene and Post-Nicene Fathers, Series II — Volume 14":
            row["summary"]="Historical English edition of the acts and canons of the seven ecumenical councils and related materials; historical editorial interpretations are not magisterial teaching."
            row["topics"]=tags_for("ecumenical councils",["Councils","Church history","Reference"])
    return row

def normalized(s):return re.sub(r"[^a-z0-9]","",s.lower())
def semantic_key(r):
    return normalized(r["title"]),normalized(r["author"])
def dedupe(rows,base):
    urls={canon(r["url"]) for r in base}; titles={semantic_key(r) for r in base}; ids={r["id"] for r in base}
    accepted=[]; rejected=[]
    for r in rows:
        key=canon(r["url"]); sem=semantic_key(r)
        if key in urls or r["id"] in ids or sem in titles:
            rejected.append({"title":r["title"],"url":r["url"],"reason":"Canonical URL, stable ID, or title-author duplicate"});continue
        urls.add(key);ids.add(r["id"]);titles.add(sem);accepted.append(r)
    return accepted,rejected

def verify_target(transport,row):
    # Fetch only initial 12KiB to confirm status and HTML title; no source body is retained.
    try:
        final,head=transport.fetch(row["url"],limit=12288,index=False)
        m=re.search(r"<title[^>]*>(.*?)</title>",head,re.I|re.S)
        title=clean(re.sub(r"<[^>]+>","",m.group(1))) if m else ""
        if not title:
            row["review_required"]=True;row["review_reason"]="Destination has no readable HTML title in bounded verification sample";return False
        if re.search(r"not found|404|access denied|forbidden|unavailable|error",title,re.I):
            row["review_required"]=True;row["review_reason"]="Destination title indicates error";return False
        row["metadata_verification"]="Live publisher index + destination HTTP 200 and HTML title"
        row["target_title"]=title[:220];row["target_url"]=final;return True
    except Exception as e:
        row["review_required"]=True;row["review_reason"]="Destination verification failed: "+str(e)[:160];return False

def atomic_json(path,data):
    tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8");tmp.replace(path)

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--base",type=pathlib.Path,default=BASE)
    ap.add_argument("--output",type=pathlib.Path,default=ROOT/"output");ap.add_argument("--sources",nargs="+",choices=list(SOURCES),default=list(SOURCES))
    ap.add_argument("--verify-limit",type=int,default=8,help="maximum destination checks across sources; zero indexes only")
    ap.add_argument("--delay",type=float,default=DEFAULT_DELAY,help="minimum delay between same-host requests, higher robots delay wins")
    ap.add_argument("--timeout",type=float,default=20)
    args=ap.parse_args(argv)
    if args.verify_limit<0 or args.verify_limit>250:ap.error("verify-limit must be 0..250")
    base=json.loads(args.base.read_text());o=args.output;o.mkdir(parents=True,exist_ok=True)
    t=Transport(timeout=args.timeout,delay=args.delay)
    allrows=[];stats={}
    for source in args.sources:
        index=SOURCES[source]
        try:
            final,txt=t.fetch(index,index=True)
            found=[editorial_screen(x) for x in PARSERS[source](final,txt)];allrows.extend(found);stats[source]={"index":final,"parsed":len(found),"status":"ok" if found else "empty_parse"}
            print(f"{source}: {len(found)} indexed links",flush=True)
            del txt
        except Exception as e:
            stats[source]={"index":index,"parsed":0,"status":"skipped","reason":str(e)[:200]}
            print(f"{source}: skipped {str(e)[:200]}",flush=True)
    unique,duplicates=dedupe(allrows,base)
    # Topic capitalization follows base catalogue where possible.
    spell={x.casefold():x for r in base for x in r.get("topics",[])}
    for r in unique:r["topics"]=[spell.setdefault(x.casefold(),x) for x in r["topics"]]
    remaining=args.verify_limit;verified=0
    # Round-robin across sources to avoid monopolizing any host. Never check review-only sources.
    buckets={s:[r for r in unique if r["source"]==s and not r["review_required"]] for s in args.sources}
    while remaining and any(buckets.values()):
        for s in args.sources:
            if not remaining:break
            if buckets[s]:
                row=buckets[s].pop(0);remaining-=1
                ok=verify_target(t,row);verified+=int(ok);print(f"destination {row['title']}: {'verified' if ok else 'review'}",flush=True)
    eligible=[r for r in unique if not r["review_required"]]
    review=[r for r in unique if r["review_required"]]
    strict=[r for r in eligible if r["metadata_verification"].startswith("Live publisher index +")]
    report={"utc":dt.datetime.now(dt.timezone.utc).isoformat(),"base_count":len(base),"sources":stats,"index_links":len(allrows),"deduplicated":len(duplicates),"unique":len(unique),"index_confirmed_eligible":len(eligible),"destination_verified_eligible":len(strict),"review_only":len(review),"destination_attempts":args.verify_limit-remaining,"destination_successes":verified,"by_source":dict(collections.Counter(r["source"] for r in eligible)),"review_by_source":dict(collections.Counter(r["source"] for r in review)),"limits":{"min_delay":t.delay,"destination_limit":args.verify_limit,"robots_required":True}}
    atomic_json(o/"index-confirmed.json",eligible);atomic_json(o/"destination-verified.json",strict);atomic_json(o/"review-candidates.json",review);atomic_json(o/"duplicate-log.json",duplicates);atomic_json(o/"transport-log.json",t.logs);atomic_json(o/"report.json",report)
    print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
