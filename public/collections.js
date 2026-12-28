'use strict';
// These are exact, reviewed catalogue credit variants, not fuzzy identity guesses.
// Historical/disputed and co-author credits remain separate in the complete index.
const groups=[
 ['Scripture','▤','The Bible, biblical studies, and commentary on sacred Scripture.'],['Fathers','◈','Early Christian writings, patristic editions, and scholarship on the Church Fathers.'],['Magisterium','✛','Papal encyclicals, apostolic letters and other official Church documents.'],['Councils','§','Conciliar documents, canons, decrees and historical council editions.'],['Doctors & theology','◇','Theologians, Doctors of the Church, scholastic works and philosophical studies.'],['Spirituality','☼','Prayer, devotional works, spiritual theology and the lives of saints.'],['Canon law','§','The legal tradition of the Church, legislation, commentaries and related sources.'],['Apologetics','◉','Works defending and explaining the Catholic faith.'],['Research & archives','▥','Historical sources, academic research, reference tools, archives and other aids.'],['Audio & video','▶','Lectures, educational media and resources available to watch or listen to.']
];
const eras=['Biblical','Patristic','Medieval','Early modern','Modern','Contemporary','Cross-era'];
const people=[
 ['St. Augustine of Hippo','Father · Doctor',['St. Augustine','Augustine, Saint, Bishop of Hippo','Augustine, of Hippo, Saint, 354-430','Saint Augustine (Bishop of Hippo.)']],
 ['St. John Chrysostom','Father · Doctor',['St. John Chrysostom','John Chrysostom','Saint John Chrysostom','John Chrysostom, Saint, d. 407','John Chrysostom, Saint, -407','John Chrysostom, Saint, -407, author','John Chrysostom, Saint, d. 407. Homilies on the Gospel of Saint Matthew. Armenian & Greek. Selections']],
 ['St. Athanasius','Father · Doctor',['St. Athanasius','Athanasius','Athanasius santo ; patriarca di Alessandria','Athanasius, Saint, Patriarch of Alexandria, d. 373','Athanasius, Saint, Patriarch of Alexandria, -373']],
 ['St. Irenaeus of Lyons','Father · Doctor',['St. Irenaeus','St. Irenaeus of Lyons','Irenaeus of Lyons']],
 ['St. Cyprian of Carthage','Father',['St. Cyprian of Carthage','Cyprian, Saint, Bishop of Carthage']],
 ['St. Jerome','Father · Doctor',['St. Jerome','Jerome, Saint, -419 or 420, author']],
 ['St. Ambrose of Milan','Father · Doctor',['St. Ambrose','Ambrose, Saint, Bishop of Milan, approximately 340-397']],
 ['St. Basil the Great','Father · Doctor',['St. Basil the Great','Basil, Saint, Bishop of Caesarea, approximately 329-379']],
 ['St. Gregory of Nazianzus','Father · Doctor',['St. Gregory Nazianzen','St. Gregory of Nazianzus']],
 ['St. Gregory of Nyssa','Father',['St. Gregory of Nyssa','St Gregory of Nyssa','Gregory, of Nyssa, Saint, approximately 335-approximately 394']],
 ['St. Ephrem the Syrian','Father · Doctor',['St. Ephrem the Syrian']],
 ['St. Maximus the Confessor','Father',['St. Maximus the Confessor']],
 ['St. Cyril of Alexandria','Father · Doctor',['St. Cyril of Alexandria']],
 ['St. Cyril of Jerusalem','Father · Doctor',['St. Cyril of Jerusalem']],
 ['St. Leo the Great','Father · Doctor',['Pope St. Leo the Great']],
 ['St. Gregory the Great','Father · Doctor',['Pope St Gregory the Great','Pope St. Gregory the Great','St. Gregory the Great','Gregory I, Pope, approximately 540-604']],
 ['St. Ignatius of Antioch','Father',['St. Ignatius of Antioch','Ignatius of Antioch']],
 ['St. Justin Martyr','Father',['St. Justin Martyr','Justin Martyr']],
 ['Tertullian','Early Christian writer',['Tertullian']],
 ['Origen','Early Christian writer',['Origen']],
 ['St. Benedict of Nursia','Monastic tradition',['St. Benedict of Nursia']],
 ['St. Thomas Aquinas','Doctor',['St. Thomas Aquinas','St Thomas Aquinas','Thomas Aquinas','Thomas, Aquinas, Saint, 1225?-1274']],
 ['St. Bonaventure','Doctor',['St. Bonaventure','Bonaventure','Bonaventure, Saint, Cardinal, ca. 1217-1274','Bonaventure, Saint, Cardinal, approximately 1217-1274']],
 ['St. Anselm of Canterbury','Doctor',['St. Anselm of Canterbury','Anselm, Saint, Archbishop of Canterbury','Anselm, Saint, Archbishop of Canterbury, 1033-1109']],
 ['St. Bernard of Clairvaux','Doctor',['St. Bernard of Clairvaux','Bernard, of Clairvaux, Saint, 1090 or 1091-1153','Bernard, of Clairvaux, Saint, 1090 or 91-1153']],
 ['St. Teresa of Ávila','Doctor',['St. Teresa of Ávila','Teresa, of Avila, Saint, 1515-1582']],
 ['St. John of the Cross','Doctor',['St. John of the Cross','John of the Cross, Saint, 1542-1591']],
 ['St. Francis de Sales','Doctor',['St. Francis de Sales','Francis, de Sales, Saint, 1567-1622']],
 ['St. Alphonsus Liguori','Doctor',['St. Alphonsus Liguori',"Liguori, Alfonso Maria de', Saint, 1696-1787","Liguori, Alfonso Maria de'","Liguori, Alfonso Maria de, Saint, 1696-1787"]],
 ['St. John Henry Newman','Doctor',['St. John Henry Newman','Newman, John Henry, 1801-1890','Newman, John Henry, Saint, 1801-1890']],
 ['St. Ignatius of Loyola','Spiritual tradition',['St. Ignatius of Loyola','Ignatius of Loyola, Saint','Ignatius, of Loyola, Saint, 1491-1556']],
 ['Benedict XVI','Pope',['Benedict XVI']], ['Leo XIII','Pope',['Leo XIII']], ['St. John Paul II','Pope',['St. John Paul II']]
];
const earlyCouncils=[['r098','Nicaea I · 325'],['r099','Constantinople I · 381'],['r100','Ephesus · 431'],['r101','Chalcedon · 451'],['r102','Constantinople II · 553'],['r103','Constantinople III · 680–681'],['r104','Nicaea II · 787']];
const laterCouncils=[
 ['Fourth Council of Constantinople','Constantinople IV · 869–870'],['First Lateran Council','Lateran I · 1123'],['Second Lateran Council','Lateran II · 1139'],['Third Lateran Council','Lateran III · 1179'],['Fourth Lateran Council','Lateran IV · 1215'],['First Council of Lyons','Lyons I · 1245'],['Second Council of Lyons','Lyons II · 1274'],['Council of Vienne','Vienne · 1311–1312'],['Council of Constance','Constance · 1414–1418'],['Council of Basel–Ferrara–Florence','Basel–Ferrara–Florence · 1431–1445',['Council of Florence']],['Fifth Lateran Council','Lateran V · 1512–1517'],['Council of Trent','Trent · 1545–1563'],['First Vatican Council','Vatican I · 1869–1870'],['Second Vatican Council','Vatican II · 1962–1965']
];
const C=typeof module==='object'&&module.exports?require('./catalog-utils.js'):window.Catalogue;
const normal=C.normal;
function catalogueURL(filters){const p=new URLSearchParams();for(const [key,v] of Object.entries(filters))for(const s of Array.isArray(v)?v:[v])p.append(key,s);return '/catalogue?'+p;}
function buildDirectory(records){
 const counts={category:new Map(),era:new Map(),author:new Map()};
 for(const r of records)for(const key of Object.keys(counts)){const label=String(r[key]||'').trim(),id=normal(label);if(!id)continue;const item=counts[key].get(id)||{label,count:0,eras:new Set()};item.count++;if(r.era)item.eras.add(r.era);counts[key].set(id,item);}
 const by=(key,value)=>counts[key].get(normal(value))?.count||0;
 const authors=[...counts.author.values()].sort((a,b)=>a.label.localeCompare(b.label,'en',{sensitivity:'base'}));
 const featured=people.map(([label,role,variants])=>{const keys=[...new Set(variants.map(normal))];const values=keys.filter(k=>counts.author.has(k)).map(k=>counts.author.get(k).label);return {label,role,values,count:values.reduce((n,v)=>n+by('author',v),0)};}).filter(x=>x.count);
 const councils=earlyCouncils.flatMap(([id,label])=>records.some(r=>r.id===id&&r.category==='Councils')?[{label,count:1,href:catalogueURL({resource:id})}]:[]);
 for(const [author,label,additional=[]] of laterCouncils){const variants=[author,...additional];const count=records.filter(r=>r.category==='Councils'&&variants.some(a=>normal(a)===normal(r.author))).length;if(count)councils.push({label,count,href:catalogueURL({category:'Councils',author:variants})});}
 return {by,authors,featured,councils};
}
function findAuthors(directory,query='',era=''){const tokens=normal(query).split(' ').filter(Boolean);return directory.authors.filter(a=>(!era||a.eras.has(era))&&tokens.every(t=>normal(a.label).includes(t)));}
if(typeof module==='object'&&module.exports)module.exports={buildDirectory,findAuthors,catalogueURL,people,eras};
if(typeof document!=='undefined'){
 const create=(tag,text,cls)=>{let e=document.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e;};
 const el=id=>document.getElementById(id);
 function link(filters,cls){const e=create('a',null,cls);e.href=catalogueURL(filters);return e;}
 function small(label,count,filters,detail){const a=link(filters,'collection-small');a.append(create('strong',label));if(detail)a.append(create('span',detail,'collection-role'));a.append(create('span',count.toLocaleString()+' resource'+(count===1?'':'s')+' →'));return a;}
 function render(records){
  const d=buildDirectory(records);
  const cards=el('collection-cards');cards.replaceChildren();
  for(const [title,icon,desc] of groups){const a=link({category:title},'entry-card');const symbol=create('span',icon,'entry-symbol');symbol.setAttribute('aria-hidden','true');a.append(symbol,create('span',d.by('category',title).toLocaleString()+' resources','collection-count'),create('h3',title),create('p',desc),create('span','Browse collection →','entry-link'));cards.append(a);}
  el('era-cards').replaceChildren(...eras.filter(x=>d.by('era',x)).map(x=>small(x,d.by('era',x),{era:x})));
  el('father-cards').replaceChildren(...d.featured.filter(p=>p.role.includes('Father')||p.role==='Early Christian writer').map(p=>small(p.label,p.count,{author:p.values},p.role)));
  el('doctor-cards').replaceChildren(...d.featured.filter(p=>p.role.includes('Doctor')).map(p=>small(p.label,p.count,{author:p.values},p.role)));
  el('other-author-cards').replaceChildren(...d.featured.filter(p=>!p.role.includes('Father')&&!p.role.includes('Doctor')&&p.role!=='Early Christian writer').map(p=>small(p.label,p.count,{author:p.values},p.role)));
  el('council-cards').replaceChildren(...d.councils.map(c=>{const a=create('a',null,'collection-small');a.href=c.href;a.append(create('strong',c.label),create('span',c.count+' indexed resource'+(c.count===1?'':'s')+' →'));return a;}));
  el('collection-status').textContent=records.length.toLocaleString()+' catalogue records organised into '+groups.length+' collections.';
  const query=el('author-query'),era=el('author-era'),sort=el('author-sort'),previous=el('author-prev'),next=el('author-next');let page=1;const size=30;
  const eraDirectories=new Map();
  for(const x of eras.filter(x=>d.by('era',x)))era.append(new Option(x,x));
  function refresh(){const found=findAuthors(d,query.value,era.value);
   if(era.value&&!eraDirectories.has(era.value))eraDirectories.set(era.value,buildDirectory(records.filter(r=>r.era===era.value)));
   const countsInEra=era.value?eraDirectories.get(era.value):d;
   if(sort.value==='count')found.sort((a,b)=>countsInEra.by('author',b.label)-countsInEra.by('author',a.label)||a.label.localeCompare(b.label,'en',{sensitivity:'base'}));
   const pages=Math.max(1,Math.ceil(found.length/size));page=Math.max(1,Math.min(page,pages));
   const shown=found.slice((page-1)*size,page*size);
   // Counts and destination must agree when historical period is selected.
   el('author-directory').replaceChildren(...shown.map(a=>small(a.label,countsInEra.by('author',a.label),{author:a.label,...(era.value?{era:era.value}:{})})));
   el('author-status').textContent=found.length.toLocaleString()+' author or credited names · Page '+page+' of '+pages;
   previous.disabled=page===1;next.disabled=page===pages;el('author-empty').hidden=found.length>0;
  }
  for(const e of [query,era,sort])e.addEventListener(e===query?'input':'change',()=>{page=1;refresh();});
  previous.addEventListener('click',()=>{page--;refresh();});next.addEventListener('click',()=>{page++;refresh();});
  refresh();
 }
 (async()=>{try{const r=await fetch('/catalog.json');if(!r.ok)throw Error();const rows=await r.json();if(!Array.isArray(rows))throw Error();render(rows);}catch{el('collection-status').textContent='Collections are temporarily unavailable. You can still search the catalogue directly.';el('author-status').textContent='Author index unavailable. Try refreshing.';}})();
}
