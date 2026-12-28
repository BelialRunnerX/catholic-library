'use strict';
const $=id=>document.getElementById(id),form=$('book-form'),fields=Object.fromEntries([...form.elements].filter(e=>e.name).map(e=>[e.name,e]));
const esc=s=>String(s??'').replace(/[&<>"']/g,v=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[v]));
const labels={'to-read':'Want to read',reading:'Currently reading',read:'Completed',reference:'Reference'};
const message=s=>$('shelf-message').textContent=s;
let items=[],progressItems=[],progressSerial=0,noteItems=[],noteSerial=0,highlightItems=[],highlightSerial=0,filter='all',pending=new URLSearchParams(location.search).get('add'),csrf='',authMode='login';
const authForm=$('auth-form');
const request=async(path,opts={})=>{let headers={...(opts.method?{'Content-Type':'application/json','X-CSRF-Token':csrf}:{}),...(opts.headers||{})};let res=await fetch(path,{credentials:'same-origin',cache:'no-store',...opts,headers});if(!res.ok){let x=await res.json().catch(()=>({}));throw new Error(x.error||'Request failed ('+res.status+')');}return res.json();};
function cleanUrl(x){try{const u=new URL(x);return u.protocol==='https:'&&!u.username&&!u.password?u.href:'';}catch{return '';}}
function render(){for(const k of ['all','owned','to-read','reading','read','reference'])$('n-'+k).textContent=items.filter(v=>k==='all'||(k==='owned'?v.owned:v.status===k)).length;
document.querySelectorAll('[data-filter]').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.filter===filter)));
let q=$('shelf-search').value.toLowerCase().trim(),shown=items.filter(x=>(filter==='all'||(filter==='owned'?x.owned:x.status===filter))&&[x.title,x.author,x.isbn,x.notes].join(' ').toLowerCase().includes(q));$('shelf-filter').textContent=shown.length+' '+(shown.length===1?'book':'books')+(filter==='all'?'':' · '+(filter==='owned'?'Owned':labels[filter]));
$('shelf-cards').innerHTML=shown.length?shown.map(x=>'<article class="shelfcard"><span class="badge">'+esc(labels[x.status])+'</span> '+(x.owned?'<span class="badge">Owned</span>':'')+'<h3>'+esc(x.title)+'</h3><p>'+esc(x.author||'Author not specified')+(x.isbn?' · ISBN '+esc(x.isbn):'')+'</p>'+(x.notes?'<p>'+esc(x.notes)+'</p>':'')+'<div class="shelfactions"><button data-edit="'+esc(x.id)+'">Edit</button>'+(cleanUrl(x.url)?'<a class="button" href="'+esc(cleanUrl(x.url))+'" target="_blank" rel="noopener noreferrer">Open source</a>':'')+'<button class="remove" data-remove="'+esc(x.id)+'">Remove</button></div></article>').join(''):'<p>No books match this view. Add a book above or explore the <a href="/catalogue">catalogue</a>.</p>';}
function edit(x={}){for(const k of ['id','title','author','isbn','url','notes'])fields[k].value=x[k]||'';fields.status.value=x.status||'to-read';fields.owned.checked=Boolean(x.owned);$('edit-title').textContent=x.id?'Edit or add this book':'Add a book or reading';}
async function refresh(){const r=await request('/api/bookshelf');items=r.items;render();}
function renderProgress(){
 const holder=$('shelf-progress-cards');holder.replaceChildren();$('shelf-progress-status').textContent=progressItems.length?progressItems.length+' saved page marker'+(progressItems.length===1?'':'s'):'No pages saved yet. Open a PDF in the Reading Room and choose Save current page.';
 for(const p of progressItems){const card=document.createElement('article');card.className='shelfcard';
  const title=document.createElement('h3');title.textContent=p.title;
  const author=document.createElement('p');author.textContent=p.author||'Author not specified';
  const position=document.createElement('p');position.textContent='PDF page '+p.page+' of '+p.pages+(p.available?'':' · Exact edition unavailable or changed');
  const actions=document.createElement('div');actions.className='shelfactions';
  if(p.available&&/^[a-z0-9][a-z0-9_-]{0,79}$/.test(p.edition_id)&&Number.isInteger(p.page)&&p.page>0){const a=document.createElement('a');a.className='button';a.href='/reading-room.html?edition='+encodeURIComponent(p.edition_id)+'&page='+p.page;a.textContent='Continue reading';actions.append(a);}
  const remove=document.createElement('button');remove.type='button';remove.className='remove';remove.textContent='Remove marker';
  remove.onclick=async()=>{if(!confirm('Remove this saved page from your account?'))return;try{await request('/api/reading-progress',{method:'DELETE',body:JSON.stringify({edition_id:p.edition_id,pdf_sha:p.pdf_sha})});await refreshProgress();message('Saved page removed.');}catch(e){message(e.message);}};
  actions.append(remove);card.append(title,author,position,actions);holder.append(card);
 }
}
async function refreshProgress(){const serial=++progressSerial;try{const r=await request('/api/reading-progress');if(serial!==progressSerial)return;progressItems=r.items||[];renderProgress();}catch(e){if(serial===progressSerial){progressItems=[];renderProgress();$('shelf-progress-status').textContent='Saved pages temporarily unavailable.';}}}

