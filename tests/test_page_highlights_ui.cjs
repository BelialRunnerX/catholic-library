'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),vm=require('node:vm');
const geometry=fs.readFileSync('public/pdf-highlight.mjs','utf8').replaceAll('export ','');
const reader=fs.readFileSync('public/pdf-reader.mjs','utf8').replace(/^import .*;\n/gm,'').replace('export async function startPdfReader','async function startPdfReader');
const source=geometry+'\n'+reader+'\n({startPdfReader,point,rectangle,paint})';
const digest='b'.repeat(64);
function fixture(signedIn=true){
 const controls=new Map(),writes=[],stored=new Map();let serial=0;
 const newElement=()=>({hidden:false,disabled:false,value:'',textContent:'',style:{},clientWidth:700,children:[],draws:[],className:'',attrs:{},classList:{toggle(){}},get firstChild(){return this.children[0]},replaceChildren(...x){this.children=x},append(x){this.children.push(x)},setAttribute(k,v){this.attrs[k]=v},addEventListener(){},scrollTo(){},getContext(){const el=this;return {clearRect(){el.draws=[]},fillRect(...v){el.draws.push(v)},strokeRect(){}}},getBoundingClientRect(){return {left:100,top:200,width:this.width,height:this.height}},setPointerCapture(){},releasePointerCapture(){},hasPointerCapture(){return true},blur(){}});
 const get=id=>{if(!controls.has(id))controls.set(id,newElement());return controls.get(id);};
 for(const id of ['rr-page-notes','rr-progress-save','rr-progress-resume','rr-progress-signin','rr-highlights'])get(id).hidden=true;
 const document={getElementById:get,createElement:newElement,addEventListener(){}};
 const doc={numPages:4,async getPage(n){return {getViewport:({scale})=>({width:500*scale,height:700*scale}),render:()=>({promise:Promise.resolve(),cancel(){}}),getTextContent:async()=>({items:[{str:'Page '+n}]})};}};
 const response=(data,status=200)=>({ok:status<400,json:async()=>data});
 async function fetch(path,opts={}){
  if(path==='/api/account')return response({signedIn,csrfToken:signedIn?'csrf-token':''});
  if(path.startsWith('/api/reading-progress')||path.startsWith('/api/page-notes'))return response({items:[]});
  if(path.startsWith('/api/page-highlights')){
   if(!signedIn)return response({error:'Not signed in'},401);
   if(!opts.method)return response({items:[...stored.values()]});
   const v=JSON.parse(opts.body);assert.equal(opts.headers['X-CSRF-Token'],'csrf-token');assert.equal(v.pdf_sha,digest);assert.equal(v.edition_id,'pg-45304');writes.push({method:opts.method,...v});
   if(opts.method==='DELETE')stored.delete(v.highlight_id);else stored.set(v.highlight_id,{...v,available:true});return response({ok:true});
  }
  throw Error('unexpected network '+path);
 }
 const ctx={pdfjs:{GlobalWorkerOptions:{},getDocument:()=>({promise:Promise.resolve(doc)})},document,window:{devicePixelRatio:1},location:{search:'?edition=pg-45304&page=2'},URLSearchParams,AbortController,setTimeout,clearTimeout,ResizeObserver:class{observe(){}},confirm:()=>true,fetch,console,crypto:{randomUUID:()=>('00000000-0000-4000-8000-'+String(++serial).padStart(12,'0'))}};
 const api=vm.runInNewContext(source,ctx);
 const layer=()=>get('rr-canvas-holder').firstChild.children[1];
 function pointer(layer,x,y){return {button:0,pointerId:1,clientX:100+layer.width*x,clientY:200+layer.height*y,preventDefault(){}}}
 return {get,api,writes,stored,layer,pointer};
}
const flush=()=>new Promise(r=>setImmediate(r));
(async()=>{
 const f=fixture(),e={sha256:digest,pages:4};await f.api.startPdfReader('pg-45304',e);
 assert.equal(f.get('rr-highlights').hidden,false);assert.equal(f.get('rr-highlight-save').disabled,true);
 let layer=f.layer();f.get('rr-highlight-mode').onclick();
 layer.onpointerdown(f.pointer(layer,.2,.4));layer.onpointermove(f.pointer(layer,.7,.45));
 assert.equal(f.get('rr-highlight-save').disabled,true);assert.equal(f.writes.length,0);
 layer.onpointerup(f.pointer(layer,.7,.45));assert.equal(f.get('rr-highlight-save').disabled,false);assert.equal(f.writes.length,0);
 await f.get('rr-highlight-save').onclick();
 assert.equal(f.writes.length,1);const h=f.writes[0];
 assert.deepEqual([h.x0,h.y0,h.x1,h.y1,h.page],[200000,400000,700000,450000,2]);
 assert.equal(layer.draws.length,1);assert(Math.abs(layer.draws[0][0]/layer.width-.2)<1e-9);
 f.get('rr-zoom').value='2';f.get('rr-zoom').onchange();await flush();
 layer=f.layer();assert.equal(layer.width,1000);assert.equal(layer.draws.length,1);assert.equal(layer.draws[0][0],200);assert.equal(layer.draws[0][1],560);
 f.get('rr-next').onclick();await flush();assert.equal(f.layer().draws.length,0);
 f.get('rr-prev').onclick();await flush();assert.equal(f.layer().draws.length,1);
 layer=f.layer();f.get('rr-highlight-mode').onclick();layer.onpointerdown(f.pointer(layer,.8,.8));layer.onpointerup(f.pointer(layer,.6,.6));assert.equal(f.writes.length,1);
 f.get('rr-next').onclick();await flush();f.get('rr-prev').onclick();await flush();assert.equal(f.get('rr-highlight-save').disabled,true);assert.equal(f.layer().draws.length,1);
 await f.get('rr-highlight-list').children[0].onclick();assert.equal(f.stored.size,0);assert.equal(f.layer().draws.length,0);assert.equal(f.writes[1].method,'DELETE');
 const guest=fixture(false);await guest.api.startPdfReader('pg-45304',e);assert.equal(guest.get('rr-highlights').hidden,true);assert.equal(guest.get('rr-canvas-holder').firstChild.children.length,0);assert.equal(guest.writes.length,0);
 const r=f.api.rectangle([800000,600000],[200000,100000]);assert.equal(r.x0,200000);assert.equal(r.y0,100000);assert.equal(f.api.rectangle([1,2],[2,3]),null);
 const pt=f.api.point({left:100,top:200,width:200,height:400},50,700);assert.equal(pt[0],0);assert.equal(pt[1],1000000);
 console.log('PASS actual reader code: pointer rectangle, explicit save, exact normalized geometry across zoom, navigation, unsaved discard, delete, guest hidden.');
})().catch(e=>{console.error(e);process.exitCode=1});
