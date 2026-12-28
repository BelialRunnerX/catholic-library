'use strict';
const $=id=>document.getElementById(id),C=Catalogue;
let editions=[];
const el=(tag,txt)=>{let e=document.createElement(tag);if(txt!=null)e.textContent=String(txt);return e;};
const link=(text,url)=>{let a=el('a',text);a.href=url;return a;};
const external=(text,url)=>{const safe=C.safeUrl(url);if(!safe)return null;let a=link(text,safe);a.target='_blank';a.rel='noopener noreferrer';return a;};
const validId=s=>typeof s==='string'&&/^[a-z0-9][a-z0-9_-]{0,79}$/.test(s);
const label=r=>r.kind==='original-scan'?'Original historical scan':'Typeset historical text';
async function fetchJSON(url){let r=await fetch(url);if(!r.ok)throw Error('Unavailable');return r.json();}
function render(){
 const q=C.normal($('rr-search').value),subject=C.normal($('rr-subject').value),kind=$('rr-format').value;
 const detected=editions.some(r=>r.subjects.some(t=>C.normal(t)===q))&&q;
 let rows=editions.filter(r=>(!kind||r.kind===kind)&&(!subject||r.subjects.some(t=>C.normal(t)===subject))&&(!q||(detected?r.subjects.some(t=>C.normal(t)===q):q.split(' ').every(t=>C.normal([r.title,r.author,r.translator_editor,r.publication,r.subjects.join(' ')].join(' ')).includes(t)))));
 $('rr-count').textContent=rows.length+' available historical PDF'+(rows.length===1?'':'s')+(detected?' · exact subject':'');
 $('rr-books').replaceChildren();
 if(!rows.length){$('rr-books').append(el('p',editions.length?'No matching editions.':'Hosted PDFs are not currently available. The public link catalogue remains open.'));return;}
 for(let r of rows){if(!validId(r.edition_id))continue;let card=el('article');card.className='rr-book';
 const note=el('p',r.reading_note||'');note.className='rr-note';
 const actions=el('div');actions.className='rr-card-actions';
 actions.append(link('Read PDF','/reading-room.html?edition='+encodeURIComponent(r.edition_id)),link('Download PDF','/archive/download/'+encodeURIComponent(r.edition_id)));
 card.append(el('p','PDF · '+r.publication_year+' · '+label(r)),el('h3',r.title),el('p',r.author),el('p',r.translator_editor||''),el('p',r.subjects.join(' · ')),note,actions);$('rr-books').append(card);}
}
function fallbackPDF(id){
 $('pdf-viewer').hidden=true;$('rr-native').hidden=false;const p=Number(new URLSearchParams(location.search).get('page'));$('rr-pdf').src='/archive/pdf/'+id+(Number.isInteger(p)&&p>0?'#page='+p:'');
 $('rr-pdf-fallback').hidden=false;$('rr-pdf-fallback').textContent='If your device cannot embed the PDF, select Download PDF or Open PDF separately.';
}
function mountSourceContext(section,r,id){
 const prof=C.editionProfile(r,null);if(!prof||!section)return ()=>{};
 section.hidden=false;section.replaceChildren(el('h3','Mixed historical edition'),el('p',prof.note));
 const context=el('p','Select a page to identify its source section.');context.setAttribute('role','status');section.append(context);
 const parts=el('ul');for(const c of prof.components){const li=el('li');const a=link(c.title,'/reading-room.html?edition='+encodeURIComponent(id)+'&page='+c.start);li.append(a,el('span',' · '+c.role+' · '+c.language+' · PDF pages '+c.start+'–'+c.end));parts.append(li);}section.append(parts);
 return n=>{const cur=C.editionProfile(r,n)?.component;context.textContent=cur?'Current PDF section: '+cur.title+' — '+cur.role+' ('+cur.language+'). '+cur.note:'Current page has no reviewed source section.';};
}
async function openEdition(id){
 if(!validId(id))return;let r;
 try{r=await fetchJSON('/api/reading-room/'+id);}catch{$('rr-count').textContent='The requested PDF is not available.';return;}
 if(r.format!=='pdf'){ $('rr-count').textContent='This PDF is not available.';return; }
 $('reader').hidden=false;$('edition-list').hidden=true;
 document.title=r.title+' — Benedict’s Catholic Library';
 $('rr-kind').textContent=label(r);$('rr-title').textContent=r.title;$('rr-author').textContent=r.author;
 for(const [name,key] of [['Translator/editor','translator_editor'],['Edition/publication','publication'],['Year','publication_year'],['Language','language'],['Rights','rights'],['Rights evidence','rights_evidence'],['Reading note','reading_note'],['Hosting review','hosting_review'],['Verified on','verified_at'],['PDF SHA-256','sha256'],['Original source SHA-256','source_sha256']])if(r[key])$('rr-meta').append(el('p',name+': '+r[key]));
 const note=el('p',r.reading_note||'');note.className='rr-note';$('rr-actions').append(note);
 const d=link('Download PDF','/archive/download/'+id);d.className='primary';$('rr-actions').append(d,link('Open PDF separately','/archive/pdf/'+id));
 for(const [name,key] of [['Original source','source_item'],['Source rights notice','source_license']]){const a=external(name,r[key]);if(a)$('rr-actions').append(a);}
 for(let rid of r.related_catalogue_ids||[]){if(typeof rid==='string')$('rr-actions').append(link('Related catalogue work (other edition)','/catalogue?resource='+encodeURIComponent(rid)));}
 const updateSource=mountSourceContext($('rr-source-profile'),r,id);
 const citation=BCLCitation.mount($('rr-citation'),r,{hosted:true});
 const updatePage=n=>{citation.setPage(n);updateSource(n);};
 try{const viewer=await import('/pdf-reader.mjs');await viewer.startPdfReader(id,r,updatePage);}catch(err){console.warn('PDF viewer unavailable:',err?.message);fallbackPDF(id);}
}
let searchGeneration=0,searchController=null;
async function searchArchiveText(){
 const q=$('archive-text-query').value.trim(),output=$('archive-text-results'),status=$('archive-text-status');if(!q)return;
 if(searchController)searchController.abort();searchController=new AbortController();const serial=++searchGeneration;
 status.textContent='Searching indexed pages…';output.replaceChildren();
 const params=new URLSearchParams({q,phrase:String($('archive-text-phrase').checked)});const edition=$('archive-text-edition').value;if(edition)params.set('edition',edition);
 try{
  const response=await fetch('/api/text-search?'+params,{signal:searchController.signal});const data=await response.json();if(serial!==searchGeneration)return;if(!response.ok)throw Error(data.error||'Search unavailable');
  if(!data.available){status.textContent='The text index is being built or is temporarily unavailable. You can still search titles and open any available edition.';return;}
  status.textContent=data.results.length+' matching page'+(data.results.length===1?'':'s')+' shown · '+data.indexed_pages.toLocaleString()+' searchable pages across '+data.indexed_editions+' indexed editions · '+data.total_pdf_pages.toLocaleString()+' hosted pages with known pagination. Check the original page before quoting OCR.';
  for(const r of data.results){if(!validId(r.edition_id)||!Number.isInteger(r.page)||r.page<1)continue;const card=el('article');card.className='rr-passage';const meta=el('p',r.author+' · '+r.publication_year+' · PDF page '+r.page);meta.className='rr-note';const edition=editions.find(e=>e.edition_id===r.edition_id),part=C.editionProfile(edition,r.page)?.component;const quote=el('blockquote',r.excerpt);const read=link('Read page '+r.page,'/reading-room.html?edition='+encodeURIComponent(r.edition_id)+'&page='+r.page);card.append(el('h3',r.title),meta);if(part)card.append(el('p','Source section: '+part.title+' — '+part.role));card.append(quote,read);output.append(card);}
  if(!data.results.length)output.append(el('p','No matching passage. Try fewer words or turn off exact phrase.'));
 }catch(err){if(serial===searchGeneration&&err.name!=='AbortError')status.textContent=err.message||'Passage search temporarily unavailable.';}
}
$('archive-text-form').addEventListener('submit',e=>{e.preventDefault();searchArchiveText();});
for(const id of ['rr-search','rr-subject','rr-format'])$(id).addEventListener(id==='rr-search'?'input':'change',render);
(async()=>{try{let data=await fetchJSON('/api/reading-room');editions=(data.editions||[]).filter(r=>r.format==='pdf'&&validId(r.edition_id));const subjects=[...new Set(editions.flatMap(r=>r.subjects))].sort();for(let s of subjects){let o=el('option',s);o.value=s;$('rr-subject').append(o);}for(const row of [...editions].sort((a,b)=>a.title.localeCompare(b.title))){const o=el('option',row.title+' — '+row.author);o.value=row.edition_id;$('archive-text-edition').append(o);}let params=new URLSearchParams(location.search);$('rr-search').value=params.get('q')||'';render();if(params.has('edition'))await openEdition(params.get('edition'));else if(params.has('text')){$('archive-text-query').value=params.get('text');await searchArchiveText();}}catch{$('rr-count').textContent='Reading room temporarily unavailable.';}})();
