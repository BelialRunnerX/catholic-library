(function(root){
  'use strict';
  const normal=s=>String(s||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
  const aliases={
    eucharist:['communion','mass','real presence','sacrament'],
    papacy:['pope','papal','primacy','petrine','rome','roman'],
    icons:['icon','icons','image','images','veneration','iconoclasm'],
    salvation:['justification','grace','merit','faith and works','redemption'],
    aquinas:['thomas','thomism','thomistic','summa','metaphysics'],
    mary:['marian','theotokos','virgin','mother of god']
  };
  const ROLE={
    scripture:'Scripture',teaching:'Church teaching (recorded)',law:'Church law (recorded)',
    papal:'Papal catechesis / address',official:'Official source — genre unspecified',
    primary:'Historical primary text',mixed:'Mixed edition / collection',
    council:'Conciliar edition — check contents',scholar:'Scholarship / commentary',
    dialogue:'Ecumenical dialogue / commission study',education:'Education / apologetics',
    witness:'Historical or disputed witness',spiritual:'Historical theological / spiritual writing',unknown:'Source role not classified'
  };
  const CHIETI='https://www.christianunity.va/content/unitacristiani/en/dialoghi/sezione-orientale/chiese-ortodosse-di-tradizione-bizantina/commissione-mista-internazionale-per-il-dialogo-teologico-tra-la/documenti-di-dialogo/testo-in-inglese1.html';
  const ORANGE_ID='ia-selectantipelagi00auguuoft',ORANGE_SHA='284d7fdaf502db70a950b2f5ed553047f3ac97d02e17ce3d8db88f70fccf7b7f';
  const orangeComponents=[
    {title:'William Bright’s introduction',role:'Historical editorial scholarship',language:'English',start:13,end:74,note:'The nineteenth-century Anglican scholar’s introduction; not a council act.'},
    {title:'Augustine’s selected anti-Pelagian treatises',role:'Patristic primary texts, with editorial headings',language:'Latin; English headings',start:75,end:457,note:'Historical primary writings, not conciliar decrees. Check editorial headings and notes separately.'},
    {title:'Second Council of Orange',role:'Historical conciliar text, with editorial headings',language:'Latin; English headings',start:458,end:466,note:'The historical council act; headings and editorial apparatus are distinct from the act.'},
    {title:'Index and later end matter',role:'Editorial apparatus',language:'English / mixed',start:467,end:518,note:'Index, errata and publisher material, not the underlying primary text.'}
  ];
  const chalcedonComponents=[
    {title:'Definition of Faith',role:'Formal conciliar definition (historical translation)',language:'English translation',url:'https://ccel.org/ccel/schaff/npnf214/npnf214.xi.xiii.html',note:'The formal definition is distinct from the recorded proceedings and annotations.'},
    {title:'Session II — acclamation after the reading of Leo’s letter',role:'Recorded conciliar proceedings',language:'English translation',url:'https://www.ccel.org/ccel/schaff/npnf214.xi.viii.html',note:'A recorded acclamation, not the separate formal Definition of Faith; the edition also includes brackets and notes.'},
    {title:'Canon 28',role:'Conciliar canon with appended editorial notes',language:'English translation',url:'https://ccel.org/ccel/schaff/npnf214/npnf214.xi.xviii.xxviii.html',note:'Read the canon itself separately from the following epitome and scholarly notes. Its reception is historically disputed.'},
    {title:'Later history of Canon 28',role:'Editorial historical excursus',language:'English',url:'https://ccel.org/ccel/schaff/npnf214/npnf214.xi.xviii.xxix.html',note:'Later commentary in the edition; not a decree of Chalcedon.'}
  ];
  const orangeRecord=r=>r?.id==='ext-fc38e22181e7386a'&&r.url==='https://archive.org/details/selectantipelagi00auguuoft';
  const chalcedonRecord=r=>r?.id==='r101'&&r.url==='https://www.newadvent.org/fathers/3811.htm';
  const dialogueRecord=r=>r?.url===CHIETI;
  const verifiedEdition=e=>e?.edition_id===ORANGE_ID&&e.sha256===ORANGE_SHA&&e.pages===518;
  const reviewedLabel=(role,note,components=[],comparison=[])=>({role,basis:'Individually reviewed source description',note,components,comparison});
  function profile(r){
    if(chalcedonRecord(r))return reviewedLabel(ROLE.mixed,'This compilation includes formal definitions, proceedings, canons and editorial material. The component links are to the corresponding historical CCEL edition; authority belongs to the particular document, not the entire webpage.',chalcedonComponents,[{title:'Chieti joint Catholic–Orthodox dialogue (2016)',role:'Ecumenical dialogue document, not a council decree',url:CHIETI,note:'A later comparative source; not part of Chalcedon or a standalone magisterial definition.'}]);
    if(orangeRecord(r))return reviewedLabel(ROLE.mixed,'Latin primary texts with English introduction and headings. This edition is not an English translation of the treatises or council act. The introduction and editorial apparatus are not conciliar teaching.',orangeComponents.map(c=>({...c})));
    if(dialogueRecord(r))return reviewedLabel(ROLE.dialogue,'Joint Catholic–Orthodox dialogue document; its official hosting does not make it a council decree or a standalone magisterial definition.');
    const a=String(r?.authority||'');
    // Conservative mapping from the already recorded catalogue label, not a
    // fresh individual review, not a declaration of doctrinal rank.
    let role=ROLE.unknown;
    if(a==='Sacred Scripture')role=ROLE.scripture;
    else if(a==='Official Church teaching')role=ROLE.teaching;
    else if(a==='Official Church law')role=ROLE.law;
    else if(a==='Papal catechesis / address')role=ROLE.papal;
    else if(a==='Official Church source'||a==='Official Church document'||a==='Official Biblical Commission source / historical context')role=ROLE.official;
    else if(a==='Official theological commission study (not itself magisterial teaching)')role=ROLE.dialogue;
    else if(a==='Conciliar text (historical edition)')role=ROLE.council;
    else if(['Historical primary text','Historical primary text (Anglican period)','Historical primary source (not magisterial)'].includes(a))role=ROLE.primary;
    else if(['Historical primary text collection','Historical text / edition','Historical primary text / edition; translation and editor apparatus distinct from Catholic magisterium','Historical edition or anthology; translation/editorial commentary not magisterial'].includes(a))role=ROLE.mixed;
    else if(['Reference / scholarship','Historical edition / study — not magisterial authority','Historical scholarship; not magisterial authority'].includes(a))role=ROLE.scholar;
    else if(a==='Historical Catholic spiritual or theological writing')role=ROLE.spiritual;
    else if(['Catholic adult education','Catholic apologetics / selected quotations','Educational / commentary'].includes(a))role=ROLE.education;
    else if(a==='Historical witness / disputed or non-Catholic theological source')role=ROLE.witness;
    return {role,basis:'Derived from existing catalogue metadata; not individually reviewed',note:'Source role is a research aid, not a judgment of dogmatic weight. Verify the document, edition and exact passage; hosting by an official site does not itself establish magisterial authority.',components:[],comparison:[]};
  }
  function editionProfile(e,page){
    if(!verifiedEdition(e))return null;
    const component=Number.isInteger(page)?orangeComponents.find(c=>page>=c.start&&page<=c.end):null;
    return {role:ROLE.mixed,component:component||null,components:orangeComponents,note:'Individually reviewed scan. Section ranges use PDF viewer pages, not printed pagination. Editorial headings may appear on primary-text pages; verify each passage before quoting.'};
  }
  // A passage points only to an explicitly reviewed catalogue identity and
  // the exact edition SHA/page count seen in the current live archive.
  // A changed or missing PDF must never inherit an old location.
  const cyprianPDF={edition:'ia-anc-08',sha:'d21d886c2f9f82a3014c3913ef221a9028d7f4287ae8392cd907b873bbc64be0',pages:428};
  const zollnerPDF={edition:'ia-pulpitorator03zolluoft',sha:'7159cbab5b09136f5709ad087f986c2127944c10a88d3496a7e92380bfae401c',pages:446};
  const passages={
    'ext-571cca1a7ed2a47f':{url:'https://www.newadvent.org/fathers/050651.htm',pdf:cyprianPDF,items:[{page:137,title:'Epistle 51, section 8 — Cornelius and the place of Peter',note:'The letter discusses Roman episcopal succession and the legitimacy of Cornelius.'}]},
    'ext-6c0fc6ef4dad0276':{url:'https://www.newadvent.org/fathers/050654.htm',pdf:cyprianPDF,items:[{page:166,title:'Epistle 54 (Oxford 59), section 14 — Rome and priestly unity',note:'Read the discussion of the chair of Peter together with its reference to each pastor’s assigned flock and local cases.'}]},
    'ext-e0e03eec9aa9d144':{url:'https://www.newadvent.org/fathers/050670.htm',pdf:cyprianPDF,items:[{page:231,title:'Epistle 70, section 3 — Peter and Paul',note:'Discusses primacy language and cautions against arrogantly asserting it during a dispute.'}]},
    'ext-f6c7f79e06732829':{url:'https://www.newadvent.org/fathers/050701.htm',pdf:cyprianPDF,items:[{page:330,title:'On the Unity of the Church, section 4',note:'New Advent numbers this Treatise 1; the 1868 edition numbers it Treatise III. Brackets mark variant readings; see the original scan before quoting.'}]},
    'ext-48f15c655c101eba':{url:'https://archive.org/details/pulpitorator03zolluoft',pdf:zollnerPDF,items:[{page:417,title:'Printed p. 449 — The Infallibility of the Pope',note:'A historical catechetical sermon on infallibility, not an independent magisterial definition.'},{page:422,title:'Printed pp. 454–455 — The Election and Coronation of the Pope',note:'The opening discusses Peter’s headship and governing the Church through successors; distinct from the infallibility sermon.'}]}
  };
  function reviewedPassages(r,editions){
    if(!r||!Object.hasOwn(passages,r.id)||!Array.isArray(editions))return [];
    const review=passages[r.id];if(r.url!==review.url)return [];
    const e=editions.find(e=>e&&e.edition_id===review.pdf.edition&&e.sha256===review.pdf.sha&&e.pages===review.pdf.pages&&e.format==='pdf');
    return e?review.items.map(x=>({...x,url:'/reading-room.html?edition='+encodeURIComponent(e.edition_id)+'&page='+x.page})): [];
  }
  const dimensions=[
    {key:'category',label:'Collection',plural:'Collections',open:true},
    {key:'author',label:'Author',plural:'Authors',search:true},
    {key:'source',label:'Source site',plural:'Source sites',search:true},
    {key:'kind',label:'Content type',plural:'Content types',search:true},
    {key:'topic',label:'Subject',plural:'Exact subject tags',search:true},
    {key:'era',label:'Historical era',plural:'Historical eras'},
    {key:'date',label:'Date',plural:'Document date'},
    {key:'role',label:'Source role',plural:'Evidence / source role',search:true},
    {key:'authority',label:'Recorded authority',plural:'Recorded authority labels'},
    {key:'language',label:'Language',plural:'Languages'},
    {key:'access',label:'Availability',plural:'Availability'},
    {key:'verification',label:'Verification',plural:'Link verification'},
  ];
  const dateOrder=['Before 500','500–1499','1500–1799','1800–1899','1900–1999','2000 onward','Date unspecified'];
  const dateBucket=year=>year===null||year===undefined||year===''||!Number.isFinite(Number(year))?dateOrder[6]
    :year<500?dateOrder[0]:year<1500?dateOrder[1]:year<1800?dateOrder[2]:year<1900?dateOrder[3]:year<2000?dateOrder[4]:dateOrder[5];
  const cmp=(a,b)=>String(a).localeCompare(String(b),'en',{sensitivity:'base',numeric:true});
  const values=(r,k)=>k==='topic'?r.topics||[]:k==='role'?[profile(r).role]:k==='date'?[dateBucket(r.year)]:[r[k]];
  function selections(v){return Array.isArray(v)?v.filter(Boolean):v?[v]:[];}
  const hasTopic=(r,q)=>(r.topics||[]).some(t=>normal(t)===normal(q));
  const cache=new WeakMap();
  function buildIndex(resources){
    if(cache.has(resources))return cache.get(resources);
    const options=Object.fromEntries(dimensions.map(d=>[d.key,new Map()]));
    const records=resources.map(r=>{
      const facets={};
      for(const {key} of dimensions){
        const seen=new Set();
        facets[key]=values(r,key).map(v=>{
          const s=String(v??'').trim(),n=normal(s);
          if(!n||seen.has(n))return null;
          seen.add(n);if(!options[key].has(n))options[key].set(n,s);return n;
        }).filter(Boolean);
      }
      const title=normal(r.title),author=normal(r.author),topics=normal((r.topics||[]).join(' ')),description=normal([r.summary,r.category,r.kind,r.source,r.authority,r.era,r.language,r.verification,r.edition,r.access,r.year].join(' '));
      return {r,facets,title,author,topics,description,combined:[title,author,topics,description].join(' ')};
    });
    const idx={records,options};cache.set(resources,idx);return idx;
  }
  function exactSubject(resources,q){return buildIndex(resources).options.topic.get(normal(q))||null;}
  function scoreRecord(record,q,subject){
    const {r,facets,title,author,topics,description,combined}=record;
    if(subject)return facets.topic.includes(normal(subject))?(r.featured?2:1):0;
    const query=normal(q);if(!query)return r.featured?5:1;
    let score=0;
    for(const token of query.split(' ')){
      if(title.includes(token))score+=10;else if(author.includes(token))score+=7;else if(topics.includes(token))score+=5;else if(description.includes(token))score+=2;
      else {const group=Object.entries(aliases).find(([k,v])=>k===token||v.includes(token));if(!group||![group[0],...group[1]].some(t=>combined.includes(normal(t))))return 0;score+=1;}
    }
    if(title.includes(query))score+=25;if(author.includes(query))score+=14;if(topics.includes(query))score+=9;
    return score+(r.featured?.5:0);
  }
  const searchScore=(r,q,subject=null)=>scoreRecord(buildIndex([r]).records[0],q,subject);
  const selectedSets=s=>Object.fromEntries(dimensions.map(({key})=>[key,new Set(selections(s[key]).map(normal).filter(Boolean))]));
  function recordMatches(r,s,ignoreCategory=false,subject=null){
    const record=buildIndex([r]).records[0],selected=selectedSets(s);
    return (!s.featured||r.featured)&&scoreRecord(record,s.query,subject)>0&&dimensions.every(({key})=>ignoreCategory&&key==='category'||!selected[key].size||record.facets[key].some(v=>selected[key].has(v)));
  }
  function sortRows(rows,s){
    return rows.sort((a,b)=>{const x=a.r,y=b.r;
      let result=s.sort==='title'?cmp(x.title,y.title):s.sort==='author'?cmp(x.author,y.author)||cmp(x.title,y.title):
        s.sort==='oldest'?(x.year??Infinity)-(y.year??Infinity)||cmp(x.title,y.title):
        s.sort==='newest'?(y.year??-Infinity)-(x.year??-Infinity)||cmp(x.title,y.title):
        b.score-a.score||Number(y.featured)-Number(x.featured)||cmp(x.title,y.title);
      return result||cmp(x.id,y.id);
    }).map(x=>x.r);
  }
  // One pass computes matching records and disjunctive facet counts:
  // every dimension counts matching resources ignoring its own selection only.
  // A multi-tag resource contributes once to each distinct normalized value.
  function faceted(resources,s){
    const idx=buildIndex(resources),selected=selectedSets(s),subject=idx.options.topic.get(normal(s.query))||null;
    const counts=Object.fromEntries(dimensions.map(d=>[d.key,new Map()]));
    const rows=[];
    for(const record of idx.records){
      const {r,facets}=record;
      if(s.featured&&!r.featured)continue;
      const score=scoreRecord(record,s.query,subject);if(!score)continue;
      const failures=[];
      for(const {key} of dimensions)if(selected[key].size&&!facets[key].some(v=>selected[key].has(v)))failures.push(key);
      if(!failures.length)rows.push({r,score});
      if(failures.length>1)continue;
      const eligible=failures.length?failures:dimensions.map(d=>d.key);
      for(const k of eligible)for(const v of facets[k])counts[k].set(v,(counts[k].get(v)||0)+1);
    }
    const facets={};
    for(const {key} of dimensions){
      const opts=new Map(idx.options[key]);
      for(const v of selections(s[key])){const n=normal(v);if(n&&!opts.has(n))opts.set(n,String(v));}
      facets[key]=Array.from(opts,([id,label])=>({id,label,count:counts[key].get(id)||0,selected:selected[key].has(id)}));
      facets[key].sort((a,b)=>Number(b.selected)-Number(a.selected)||(key==='date'?dateOrder.indexOf(a.label)-dateOrder.indexOf(b.label):key==='category'?cmp(a.label,b.label):b.count-a.count||cmp(a.label,b.label)));
    }
    return {rows:sortRows(rows,s),facets,subject};
  }
  const filtered=(resources,s)=>faceted(resources,s).rows;
  // Values use repeated URL parameters; old single-valued links remain valid.
  function readState(params){
    const p=params instanceof URLSearchParams?params:new URLSearchParams(params),s={};
    for(const {key} of dimensions)s[key]=[...new Map(p.getAll(key).filter(x=>normal(x)).map(v=>[normal(v),v])).values()];
    s.query=p.get('q')||'';s.featured=p.get('featured')==='1';
    s.mode=p.get('mode')==='sources'?'sources':'catalogue';
    s.sort=['relevance','title','author','oldest','newest'].includes(p.get('sort'))?p.get('sort'):'relevance';
    s.view=p.get('view')==='list'?'list':'grid';s.page=Math.max(1,Math.min(100000,Math.floor(Number(p.get('page')))||1));
    s.resource=p.get('resource')||null;return s;
  }
  function writeState(s,mode=s.mode||'catalogue'){
    const p=new URLSearchParams();
    if(s.query)p.set('q',s.query);
    for(const {key} of dimensions)for(const v of selections(s[key]))p.append(key,v);
    if(s.featured)p.set('featured','1');
    if(mode==='sources')p.set('mode','sources');
    if(s.sort&&s.sort!=='relevance')p.set('sort',s.sort);
    if(s.view==='list')p.set('view','list');
    if(s.page>1)p.set('page',s.page);
    return p;
  }
  const safeUrl=s=>{try{const u=new URL(s);return u.protocol==='https:'&&!u.username&&!u.password?u.href:null;}catch{return null;}};
  const citation=r=>[r.author,r.title+(r.year?' ('+r.year+')':''),r.source,r.url].filter(Boolean).join('. ');
  const api={normal,hasTopic,exactSubject,searchScore,matches:recordMatches,filtered,faceted,dimensions,selections,dateBucket,readState,writeState,safeUrl,citation,profile,editionProfile,reviewedPassages,ROLE,CHIETI};
  if(typeof module!=='undefined')module.exports=api;else root.Catalogue=api;
})(typeof globalThis!=='undefined'?globalThis:this);