function renderNotes(){
 const holder=$('shelf-note-cards');holder.replaceChildren();const q=$('shelf-notes-search').value.trim().toLowerCase();
 const shown=noteItems.filter(n=>[n.title,n.author,n.note].join(' ').toLowerCase().includes(q));
 $('shelf-notes-status').textContent=noteItems.length?shown.length+' of '+noteItems.length+' private page notes':'No private page notes yet. Open a PDF and save a note for a page.';
 for(const n of shown){const card=document.createElement('article');card.className='shelfcard';
  const title=document.createElement('h3');title.textContent=n.title;const pos=document.createElement('p');pos.textContent=(n.author||'Author not specified')+' · PDF page '+n.page+' of '+n.pages+(n.available?'':' · Exact edition unavailable or changed');
  const note=document.createElement('p');note.textContent=n.note;note.className='shelf-page-note';const actions=document.createElement('div');actions.className='shelfactions';
  if(n.available&&/^[a-z0-9][a-z0-9_-]{0,79}$/.test(n.edition_id)&&Number.isInteger(n.page)&&n.page>0){const a=document.createElement('a');a.className='button';a.href='/reading-room.html?edition='+encodeURIComponent(n.edition_id)+'&page='+n.page;a.textContent='Open noted page';actions.append(a);}
  const remove=document.createElement('button');remove.type='button';remove.className='remove';remove.textContent='Delete note';remove.onclick=async()=>{if(!confirm('Delete this private page note?'))return;try{await request('/api/page-notes',{method:'DELETE',body:JSON.stringify({edition_id:n.edition_id,pdf_sha:n.pdf_sha,page:n.page})});await refreshNotes();message('Private page note deleted.');}catch(e){message(e.message);}};
  actions.append(remove);card.append(title,pos,note,actions);holder.append(card);
 }
}
async function refreshNotes(){const serial=++noteSerial;try{const r=await request('/api/page-notes');if(serial!==noteSerial)return;noteItems=r.items||[];renderNotes();}catch{if(serial===noteSerial){noteItems=[];renderNotes();$('shelf-notes-status').textContent='Private notes temporarily unavailable.';}}}
$('shelf-notes-search').oninput=renderNotes;

