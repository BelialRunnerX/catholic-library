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
  const dimensions=[
    {key:'category',label:'Collection',plural:'Collections',open:true},
    {key:'author',label:'Author',plural:'Authors',search:true},
    {key:'source',label:'Source site',plural:'Source sites',search:true},
    {key:'kind',label:'Content type',plural:'Content types',search:true},
    {key:'topic',label:'Subject',plural:'Exact subject tags',search:true},
    {key:'era',label:'Historical era',plural:'Historical eras'},
    {key:'date',label:'Date',plural:'Document date'},
    {key:'authority',label:'Authority',plural:'Authority / source type'},
    {key:'language',label:'Language',plural:'Languages'},
    {key:'access',label:'Availability',plural:'Availability'},
    {key:'verification',label:'Verification',plural:'Link verification'},
  ];
  const dateOrder=['Before 500','500–1499','1500–1799','1800–1899','1900–1999','2000 onward','Date unspecified'];
  const dateBucket=year=>year===null||year===undefined||year===''||!Number.isFinite(Number(year))?dateOrder[6]
    :year<500?dateOrder[0]:year<1500?dateOrder[1]:year<1800?dateOrder[2]:year<1900?dateOrder[3]:year<2000?dateOrder[4]:dateOrder[5];
  const cmp=(a,b)=>String(a).localeCompare(String(b),'en',{sensitivity:'base',numeric:true});
  const values=(r,k)=>k==='topic'?r.topics||[]:k==='date'?[dateBucket(r.year)]:[r[k]];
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
    return (!s.featured||r.featured)&&(!s.savedOnly||s.saved?.has(r.id))&&scoreRecord(record,s.query,subject)>0&&dimensions.every(({key})=>ignoreCategory&&key==='category'||!selected[key].size||record.facets[key].some(v=>selected[key].has(v)));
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
      if(s.featured&&!r.featured||s.savedOnly&&!s.saved?.has(r.id))continue;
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
    s.query=p.get('q')||'';s.featured=p.get('featured')==='1';s.savedOnly=p.get('saved')==='1';
    s.mode=p.get('mode')==='sources'?'sources':s.savedOnly?'saved':'catalogue';
    s.sort=['relevance','title','author','oldest','newest'].includes(p.get('sort'))?p.get('sort'):'relevance';
    s.view=p.get('view')==='list'?'list':'grid';s.page=Math.max(1,Math.min(100000,Math.floor(Number(p.get('page')))||1));
    s.resource=p.get('resource')||null;return s;
  }
  function writeState(s,mode=s.mode||'catalogue'){
    const p=new URLSearchParams();
    if(s.query)p.set('q',s.query);
    for(const {key} of dimensions)for(const v of selections(s[key]))p.append(key,v);
    if(s.featured)p.set('featured','1');
    if(mode==='sources')p.set('mode','sources');else if(mode==='saved'||s.savedOnly)p.set('saved','1');
    if(s.sort&&s.sort!=='relevance')p.set('sort',s.sort);
    if(s.view==='list')p.set('view','list');
    if(s.page>1)p.set('page',s.page);
    return p;
  }
  const safeUrl=s=>{try{const u=new URL(s);return u.protocol==='https:'&&!u.username&&!u.password?u.href:null;}catch{return null;}};
  const citation=r=>[r.author,r.title+(r.year?' ('+r.year+')':''),r.source,r.url].filter(Boolean).join('. ');
  const api={normal,hasTopic,exactSubject,searchScore,matches:recordMatches,filtered,faceted,dimensions,selections,dateBucket,readState,writeState,safeUrl,citation};
  if(typeof module!=='undefined')module.exports=api;else root.Catalogue=api;
})(typeof globalThis!=='undefined'?globalThis:this);
