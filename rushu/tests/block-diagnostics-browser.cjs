// Real Chromium QA; start a disposable local Rushu server, supply RUSHU_QA_URL.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
(async()=>{
 const base=process.env.RUSHU_QA_URL;
 if(!base)throw Error('RUSHU_QA_URL is required');
 const browser=await chromium.launch({...(process.env.RUSHU_QA_BROWSER_CHANNEL?{channel:process.env.RUSHU_QA_BROWSER_CHANNEL}:{executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium'}),headless:true,args:['--no-sandbox']});
 try{
  const page=await browser.newPage();
  await page.goto(base);await page.locator('#start-blank').click();
  const cell=page.locator('.cell.code').first(),input=cell.locator('textarea');
  const src="循 2 次\n 若 真 则\n  显 1.\n环.";
  await input.fill(src);
  await cell.locator('.cell-head .run-cell').click();
  const primary=cell.locator('button.diagnostic-jump').filter({hasText:'定位错误'});
  const related=cell.locator('button.diagnostic-jump').filter({hasText:'定位块起点'});
  await primary.waitFor();await related.waitFor();
  await primary.click();assert.equal(await input.evaluate(e=>e.value.slice(e.selectionStart,e.selectionEnd)),'环');
  await related.click();assert.equal(await input.evaluate(e=>e.value.slice(e.selectionStart,e.selectionEnd)),'若');
  await input.fill(src.replace('环.','然. 环.'));
  await related.waitFor({state:'hidden'});
  await cell.locator('.cell-head .run-cell').click();
  await page.waitForFunction(()=>!document.querySelector('#run-all').disabled);
  assert.equal(await related.count(),0);
  assert.match(await cell.locator('.cell-output').innerText(),/1\s+1/);
  console.log('PASS: real Chromium Python kernel primary/related jump, stale edit, corrected run');
 }catch(error){
  const page=browser.contexts()[0]?.pages()[0];
  if(page)console.error('Visible output on failure:',await page.locator('.cell-output').allTextContents());
  throw error;
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
