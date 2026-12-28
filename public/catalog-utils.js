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
  const hasTopic=(r,q)=>(r.topics||[]).some(t=>normal(t)===normal(q));
  function exactSubject(resources,q){const key=normal(q);return key?resources.flatMap(r=>r.topics||[]).find(t=>normal(t)===key)||null:null;}
  function searchScore(r,q,subject=null){
    if(subject)return hasTopic(r,subject)?(r.featured?2:1):0;
    const query=normal(q); if(!query)return r.featured?5:1;
    const title=normal(r.title),author=normal(r.author),topics=normal((r.topics||[]).join(' ')),description=normal([r.summary,r.category,r.kind,r.source,r.authority,r.era,r.language,r.verification,r.edition].join(' '));
    const fields=[title,author,topics,description],combined=fields.join(' ');let score=0;
    for(const token of query.split(' ')){
      if(title.includes(token))score+=10;else if(author.includes(token))score+=7;else if(topics.includes(token))score+=5;else if(description.includes(token))score+=2;
      else {const group=Object.entries(aliases).find(([k,v])=>k===token||v.includes(token));if(!group||![group[0],...group[1]].some(t=>combined.includes(normal(t))))return 0;score+=1;}
    }
    if(title.includes(query))score+=25;if(author.includes(query))score+=14;if(topics.includes(query))score+=9;
    return score+(r.featured?.5:0);
  }
  const matches=(r,s,ignoreCategory=false,subject=null)=> (ignoreCategory||!s.category||r.category===s.category)&&
     (!s.kind||r.kind===s.kind)&&(!s.era||r.era===s.era)&&(!s.authority||r.authority===s.authority)&&
     (!s.source||r.source===s.source)&&(!s.topic||hasTopic(r,s.topic))&&(!s.language||r.language===s.language)&&
     (!s.verification||r.verification===s.verification)&&(!s.featured||r.featured)&&(!s.savedOnly||s.saved.has(r.id))&&searchScore(r,s.query,subject)>0;
  function filtered(resources,s){const subject=exactSubject(resources,s.query),rows=resources.filter(r=>matches(r,s,false,subject));
    const compare=(a,b)=>a.localeCompare(b,'en',{sensitivity:'base',numeric:true});
    rows.sort((a,b)=>s.sort==='title'?compare(a.title,b.title):s.sort==='author'?compare(a.author,b.author)||compare(a.title,b.title):
        s.sort==='oldest'?(a.year??99999)-(b.year??99999)||compare(a.title,b.title):
        s.sort==='newest'?(b.year??-99999)-(a.year??-99999)||compare(a.title,b.title):
        searchScore(b,s.query,subject)-searchScore(a,s.query,subject)||Number(b.featured)-Number(a.featured)||compare(a.title,b.title));
    return rows;}
  const safeUrl=s=>{try{const u=new URL(s);return u.protocol==='https:'&&!u.username&&!u.password?u.href:null;}catch{return null;}};
  const citation=r=>[r.author, r.title+(r.year?' ('+r.year+')':''),r.source,r.url].filter(Boolean).join('. ');
  const api={normal,hasTopic,exactSubject,searchScore,matches,filtered,safeUrl,citation};if(typeof module!=='undefined')module.exports=api;else root.Catalogue=api;
})(typeof globalThis!=='undefined'?globalThis:this);