function renderHighlights(){
 const holder=$('shelf-highlight-cards');holder.replaceChildren();const q=$('shelf-highlights-search').value.trim().toLowerCase();
 const shown=highlightItems.filter(n=>[n.title,n.author].join(' ').toLowerCase().includes(q));
 $('shelf-highlights-status').textContent=highlightItems.length?shown.length+' of '+highlightItems.length+' private PDF highlights':'No private PDF highlights yet. Open a PDF and draw a highlight.';
 for(const n of shown){const card=document.createElement('article');card.className='shelfcard';
  const title=document.createElement('h3');title.textContent=n.title;const pos=document.createElement('p');pos.textContent=(n.author||'Author not specified')+' · PDF page '+n.page+' of '+n.pages+(n.available?'':' · Exact edition unavailable or changed');
  const actions=document.createElement('div');actions.className='shelfactions';
  if(n.available&&/^[a-z0-9][a-z0-9_-]{0,79}$/.test(n.edition_id)&&Number.isInteger(n.page)&&n.page>0){const a=document.createElement('a');a.className='button';a.href='/reading-room.html?edition='+encodeURIComponent(n.edition_id)+'&page='+n.page;a.textContent='Open highlighted page';actions.append(a);}
  const remove=document.createElement('button');remove.type='button';remove.className='remove';remove.textContent='Remove highlight';remove.onclick=async()=>{if(!confirm('Remove this private PDF highlight?'))return;try{await request('/api/page-highlights',{method:'DELETE',body:JSON.stringify({edition_id:n.edition_id,pdf_sha:n.pdf_sha,page:n.page,highlight_id:n.highlight_id})});await refreshHighlights();message('Private highlight removed.');}catch(e){message(e.message);}};
  actions.append(remove);card.append(title,pos,actions);holder.append(card);
 }
}
async function refreshHighlights(){const serial=++highlightSerial;try{const r=await request('/api/page-highlights');if(serial!==highlightSerial)return;highlightItems=r.items||[];renderHighlights();}catch{if(serial===highlightSerial){highlightItems=[];renderHighlights();$('shelf-highlights-status').textContent='Private highlights temporarily unavailable.';}}}
$('shelf-highlights-search').oninput=renderHighlights;
form.onsubmit=async e=>{e.preventDefault();try{const x={};for(const k of ['id','title','author','isbn','url','notes','status'])x[k]=fields[k].value;x.owned=fields.owned.checked;if(!x.id)x.id=crypto.randomUUID();await request('/api/bookshelf',{method:'POST',body:JSON.stringify(x)});await refresh();edit();message('Saved to your account bookshelf.');}catch(e){message(e.message);}};
$('clear-edit').onclick=()=>edit();$('shelf-search').oninput=render;
document.addEventListener('click',async e=>{let b=e.target.closest('button');if(!b)return;let d=b.dataset;if(d.filter){filter=d.filter;render();}if(d.edit){edit(items.find(x=>x.id===d.edit));$('edit-panel').scrollIntoView({behavior:'smooth'});}if(d.remove){if(!confirm('Remove this book from your account bookshelf?'))return;try{await request('/api/bookshelf',{method:'DELETE',body:JSON.stringify({id:d.remove})});await refresh();message('Book removed.');}catch(e){message(e.message);}}});
$('shelf-export').onclick=()=>{let u=URL.createObjectURL(new Blob([JSON.stringify({format:'benedicts-account-bookshelf-v1',items,reading_progress:progressItems,page_notes:noteItems,page_highlights:highlightItems},null,2)],{type:'application/json'})),a=document.createElement('a');a.href=u;a.download='benedicts-bookshelf.json';a.click();URL.revokeObjectURL(u);};
function mode(m){authMode=m;const signup=m==='signup';$('auth-login').setAttribute('aria-pressed',String(!signup));$('auth-signup').setAttribute('aria-pressed',String(signup));$('auth-title').textContent=signup?'Create your account':'Sign in';$('auth-submit').textContent=signup?'Create account':'Sign in';$('confirm-label').hidden=!signup;$('auth-confirm').required=signup;$('auth-password').autocomplete=signup?'new-password':'current-password';$('auth-password').minLength=signup?12:1;authForm.reset();message('');}
$('auth-login').onclick=()=>mode('login');
$('auth-signup').onclick=()=>mode('signup');
async function showAccount(account){csrf=account.csrfToken||'';const signedIn=account.signedIn;
 $('signedout').hidden=signedIn;$('shelfapp').hidden=!signedIn;$('signout').hidden=!signedIn;$('signin').hidden=signedIn;
 if(!signedIn){progressSerial++;noteSerial++;highlightSerial++;items=[];progressItems=[];noteItems=[];highlightItems=[];render();renderProgress();renderNotes();renderHighlights();return;}
 $('account-welcome').textContent='Signed in as '+account.username;
 await refresh();await Promise.all([refreshProgress(),refreshNotes(),refreshHighlights()]);
 if(pending&&/^[A-Za-z0-9_-]{1,100}$/.test(pending)){let existing=items.find(x=>x.id===pending);if(existing)edit(existing);else{let r=await request('/catalog.json'),rec=r.find(x=>x.id===pending);if(rec)edit({id:rec.id,title:rec.title,author:rec.author,url:rec.url});}history.replaceState(null,'','bookshelf.html');pending=null;}
}
authForm.onsubmit=async e=>{e.preventDefault();if(authMode==='signup'&&$('auth-password').value!==$('auth-confirm').value){message('Your passwords do not match.');return;}
 $('auth-submit').disabled=true;message(authMode==='signup'?'Creating your account…':'Signing in…');
 try{const data={username:$('auth-username').value,password:$('auth-password').value};const a=await request('/api/auth/'+authMode,{method:'POST',body:JSON.stringify(data)});authForm.reset();await showAccount(a);message('You are signed in.');}
 catch(e){message(e.message);}finally{$('auth-submit').disabled=false;}
};
$('signout').onclick=async()=>{try{await request('/api/auth/logout',{method:'POST',body:'{}'});edit();items=[];await showAccount(await request('/api/account'));mode('login');message('Signed out.');}catch(e){message(e.message);}};
(async()=>{try{await showAccount(await request('/api/account'));message('');}catch(e){message('Unable to load account: '+e.message);}})();
