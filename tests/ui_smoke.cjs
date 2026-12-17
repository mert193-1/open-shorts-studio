/* Optional desktop UI smoke: npm install --no-save playwright, install Chromium or set CHROMIUM_PATH. */
const { chromium } = require('playwright');
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const assert = require('node:assert/strict');
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'oss-ui-'));
const port=18847;
const server=spawn(process.env.PYTHON||'python',['app.py','--no-browser','--port',String(port)],{env:{...process.env,SHORTS_STUDIO_DATA:tmp},stdio:'ignore',cwd:path.resolve(__dirname,'..')});
(async()=>{
 let browser;
 try {
  for(let i=0;i<100;i++){try{if((await fetch('http://127.0.0.1:'+port+'/api/status')).ok)break}catch{};await new Promise(r=>setTimeout(r,100))}
  browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH||undefined,args:['--no-sandbox']});
  const page=await browser.newPage({viewport:{width:1440,height:1000}});
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto('http://127.0.0.1:'+port);
  await page.waitForFunction(()=>document.getElementById('engine').textContent.includes('ready'));
  assert.equal(await page.locator('#topic').inputValue(),'');
  assert.equal(await page.locator('#script').inputValue(),'');
  assert.equal(await page.locator('img[src*="/assets/"]').count(),0);
  if(process.env.OSS_UI_SCREENSHOT)await page.screenshot({path:process.env.OSS_UI_SCREENSHOT,fullPage:true});
  await page.locator('#topic').fill('Independent project');
  await page.locator('#script').fill('This first scene has more than nine words to keep it separate.\nThis is the second scene.');
  await page.locator('#voice').selectOption('silent');
  await page.locator('#quality').selectOption('720');
  await page.locator('#seconds-0').fill('1');await page.locator('#seconds-0').press('Tab');
  await page.locator('#seconds-1').fill('2');await page.locator('#seconds-1').press('Tab');
  await page.getByRole('button',{name:'Move scene down',exact:true}).first().click();
  assert.match(await page.locator('#script').inputValue(),/^This is the second scene/);
  await page.locator('input[value="kinetic"]').check();
  await page.locator('#render').click();
  await page.waitForFunction(()=>!document.getElementById('create-downloads').classList.contains('hidden'),{},{timeout:60000});
  await page.locator('#publish').click();
  await page.waitForFunction(()=>!document.getElementById('publish-result').classList.contains('hidden'),{},{timeout:30000});
  assert.match(await page.locator('#publish-titles').inputValue(),/Independent project/);
  await page.waitForFunction(()=>document.getElementById('cover-preview').complete&&document.getElementById('cover-preview').naturalWidth===1080);
  assert.deepEqual(errors,[]);
  page.once('dialog',dialog=>dialog.accept('Saved browser project'));
  await page.locator('#save-project').click();
  await page.waitForFunction(()=>document.getElementById('project-state').textContent.includes('· saved'));
  await page.reload();
  await page.locator('button[data-tab="library"]').click();
  await page.getByRole('button',{name:'Open project',exact:true}).first().click();
  await page.waitForFunction(()=>document.getElementById('topic').value==='Independent project');
  assert.match(await page.locator('#script').inputValue(),/^This is the second scene/);
  await page.setViewportSize({width:390,height:844});
  await page.goto('http://127.0.0.1:'+port);
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1),true);
  console.log('Browser UI: empty project, timeline reordering, silent render, cover, project reopen, mobile width; no JavaScript errors.');
 } finally {if(browser)await browser.close();server.kill();fs.rmSync(tmp,{recursive:true,force:true})}
})().catch(e=>{console.error(e);process.exitCode=1});
