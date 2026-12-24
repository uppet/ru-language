// Real Chromium keyboard/undo test; run against an isolated local Rushu server.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',headless:true,args:['--no-sandbox']});
 const page=await browser.newPage(),requests=[],errors=[];
 page.on('request',r=>requests.push(r.url()));page.on('pageerror',e=>errors.push(String(e)));
 try{
  await page.goto(process.env.RUSHU_QA_URL);
  await page.locator('#start-templates [data-template=generation]').click();
  await page.waitForFunction(()=>!document.querySelector('#run-all').disabled);
  const cell=page.locator('.cell.code').first(),input=cell.locator('.code-editor textarea'),prompt=cell.locator('.generation-panel textarea').first();
  const code="若 真 则\n显 '中文😀'.\n  然.\n# marker";
  const other=page.locator('.cell').nth(0),otherBefore=await other.textContent();
  const promptBefore=await prompt.inputValue(),historyBefore=await cell.locator('.generation-panel').textContent();
  const backend=cell.locator('input[type=checkbox]').first(),backendBefore=await backend.isChecked();
  const coherent=async text=>{
    assert.equal(await input.inputValue(),text);
    assert.equal(await cell.locator('.code-editor pre').textContent(),text+'\n');
    assert.equal(await prompt.inputValue(),promptBefore);
    assert.equal(await cell.locator('.generation-panel').textContent(),historyBefore);
    assert.equal(await other.textContent(),otherBefore);
    assert.equal(await backend.isChecked(),backendBefore);
  };
  await input.fill(code);await input.press('End');await page.keyboard.type('X');
  const original=code+'X',expected="若 真 则\n    显 '中文😀'.\n然.\n# markerX";
  const preview=cell.getByRole('button',{name:'预览并整理本格缩进',exact:true}),dialog=cell.locator('.format-preview');
  await preview.click();await dialog.waitFor({state:'visible'});assert.equal(await input.inputValue(),original);
  await dialog.getByRole('button',{name:'取消整理'}).click();assert.equal(await input.inputValue(),original);
  await preview.click();await dialog.waitFor({state:'visible'});
  await dialog.getByRole('button',{name:'应用本格缩进整理'}).click();
  await coherent(expected);assert(await input.evaluate(e=>e===document.activeElement));
  await page.keyboard.press('Control+z');await coherent(original);
  await page.keyboard.press('Control+z');await coherent(code);
  const downloadPromise=page.waitForEvent('download');
  await page.locator('#save-book').click();
  const download=await downloadPromise;
  const stream=await download.createReadStream(),chunks=[];
  for await (const chunk of stream) chunks.push(chunk);
  const saved=JSON.parse(Buffer.concat(chunks).toString('utf8'));
  assert.equal(saved.cells.find(c=>c.type==='code').source,code);
  assert(saved.cells.every(c=>c.execution_count===null&&c.outputs.length===0));
  assert(!requests.some(x=>/\/(execute|generate)(?:$|\?)/.test(x)));
  assert.deepEqual(errors,[]);
  console.log('format preview/cancel/apply and two native undo steps passed');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
