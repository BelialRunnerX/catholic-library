'use strict';
const assert=require('node:assert/strict');
const C=require('../public/catalog-utils.js'),D=require('../public/collections.js'),rows=require('../public/catalog.json');
const d=D.buildDirectory(rows);
const norm=C.normal;
const actualCount=(href)=>{const url=new URL(href,'https://example.com');const resource=url.searchParams.get('resource');return resource?rows.filter(r=>r.id===resource&&r.category==='Councils').length:C.filtered(rows,C.readState(url.search)).length;};
assert.equal(d.authors.length,new Set(rows.map(r=>norm(r.author)).filter(Boolean)).size);
assert.ok(d.authors.length>1000);
assert.ok(d.featured.length>=30);
assert.equal(d.councils.length,21);
for(const p of d.featured){assert.equal(actualCount(D.catalogueURL({author:p.values})),p.count,p.label);assert.equal(new Set(p.values.map(norm)).size,p.values.length);}
for(const c of d.councils){assert.equal(actualCount(c.href),c.count,c.label);assert.ok(c.count>0);}
for(const e of D.eras)assert.equal(actualCount(D.catalogueURL({era:e})),d.by('era',e));
const aug=d.featured.find(p=>p.label==='St. Augustine of Hippo');
assert.ok(aug.count>110);assert.ok(!aug.values.some(v=>/spurious|Baker/i.test(v)));
const ath=d.featured.find(p=>p.label==='St. Athanasius');assert.ok(!ath.values.some(v=>/Kircher|spurious/i.test(v)));
const bona=d.featured.find(p=>p.label==='St. Bonaventure');assert.ok(!bona.values.some(v=>/pseudo|Hammer|attributed|spurious/i.test(v)));
assert.ok(D.findAuthors(d,'cyprian','Patristic').every(a=>a.eras.has('Patristic')));
assert.equal(D.findAuthors(d,'nonexistent__zzxx').length,0);
for(const era of D.eras){const local=D.buildDirectory(rows.filter(r=>r.era===era));for(const a of D.findAuthors(d,'augustine',era)){assert.equal(actualCount(D.catalogueURL({author:a.label,era})),local.by('author',a.label));}}
assert.equal(d.authors.reduce((n,a)=>n+a.count,0),rows.filter(r=>norm(r.author)).length);
console.log('PASS: '+d.authors.length+' distinct normalized credits, '+d.featured.length+' curated people, '+d.councils.length+' council links, exact alias/era counts and false-name exclusions.');
