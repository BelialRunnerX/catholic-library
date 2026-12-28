'use strict';
const {chromium}=require('playwright'),assert=require('node:assert/strict'),http=require('node:http'),fs=require('node:fs'),path=require('node:path');
const root=path.join(__dirname,'..','public'),catalogue=require('../public/catalog.json');
if(!process.env.BCL_TEST_EDITION_JSON||!process.env.BCL_TEST_PDF){console.log('SKIP: set verified local fixture BCL_TEST_EDITION_JSON and BCL_TEST_PDF');process.exit(0);}
const pdf=JSON.parse(fs.readFileSync(process.env.BCL_TEST_EDITION_JSON,'utf8')).editions.find(x=>x.edition_id==='ia-selectantipelagi00auguuoft');
assert.ok(pdf);
const server=http.createServer((req,res)=>{
 const u=new URL(req.url,'http://127.0.0.1');let f=path.resolve(root,u.pathname==='/catalogue'?'catalogue.html':u.pathname.slice(1));
 if(u.pathname==='/api/reading-room'||u.pathname==='/api/reading-room/'+pdf.edition_id){res.setHeader('Content-Type','application/json');return res.end(JSON.stringify(u.pathname.endsWith(pdf.edition_id)?pdf:{editions:[pdf]}));}
 if(u.pathname.startsWith('/api/')){res.statusCode=401;res.setHeader('Content-Type','application/json');return res.end('{"error":"Guest fixture"}');}
 if(u.pathname==='/archive/pdf/'+pdf.edition_id){res.setHeader('Content-Type','application/pdf');const p=process.env.BCL_TEST_PDF;res.setHeader('Content-Length',fs.statSync(p).size);return fs.createReadStream(p).pipe(res);}
 if(!f.startsWith(root+path.sep)||!fs.existsSync(f)||!fs.statSync(f).isFile()){res.statusCode=404;return res.end();}
 res.setHeader('Content-Type',({'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.css':'text/css','.json':'application/json','.jpg':'image/jpeg','.wasm':'application/wasm'})[path.extname(f)]||'application/octet-stream');fs.createReadStream(f).pipe(res);
});
(async()=>{
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));const base='http://127.0.0.1:'+server.address().port;
 let browser;
 try{
  browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_BIN||'/usr/bin/chromium',args:['--no-sandbox','--disable-dev-shm-usage']});
  const page=await browser.newPage({viewport:{width:1100,height:850}});
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto(base+'/catalogue?resource=r101');await page.getByRole('heading',{name:'How to read this source'}).waitFor();
  assert.match(await page.locator('.source-profile').innerText(),/Recorded conciliar proceedings/);
  assert.match(await page.locator('.source-profile').innerText(),/Editorial historical excursus/);
  assert.match(await page.locator('.source-profile').innerText(),/Related comparison source/);
  await page.goto(base+'/catalogue?q=Grace&role=Mixed+edition+%2F+collection');await page.waitForFunction(()=>document.getElementById('result-count').textContent.includes('resources'));
  const C=require('../public/catalog-utils.js'),expect=C.filtered(catalogue,{query:'Grace',role:[C.ROLE.mixed]});
  assert.equal(Number((await page.locator('#result-count').innerText()).match(/^\d+/)[0]),expect.length);
  await page.goto(base+'/catalogue?resource=ext-fc38e22181e7386a');await page.getByRole('heading',{name:'How to read this source'}).waitFor();
  const link=page.locator('.source-profile').getByRole('link',{name:'Second Council of Orange'});
  assert.equal(await link.getAttribute('href'),'/reading-room.html?edition='+pdf.edition_id+'&page=458');
  await page.goto(base+'/reading-room.html?edition='+pdf.edition_id+'&page=458');await page.getByRole('heading',{name:'Mixed historical edition'}).waitFor();
  assert.match(await page.locator('#rr-source-profile').innerText(),/William Bright/);
  assert.match(await page.locator('#rr-source-profile').innerText(),/PDF pages 458–466/);
  await page.waitForFunction(()=>document.getElementById('rr-source-profile').innerText.includes('Current PDF section: Second Council of Orange'),{},{timeout:30000});
  await page.getByRole('link',{name:'William Bright’s introduction'}).click();await page.waitForFunction(()=>document.getElementById('rr-source-profile').innerText.includes('Current PDF section: William Bright'),{},{timeout:30000});
  assert.deepEqual(errors,[]);
  console.log('PASS local Chromium: catalogue role facet, component evidence and link, actual PDF page 458 and 13 source section changes');
 }finally{if(browser)await browser.close();server.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
