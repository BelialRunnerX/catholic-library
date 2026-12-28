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
 $('pdf-viewer').hidden=true;$('rr-native').hidden=false;$('rr-pdf').src='/archive/pdf/'+id;
 $('rr-pdf-fallback').hidden=false;$('rr-pdf-fallback').textContent='If your device cannot embed the PDF, select Download PDF or Open PDF separately.';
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
 for(let rid of r.related_catalogue_ids||[]){if(typeof rid==='string')$('rr-actions').append(link('Related catalogue work (other edition)','/catalogue.html?resource='+encodeURIComponent(rid)));}
 try{const viewer=await import('/pdf-reader.mjs');await viewer.startPdfReader(id);}catch(err){console.warn('PDF viewer unavailable:',err?.message);fallbackPDF(id);}
}
for(const id of ['rr-search','rr-subject','rr-format'])$(id).addEventListener(id==='rr-search'?'input':'change',render);
(async()=>{try{let data=await fetchJSON('/api/reading-room');editions=(data.editions||[]).filter(r=>r.format==='pdf'&&validId(r.edition_id));const subjects=[...new Set(editions.flatMap(r=>r.subjects))].sort();for(let s of subjects){let o=el('option',s);o.value=s;$('rr-subject').append(o);}let params=new URLSearchParams(location.search);$('rr-search').value=params.get('q')||'';render();if(params.has('edition'))await openEdition(params.get('edition'));}catch{$('rr-count').textContent='Reading room temporarily unavailable.';}})();
