'use strict';
const assert=require('node:assert/strict'), C=require('../public/catalog-utils'), rows=require('../public/catalog.json'),fs=require('node:fs'),vm=require('node:vm');
const cyprian={edition_id:'ia-anc-08',sha256:'d21d886c2f9f82a3014c3913ef221a9028d7f4287ae8392cd907b873bbc64be0',pages:428,format:'pdf'}, zollner={edition_id:'ia-pulpitorator03zolluoft',sha256:'7159cbab5b09136f5709ad087f986c2127944c10a88d3496a7e92380bfae401c',pages:446,format:'pdf'};
const expected={'ext-571cca1a7ed2a47f':[137],'ext-6c0fc6ef4dad0276':[166],'ext-e0e03eec9aa9d144':[231],'ext-f6c7f79e06732829':[330],'ext-48f15c655c101eba':[417,422]};
const app=fs.readFileSync(require.resolve('../public/app.js'),'utf8'),code=app.slice(app.indexOf('function profileMarkup'),app.indexOf('function openDetails'));
const escape=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const render=vm.runInNewContext(code+';profileMarkup',{C,escape,hostedEditions:[cyprian,zollner]});
for(const [id,pages] of Object.entries(expected)){
 const r=rows.find(r=>r.id===id);assert.ok(r);assert.ok(C.hasTopic(r,'Papal primacy'));
 const actual=C.reviewedPassages(r,[cyprian,zollner]);assert.deepEqual(actual.map(x=>x.page),pages);
 for(const p of pages)assert.ok(render(r).includes('&amp;page='+p));
 assert.deepEqual(C.reviewedPassages({...r,url:'https://example.com'},[cyprian,zollner]),[]);
 assert.deepEqual(C.reviewedPassages(r,[]),[]);
 assert.deepEqual(C.reviewedPassages(r,[{...cyprian,sha256:'0'.repeat(64)},{...zollner,pages:445}]),[]);
 assert.notEqual(C.profile(r).role,C.ROLE.teaching);
}
assert.deepEqual(C.reviewedPassages({id:'__proto__'},[cyprian]),[]);
assert.ok(!C.hasTopic(rows.find(r=>r.id==='r131'),'Papal primacy'));
assert.ok(!C.hasTopic(rows.find(r=>r.id==='r132'),'Papal primacy'));
assert.equal(C.filtered(rows,{query:'Papal primacy'}).length,22);
assert.equal(rows.length,3475);assert.equal(rows.filter(r=>r.source==='Open Apostolic Fathers').length,15);
console.log('PASS exact reviewed passage binding and digest mismatch exclusion; 22 exact primacy results.');
