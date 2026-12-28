'use strict';
const assert=require('node:assert/strict'),C=require('../public/citation.js');
const r={edition_id:'pg-45304',title:'The City of God, Volume I',author:'Augustine of Hippo',publication_year:1871,publication:'Edinburgh: T. & T. Clark; The Works of Aurelius Augustine',translator_editor:'Marcus Dods (editor and translator); George Wilson',source_item:'https://www.gutenberg.org/ebooks/45304',pages:432,kind:'original-scan'};
for(const f of ['chicago','apa','mla','bibtex']){
 const x=C.make(r,f,{hosted:true,page:32,printed:'xvi'});assert(x.includes('Augustine of Hippo')&&x.includes('1871')&&x.includes('Marcus Dods')&&x.includes('xvi')&&x.includes('PDF viewer page 32'),x);
 assert(x.includes('pg-45304')&&x.includes('page=32'));
 const whole=C.make(r,f,{hosted:true,page:999,printed:'42'});assert(!whole.includes('PDF viewer page')&&!whole.includes('Printed page(s)')&&!whole.includes('page=999'));
}
const b=C.make(r,'bibtex',{hosted:true,page:1});assert(b.startsWith('@book{bcl_pg-45304,')&&b.includes('author = {{Augustine of Hippo}}')&&b.includes('year = {1871}')&&b.includes('Original source: https://www.gutenberg.org/ebooks/45304'));
const linked={id:'r-123',title:'A linked resource',year:null,author:'',url:'javascript:alert(1)',source:'Example',kind:'Article',edition:'Unknown edition'};
const apa=C.make(linked,'apa');assert(apa.startsWith('A linked resource. (n.d.)')&&!apa.includes('javascript'));
assert(!C.make(linked,'bibtex').includes('year ='));
const hostile=C.make({...r,title:'A {test} & #1 % rash _ $ \\ x',author:'One; Two'},'bibtex',{hosted:true});assert(hostile.includes('\\{test\\}')&&hostile.includes('\\&')&&hostile.includes('\\#')&&hostile.includes('author = {{One} and {Two}}')&&hostile.includes('\\textbackslash{}'));
assert.throws(()=>C.make(r,'unknown'));
const t=C.data({...r,edition_id:'../secret'},{hosted:true,page:4});assert(!t.pdf&&!t.n);
console.log('PASS: Chicago/APA/MLA/BibTeX drafts, exact PDF viewer URL and printed locator distinction, missing metadata, safe source URL and BibTeX escaping.');
// Deterministic DOM fixture exercises the real UI renderer and page tracking.
const made=[];
function element(tag){const e={tag,children:[],attrs:{},value:'',append(...nodes){for(const n of nodes){this.children.push(n);if(this.tag==='select'&&!this.value&&n.tag==='option')this.value=n.value;}},replaceChildren(...n){this.children=n},setAttribute(k,v){this.attrs[k]=v},focus(){},select(){},click(){}};made.push(e);return e;}
global.document={createElement:element};
const holder=element('div'),control=C.mount(holder,r,{hosted:true});
const output=made.find(e=>e.tag==='textarea'),printed=made.find(e=>e.tag==='input'),select=made.find(e=>e.tag==='select');
assert(printed.disabled);assert(!output.value.includes('PDF viewer page'));
control.setPage(32);assert(!printed.disabled);assert(output.value.includes('PDF viewer page 32'));
printed.value='xvi';printed.oninput();assert(output.value.includes('xvi'));control.setPage(32);assert(output.value.includes('xvi'));
select.value='bibtex';select.onchange();assert(output.value.startsWith('@book{'));
control.setPage(33);assert(!printed.value&&!output.value.includes('xvi')&&output.value.includes('page=33'));
control.setPage(null);assert(printed.disabled&&!output.value.includes('page=33'));
const other=element('div');C.mount(other,linked);assert(other.children.length===1);
delete global.document;
console.log('PASS: citation controls follow actual rendered page and format, reset printed locator only across page changes.');
