import * as pdfjs from '/pdfjs/pdf.min.mjs';
import {point,rectangle,valid,paint} from '/pdf-highlight.mjs';
pdfjs.GlobalWorkerOptions.workerSrc='/pdfjs/pdf.worker.min.mjs';
const $=id=>document.getElementById(id);
const levels=['.75','1','1.25','1.5','2','2.5'];
const clamp=(n,min,max)=>Math.min(max,Math.max(min,n));
function normal(s){return String(s).normalize('NFKC').toLowerCase().replace(/\s+/g,' ').trim();}
async function privateRequest(path,opts={}){
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),opts.method?8000:3500);
 try{const response=await fetch(path,{credentials:'same-origin',cache:'no-store',...opts,signal:controller.signal});const data=await response.json().catch(()=>({}));
 if(!response.ok)throw Error(data.error||'Account request failed.');return data;}finally{clearTimeout(timer);}
}
export async function startPdfReader(id,edition,onRenderedPage=()=>{}){
 if(!/^[a-z0-9][a-z0-9_-]{0,79}$/.test(id))throw Error('Invalid edition');
 const shell=$('pdf-viewer'),stage=$('rr-page-stage'),holder=$('rr-canvas-holder');
 shell.hidden=false;
 const task=pdfjs.getDocument({url:'/archive/pdf/'+id,cMapUrl:'/pdfjs/cmaps/',cMapPacked:true,
   standardFontDataUrl:'/pdfjs/standard_fonts/',wasmUrl:'/pdfjs/wasm/',iccUrl:'/pdfjs/iccs/',
   isEvalSupported:false,enableXfa:false,disableAutoFetch:true,disableStream:true,rangeChunkSize:262144});
 task.onProgress=({loaded,total})=>{$('rr-pdf-status').textContent=total?'Opening PDF… '+Math.min(100,Math.round(loaded/total*100))+'%':'Opening PDF…';};
 const doc=await task.promise;
 let page=1,zoom='fit',serial=0,renderTask=null,searchSerial=0,resizeTimer=null,lastScale=1;
 const params=new URLSearchParams(location.search);let requested=Number(params.get('page'));const explicit=params.has('page')&&Number.isInteger(requested)&&requested>=1;
 if(explicit)page=clamp(requested,1,doc.numPages);
 const progressStatus=$('rr-progress-status'),save=$('rr-progress-save'),resume=$('rr-progress-resume'),signin=$('rr-progress-signin');
 let csrf='',savedPage=null,renderedPage=null,saving=false,noteCsrf='',notesReady=false,noteBusy=false;
 const noteSection=$('rr-page-notes'),noteInput=$('rr-note-text'),noteSave=$('rr-note-save'),noteDelete=$('rr-note-delete'),noteStatus=$('rr-note-status');
 const pageNotes=new Map(),drafts=new Map();let notePage=null;
 function noteControls(){
  const valid=notesReady&&renderedPage===page&&!noteBusy;noteInput.disabled=!valid;noteSave.disabled=!valid||!noteInput.value.trim()||noteInput.value.trim()===(pageNotes.get(page)||'');noteDelete.disabled=!valid||!pageNotes.has(page);
 }
 function noteShow(n){
  if(!notesReady)return;notePage=n;noteInput.value=drafts.get(n)??pageNotes.get(n)??'';$('rr-note-label').textContent='Note for PDF page '+n;noteStatus.textContent=drafts.has(n)&&drafts.get(n).trim()!==(pageNotes.get(n)||'')?'Unsaved draft for page '+n+'. Save to keep it in your account.':pageNotes.has(n)?'Private note saved for this exact page.':'Write a private note for this exact page.';noteControls();
 }
 noteInput.oninput=()=>{if(notePage!==null){drafts.set(notePage,noteInput.value);noteStatus.textContent='Unsaved draft for page '+notePage+'. Save to keep it in your account.';}noteControls();};
 async function noteWrite(method){
  if(!notesReady||!noteCsrf||noteBusy||notePage!==page||renderedPage!==page)return;
  const n=page,value=noteInput.value.trim();if(method==='POST'&&!value)return;if(method==='DELETE'&&!confirm('Delete your private note for this page?'))return;noteBusy=true;noteControls();
  try{await privateRequest('/api/page-notes',{method,headers:{'Content-Type':'application/json','X-CSRF-Token':noteCsrf},body:JSON.stringify({edition_id:id,pdf_sha:edition.sha256,page:n,note:value})});
   if(method==='DELETE')pageNotes.delete(n);else pageNotes.set(n,value);drafts.delete(n);if(notePage===n&&page===n){noteShow(n);noteStatus.textContent=method==='DELETE'?'Note deleted.':'Private note saved.';}
  }catch(e){if(notePage===n)noteStatus.textContent=e.message;}finally{noteBusy=false;noteControls();}
 }
 noteSave.onclick=()=>noteWrite('POST');noteDelete.onclick=()=>noteWrite('DELETE');
 const highSection=$('rr-highlights'),highStatus=$('rr-highlight-status'),highMode=$('rr-highlight-mode'),highSave=$('rr-highlight-save'),highCancel=$('rr-highlight-cancel'),highList=$('rr-highlight-list');
 let highReady=false,highCsrf='',highBusy=false,highDrawing=false,overlay=null,draft=null,drag=null;
 const highlights=new Map(),highlightKey=r=>r.page+":"+r.highlight_id;
 const currentHighlights=()=>[...highlights.values()].filter(r=>r.page===page);
 function highPaint(){if(overlay&&renderedPage===page)paint(overlay,currentHighlights(),draft?.page===page?draft:null);}
 function highControls(){
  const ok=highReady&&renderedPage===page&&!highBusy&&!!overlay;
  highMode.disabled=!ok;highMode.setAttribute('aria-pressed',String(ok&&highDrawing));
  highMode.textContent=highDrawing?'Stop drawing':'Draw highlight';
  highSave.disabled=!ok||!!drag||!draft||draft.page!==page||!draft.highlight_id||!valid(draft);
  highCancel.disabled=!draft||draft.page!==page||highBusy;
  if(overlay)overlay.classList.toggle('drawing',ok&&highDrawing);
 }
 function highShow(){
  if(!highReady)return;
  highList.replaceChildren();
  const rows=currentHighlights();
  for(let i=0;i<rows.length;i++){
   const r=rows[i],b=document.createElement('button');b.type='button';b.textContent='Remove highlight '+(i+1);b.disabled=highBusy;
   b.onclick=()=>highWrite('DELETE',r);highList.append(b);
  }
  highStatus.textContent=rows.length+' saved highlight'+(rows.length===1?'':'s')+' on page '+page+'. '+(draft?.page===page?'Unsaved highlight. Save or cancel it.':'Select Draw highlight to mark a region.');
  highPaint();highControls();
 }
 function cancelDrawing(){drag=null;highDrawing=false;draft=null;highPaint();highControls();}
 highMode.onclick=()=>{if(!highReady||renderedPage!==page||highBusy)return;highDrawing=!highDrawing;drag=null;highControls();highStatus.textContent=highDrawing?'Drag over a region of the PDF page, then choose Save highlight.':'Drawing stopped. Existing highlights are unchanged.';};
 highCancel.onclick=()=>{cancelDrawing();highShow();};
 async function highWrite(method,row){
  if(!highCsrf||!highReady||highBusy||!row||row.page!==page||renderedPage!==page)return;
  if(method==='POST'&&(drag||!row.highlight_id||!valid(row)))return;
  if(method==='DELETE'&&!confirm('Remove this private highlight?'))return;
  highBusy=true;highDrawing=false;highControls();highShow();
  const payload={edition_id:id,pdf_sha:edition.sha256,page:row.page,highlight_id:row.highlight_id};
  if(method==='POST')Object.assign(payload,{x0:row.x0,y0:row.y0,x1:row.x1,y1:row.y1});
  try{
   await privateRequest('/api/page-highlights',{method,headers:{'Content-Type':'application/json','X-CSRF-Token':highCsrf},body:JSON.stringify(payload)});
   if(method==='POST'){highlights.set(highlightKey(row),{...row});if(draft?.highlight_id===row.highlight_id)draft=null;}
   else highlights.delete(highlightKey(row));
   if(row.page===page)highStatus.textContent=method==='POST'?'Highlight saved privately.':'Highlight removed.';
  }catch(e){highStatus.textContent=e.message;return;}
  finally{highBusy=false;highControls();highPaint();if(row.page===page){const message=highStatus.textContent;highShow();highStatus.textContent=message;}}
 }
 highSave.onclick=()=>highWrite('POST',draft);
 function mountHighlights(canvas){
  if(!highReady){holder.replaceChildren(canvas);return;}
  const wrapper=document.createElement('div');wrapper.className='pdf-page-wrap';wrapper.append(canvas);
  const layer=document.createElement('canvas');layer.className='rr-highlight-overlay';layer.setAttribute('aria-hidden','true');layer.width=canvas.width;layer.height=canvas.height;wrapper.append(layer);holder.replaceChildren(wrapper);overlay=layer;
  function local(e){return point(layer.getBoundingClientRect(),e.clientX,e.clientY);}
  function active(){return overlay===layer&&renderedPage===page&&highDrawing&&!highBusy;}
  layer.onpointerdown=e=>{if(!active()||e.button!==0||drag)return;const a=local(e);if(!a)return;e.preventDefault();drag={id:e.pointerId,start:a,page};layer.setPointerCapture(e.pointerId);draft=null;highPaint();highControls();};
  layer.onpointermove=e=>{if(!active()||!drag||drag.id!==e.pointerId||drag.page!==page)return;const rect=rectangle(drag.start,local(e));draft=rect?{...rect,page,highlight_id:''}:null;highPaint();};
  layer.onpointerup=e=>{if(!active()||!drag||drag.id!==e.pointerId||drag.page!==page)return;const rect=rectangle(drag.start,local(e));drag=null;if(layer.hasPointerCapture(e.pointerId))layer.releasePointerCapture(e.pointerId);draft=rect?{...rect,page,highlight_id:crypto.randomUUID()}:null;highDrawing=false;highShow();if(!rect)highStatus.textContent='Region too small. Draw a larger rectangle.';};
  layer.onpointercancel=e=>{if(overlay===layer&&drag?.id===e.pointerId){cancelDrawing();highShow();}};
 }
 function markerControls(){
  save.disabled=!csrf||saving||renderedPage!==page;resume.hidden=!csrf||!savedPage||savedPage===page;resume.textContent='Resume page '+(savedPage||'');
 }
 function markerStatus(){if(csrf)progressStatus.textContent=savedPage?'Saved page '+savedPage+' of '+doc.numPages+'. Only saved pages follow your account.':'Save a rendered page to resume it on another device.';markerControls();}
 try{
  const account=await privateRequest('/api/account');
  if(!account.signedIn){signin.hidden=false;progressStatus.textContent='Read freely. Sign in to save your place across devices.';}
  else if(!edition||!(/^[0-9a-f]{64}$/).test(edition.sha256)||edition.pages!==doc.numPages){progressStatus.textContent='Verified page metadata is unavailable for this edition; you can still read it.';}
  else {
   noteCsrf=account.csrfToken||'';
   if(noteCsrf){noteSection.hidden=false;try{const saved=await privateRequest('/api/page-notes?edition='+encodeURIComponent(id));for(const row of saved.items||[])if(row.available&&row.pdf_sha===edition.sha256&&Number.isInteger(row.page)&&row.page>=1&&row.page<=doc.numPages)pageNotes.set(row.page,String(row.note||''));notesReady=true;}catch{noteStatus.textContent='Page notes temporarily unavailable.';}}
   highCsrf=account.csrfToken||'';
   if(highCsrf){highSection.hidden=false;try{const saved=await privateRequest('/api/page-highlights?edition='+encodeURIComponent(id));for(const row of saved.items||[])if(row.available&&row.pdf_sha===edition.sha256&&Number.isInteger(row.page)&&row.page>=1&&row.page<=doc.numPages&&valid(row)&&typeof row.highlight_id==='string')highlights.set(highlightKey(row),row);highReady=true;}catch{highStatus.textContent='Highlights temporarily unavailable.';}}
   const marks=await privateRequest('/api/reading-progress?edition='+encodeURIComponent(id));
   const marker=(marks.items||[]).find(x=>x.available&&x.pdf_sha===edition.sha256&&Number.isInteger(x.page)&&x.page>=1&&x.page<=doc.numPages);
   csrf=account.csrfToken||'';savedPage=marker?.page||null;save.hidden=!csrf;if(savedPage&&!explicit)page=savedPage;markerStatus();
  }
 }catch{progressStatus.textContent='Reading progress is temporarily unavailable. You can still read the PDF.';}
 save.onclick=async()=>{
  if(!csrf||saving||renderedPage!==page)return;
  const n=page;saving=true;markerControls();
  try{
   await privateRequest('/api/reading-progress',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify({edition_id:id,pdf_sha:edition.sha256,page:n})});
   savedPage=n;markerStatus();
  }catch(e){progressStatus.textContent=e.message;}
  finally{saving=false;markerControls();}
 };
 resume.onclick=()=>{if(savedPage)go(savedPage);};

 $('rr-pages').textContent='of '+doc.numPages;$('rr-page').max=doc.numPages;
 function controls(){
  $('rr-page').value=page;$('rr-prev').disabled=page<=1;$('rr-next').disabled=page>=doc.numPages;
  $('rr-zoom').value=zoom;$('rr-zoom-out').disabled=zoom===levels[0];$('rr-zoom-in').disabled=zoom===levels[levels.length-1];
 }
 async function draw(n=page,scroll=true){
  const targetPage=clamp(Number(n)||1,1,doc.numPages);if(targetPage!==page){draft=null;drag=null;highDrawing=false;onRenderedPage(null);}else if(drag){drag=null;draft=null;highDrawing=false;}
  page=targetPage;renderedPage=null;clearPageText();controls();markerControls();noteControls();highControls();
  const t=++serial;if(renderTask)renderTask.cancel();
  $('rr-pdf-status').textContent='Rendering page '+page+' of '+doc.numPages+'…';
  try{
   const p=await doc.getPage(page);if(t!==serial)return;
   const unit=p.getViewport({scale:1});
   const fit=Math.max(.1,Math.min(2.75,(stage.clientWidth-24)/unit.width));
   const scale=zoom==='fit'?fit:Number(zoom);lastScale=scale;
   const viewport=p.getViewport({scale});
   const res=Math.min(window.devicePixelRatio||1,2,Math.sqrt(16000000/(viewport.width*viewport.height)));
   const canvas=document.createElement('canvas');
   canvas.width=Math.max(1,Math.floor(viewport.width*res));canvas.height=Math.max(1,Math.floor(viewport.height*res));
   canvas.style.width=Math.floor(viewport.width)+'px';canvas.style.height=Math.floor(viewport.height)+'px';
   canvas.setAttribute('role','img');canvas.setAttribute('aria-label','Image of PDF page '+page);
   const ctx=canvas.getContext('2d',{alpha:false});
   const drawTask=p.render({canvasContext:ctx,viewport,transform:res!==1?[res,0,0,res,0,0]:null});
   renderTask=drawTask;await drawTask.promise;if(t!==serial)return;
   mountHighlights(canvas);renderTask=null;
   if(scroll)stage.scrollTo({top:0,left:0});
   $('rr-pdf-status').textContent='Page '+page+' of '+doc.numPages+' · '+Math.round(scale*100)+'%';
   renderedPage=page;markerControls();noteShow(page);highShow();onRenderedPage(page);if($('rr-page-text').open)loadPageText();
  }catch(err){if(t!==serial||err?.name==='RenderingCancelledException')return;$('rr-pdf-status').textContent='Unable to render this page. Use Open PDF separately or Download PDF.';if(!holder.firstChild)throw err;}
 }
 // The image remains the source of record; text is an optional unmodified
 // extraction, not a claim of semantic tagging or verified reading order.
 let pageTextSerial=0;
 function clearPageText(){pageTextSerial++;$('rr-page-text-content').textContent='';$('rr-page-text-status').textContent=$('rr-page-text').open?'Waiting for current rendered page…':'Open to load embedded text for the current page.';}
 async function loadPageText(){
  const n=renderedPage,seq=++pageTextSerial;if(!n||!$('rr-page-text').open)return;
  $('rr-page-text-content').textContent='';$('rr-page-text-status').textContent='Loading embedded text from page '+n+'…';
  try{
   const p=await doc.getPage(n),c=await p.getTextContent();if(seq!==pageTextSerial||renderedPage!==n||!$('rr-page-text').open)return;
   const text=c.items.filter(x=>typeof x.str==='string').map(x=>x.str+(x.hasEOL?'\n':' ')).join('').trim();
   $('rr-page-text-content').textContent=text;
   $('rr-page-text-status').textContent=text?'Embedded text, PDF page '+n+'. Verify against the image; reading order and OCR may be imperfect.':'No embedded text on PDF page '+n+'. Consult the page image or try another edition.';
  }catch{if(seq===pageTextSerial)$('rr-page-text-status').textContent='Embedded text could not be extracted for this page.';}
 }
 $('rr-page-text').addEventListener('toggle',()=>{if($('rr-page-text').open)loadPageText();else clearPageText();});
 function go(n){draw(n).catch(()=>{});}
 $('rr-prev').onclick=()=>go(page-1);$('rr-next').onclick=()=>go(page+1);
 $('rr-page').onchange=()=>{const n=Number($('rr-page').value);if(Number.isInteger(n)&&n>=1&&n<=doc.numPages)go(n);else controls();};
 $('rr-page').addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();$('rr-page').onchange();}});
 $('rr-zoom').onchange=()=>{zoom=$('rr-zoom').value;draw(page,false).catch(()=>{});};
 function zoomBy(dir){let n=zoom==='fit'?lastScale:Number(zoom);let next=dir>0?levels.find(x=>Number(x)>n+.001):[...levels].reverse().find(x=>Number(x)<n-.001);zoom=next??(dir>0?levels.at(-1):levels[0]);draw(page,false).catch(()=>{});}
 $('rr-zoom-in').onclick=()=>zoomBy(1);$('rr-zoom-out').onclick=()=>zoomBy(-1);
 stage.addEventListener('keydown',e=>{const canPan=stage.scrollWidth>stage.clientWidth+1;if(e.key==='PageDown'||(e.key==='ArrowRight'&&!canPan)){e.preventDefault();go(page+1);}else if(e.key==='PageUp'||(e.key==='ArrowLeft'&&!canPan)){e.preventDefault();go(page-1);}else if(e.key==='Home'){e.preventDefault();go(1);}else if(e.key==='End'){e.preventDefault();go(doc.numPages);}});
 if(shell.requestFullscreen&&document.exitFullscreen){
   $('rr-fullscreen').hidden=false;$('rr-fullscreen').onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await shell.requestFullscreen();}catch{}};
   document.addEventListener('fullscreenchange',()=>{$('rr-fullscreen').textContent=document.fullscreenElement?'Exit fullscreen':'Fullscreen';if(zoom==='fit')draw(page,false).catch(()=>{});});
 }
 new ResizeObserver(()=>{if(zoom==='fit'){clearTimeout(resizeTimer);resizeTimer=setTimeout(()=>draw(page,false).catch(()=>{}),180);}}).observe(stage);
 const textCache=new Map();
 async function pageText(n){if(textCache.has(n))return textCache.get(n);const p=await doc.getPage(n);const content=await p.getTextContent();let text=normal(content.items.map(x=>typeof x.str==='string'?x.str:'').join(' '));if(textCache.size<1000)textCache.set(n,text);return text;}
 $('rr-stop').onclick=()=>{searchSerial++;$('rr-stop').hidden=true;$('rr-find-status').textContent='Search stopped. Results below may be incomplete.';};
 $('rr-find-form').addEventListener('submit',async e=>{
  e.preventDefault();const q=normal($('rr-find').value);const seq=++searchSerial;const output=$('rr-find-results');output.replaceChildren();output.hidden=true;if(!q)return;
  $('rr-stop').hidden=false;let hits=0,textPages=0;
  try{for(let n=1;n<=doc.numPages;n++){
    if(seq!==searchSerial)return;
    let text=await pageText(n);if(seq!==searchSerial)return;if(text)textPages++;let at=text.indexOf(q);
    if(at>=0){hits++;let row=document.createElement('button');row.type='button';row.className='pdf-find-result';row.textContent='Page '+n+' · '+(at>50?'…':'')+text.slice(Math.max(0,at-50),at+q.length+70)+(at+q.length+70<text.length?'…':'');row.onclick=()=>go(n);output.append(row);output.hidden=false;}
    $('rr-find-status').textContent='Searching '+n+'/'+doc.numPages+' pages · '+hits+' matching page'+(hits===1?'':'s');
    if(n%10===0)await new Promise(r=>setTimeout(r,0));
  }if(seq===searchSerial){$('rr-find-status').textContent=textPages?(hits?'Matches on '+hits+' page'+(hits===1?'':'s'):'No matching text found.'):'No embedded searchable text was found in this PDF.';}}
  catch{if(seq===searchSerial)$('rr-find-status').textContent='Search could not finish; results may be incomplete.';}
  finally{if(seq===searchSerial)$('rr-stop').hidden=true;}
 });
 await draw(page);
}
