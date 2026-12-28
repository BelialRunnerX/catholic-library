'use strict';
const $=id=>document.getElementById(id),C=Catalogue;
let editions=[],current=null,page=1,pages=1,requestSerial=0;
const el=(tag,txt)=>{let e=document.createElement(tag);if(txt!=null)e.textContent=String(txt);return e;};
const link=(text,url)=>{let a=el('a',text);a.href=url;return a;};
const external=(text,url)=>{const safe=C.safeUrl(url);if(!safe)return null;let a=link(text,safe);a.target='_blank';a.rel='noopener noreferrer';return a;};
const validId=s=>typeof s==='string'&&/^[a-z0-9][a-z0-9_-]{0,79}$/.test(s);
async function fetchJSON(url){let r=await fetch(url);if(!r.ok)throw Error('Unavailable');return r.json();}
function render(){
 const q=C.normal($('rr-search').value),subject=C.normal($('rr-subject').value),fmt=$('rr-format').value;
 let detected=editions.some(r=>r.subjects.some(t=>C.normal(t)===q))&&q;
 let rows=editions.filter(r=>(!fmt||r.format===fmt)&&(!subject||r.subjects.some(t=>C.normal(t)===subject))&&(!q||(detected?r.subjects.some(t=>C.normal(t)===q):q.split(' ').every(t=>C.normal([r.title,r.author,r.translator_editor,r.publication,r.subjects.join(' ')].join(' ')).includes(t)))));
 $('rr-count').textContent=rows.length+' available historical edition'+(rows.length===1?'':'s')+(detected?' · exact subject':'');
 $('rr-books').replaceChildren();
 if(!rows.length){$('rr-books').append(el('p',editions.length?'No matching editions.':'Hosted editions are not currently available. The public link catalogue remains open.'));return;}
 for(let r of rows){if(!validId(r.edition_id))continue;let card=el('article');card.className='rr-book';card.append(el('p',r.format.toUpperCase()+' · '+r.publication_year),el('h3',r.title),el('p',r.author),el('p',r.translator_editor||''),el('p',r.subjects.join(' · ')),el('p',r.reading_note||''),link('Read edition','/reading-room.html?edition='+encodeURIComponent(r.edition_id)),link('Download file','/archive/download/'+encodeURIComponent(r.edition_id)));$('rr-books').append(card);}
}
async function loadPage(n){
 if(!current)return;const serial=++requestSerial;
 $('rr-text-status').textContent='Loading page…';
 try{let data=await fetchJSON('/api/reading-room/'+current.edition_id+'/text?page='+n);if(serial!==requestSerial)return;
 page=data.page;pages=data.pages;$('rr-text').textContent=data.text;
 $('rr-page').value=page;$('rr-page').max=pages;$('rr-pages').textContent='of '+pages;
 $('rr-prev').disabled=page<=1;$('rr-next').disabled=page>=pages;$('rr-text-status').textContent='Reader page '+page+' of '+pages+' (not original print pagination).';
 }catch{if(serial===requestSerial){$('rr-text').textContent='';$('rr-text-status').textContent='This page is currently unavailable.';}}
}
async function openEdition(id){
 if(!validId(id))return;try{current=await fetchJSON('/api/reading-room/'+id);}catch{$('rr-count').textContent='The requested edition is not available.';return;}
 $('reader').hidden=false;$('edition-list').hidden=true;$('rr-title').textContent=current.title;$('rr-author').textContent=current.author;
 for(const [label,key] of [['Translator/editor','translator_editor'],['Edition/publication','publication'],['Year','publication_year'],['Language','language'],['Rights','rights'],['Rights evidence','rights_evidence'],['Reading note','reading_note'],['Hosting review','hosting_review'],['Verified on','verified_at'],['SHA-256','sha256']]){if(current[key])$('rr-meta').append(el('p',label+': '+current[key]));}
 $('rr-actions').append(link('Download original file','/archive/download/'+id));
 for(const [label,key] of [['Original source','source_item'],['Source license','source_license']]){const a=external(label,current[key]);if(a)$('rr-actions').append(a);}
 for(let rid of current.related_catalogue_ids||[]){if(typeof rid==='string')$('rr-actions').append(link('Related catalogue work (other edition)','/?resource='+encodeURIComponent(rid)));}
 if(current.format==='txt'){$('text-reader').hidden=false;await loadPage(1);}
 else if(current.format==='pdf'){$('rr-pdf').src='/archive/pdf/'+id;$('rr-pdf').hidden=false;$('rr-pdf-fallback').hidden=false;$('rr-actions').append(link('Open PDF separately','/archive/pdf/'+id));}
}
$('rr-prev').onclick=()=>loadPage(page-1);$('rr-next').onclick=()=>loadPage(page+1);
$('rr-page').onchange=()=>{let n=Number($('rr-page').value);if(Number.isInteger(n)&&n>=1&&n<=pages)loadPage(n);};
$('rr-size').onchange=()=>$('rr-text').className='rr-text-size-'+$('rr-size').value;
for(const id of ['rr-search','rr-subject','rr-format'])$(id).addEventListener(id==='rr-search'?'input':'change',render);
(async()=>{try{let data=await fetchJSON('/api/reading-room');editions=data.editions||[];const subjects=[...new Set(editions.flatMap(r=>r.subjects))].sort();for(let s of subjects){let o=el('option',s);o.value=s;$('rr-subject').append(o);}let params=new URLSearchParams(location.search);$('rr-search').value=params.get('q')||'';render();if(params.has('edition'))await openEdition(params.get('edition'));}catch{$('rr-count').textContent='Reading room temporarily unavailable.';}})();
