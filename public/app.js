'use strict';
const $=id=>document.getElementById(id), C=Catalogue;
const escape=s=>String(s??'').replace(/[&<>"']/g,v=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[v]));
const icons={'Scripture':'▤','Magisterium':'✛','Councils':'◈','Fathers':'▣','Doctors & theology':'◇','Spirituality':'☼','Canon law':'§','Apologetics':'◉','Research & archives':'▥','Audio & video':'▶'};
const state={query:'',...Object.fromEntries(C.dimensions.map(d=>[d.key,[]])),featured:false,sort:'relevance',page:1,view:'grid'};
const facetUI={};let currentFacets={},typingTime=0,lastResultCount=0,loaded=false;
let hostedEditions=[], catalogue=[],all=[],mode='catalogue',timer,detailId=null,detailReturn=null;const pageSize=18;
const portal={
 'Aquinas English Archive':'https://isidore.co/aquinas/','Internet Archive':'https://archive.org/','Project Gutenberg':'https://www.gutenberg.org/','Institute of Catholic Culture':'https://instituteofcatholicculture.org/','Catholic Route':'https://catholicroute.com/','Church Fathers':'https://www.churchfathers.org/',
 'Augustinus.it':'https://www.augustinus.it/francese/index_lat.htm','Fordham Internet History Sourcebooks':'https://sourcebooks.fordham.edu/sbook1e.asp','Newman Reader':'https://www.newmanreader.org/works/index.html','Katholikon Orthodox Library':'https://katholikon.org/','Patristic Text Archive':'https://pta.bbaw.de/en','Syri.ac':'https://syri.ac/','Franciscan Tradition':'https://www.franciscantradition.org/digital-collections/','Pappas Patristic Institute':'https://www.pappaspatristicinstitute.com/links','Early Christian Writings':'https://www.earlychristianwritings.com/','Tertullian Project':'https://www.tertullian.org/fathers/',
 'Indulgences Library':'https://indulgenceslibrary.com/','HistoricalChristian.Faith':'https://www.historicalchristian.faith/doctrine/','Catholic Culture':'https://www.catholicculture.org/culture/library/','Papal Encyclicals Online':'https://www.papalencyclicals.net/','Early Christian Writings':'https://www.earlychristianwritings.com/','Tertullian Project':'https://www.tertullian.org/fathers/','FishEaters':'https://www.fisheaters.com/',
 'Vatican':'https://www.vatican.va/archive/index.htm','USCCB':'https://bible.usccb.org/','New Advent':'https://www.newadvent.org/','CCEL':'https://www.ccel.org/','Corpus Thomisticum':'https://www.corpusthomisticum.org/','DCO':'https://web.documentacatholicaomnia.eu/','YouTube':'https://www.youtube.com/','Catholic Answers':'https://www.catholic.com/','Thomistic Institute':'https://thomisticinstitute.org/','Vatican News':'https://www.vaticannews.va/en.html','Word on Fire':'https://www.wordonfire.org/','Hanover College':'https://history.hanover.edu/early/TRENT.html','Order of St. Benedict':'https://www.archive.osb.org/rb/','IARCCUM':'https://iarccum.org/','Roman Missal':'https://www.romanmissal.org/'
};
function notify(s){const t=$('toast');t.textContent=s;t.hidden=false;clearTimeout(timer);timer=setTimeout(()=>t.hidden=true,3200);}
function updateUrl(behavior='push'){
 const p=C.writeState(state,mode),next=location.pathname+(p.size?'?'+p.toString():'')+location.hash;
 if(next!==location.pathname+location.search+location.hash)history[behavior==='replace'?'replaceState':'pushState'](null,'',next);
}
function onChange(behavior='push',resetPage=true){if(resetPage)state.page=1;if(behavior!=='typing')typingTime=0;render();if(behavior==='typing'){const now=Date.now();updateUrl(now-typingTime<900?'replace':'push');typingTime=now;}else updateUrl(behavior);}
function readUrl(){const parsed=C.readState(location.search);for(const {key} of C.dimensions)state[key]=parsed[key];for(const k of ['query','featured','sort','view','page'])state[k]=parsed[k];mode=parsed.mode;$('search').value=state.query;$('featured-only').checked=state.featured;$('sort').value=state.sort;applyMode();return parsed.resource;}
function applyMode(){$('catalogue').hidden=mode==='sources';$('sources').hidden=mode!=='sources';for(const k of ['catalogue','sources']){$('nav-'+k).classList.toggle('navactive',mode===k);$('nav-'+k).setAttribute('aria-pressed',String(mode===k));}}
function toggleFacet(key,label){if(!C.dimensions.some(d=>d.key===key))return;let current=C.selections(state[key]);const normalized=C.normal(label);state[key]=current.some(v=>C.normal(v)===normalized)?current.filter(v=>C.normal(v)!==normalized):[...current,label];onChange();}
function addFacet(key,label){if(!C.selections(state[key]).some(v=>C.normal(v)===C.normal(label))){state[key]=[...C.selections(state[key]),label];onChange();}}
const smallScreen=()=>window.matchMedia('(max-width: 850px)').matches;
function moveTo(el,focus=false){if(!el)return;if(focus)el.focus({preventScroll:true});el.scrollIntoView({behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth',block:'start'});}
function setMobileFilters(open,moveFocus=false){
 $('filters').classList.toggle('open',open);
 for(const id of ['mobile-filters','result-filters'])$(id).setAttribute('aria-expanded',String(open));
 if(moveFocus&&smallScreen())moveTo(open?$('filter-title'):$('result-title'),true);
}
function dismissMobileFilters(){if(smallScreen()&&$('filters').classList.contains('open')){setMobileFilters(false,true);return true;}return false;}
function verification(r){if(/Actual source bytes and provider SHA1\/MD5 verified/i.test(r.metadata_verification||''))return 'Source file & edition verified';if(/Actual .* PDF checked against provider MD5 and SHA1/i.test(r.metadata_verification||''))return 'Edition checked; linked only';if(r.metadata_verification==='Live publisher index + destination HTTP 200 and HTML title')return 'Publisher index & destination checked';if(/destination not (?:yet )?checked/i.test(r.metadata_verification||''))return 'Publisher index confirmed; destination unchecked';return 'Curated resource link';}
function rebuild(){all=catalogue.map(r=>({...r,verification:verification(r)}));populate();renderSources();render();}
function populate(){$('stat-total').textContent=all.length;$('stat-sources').textContent=new Set(catalogue.map(r=>r.source)).size;}
function setMode(m,update=true){mode=m;applyMode();if(update)onChange();if(m==='sources'){renderSources();moveTo($('sources'));}}
function setQuery(q,behavior='push',scroll=true){state.query=q;$('search').value=q;if(mode==='sources')setMode('catalogue',false);onChange(behavior);if(scroll)moveTo($('result-title'),true);}
function clearFilters(alsoQuery=true,update=true){for(const {key} of C.dimensions){state[key]=[];if(facetUI[key]){facetUI[key].term='';facetUI[key].expanded=false;const el=$('facet-search-'+key);if(el)el.value='';}}state.featured=false;$('featured-only').checked=false;if(alsoQuery){state.query='';$('search').value='';}if(update)onChange();}
function setupFacets(){
 $('facet-groups').innerHTML=C.dimensions.map(d=>'<details class="facet-group" id="facet-group-'+d.key+'" '+(d.open?'open':'')+'><summary><span>'+escape(d.plural)+'</span><span class="facet-selected" id="facet-selected-'+d.key+'" hidden>0</span></summary><div class="facet-body">'+(d.search?'<label class="sr-only" for="facet-search-'+d.key+'">Find '+escape(d.plural.toLowerCase())+'</label><input class="facet-search" type="search" id="facet-search-'+d.key+'" placeholder="Find '+escape(d.label.toLowerCase())+'…" autocomplete="off">':'')+'<div class="facet-options" id="facet-options-'+d.key+'" role="group" aria-label="'+escape(d.plural)+'"></div><button class="facet-more" id="facet-more-'+d.key+'" type="button" hidden></button></div></details>').join('');
 for(const d of C.dimensions){const key=d.key;facetUI[key]={term:'',expanded:false};const search=$('facet-search-'+key);if(search)search.addEventListener('input',()=>{facetUI[key].term=search.value;facetUI[key].expanded=false;renderFacet(key);});$('facet-more-'+key).addEventListener('click',()=>{facetUI[key].expanded=!facetUI[key].expanded;renderFacet(key);});}
 $('facet-groups').addEventListener('change',e=>{const el=e.target;if(el.matches('input[data-facet]'))toggleFacet(el.dataset.facet,el.value);});
}
function renderFacet(key){
 const d=C.dimensions.find(x=>x.key===key),ui=facetUI[key],rows=currentFacets[key]||[],selected=rows.filter(x=>x.selected),term=C.normal(ui.term);
 const matching=rows.filter(x=>x.selected||!term||C.normal(x.label).includes(term));
 const shown=matching.filter((x,i)=>x.selected||ui.expanded||i<Math.max(7,selected.length+4)||key==='category'||key==='date');
 const list=$('facet-options-'+key),more=$('facet-more-'+key),badge=$('facet-selected-'+key);
 const focused=document.activeElement?.matches('input[data-facet]')&&document.activeElement.dataset.facet===key?C.normal(document.activeElement.value):null;
 const scrollTop=list.scrollTop;
 badge.textContent=selected.length;badge.hidden=!selected.length;
 list.innerHTML=shown.length?shown.map(x=>'<label class="facet-option '+(x.selected?'checked':'')+(x.count===0?' zero':'')+'"><input type="checkbox" data-facet="'+key+'" value="'+escape(x.label)+'" '+(x.selected?'checked':'')+'><span class="facet-label">'+(key==='category'?'<span class="facet-icon" aria-hidden="true">'+(icons[x.label]||'▤')+'</span>':'')+escape(x.label)+'</span><span class="facet-count"><span class="sr-only">, matching resources: </span>'+x.count+'</span></label>').join(''):'<p class="facet-empty">No matching options.</p>';
 list.classList.toggle('expanded',ui.expanded);list.scrollTop=scrollTop;
 more.hidden=matching.length===shown.length&&!ui.expanded;more.textContent=ui.expanded?'Show fewer':'Show all '+matching.length;
 more.setAttribute('aria-expanded',String(ui.expanded));more.setAttribute('aria-controls','facet-options-'+key);
 if(focused){const target=[...list.querySelectorAll('input')].find(e=>C.normal(e.value)===focused);(target||$('facet-group-'+key).querySelector('summary')).focus({preventScroll:true});}
}
function renderFacets(){for(const {key} of C.dimensions)renderFacet(key);}
function render(){
 const snapshot=C.faceted(all,state),shown=snapshot.rows,subject=snapshot.subject;currentFacets=snapshot.facets;lastResultCount=shown.length;
 renderFacets();
 const count=C.dimensions.reduce((n,d)=>n+C.selections(state[d.key]).length,0)+Number(state.featured);
 $('filter-total').textContent=count;$('filter-total').hidden=!count;$('mobile-filters').textContent=count?'Filters ('+count+')':'Filters';
 $('show-results').textContent='Show '+shown.length+' result'+(shown.length===1?'':'s');
 $('result-title').textContent=state.category.length===1?state.category[0]:'Explore the library';
 $('result-count').textContent=shown.length+' resource'+(shown.length===1?'':'s')+(subject?' tagged “'+subject+'”':state.query?' matching “'+state.query+'”':'');
 const chips=C.dimensions.flatMap(d=>C.selections(state[d.key]).map(v=>'<button class="chip" data-chip="'+d.key+'" data-value="'+escape(v)+'" aria-label="Remove '+escape(d.label)+': '+escape(v)+'"><span class="chip-key">'+escape(d.label)+':</span> '+escape(v)+' <span aria-hidden="true">×</span></button>'));
 if(state.query)chips.unshift('<button class="chip" data-chip="query" aria-label="Remove search"><span class="chip-key">'+(subject?'Exact subject':'Search')+':</span> '+escape(subject||state.query)+' <span aria-hidden="true">×</span></button>');
 if(state.featured)chips.push('<button class="chip" data-chip="featured" aria-label="Remove recommended filter">Starting points <span aria-hidden="true">×</span></button>');
 $('active-chips').innerHTML=chips.join('')+(chips.length?'<button class="clear-chips" type="button" id="clear-chips">Clear all</button>':'');
 const pages=Math.max(1,Math.ceil(shown.length/pageSize));state.page=Math.min(state.page,pages);const start=(state.page-1)*pageSize;
 const span=shown.slice(start,start+pageSize);
 $('cards').classList.toggle('list',state.view==='list');$('grid').classList.toggle('selected',state.view==='grid');$('list').classList.toggle('selected',state.view==='list');$('grid').setAttribute('aria-pressed',state.view==='grid');$('list').setAttribute('aria-pressed',state.view==='list');
 $('cards').innerHTML=span.length?span.map(card).join(''):'<div class="empty"><h3>No matching resources</h3><p>Try a different spelling, broaden your filters, or explore the wider source collections below.</p><button id="empty-reset">Clear search and filters</button></div>';
 $('pagination').innerHTML=pages>1?'<button data-page="'+(state.page-1)+'" '+(state.page===1?'disabled':'')+'>Previous</button>'+Array.from({length:pages},(_,j)=>j+1).filter(n=>n===1||n===pages||Math.abs(n-state.page)<=2).map((n,j,ns)=>(j&&n-ns[j-1]>1?'<span aria-hidden="true">…</span>':'')+'<button aria-label="Page '+n+'" data-page="'+n+'" '+(state.page===n?'aria-current="page"':'')+'>'+n+'</button>').join('')+'<button data-page="'+(state.page+1)+'" '+(state.page===pages?'disabled':'')+'>Next</button>':'';
}
function hostedLinks(r){
 const idOk=id=>typeof id==='string'&&/^[a-z0-9][a-z0-9_-]{0,79}$/.test(id);
 return hostedEditions.filter(e=>e.format==='pdf'&&Array.isArray(e.related_catalogue_ids)&&e.related_catalogue_ids.includes(r.id)&&idOk(e.edition_id)).map(e=>{
  const eid=encodeURIComponent(e.edition_id),reader='/reading-room.html?edition='+eid,download='/archive/download/'+eid;
  // Only known local archive routes; remote, javascript and mismatched URLs cannot become new links.
  const readUrl=e.reader_url===reader?e.reader_url:reader,downloadUrl=e.download_url===download?e.download_url:download;
  const title=e.title||'Hosted edition';
  return '<span class="hosted-links" aria-label="'+escape(title)+'"><a class="booklink" href="'+escape(readUrl)+'" aria-label="Read PDF: '+escape(title)+'">Read PDF</a> <a class="booklink" href="'+escape(downloadUrl)+'" aria-label="Download PDF: '+escape(title)+'">Download PDF</a></span>';
 }).join('');
}
function card(r){const url=C.safeUrl(r.url),activeSubjects=[C.exactSubject(all,state.query),...C.selections(state.topic)].map(C.normal);if(!url)return '';const profile=C.profile(r),approval=profile.role===C.ROLE.teaching||profile.role===C.ROLE.law?' official':profile.role===C.ROLE.scripture?' scripture':'';
 return '<article class="card"><div class="card-top"><span class="type"><span class="type-icon" aria-hidden="true">'+(icons[r.category]||'▤')+'</span>'+escape(r.kind)+'</span></div><h3>'+escape(r.title)+'</h3><p class="meta">'+escape(r.author)+(r.year?' · '+escape(r.year):'')+' · '+escape(r.source)+'</p><p class="summary">'+escape(r.summary)+'</p><span class="authority'+approval+'">'+escape(profile.role)+'</span><span class="verification-badge">'+escape(r.verification||verification(r))+'</span><div class="tags">'+(r.topics||[]).slice().sort((a,b)=>Number(activeSubjects.includes(C.normal(b)))-Number(activeSubjects.includes(C.normal(a)))).slice(0,3).map(t=>'<button class="tag" data-topic="'+escape(t)+'">'+escape(t)+'</button>').join('')+'</div><div class="card-bottom"><a class="open" href="'+escape(url)+'" target="_blank" rel="noopener">'+(['Video','Channel','Audio','Media','Course'].includes(r.kind)?'Watch / listen':'Open source')+'</a><button class="record" data-record="'+escape(r.id)+'">Details & citation</button><a class="booklink" href="bookshelf.html?add='+encodeURIComponent(r.id)+'">Add to bookshelf</a>'+hostedLinks(r)+'</div></article>';
}
function renderSources(){const pinned=['CCEL','New Advent','Indulgences Library','HistoricalChristian.Faith','Institute of Catholic Culture','Catholic Route','Church Fathers'];const sources=[...pinned,...[...new Set(catalogue.map(r=>r.source))].filter(s=>!pinned.includes(s)).sort()];$('source-cards').innerHTML=sources.map(s=>{const list=catalogue.filter(r=>r.source===s),link=portal[s]||list[0]?.url,description=list.find(r=>r.kind==='Archive'&&r.source===s)?.summary||list.find(r=>r.url===link)?.summary||'Explore the complete source and its collections.',display={'CCEL':'Christian Classics Ethereal Library (CCEL)','Indulgences Library':'Catholic Works & Prayers','HistoricalChristian.Faith':'Doctrine Across Time — Index','Institute of Catholic Culture':'Catholic Adult Education — Institute of Catholic Culture'}[s]||s;return '<article class="source-card"><p class="eyebrow">SOURCE COLLECTION</p><h3>'+escape(display)+'</h3><p>'+escape(description)+'</p><p>'+list.length+' indexed resource'+(list.length!==1?'s':'')+'</p>'+(list.length?'<button data-source="'+escape(s)+'">Browse catalogue</button> ':'')+'<a href="'+escape(C.safeUrl(link)||'#')+'" target="_blank" rel="noopener">Visit source</a></article>';}).join('');}
function profileMarkup(r){
 const p=C.profile(r);
 const item=(c,edition)=>{const local=edition&&Number.isInteger(c.start)?'/reading-room.html?edition='+encodeURIComponent(edition.edition_id)+'&page='+c.start:null;const url=local||C.safeUrl(c.url);
 const title=url?'<a href="'+escape(url)+'"'+(local?'':' target="_blank" rel="noopener noreferrer"')+'>'+escape(c.title)+'</a>':escape(c.title);
 return '<li><strong>'+title+'</strong><span class="source-component-role">'+escape(c.role)+(c.language?' · '+escape(c.language):'')+'</span><p>'+escape(c.note)+'</p></li>';};
 const edition=hostedEditions.find(e=>e.related_catalogue_ids?.includes(r.id)&&C.editionProfile(e,null));
 const reviewed=C.reviewedPassages(r,hostedEditions);
 const reviewedMarkup=reviewed.length?'<h4>Relevant passages in our Reading Room</h4><p>Viewer pages in the exact reviewed edition. This is a historical OCR-derived text; verify quotations against the original scan.</p><ul>'+reviewed.map(c=>'<li><strong><a href="'+escape(c.url)+'">'+escape(c.title)+' (PDF page '+escape(c.page)+')</a></strong><p>'+escape(c.note)+'</p></li>').join('')+'</ul>':'';

 return '<section class="source-profile"><h3>How to read this source</h3><p class="source-profile-basis">'+escape(p.basis)+'</p><p>'+escape(p.note)+'</p>'+
 (p.components.length?'<h4>Parts of this source</h4><ul>'+p.components.map(c=>item(c,edition)).join('')+'</ul>':'')+
 (p.comparison.length?'<h4>Related comparison source</h4><ul>'+p.comparison.map(c=>item(c,null)).join('')+'</ul>':'')+reviewedMarkup+'</section>';
}
function openDetails(id,opener=null){let r=all.find(v=>v.id===id);if(!r)return;detailId=id;detailReturn=opener;const fields=[['Author / organization',r.author],['Source',r.source],['Historical era',r.era],['Format',r.kind],['Recorded authority',r.authority],['Evidence / source role',C.profile(r).role],['Language',r.language],['Access',r.access],['Year',r.year||'Not specified'],['Link verification',r.metadata_verification||r.verification||verification(r)],['Edition / translation',r.edition||'See linked source']];$('detail-content').innerHTML='<h2 id="detail-title" tabindex="-1">'+escape(r.title)+'</h2><p>'+escape(r.summary)+'</p><div class="detail-meta">'+fields.map(([k,v])=>'<div><span>'+k+'</span><strong>'+escape(v)+'</strong></div>').join('')+'</div>'+(C.safeUrl(r.source_index)?'<p><a href="'+escape(C.safeUrl(r.source_index))+'" target="_blank" rel="noopener">Publisher source index</a></p>':'')+profileMarkup(r)+'<div id="detail-citation"></div><div class="detail-actions"><a class="primary" href="'+escape(C.safeUrl(r.url))+'" target="_blank" rel="noopener">Open original</a><a class="button" href="bookshelf.html?add='+encodeURIComponent(r.id)+'">Add to bookshelf</a><button data-share="'+escape(id)+'">Copy record link</button>'+hostedLinks(r)+'</div>';if($('detail-citation'))BCLCitation.mount($('detail-citation'),r);if(!$('details').open)$('details').showModal();$('detail-title')?.focus({preventScroll:true});}
async function copy(s){try{await navigator.clipboard.writeText(s);notify('Copied to clipboard');}catch{notify('Clipboard unavailable. Select and copy the citation manually.');}}
document.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;const d=b.dataset;
 if(d.query){setQuery(d.query);}else if(d.topic){addFacet('topic',d.topic);}
 else if(d.record)openDetails(d.record,b);
 else if(d.page){state.page=Number(d.page);onChange('push',false);moveTo($('result-title'),true);}
 else if(d.chip){if(d.chip==='featured'){state.featured=false;$('featured-only').checked=false;onChange();}else if(d.chip==='query'){state.query='';$('search').value='';onChange();}else toggleFacet(d.chip,d.value);const next=$('active-chips').querySelector('button');(next||$('result-count')).focus({preventScroll:true});}
 else if(d.source){clearFilters(true,false);state.source=[d.source];setMode('catalogue');moveTo($('result-title'),true);}
 else if(d.close){$(d.close).close();}
 else if(d.copy){const r=all.find(x=>x.id===d.copy);if(r)copy(C.citation(r));}
 else if(d.share){copy(location.origin+location.pathname+'?resource='+encodeURIComponent(d.share));}
 else if(b.id==='empty-reset'||b.id==='clear-chips'){clearFilters();moveTo($('result-title'),true);}
});
$('searchform').addEventListener('submit',e=>{e.preventDefault();setQuery($('search').value);});
$('search').addEventListener('input',()=>setQuery($('search').value,'typing',false));
$('sort').addEventListener('change',()=>{state.sort=$('sort').value;onChange();});
$('featured-only').addEventListener('change',()=>{state.featured=$('featured-only').checked;onChange();});
$('clear-filters').onclick=()=>clearFilters();
$('grid').onclick=()=>{state.view='grid';onChange('push',false);};$('list').onclick=()=>{state.view='list';onChange('push',false);};
$('nav-catalogue').onclick=()=>setMode('catalogue');$('nav-sources').onclick=()=>setMode('sources');
for(const id of ['mobile-filters','result-filters'])$(id).onclick=()=>{if(mode==='sources')setMode('catalogue');setMobileFilters(!$('filters').classList.contains('open'),true);};
$('show-results').onclick=()=>setMobileFilters(false,true);
$('filters').addEventListener('keydown',e=>{if(e.key==='Escape'&&dismissMobileFilters())e.preventDefault();});
window.addEventListener('popstate',()=>{if(!loaded)return;typingTime=0;const resource=readUrl();if($('details').open)$('details').close();render();if(resource)openDetails(resource);});
$('details').addEventListener('close',()=>{if($('details').open)return;detailId=null;const opener=detailReturn;detailReturn=null;(opener?.isConnected?opener:$('result-title')).focus({preventScroll:true});});
(async()=>{const legacy=new URLSearchParams(location.search);if(legacy.get('saved')==='1'||legacy.get('mode')==='saved'){location.replace('/bookshelf.html');return;}try{const res=await fetch('catalog.json');if(!res.ok)throw new Error('load');catalogue=await res.json();try{const v=await (await fetch('catalogue-status.json')).json();$('verification-overview').textContent=v.index_confirmed_only+' links verified at publisher index (individual destinations not yet checked); '+v.destination_checked+' links additionally passed destination or specific edition checks. '+(v.source_file_verified||0)+' source files passed whole-file and edition review. Other entries are curated reference links. See each record for its evidence.';$('pending-overview').textContent=v.pending_review+' candidate records remain in editorial review and are excluded from the public catalogue.';}catch{}try{const archive=await (await fetch('/api/reading-room')).json();hostedEditions=Array.isArray(archive.editions)?archive.editions:[];}catch{}setupFacets();$('result-count').tabIndex=-1;const resource=readUrl();rebuild();loaded=true;if(resource)openDetails(resource);}catch{$('result-count').textContent='Catalogue could not be loaded. Refresh to try again.';}})();
