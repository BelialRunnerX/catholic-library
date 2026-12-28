'use strict';
// Run against a local static fixture (no account or production writes).
const {chromium}=require('playwright'),assert=require('node:assert/strict'),http=require('node:http'),fs=require('node:fs'),path=require('node:path');
const root=path.join(__dirname,'..','public');
const pdf=Buffer.from((()=>{let p='%PDF-1.4\n',offset=[0];const streamA='BT /F1 16 Tf 40 700 Td (Readable first PDF page) Tj ET',streamB='BT /F1 16 Tf 40 700 Td (Readable second PDF page) Tj ET';const objects=['<< /Type /Catalog /Pages 2 0 R >>','<< /Type /Pages /Count 2 /Kids [3 0 R 4 0 R] >>','<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 6 0 R >>','<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 7 0 R >>','<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>','<< /Length '+streamA.length+' >>\nstream\n'+streamA+'\nendstream','<< /Length '+streamB.length+' >>\nstream\n'+streamB+'\nendstream'];objects.forEach((obj,i)=>{offset.push(p.length);p+=(i+1)+' 0 obj\n'+obj+'\nendobj\n';});const x=p.length;p+='xref\n0 8\n0000000000 65535 f \n'+offset.slice(1).map(x=>String(x).padStart(10,'0')+' 00000 n \n').join('')+'trailer\n<< /Size 8 /Root 1 0 R >>\nstartxref\n'+x+'\n%%EOF\n';return p;})());
const edition={edition_id:'fixture-01',format:'pdf',title:'Accessibility fixture',author:'Example',publication_year:1900,kind:'original-scan',subjects:['Example'],pages:2,sha256:'a'.repeat(64),related_catalogue_ids:[]};
const server=http.createServer((req,res)=>{const p=new URL(req.url,'http://127.0.0.1').pathname;
 if(p==='/api/account'||p==='/api/reading-room'||p==='/api/reading-room/fixture-01'){res.setHeader('Content-Type','application/json');return res.end(JSON.stringify(p==='/api/account'?{signedIn:false}:p.endsWith('fixture-01')?edition:{editions:[edition]}));}
 if(p.startsWith('/archive/pdf/')||p.startsWith('/archive/download/')){res.setHeader('Content-Type','application/pdf');res.setHeader('Content-Length',pdf.length);return res.end(pdf);}
 const f=path.resolve(root,p==='/'?'index.html':p==='/catalogue'?'catalogue.html':p.slice(1));if(!f.startsWith(root+path.sep)||!fs.existsSync(f)){res.statusCode=404;return res.end();}
 res.setHeader('Content-Type',({'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.css':'text/css','.json':'application/json','.jpg':'image/jpeg'})[path.extname(f)]||'application/octet-stream');fs.createReadStream(f).pipe(res);
});
(async()=>{let browser;await new Promise(r=>server.listen(0,'127.0.0.1',r));const base='http://127.0.0.1:'+server.address().port;
 try{browser=await chromium.launch({headless:true,...(process.env.CHROMIUM_BIN?{executablePath:process.env.CHROMIUM_BIN}:{}),args:['--no-sandbox','--disable-dev-shm-usage']});
 for(const width of [320,390,1440]){
  const page=await browser.newPage({viewport:{width,height:844},reducedMotion:'reduce'});
  await page.goto(base+'/catalogue');await page.waitForFunction(()=>document.querySelector('#result-count').textContent.includes('resources'));
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'catalogue overflow '+width);
  if(width<=850){await page.locator('#result-filters').click();assert.equal(await page.locator('#filter-title').evaluate(e=>e===document.activeElement),true);await page.keyboard.press('Escape');assert.equal(await page.locator('#filters').isVisible(),false);assert.equal(await page.locator('#result-title').evaluate(e=>e===document.activeElement),true);}
  const detail=page.locator('[data-record]').first();await detail.click();assert.equal(await page.locator('#detail-title').evaluate(e=>e===document.activeElement),true);await page.keyboard.press('Escape');assert.equal(await detail.evaluate(e=>e===document.activeElement),true);
  await page.locator('#pagination [data-page="2"]').first().click();assert.equal(await page.locator('#result-title').evaluate(e=>e===document.activeElement),true);
  await page.goto(base+'/reading-room.html?edition=fixture-01&page=1');await page.waitForFunction(()=>document.querySelector('#rr-pdf-status').textContent.startsWith('Page 1 of 2'));
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'reader overflow '+width);
  await page.locator('#rr-page-text summary').click();await page.waitForFunction(()=>document.querySelector('#rr-page-text-content').textContent.includes('Readable first PDF page'));
  await page.locator('#rr-next').click();await page.waitForFunction(()=>document.querySelector('#rr-page-text-content').textContent.includes('Readable second PDF page'));
  assert.equal(await page.locator('#rr-page-text-content').textContent(),'Readable second PDF page');assert.equal(await page.getByRole('link',{name:'Download PDF',exact:true}).getAttribute('href'),'/archive/download/fixture-01');
  await page.close();
 }
 console.log('PASS real browser 320/390/1440, modal and filter focus, pagination, current-page text, reader/download links.');
 }finally{if(browser)await browser.close();server.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
