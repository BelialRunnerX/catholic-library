'use strict';
const number=n=>Number.isSafeInteger(n)&&n>=0?n.toLocaleString():null;
async function catalogueCounts(){try{const r=await fetch('/catalogue-status.json');if(!r.ok)return;const j=await r.json();const count=number(j.public_records);if(count!==null)document.getElementById('home-records').textContent=count;}catch{}}
async function archiveCounts(){try{const r=await fetch('/api/reading-room');if(!r.ok)return;const j=await r.json();if(!Array.isArray(j.editions))return;const rows=j.editions.filter(x=>x.format==='pdf');document.getElementById('home-pdfs').textContent=rows.length.toLocaleString();const pages=rows.reduce((n,x)=>n+(Number.isSafeInteger(x.pages)&&x.pages>0?x.pages:0),0);document.getElementById('home-pages').textContent=pages.toLocaleString();if(rows.some(x=>!Number.isSafeInteger(x.pages)))document.getElementById('home-pages').title='Pages reported by verified editions only';}catch{}}
catalogueCounts();archiveCounts();
