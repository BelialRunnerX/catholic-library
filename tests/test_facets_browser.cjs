'use strict';
// Isolated browser regression for the local catalogue source. No live accounts or remote services.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const http=require('node:http'),fs=require('node:fs'),path=require('node:path');
const root=path.join(__dirname,'..','public');
let server=http.createServer((req,res)=>{
 const pathname=new URL(req.url,'http://127.0.0.1').pathname;
 if(pathname==='/api/reading-room'){res.setHeader('Content-Type','application/json');return res.end('{"editions":[]}');}
 const file=path.resolve(root,pathname==='/'?'index.html':pathname==='/catalogue'?'catalogue.html':pathname.slice(1));
 if(!file.startsWith(root+path.sep)||!fs.existsSync(file)){res.statusCode=404;return res.end();}
 const ext=path.extname(file);res.setHeader('Content-Type',({'.html':'text/html','.js':'text/javascript','.css':'text/css','.json':'application/json','.jpg':'image/jpeg'})[ext]||'application/octet-stream');fs.createReadStream(file).pipe(res);
});
(async()=>{
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));const url='http://127.0.0.1:'+server.address().port+'/catalogue';
 let browser;
 try{
  browser=await chromium.launch({headless:true,...(process.env.CHROMIUM_BIN?{executablePath:process.env.CHROMIUM_BIN}:{}),args:['--no-sandbox','--disable-dev-shm-usage']});
  const page=await browser.newPage({viewport:{width:1440,height:990}});
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto(url);await page.waitForFunction(()=>document.getElementById('result-count').textContent.includes('resources'));
  const check=async(key,value)=>{const locator=page.locator('#facet-group-'+key);if(!await locator.getAttribute('open')){if(!await locator.evaluate(el=>el.open))await locator.locator('summary').click();}const field=locator.getByRole('searchbox');if(await field.count())await field.fill(value);const exact=locator.locator('input[data-facet][value="'+value+'"]');await exact.check();};
  const count=async()=>Number((await page.locator('#result-count').textContent()).match(/^\d+/)[0]);
  const data=JSON.parse(fs.readFileSync(path.join(root,'catalog.json'),'utf8'));
  assert.equal(await count(),data.length);
  await check('author','St. Augustine');assert.equal(await count(),data.filter(r=>r.author==='St. Augustine').length);
  await check('author','St. Thomas Aquinas');assert.equal(await count(),data.filter(r=>['St. Augustine','St. Thomas Aquinas'].includes(r.author)).length);
  await check('source','New Advent');let expected=data.filter(r=>['St. Augustine','St. Thomas Aquinas'].includes(r.author)&&r.source==='New Advent');
  assert.equal(await count(),expected.length);
  await check('kind','Book');expected=expected.filter(r=>r.kind==='Book');assert.equal(await count(),expected.length);
  await check('topic','Grace');expected=expected.filter(r=>r.topics.includes('Grace'));assert.equal(await count(),expected.length);
  const urlCombined=page.url();assert.equal(new URL(urlCombined).searchParams.getAll('author').length,2);
  await page.getByRole('button',{name:'Remove Content type: Book'}).click();assert.equal(await page.locator('#active-chips [data-chip=kind]').count(),0);
  await page.goBack();assert.equal(await count(),expected.length);
  await page.goForward();assert.equal(await page.locator('#active-chips [data-chip=kind]').count(),0);
  await page.goto(urlCombined);assert.equal(await count(),expected.length);
  await page.locator('#facet-group-author summary').click();await page.locator('#facet-search-author').fill('St. Augustine');assert.equal(await page.locator('#facet-options-author input[value="St. Augustine"]').isChecked(),true);
  await page.locator('#clear-filters').click();assert.equal(await count(),data.length);
  await page.locator('#search').fill('papal-primacy');assert.equal(await count(),data.filter(r=>r.topics.some(t=>t.toLowerCase()==='papal primacy')).length);
  await page.getByRole('button',{name:'Remove search'}).click();assert.equal(await count(),data.length);
  await page.goto(url+'?author=St.+Augustine&source=USCCB');assert.equal(await count(),0);assert.equal(await page.getByText('No matching resources',{exact:true}).count(),1);
  await page.getByRole('button',{name:'Clear search and filters'}).click();assert.equal(await count(),data.length);
  await page.getByRole('button',{name:'Other Sources',exact:true}).click();await page.getByRole('heading',{name:'Other Sources',exact:true}).waitFor();
  await page.locator('button[data-source="New Advent"]').click();assert.equal(await count(),data.filter(r=>r.source==='New Advent').length);
  await page.locator('#clear-filters').click();
  if(!await page.locator('#facet-group-author').evaluate(el=>el.open))await page.locator('#facet-group-author summary').click();
  await page.getByRole('searchbox',{name:'Find authors'}).fill('St. Augustine');
  const first=page.locator('#facet-options-author input').first();await first.focus();
  // Space toggles—the native checkbox should retain keyboard focus during redraw.
  await page.keyboard.press('Space');assert.equal(await first.isChecked(),true);assert.equal(await first.evaluate(el=>document.activeElement===el),true);
  await check('source','New Advent');
  await page.locator('#result-title').scrollIntoViewIfNeeded();
  await page.screenshot({path:'/tmp/bcl-facet-desktop.png'});
  const mobile=await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true});
  mobile.on('pageerror',e=>errors.push(e.message));
  await mobile.goto(url);await mobile.waitForFunction(()=>document.getElementById('result-count').textContent.includes('resources'));
  await mobile.locator('#result-filters').click();assert.equal(await mobile.locator('#filters').isVisible(),true);assert.equal(await mobile.locator('#mobile-filters').getAttribute('aria-expanded'),'true');
  await mobile.locator('#facet-group-author summary').click();await mobile.locator('#facet-search-author').fill('Augustine');
  await mobile.locator('#facet-options-author input[value="St. Augustine"]').check();
  assert.equal(await mobile.locator('#filter-total').textContent(),'1');
  await mobile.locator('#show-results').click();assert.equal(await mobile.locator('#filters').isVisible(),false);assert.equal(await mobile.locator('#result-count').textContent(),data.filter(r=>r.author==='St. Augustine').length+' resources');
  await mobile.locator('#result-title').scrollIntoViewIfNeeded();await mobile.screenshot({path:'/tmp/bcl-facet-mobile.png'});
  assert.equal(await mobile.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true,'No horizontal overflow');
  assert.deepEqual(errors,[]);
  console.log('Desktop and mobile browser regressions passed: selection combinations, counts, history, exact subject, empty state, source portal, keyboard, and mobile UI.');
 }finally{if(browser)await browser.close();server.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
