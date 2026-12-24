// Real Chromium QA; start a disposable local Rushu server, supply RUSHU_QA_URL.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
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
  // Import exact escaped CRLF through the ordinary .rushu.json file picker;
  // do not fill/normalize its textarea before executing.
  const importedPage=await browser.newPage({acceptDownloads:true});
  await importedPage.goto(base);
  const raw=src.replaceAll('\n','\r\n');
  const history={prompt:'练习',revisions:[{id:'original',timestamp:'2026-12-24T00:00:00.000Z',kind:'human',prompt:'练习',source:raw}]};
  const fixture={format:'rushu-notebook',version:1,title:'CRLF 控制',cells:[{id:'crlf-control',type:'code',source:raw,execution_backend:'python',generation:history,execution_count:null,outputs:[]},{id:'adjacent-control',type:'code',source:"显 '不运行'.",execution_backend:'browser-js',execution_count:null,outputs:[]}]};
  await importedPage.locator('#file-picker').setInputFiles({name:'crlf-control.rushu.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(fixture),'utf8')});
  const imported=importedPage.locator('.cell[data-cell-id="crlf-control"]');
  await imported.waitFor();
  const rawInput=imported.locator('.code-editor textarea');
  assert.equal(await rawInput.inputValue(),src,'CRLF display should be LF');
  assert.equal(await imported.locator('.code-editor pre').textContent(),src+'\n','mirror should agree with display');
  const request=importedPage.waitForRequest(r=>r.method()==='POST'&&new URL(r.url()).pathname.endsWith('/execute'));
  const response=importedPage.waitForResponse(async r=>{
   if(!new URL(r.url()).pathname.endsWith('/events'))return false;
   try{return (await r.json()).events?.some(e=>e.type==='error'&&e.cell_id==='crlf-control');}catch{return false;}
  });
  await imported.locator('.cell-head .run-cell').click();
  assert.equal((await request).postDataJSON().code,raw,'submitted source retained raw CRLF');
  const event=(await (await response).json()).events.find(e=>e.type==='error'&&e.cell_id==='crlf-control');
  assert.equal(event.diagnostic.source.source_version,createHash('sha256').update(raw).digest('hex'),'diagnostic identity hashes raw source');
  assert.deepEqual([event.diagnostic.line,event.diagnostic.col,event.diagnostic.related.line,event.diagnostic.related.col],[4,1,2,2]);
  const rawPrimary=imported.locator('button.diagnostic-jump').filter({hasText:'定位错误'});
  const rawRelated=imported.locator('button.diagnostic-jump').filter({hasText:'定位块起点'});
  const selection=()=>rawInput.evaluate(e=>({start:e.selectionStart,end:e.selectionEnd,text:e.value.slice(e.selectionStart,e.selectionEnd)}));
  await rawPrimary.click();const selectedPrimary=await selection();
  await rawRelated.click();const selectedRelated=await selection();
  console.log('CRLF imported selection evidence:',JSON.stringify({primary:selectedPrimary,related:selectedRelated}));
  const downloaded=importedPage.waitForEvent('download');
  await importedPage.locator('#save-book').click();
  const stream=await(await downloaded).createReadStream(),chunks=[];
  for await(const chunk of stream)chunks.push(chunk);
  const saved=JSON.parse(Buffer.concat(chunks).toString('utf8'));
  assert.equal(saved.cells[0].source,raw);assert.equal(saved.cells[0].execution_backend,'python');assert.deepEqual(saved.cells[0].generation,history);
  assert.deepEqual(saved.cells[1],fixture.cells[1]);
  // Editing invalidates both links even though the imported code displayed LF.
  await rawInput.press('End');await rawInput.press('Space');await rawRelated.waitFor({state:'hidden'});await rawPrimary.waitFor({state:'hidden'});
  assert.equal(selectedPrimary.text,'环','imported CRLF primary should select closing token');
  assert.equal(selectedRelated.text,'若','imported CRLF related should select opening token');
  console.log('PASS: imported CRLF primary/related and raw source/hash/history/backend preserved');

 }catch(error){
  const page=browser.contexts()[0]?.pages()[0];
  if(page)console.error('Visible output on failure:',await page.locator('.cell-output').allTextContents());
  throw error;
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
