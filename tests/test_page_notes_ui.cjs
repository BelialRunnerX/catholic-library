'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('public/pdf-reader.mjs','utf8').replace(/^import \* as pdfjs from .*;\n/,'').replace(/^import \{point,rectangle,valid,paint\} from .*;\n/m,'').replace('export async function startPdfReader','async function startPdfReader')+'\nstartPdfReader';
const digest='a'.repeat(64),edition={sha256:digest,pages:4};
function fixture(signedIn=true){
 const controls=new Map(),writes=[],notes=new Map([[2,'Saved page two note']]);
 const newElement=()=>({hidden:false,disabled:false,value:'',textContent:'',style:{},clientWidth:700,children:[],get firstChild(){return this.children[0]},replaceChildren(...x){this.children=x},append(x){this.children.push(x)},setAttribute(){},addEventListener(){},scrollTo(){},getContext(){return {}},blur(){}});
 const get=id=>{if(!controls.has(id))controls.set(id,newElement());return controls.get(id);};
 for(const id of ['rr-page-notes','rr-progress-save','rr-progress-resume','rr-progress-signin','rr-highlights'])get(id).hidden=true;
 const document={getElementById:get,createElement:newElement,addEventListener(){}};
 const doc={numPages:4,async getPage(n){return {getViewport:({scale})=>({width:500*scale,height:700*scale}),render:()=>({promise:Promise.resolve(),cancel(){}}),getTextContent:async()=>({items:[{str:'Page '+n}]})};}};
 const response=(data,status=200)=>({ok:status<400,json:async()=>data});
 async function fetch(path,opts={}){
  if(path==='/api/account')return response({signedIn,csrfToken:signedIn?'csrf-token':''});
  if(path.startsWith('/api/page-highlights'))return response({error:'QA unavailable'},503);
  if(path.startsWith('/api/reading-progress'))return response({items:[]});
  if(path.startsWith('/api/page-notes')){
   if(!signedIn)return response({error:'Not signed in'},401);
   if(!opts.method)return response({items:[...notes].map(([page,note])=>({page,note,available:true,pdf_sha:digest}))});
   const v=JSON.parse(opts.body);assert.equal(opts.headers['X-CSRF-Token'],'csrf-token');assert.equal(v.pdf_sha,digest);assert.equal(v.edition_id,'pg-45304');writes.push({method:opts.method,...v});
   if(opts.method==='DELETE')notes.delete(v.page);else notes.set(v.page,v.note);
   return response({ok:true});
  }
  throw Error('unexpected network '+path);
 }
 const ctx={pdfjs:{GlobalWorkerOptions:{},getDocument:()=>({promise:Promise.resolve(doc)})},document,window:{devicePixelRatio:1},location:{search:'?edition=pg-45304&page=2'},URLSearchParams,AbortController,setTimeout,clearTimeout,ResizeObserver:class{observe(){}},confirm:()=>true,fetch,console};
 const start=vm.runInNewContext(source,ctx);return {get,start,writes,notes};
}
const flush=()=>new Promise(r=>setImmediate(r));
(async()=>{
 const f=fixture();await f.start('pg-45304',edition);
 assert.equal(f.get('rr-page').value,2);assert.equal(f.get('rr-page-notes').hidden,false);
 assert.equal(f.get('rr-note-text').value,'Saved page two note');assert.equal(f.get('rr-note-save').disabled,true);
 f.get('rr-note-text').value='My unsaved draft';f.get('rr-note-text').oninput();
 assert.equal(f.get('rr-note-save').disabled,false);
 f.get('rr-next').onclick();await flush();
 assert.equal(f.get('rr-page').value,3);assert.equal(f.get('rr-note-text').value,'');assert.equal(f.writes.length,0);
 f.get('rr-prev').onclick();await flush();
 assert.equal(f.get('rr-note-text').value,'My unsaved draft');
 await f.get('rr-note-save').onclick();
 assert.equal(f.notes.get(2),'My unsaved draft');assert.equal(f.writes.length,1);
 assert.equal(f.get('rr-note-save').disabled,true);
 await f.get('rr-note-delete').onclick();
 assert.equal(f.notes.has(2),false);assert.equal(f.get('rr-note-text').value,'');assert.equal(f.writes[1].method,'DELETE');
 const g=fixture(false);await g.start('pg-45304',edition);assert.equal(g.get('rr-page-notes').hidden,true);assert.equal(g.get('rr-page').value,2);assert.equal(g.writes.length,0);
 console.log('PASS: actual reader JS in deterministic DOM harness; exact page, draft survives navigation, explicit save/delete, guest controls hidden.');
})().catch(e=>{console.error(e);process.exitCode=1});
