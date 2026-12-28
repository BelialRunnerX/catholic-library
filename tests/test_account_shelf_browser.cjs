'use strict';
// Real local HTTP server, temporary test accounts. No production data or writes.
const {chromium}=require('playwright'),assert=require('node:assert/strict'),net=require('node:net'),fs=require('node:fs'),os=require('node:os'),path=require('node:path'),{spawn}=require('node:child_process');
(async()=>{
 const listener=net.createServer();await new Promise(r=>listener.listen(0,'127.0.0.1',r));const port=listener.address().port;await new Promise(r=>listener.close(r));
 const origin='http://127.0.0.1:'+port,temp=fs.mkdtempSync(path.join(os.tmpdir(),'bcl-account-ui-'));let browser;
 const proc=spawn(process.env.PYTHON||'python',['-m','uvicorn','app:app','--host','127.0.0.1','--port',String(port),'--no-access-log'],{cwd:path.join(__dirname,'..'),env:{...process.env,BCL_INSECURE_DEV:'1',BCL_ORIGINS:origin,BCL_DB_PATH:path.join(temp,'test.sqlite3')},stdio:'ignore'});
 try{
  for(let i=0;i<100;i++){try{if((await fetch(origin+'/healthz')).ok)break;}catch{}if(i===99)throw Error('local test server did not start');await new Promise(r=>setTimeout(r,100));}
  browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_BIN||'/usr/bin/chromium',args:['--no-sandbox','--disable-dev-shm-usage']});
  const page=await browser.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto(origin+'/catalogue.html');await page.locator('.card').first().waitFor();
  // Legacy local data is untouched but no longer read into a public catalogue or private shelf.
  await page.evaluate(()=>{localStorage.setItem('bcl-custom',JSON.stringify([{title:'Legacy guest hidden book',url:'https://example.org/old'}]));localStorage.setItem('bcl-saved','["r001"]');});await page.reload();await page.locator('.card').first().waitFor();
  assert.equal(await page.locator('#nav-saved,[data-save],#add-dialog').count(),0);assert.equal(await page.getByText('Legacy guest hidden book',{exact:true}).count(),0);
  const add=page.locator('.card .booklink').filter({hasText:'Add to bookshelf'}).first();await add.click();await page.locator('#signedout').waitFor();assert.equal(await page.locator('#shelfapp').isVisible(),false);
  await page.locator('#auth-signup').click();await page.locator('#auth-username').fill('BrowserReaderA');await page.locator('#auth-password').fill('Test-only-Password-1234');await page.locator('#auth-confirm').fill('Test-only-Password-1234');await page.locator('#auth-submit').click();await page.locator('#shelfapp').waitFor();
  await page.waitForFunction(()=>document.querySelector('#book-form [name=title]').value.length>0);const catalogueTitle=await page.locator('#book-form [name=title]').inputValue();await page.locator('#book-form button[type=submit]').click();await page.getByRole('heading',{name:catalogueTitle,exact:true}).waitFor();
  await page.locator('#clear-edit').click();await page.locator('#book-form [name=title]').fill('My own physical book');await page.locator('#book-form [name=author]').fill('Personal writer');await page.locator('#book-form [name=owned]').check();await page.locator('#book-form [name=status]').selectOption('reading');await page.locator('#book-form button[type=submit]').click();await page.getByRole('heading',{name:'My own physical book',exact:true}).waitFor();assert.equal(await page.locator('#n-all').textContent(),'2');
  await page.locator('#signout').click();await page.locator('#signedout').waitFor();assert.equal(await page.locator('#shelfapp').isVisible(),false);
  await page.goto(origin+'/?saved=1');await page.waitForURL('**/bookshelf.html');await page.locator('#signedout').waitFor();assert.equal(await page.evaluate(()=>localStorage.getItem('bcl-saved')),'["r001"]');
  const fresh=await browser.newPage();fresh.on('pageerror',e=>errors.push(e.message));await fresh.goto(origin+'/bookshelf.html');await fresh.locator('#signedout').waitFor();await fresh.locator('#auth-username').fill('BrowserReaderA');await fresh.locator('#auth-password').fill('Test-only-Password-1234');await fresh.locator('#auth-submit').click();await fresh.getByRole('heading',{name:'My own physical book',exact:true}).waitFor();assert.equal(await fresh.locator('#n-all').textContent(),'2');
  assert.equal(await fresh.evaluate(()=>localStorage.getItem('bcl-saved')),null);assert.deepEqual(errors,[]);
  console.log('PASS: account-only browser shelf; guest catalogue, old shelf redirect, login, catalogue item, personal book, logout, new browser persisted account and no local storage.');
 }finally{if(browser)await browser.close();proc.kill('SIGTERM');await new Promise(r=>proc.once('exit',r));fs.rmSync(temp,{force:true,recursive:true});}
})().catch(e=>{console.error(e);process.exitCode=1;});
