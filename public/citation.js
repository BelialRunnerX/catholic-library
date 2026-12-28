(function(root){
'use strict';
const BASE='https://benedictscatholiclibrary.com',FORMATS=['chicago','apa','mla','bibtex'];
function clean(v,max=1500){return typeof v==='string'?v.replace(/[\u0000-\u001f\u007f]+/g,' ').replace(/\s+/g,' ').trim().slice(0,max):'';}
function safe(v){try{const url=new URL(v);return url.protocol==='https:'&&!url.username&&!url.password?url.href:'';}catch{return '';}}
function getYear(v){return (typeof v==='number'||typeof v==='string')&&/^\d{1,4}$/.test(String(v))&&Number(v)>0&&Number(v)<=9999?String(v):'';}
const validEdition=id=>typeof id==='string'&&/^[a-z0-9][a-z0-9_-]{0,79}$/.test(id);
function data(record,{hosted=false,page=null,printed=''}={}){
 const title=clean(record.title)||'Untitled resource',author=clean(record.author),year=getYear(hosted?record.publication_year:record.year);
 const edition=hosted?clean(record.publication):clean(record.edition),contributors=hosted?clean(record.translator_editor):'';
 const source=hosted?'Benedict’s Catholic Library':clean(record.source),src=safe(hosted?record.source_item:record.url);
 const pdf=hosted&&validEdition(record.edition_id);
 const n=pdf&&Number.isInteger(page)&&page>=1&&Number.isInteger(record.pages)&&page<=record.pages?page:null;
 const pp=n?clean(printed,80):'';
 const url=pdf?BASE+'/reading-room.html?edition='+encodeURIComponent(record.edition_id)+(n?'&page='+n:''):src;
 const key=clean(hosted?record.edition_id:record.id,100).replace(/[^A-Za-z0-9_-]/g,'')||'resource';
 return {title,author,year,edition,contributors,source,src,url,n,pp,key,pdf,kind:clean(record.kind),hosted};
}
function sentence(s){if(!s)return '';return /[.!?]$/.test(s)?s:s+'.';}
const join=xs=>xs.filter(Boolean).map(sentence).join(' ');
const latex=s=>String(s).replace(/[\\{}%&#_$~^]/g,c=>({'\\':'\\textbackslash{}','{':'\\{','}':'\\}','%':'\\%','&':'\\&','#':'\\#','_':'\\_','$':'\\$','~':'\\textasciitilde{}','^':'\\textasciicircum{}'}[c]));
function bib(d){
 const fields=[];
 if(d.author)fields.push(['author',d.author.split(';').map(a=>'{'+latex(a.trim())+'}').filter(a=>a!=='{}').join(' and '),true]);
 fields.push(['title',latex(d.title),true]);
 if(d.year)fields.push(['year',d.year,true]);
 if(d.url)fields.push(['url',latex(d.url),true]);
 const note=[d.edition,d.contributors?'Translator/editor as credited: '+d.contributors:'',d.source,d.pp?'Printed page(s): '+d.pp:'',d.n?'PDF viewer page '+d.n:'',d.pdf&&d.src?'Original source: '+d.src:''].filter(Boolean).join('; ');
 if(note)fields.push(['note',latex(note),true]);
 return '@'+(d.pdf?'book':'misc')+'{bcl_'+d.key+',\n'+fields.map(([k,v])=>'  '+k+' = {'+v+'}').join(',\n')+'\n}';
}
function make(record,format,opts={}){
 if(!FORMATS.includes(format))throw Error('Unsupported citation format');
 const d=data(record,opts),credited=d.contributors?'Translator/editor as credited: '+d.contributors:'';
 const locator=d.n?(d.pp?'Printed page(s) '+d.pp+'; PDF viewer page '+d.n:'PDF viewer page '+d.n):'';
 const link=d.url||'';
 if(format==='bibtex')return bib(d);
 const book=d.pdf||['Book','Ebook'].includes(d.kind),title=book?d.title:'“'+d.title+'”';
 const pub=[d.edition,d.year&&!d.edition.match(new RegExp('(^|[^0-9])'+d.year+'([^0-9]|$)'))?d.year:''].filter(Boolean).join(', ');
 let items;
 if(format==='chicago')items=[d.author,title,credited,pub||'n.d.',d.source,locator];
 else if(format==='apa')items=d.author?[d.author+' ('+(d.year||'n.d.')+')',d.title,credited,d.edition,d.source,locator]:[d.title,'('+ (d.year||'n.d.') +')',credited,d.edition,d.source,locator];
 else items=[d.author,title,credited,pub,d.source,locator];
 return join(items)+(link?' '+link:'');
}
function mount(host,record,opt={}){
 const hosted=!!opt.hosted, state={hosted,page:null,printed:''};let mounted=true;
 const makeEl=(tag,text)=>{const el=document.createElement(tag);if(text!==undefined)el.textContent=text;return el;};
 const panel=makeEl('section');panel.className='citation-panel';const heading=makeEl('h3',hosted?'Cite this PDF edition':'Cite this linked resource');
 const warning=makeEl('p',hosted?'Citation drafts use the edition’s recorded credits and publication details. The PDF viewer page is not necessarily the original printed page. Review the recorded name order and publication details and apply your publication’s formatting rules.':'Citation drafts use catalogue metadata, not an independently verified printed edition. Check the source for author, date, translation, and publication details before citing.');
 warning.className='citation-warning';
 const row=makeEl('div');row.className='citation-controls';
 const label=makeEl('label','Citation format '),select=makeEl('select');for(const [f,name] of [['chicago','Chicago'],['apa','APA'],['mla','MLA'],['bibtex','BibTeX']]){const item=makeEl('option',name);item.value=f;select.append(item);}label.append(select);row.append(label);
 const pageStatus=makeEl('p',hosted?'Whole edition (no page selected).':'Linked source, not a hosted edition.');pageStatus.className='citation-status';
 let printedLabel=null,printedInput=null;
 if(hosted){printedLabel=makeEl('label','Printed page(s), optional ');printedInput=makeEl('input');printedInput.type='text';printedInput.maxLength=80;printedInput.placeholder='e.g. 42 or xvi';printedInput.disabled=true;printedLabel.append(printedInput);row.append(printedLabel);}
 const out=makeEl('textarea');out.rows=5;out.spellcheck=false;out.readOnly=true;out.setAttribute('aria-label','Citation text');
 const actions=makeEl('div');actions.className='citation-controls';const copy=makeEl('button','Copy citation'),download=makeEl('button','Download citation');copy.type=download.type='button';
 const msg=makeEl('p');msg.className='citation-status';msg.setAttribute('role','status');actions.append(copy,download);
 function refresh(){if(!mounted)return;state.printed=printedInput?.value||'';out.value=make(record,select.value,state);download.textContent=select.value==='bibtex'?'Download .bib':'Download .txt';}
 select.onchange=refresh;if(printedInput)printedInput.oninput=refresh;
 copy.onclick=async()=>{try{await navigator.clipboard.writeText(out.value);msg.textContent='Citation copied.';}catch{out.focus();out.select();msg.textContent='Clipboard unavailable. Copy the selected citation manually.';}};
 download.onclick=()=>{let url=URL.createObjectURL(new Blob([out.value+'\n'],{type:select.value==='bibtex'?'application/x-bibtex':'text/plain;charset=utf-8'}));let a=makeEl('a');a.href=url;a.download='bcl-'+data(record,state).key+(select.value==='bibtex'?'.bib':'.txt');a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);msg.textContent='Citation file prepared.';};
 const d=data(record,state);if(hosted&&d.src){const original=makeEl('p');const a=makeEl('a','Original source and edition record');a.href=d.src;a.target='_blank';a.rel='noopener noreferrer';original.append(a);panel.append(heading,warning,original);}else panel.append(heading,warning);
 panel.append(pageStatus,row,out,actions,msg);host.replaceChildren(panel);refresh();
 return {setPage(n){if(!hosted)return;const verified=data(record,{hosted:true,page:n}).n;if(verified!==state.page&&printedInput)printedInput.value='';state.page=verified;printedInput.disabled=!verified;pageStatus.textContent=verified?'Citing PDF viewer page '+verified+' of '+record.pages+'. Enter the original printed page if known.':'Whole edition (no rendered page selected).';refresh();},dispose(){mounted=false;}};
}
const API={make,data,mount};if(typeof module!=='undefined'&&module.exports)module.exports=API;else root.BCLCitation=API;
})(typeof globalThis!=='undefined'?globalThis:this);
