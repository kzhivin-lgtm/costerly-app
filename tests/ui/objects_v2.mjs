import {clickDisclosure} from './disclosure.mjs';
import {checkLateProjectNaming,checkFastManualProjectNaming} from './late_project_naming.mjs';
import { statePath, reportPath, fixturePath, chromeOptions, checkClosingGap } from './support.mjs';
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,rmSync,existsSync} from 'node:fs';
import {createServer} from 'node:http';
import {setTimeout as delay} from 'node:timers/promises';
import {chromium} from 'playwright';
import {checkNumericCancellation,checkImmediateNumericReentry} from './numeric_cancel.mjs';
const config=statePath('scenario.json'),prices=statePath('objects-prices.json');
let priceDelay=0,priceFailure=false,quantityDelay=0,quantityFailure=false;
for(const file of ['object-approvals.json','object-names.json','objects-prices.json','object-quantities.json','generated-proposal.json','generated-proposal-history.json','generation-failure','proposal-delay','browser-journal'])rmSync(statePath(file),{force:true});
writeFileSync(config,JSON.stringify({objects_v2:true,detail_prefetch:true}));
writeFileSync(statePath('hold-object-preparation'),'hold');

const server=createServer(async(req,res)=>{
 if(/^\/generated-summary-v\d+\.xlsx$/.test(req.url)){
  const version=Number(req.url.match(/-v(\d+)/)[1]);
  const path=statePath('summary-v'+version+'.xlsx');
  if(!existsSync(path))return res.writeHead(404).end();
  return res.writeHead(200,{'Content-Type':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
   'Content-Disposition':`attachment; filename="V${version}_Summary.xlsx"`}).end(readFileSync(path));
 }
 if(/^\/generated-proposal(?:-v\d+)?\.pdf$/.test(req.url)){
  const version=Number(req.url.match(/-v(\d+)/)?.[1]||1);
  return res.writeHead(200,{'Content-Type':'application/pdf','Content-Disposition':`attachment; filename="Proposal_V${version}.pdf"`}).end(`%PDF-1.4\nfixture proposal V${version}\n`);
 }
 if(req.url.startsWith('/rest/v1/')){
  const headers={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'authorization,apikey,content-type,prefer','Access-Control-Allow-Methods':'POST,OPTIONS'};
  if(req.method==='OPTIONS')return res.writeHead(204,headers).end();
  let body='';for await(const chunk of req)body+=chunk;
  const row=JSON.parse(body);
  if(req.url.includes('/rpc/save_rfq_object_quantity')){
   await new Promise(resolve=>setTimeout(resolve,row.p_quantity===4?300:quantityDelay));
   if(quantityFailure)return res.writeHead(503,headers).end();
   const file=statePath('object-quantities.json'),values=existsSync(file)?JSON.parse(readFileSync(file)):{};
   values[row.p_estimate_id+':'+row.p_object_id]=row.p_quantity;
   const approvalsFile=statePath('object-approvals.json'),approvals=existsSync(approvalsFile)?JSON.parse(readFileSync(approvalsFile)):{};
   approvals[row.p_object_id]=false;writeFileSync(approvalsFile,JSON.stringify(approvals));
   writeFileSync(file,JSON.stringify(values));return res.writeHead(200,{...headers,'Content-Type':'application/json'}).end(JSON.stringify({quantity:row.p_quantity}));
  }
  await new Promise(resolve=>setTimeout(resolve,row.value===333?300:priceDelay));
  if(priceFailure)return res.writeHead(503,headers).end();
  const latest=existsSync(prices)?JSON.parse(readFileSync(prices)):[];
  const filtered=latest.filter(old=>old.object_key!==row.object_key||old.field!==row.field);filtered.push(row);writeFileSync(prices,JSON.stringify(filtered));
  return res.writeHead(204,headers).end();
 }
 if(req.url.startsWith('/api/'))return res.writeHead(202).end();
 const html=readFileSync('cloudflare/index.html','utf8').replace('data-src="https://core.costerly.ai/?embed=true"','data-src="http://127.0.0.1:8789/?embed=true"');
 res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(html);
});
await new Promise(resolve=>server.listen(8798,'127.0.0.1',resolve));
const browser=await chromium.launch(chromeOptions),report={};
try{
 const page=await browser.newPage({viewport:{width:1440,height:1000}});page.setDefaultTimeout(15000);
 await page.addInitScript(()=>{if(window!==top)return;window.objectsReady=[];addEventListener('message',event=>{if(event.data?.type==='costerly:app-ready')objectsReady.push({screen:event.data.screen,id:event.data.transitionId,at:Date.now()});});});
 const errors=[];page.on('pageerror',error=>errors.push(error.message));
 await page.goto('http://127.0.0.1:8798/');await page.locator('iframe.is-ready').waitFor();
 const core=page.frameLocator('#costerly-app-frame');const frame=await(await page.locator('#costerly-app-frame').elementHandle()).contentFrame();
 report.transitions=[];
 await frame.evaluate(()=>document.addEventListener('click',()=>{window.lastNavigationClickAt=Date.now();},true));
 async function move(control,screen){
  const before=await page.evaluate(()=>objectsReady.length);
  const previous=await core.locator('[data-costerly-render-id]').last().getAttribute('data-costerly-render-id');
  await control.click();
  await core.locator(`[data-costerly-screen="${screen}"]:not([data-costerly-render-id="${previous}"])`).waitFor({state:'attached'});
  await page.waitForFunction(({before,screen})=>objectsReady.slice(before).some(event=>event.id&&event.screen===screen),{before,screen});
  await core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
  const clickAt=await frame.evaluate(()=>window.lastNavigationClickAt);
  const ready=await page.evaluate(()=>objectsReady.at(-1));
  report.transitions.push({target:screen,clickToReadyMs:ready.at-clickAt});
 }
 await move(core.getByRole('button',{name:'Last Estimate',exact:true}),'file_review');
 await move(core.getByRole('button',{name:/^continue to project$/i}),'objects');
 await core.locator('.objects-pricing-table').waitFor();
 await page.locator('iframe.is-ready').waitFor();
 assert.equal(await core.locator('.objects-cycle-metrics').isVisible(),false,'Project Dashboard starts collapsed');
 const notes=await core.locator('.objects-pricing-materials,.objects-pricing-suggestion,.objects-pricing-summary-note').evaluateAll(nodes=>nodes.map(n=>getComputedStyle(n).fontStyle));
 assert.ok(notes.length);assert.ok(notes.every(n=>n==='italic'),JSON.stringify(notes));
 assert.equal(await core.getByRole('link',{name:/^(Done|Review)$/i}).count(),1,'Completed calculation stays Review while its read-only view prepares');
 assert.equal(await core.getByText('Estimating',{exact:true}).count(),0,'View preparation must not pretend to be estimation');
 // V5.4 exposes the completed calculation before its view cache is warm.
 // Exercise that cold Review behind the existing cover, then use the real
 // ready Object/Back boundary before measuring the independent Dashboard click.
 await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
 await core.locator('#costerly-workflow-transition').waitFor({state:'visible'});
 rmSync(statePath('hold-object-preparation'));
 await core.locator('.object-detail-shell').waitFor();
 await core.locator('[data-overhead-ready="true"]').waitFor();
 await core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 await core.getByRole('link',{name:'Back to Project',exact:true}).click();
 await core.locator('.objects-pricing-table').waitFor();
 await core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 await core.getByRole('link',{name:/^(Done|Review)$/i}).waitFor();
 report.completedReviewIndependentOfViewPreparation=true;
 const metricDefaultJournal=readFileSync(statePath('browser-journal'),'utf8');
 await core.getByRole('button',{name:'Expand technical metrics',exact:true}).click();
 assert.equal(await core.locator('.objects-cycle-metrics').isVisible(),true);
 assert.equal(readFileSync(statePath('browser-journal'),'utf8'),metricDefaultJournal,'Opening Dashboard has no read/write/rerun');

 const set=()=>core.getByRole('button',{name:'Save Prices',exact:true});
 const generate=()=>core.getByRole('button',{name:'SAVE PROJECT',exact:true});
 assert(await set().isDisabled());assert(await generate().isDisabled());
 assert.equal(await core.getByRole('button',{name:'Parts Check',exact:true}).count(),0);
 await frame.evaluate(()=>document.fonts.ready);
 assert.equal(await core.locator('h1 .workflow-title-text').innerText(),'Project');
 const logoAxis=await frame.evaluate(async()=>{
  const img=document.querySelector('.objects-estimation-header .workflow-title-mark img');await img.decode();
  const r=img.getBoundingClientRect(),canvas=document.createElement('canvas');
  canvas.width=Math.ceil(r.width*4);canvas.height=Math.ceil(r.height*4);
  const context=canvas.getContext('2d');context.drawImage(img,0,0,canvas.width,canvas.height);
  const pixels=context.getImageData(0,0,canvas.width,canvas.height).data;let first=canvas.width;
  for(let y=0;y<canvas.height;y++)for(let x=0;x<first;x++)if(pixels[(y*canvas.width+x)*4+3]>20)first=x;
  return {artwork:r.x+first/4,body:document.querySelector('.objects-pricing-header').getBoundingClientRect().x};
 });
 assert(Math.abs(logoAxis.artwork-logoAxis.body)<=1,JSON.stringify(logoAxis));report.logoAxis=logoAxis;
 report.geometry=await frame.evaluate(()=>{
  const box=node=>{const b=node.getBoundingClientRect();return{x:b.x,y:b.y,width:b.width,height:b.height};};
  const controls=document.querySelector('[class*="st-key-costerly_header_controls"]');
  const metrics=document.querySelector('.objects-cycle-metrics');
  const title=document.querySelector('h1.workflow-title');
  const buttons=[...document.querySelectorAll('.st-key-objects_actions button')];
  return{title:box(title),controls:box(controls),metrics:box(metrics),dashboard:box(document.querySelector('.objects-technical-metrics')),buttons:buttons.map(box),projectInput:box(document.querySelector('.objects-pricing-project-cost-cell .objects-pricing-price-input')),qty:box(document.querySelector('.objects-pricing-quantity-input')),
   stages:box(document.querySelector('.objects-workflow-stages')),tableHead:box(document.querySelector('.objects-pricing-header')),
   summary:box(document.querySelector('.objects-pricing-summary')),summaryTitle:box(document.querySelector('.objects-pricing-summary-title')),
   summaryValues:[...document.querySelectorAll('[data-summary-field]')].map(box),stageColors:[...document.querySelectorAll('.objects-workflow-stages strong')].map(node=>getComputedStyle(node).color)};
 });
 await page.screenshot({path:reportPath('objects-v2-initial.png'),fullPage:true});
 assert(report.geometry.controls.y>report.geometry.title.y);
 const center=b=>b.y+b.height/2,right=b=>b.x+b.width;
 assert(Math.abs(center(report.geometry.controls)-center(report.geometry.title)-4)<.1,JSON.stringify(report.geometry));
 assert(Math.abs(right(report.geometry.controls)-right(report.geometry.title))<.1);
 assert.equal(report.geometry.dashboard.y-report.geometry.controls.y-report.geometry.controls.height,8);
 assert(Math.abs(right(report.geometry.dashboard)-right(report.geometry.controls))<.1);
 assert.equal(report.geometry.buttons.length,3);assert(Math.max(...report.geometry.buttons.map(b=>b.width))-Math.min(...report.geometry.buttons.map(b=>b.width))<2);
 assert.equal(report.geometry.projectInput.width,122);assert(Math.abs(report.geometry.projectInput.x-report.geometry.qty.x)<4);
 const geometry=report.geometry;
 assert.equal(geometry.stages.y-geometry.title.y,118);
 assert.equal(geometry.tableHead.y-geometry.stages.y-geometry.stages.height,50);
 const topSpace=geometry.summaryTitle.y-geometry.summary.y;
 const bottomSpace=geometry.buttons[0].y-Math.max(...geometry.summaryValues.map(box=>box.y+box.height));
 assert(bottomSpace>=topSpace-4,JSON.stringify({topSpace,bottomSpace}));
 report.footer=await checkClosingGap(frame,'.st-key-objects_actions');
 assert(geometry.stageColors.every(color=>color===geometry.stageColors[0]),JSON.stringify(geometry.stageColors));
 assert(!/subtotal/i.test(await core.locator('body').innerText()));
 assert(!(await core.locator('[title]').evaluateAll(nodes=>nodes.map(node=>node.title).join(' '))).match(/subtotal/i));
 assert.deepEqual(await core.locator('.objects-workflow-stages strong').allTextContents(),['Review Objects','Save Prices','Save Project']);
 assert.equal(await core.locator('.objects-workflow-stages [data-stage="2"] small, .objects-workflow-stages [data-stage="3"] small').count(),0);
 assert(await core.getByRole('button',{name:'Download Summary',exact:true}).isDisabled());
 assert(await core.getByRole('button',{name:'Download Proposal',exact:true}).isDisabled());
 assert.equal(await core.locator('.objects-document-icon--excel').innerText(),'X');
 const iconState=()=>frame.evaluate(()=>[...document.querySelectorAll('.objects-document-button')].map(n=>{
  const icon=n.querySelector('.objects-document-icon'),r=icon.getBoundingClientRect();
  return{x:r.x,color:getComputedStyle(icon).color};
 }));
 const initialIcons=await iconState();
 assert.equal(initialIcons[0].x,initialIcons[1].x,'Document frames share the left edge');
 assert.equal(initialIcons[0].color,initialIcons[1].color,'Unavailable document icons are equally grey');
 report.documentIcons={initial:initialIcons};
 const baseline=JSON.parse(readFileSync(fixturePath('objects_v22_geometry.json'),'utf8'));
 // Approved V2.4 lifts the body26px; keep every other coordinate/dimension strict.
 // Only the intrinsically sized VAT
 // text box uses frozen V2.2 typography rendered with this platform's fonts,
 // rather than treating macOS glyph widths as a Linux layout requirement.
 const intrinsicWidths=await frame.evaluate(references=>Object.fromEntries(Object.entries(references).map(([selector,reference])=>{
  const host=document.createElement('div');host.style.cssText='position:fixed;left:-10000px;top:0;visibility:hidden;';
  const shadow=host.attachShadow({mode:'closed'});shadow.innerHTML=reference.html.replace('font-size:18px;line-height:1.2;font-weight:700','font-size:30px;line-height:1.2;font-weight:400');document.body.append(host);
  try{return[selector,shadow.firstElementChild.getBoundingClientRect().width];}finally{host.remove();}
 })),baseline.intrinsic_width_references);
 report.intrinsicWidths=intrinsicWidths;
 report.protectedGeometry={};report.serviceHitAreas=[];
 for(const width of [1440,2536]){
  await page.setViewportSize({width,height:1244});
  const actual=await frame.evaluate(selectors=>{
   const box=n=>{const b=n.getBoundingClientRect();return{x:b.x,y:b.y,width:b.width,height:b.height};};
   const preserved=Object.fromEntries(selectors.map(s=>[s,box(document.querySelector(s==='.objects-pricing-row--project-cost'?'.objects-pricing-row[data-object-key="delivery"]':s))]));
   const list=document.querySelector('.objects-workflow-stages'),steps=[...list.children];
   const lines=steps.slice(0,2).map(n=>parseFloat(getComputedStyle(n,'::after').width));
   const end=document.querySelector('[data-stage="3"] .objects-stage-group').getBoundingClientRect().right;
   const action=document.querySelector('.objects-pricing-action-cell').getBoundingClientRect().right;
   const docs=box(document.querySelector('.objects-pricing-downloads'));
   const heading=box(document.querySelector('.objects-pricing-summary-title'));
   const documents=[...document.querySelectorAll('.objects-document-button')].map(box);
   const back=box(document.querySelector('.st-key-objects_actions button'));
   return{preserved,lines,end,action,docs,heading,documents,back,productionHeight:box(document.querySelector('[data-commercial-term="production_time_working_days"]').closest('.objects-pricing-row')).height};
  },Object.keys(baseline.viewports[width]));
  for(const [selector,expected] of Object.entries(baseline.viewports[width]))for(const [axis,recorded] of Object.entries(expected)){
   if(selector==='.st-key-objects_actions'&&axis==='y')continue; //9.45 pins the terminal gap, all other axes remain strict.
   // Owner-approved2.18 adds one service row and raises only Price/VAT values to30px
   const shifted=selector==='.objects-pricing-row--project-cost'||selector.startsWith('.objects-pricing-summary')||selector==='.st-key-objects_actions';
   const larger=selector==='.objects-pricing-summary-price'||selector==='.objects-pricing-summary-vat';
   //2.19 reserves the same two-line helper region in every row, keeping all
   // existing field axes and typography. Only row heights/later y positions move.
   const rowHeight=133, rowGrowth=rowHeight-baseline.viewports[width]['.objects-pricing-row--project-cost'].height;
   const wholeRow=selector==='.objects-pricing-row--project-cost'||selector==='.objects-pricing-row:not(.objects-pricing-row--project-cost)';
   const laterGrowth=selector==='.objects-pricing-row--project-cost'?rowGrowth:selector.startsWith('.objects-pricing-summary')||selector==='.st-key-objects_actions'?3*rowGrowth:0;
   const value=axis==='width'&&selector in intrinsicWidths?intrinsicWidths[selector]:recorded+(axis==='y'&&selector!=='h1.workflow-title'?-26:0)+(axis==='y'&&shifted?actual.productionHeight:0)+(axis==='y'?laterGrowth:0)+(axis==='height'&&larger?14.40625:0)+(axis==='height'&&wholeRow?rowGrowth:0);
   assert(Math.abs(actual.preserved[selector][axis]-value)<.1,JSON.stringify({width,selector,axis,expected:value,actual:actual.preserved[selector][axis]}));
  }
  assert.equal(actual.productionHeight,133);
  assert.equal(await core.locator('.objects-pricing-row').evaluateAll(nodes=>new Set(nodes.map(n=>n.getBoundingClientRect().height)).size),1,'Object and service divider intervals match');
  await checkClosingGap(frame,'.st-key-objects_actions');
  assert(Math.abs(actual.lines[0]-actual.lines[1])<1);
  assert(Math.abs(actual.end-actual.action)<1);
  assert(Math.abs(actual.docs.y-actual.heading.y)<.1);
  for(const b of actual.documents)assert(Math.abs(b.width-actual.back.width/2)<.1);
  assert.equal(actual.documents[0].x,actual.documents[1].x);
  assert.equal(actual.documents[1].y-actual.documents[0].y-actual.documents[0].height,8);
  report.protectedGeometry[width]=actual;
  for(const key of ['delivery','installation']){
   const field=core.locator('.objects-pricing-row[data-object-key="'+key+'"] .objects-pricing-price-input');
   const b=await field.boundingBox();assert.equal(b.width,122);
   await field.click();assert(await field.evaluate(n=>document.activeElement===n));
   for(const distance of [1,4,8])for(const [side,x,y] of [['left',b.x-distance,b.y+b.height/2],['right',b.x+b.width+distance,b.y+b.height/2],['above',b.x+b.width/2,b.y-distance],['below',b.x+b.width/2,b.y+b.height+distance]]){
    await frame.evaluate(()=>document.activeElement?.blur());await page.mouse.click(x,y);
    assert(!(await field.evaluate(n=>document.activeElement===n)),key+' activated by '+side+' click');
    report.serviceHitAreas.push({width,key,side,distance,focused:false});
   }
  }
  await page.screenshot({path:reportPath('objects-v24-'+width+'.png'),fullPage:true});
 }
 await page.setViewportSize({width:1440,height:1000});
 const beforeJournal=readFileSync(statePath('browser-journal'),'utf8');
 const toggle=core.getByRole('button',{name:'Collapse technical metrics',exact:true});
 const dashboard=await core.locator('.objects-technical-metrics').boundingBox();
 const toggleBox=await toggle.boundingBox();
 assert(Math.abs(toggleBox.x+toggleBox.width-dashboard.x-dashboard.width)<1,'Metrics arrow is fixed at the right edge');
 const metricText=await core.locator('.objects-cycle-metrics').innerText();
 assert.match(metricText,/^T:\S+ TC:\S+ U:\S+ F:\S+\nR1:/);assert(!metricText.includes('Saved bench'));
 const metricsMarkup=await core.locator('.objects-cycle-metrics').innerHTML();
 report.metricsCounts=[];
 for(const count of [1,5,10,12,40]){
  await core.locator('.objects-cycle-metrics').evaluate((n,count)=>{
   const first='<span>T:<strong>92s</strong></span> <span>TC:<strong>8c</strong></span> <span>U:<strong>24s</strong></span> <span>F:<strong>12s</strong></span>';
   n.innerHTML=first+Array.from({length:count},(_,i)=>(i%4?' ':'<br>')+'<span>R'+(i+1)+':<strong>123s</strong></span>').join('');
  },count);
  const sizing=await frame.evaluate(()=>{
   const m=document.querySelector('.objects-cycle-metrics'),b=document.querySelector('.objects-metrics-toggle').getBoundingClientRect(),d=document.querySelector('.objects-technical-metrics').getBoundingClientRect();
   return{viewport:innerWidth,x:d.x,right:d.right,width:d.width,arrowRight:b.right,client:m.clientWidth,scroll:m.scrollWidth,
    bottom:d.bottom,stages:document.querySelector('.objects-workflow-stages').getBoundingClientRect().top,
    visible:m.clientHeight,total:m.scrollHeight,tops:[...m.querySelectorAll('span')].map(n=>n.getBoundingClientRect().top)};
  });
  assert(sizing.x>=0&&sizing.right<=sizing.viewport,'Many metrics stay inside the viewport: '+JSON.stringify(sizing));
  assert(Math.abs(sizing.arrowRight-sizing.right)<1);
  assert(sizing.bottom<=sizing.stages&&sizing.scroll<=sizing.client+1,JSON.stringify(sizing));
  assert.equal(sizing.tops.length,count+4);
  assert.ok(sizing.tops.every((y,i)=>Math.abs(y-sizing.tops[0]-15*Math.floor(i/4))<1),JSON.stringify(sizing));
  assert.equal(sizing.total>sizing.visible,count>12,JSON.stringify(sizing));
  if(count===1) await page.screenshot({path:reportPath('dashboard-four-readings.png')});
  report.metricsCounts.push({count,...sizing});
 }
 await core.locator('.objects-cycle-metrics').evaluate((n,markup)=>n.innerHTML=markup,metricsMarkup);
 const arrowBefore=await toggle.boundingBox();await toggle.click();
 assert(!(await core.locator('.objects-cycle-metrics').isVisible()));
 await frame.evaluate(()=>{const n=document.querySelector('.objects-technical-metrics'),copy=n.cloneNode(true),button=copy.querySelector('button');button.setAttribute('aria-expanded','true');button.setAttribute('aria-label','Collapse technical metrics');n.replaceWith(copy);});
 await core.getByRole('button',{name:'Expand technical metrics',exact:true}).waitFor();
 assert(!(await core.locator('.objects-cycle-metrics').isVisible()));
 const arrowAfter=await core.getByRole('button',{name:'Expand technical metrics',exact:true}).boundingBox();
 assert.equal(arrowBefore.x,arrowAfter.x);assert.equal(arrowBefore.y,arrowAfter.y);
 assert.equal(readFileSync(statePath('browser-journal'),'utf8'),beforeJournal,'Dashboard toggle must not rerun/read/write');
 const zeroService=core.locator('[data-object-key="delivery"] .objects-pricing-price-input');
 const previousZero=await zeroService.evaluate(n=>{
  const row=n.closest('[data-estimate-id]'),key=row.dataset.estimateId;
  const prices=window.__costerlyObjectsManualSalePrices[key];
  const previous={text:n.textContent,had:Object.hasOwn(prices,'delivery'),value:prices.delivery};
  prices.delivery=0;n.textContent='₪0';return previous;
 });
 await zeroService.focus();assert.equal(await zeroService.innerText(),'');
 await zeroService.press('Tab');assert.equal(await zeroService.innerText(),'₪0');
 assert(!existsSync(prices),'Zero focus and untouched blur must not write a price');
 await zeroService.evaluate((n,previous)=>{
  const prices=window.__costerlyObjectsManualSalePrices[n.closest('[data-estimate-id]').dataset.estimateId];
  if(previous.had)prices.delivery=previous.value;else delete prices.delivery;
  n.textContent=previous.text;
 },previousZero);
 await zeroService.focus();await zeroService.press('Tab');
 assert(!existsSync(prices),'Focus-only interactions must not write prices');
 for(const field of [core.locator('.objects-pricing-sale-cell .objects-pricing-price-input').first(),core.locator('[data-object-key="delivery"] .objects-pricing-price-input')]){
  for(const x of [8,50,100]){
   await field.click({position:{x,y:20}});
   assert(await field.evaluate(input=>{const s=getSelection(),r=s.getRangeAt(0).cloneRange();r.selectNodeContents(input);r.setEnd(s.anchorNode,s.anchorOffset);return r.toString().length===input.textContent.length;}),'Pointer entry always positions the shared end caret');
  }
  await field.press('Tab');
 }
 const production=core.getByRole('textbox',{name:'Estimated production time',exact:true});
 await production.click();await production.pressSequentially('1');
 assert(await production.evaluate(input=>{const r=document.createRange();r.selectNodeContents(input);const t=r.getBoundingClientRect(),b=input.getBoundingClientRect();return Math.abs(t.x+t.width/2-b.x-b.width/2)<1;}),'Active day text stays centered');
 const financialBefore=await core.locator('[data-summary-field]').allTextContents();
 const productionSaved=page.waitForResponse(response=>response.url().includes('/rfq_estimate_pricing_overrides')&&response.request().method()==='POST'&&response.request().postDataJSON()?.field==='production_time_working_days');
 await production.fill('15');await production.press('Enter');assert.equal((await productionSaved).status(),204);
 assert.equal(JSON.parse(readFileSync(prices)).find(row=>row.object_key==='__project__').value,15);
 assert.deepEqual(await core.locator('[data-summary-field]').allTextContents(),financialBefore,'Production days never enter financial totals');
 assert.equal(await production.innerText(),'15 w.days');
 await production.click();assert.equal(await production.innerText(),'15');
 await production.evaluate(input=>{const data=new DataTransfer();data.setData('text/plain','12.5');input.dispatchEvent(new ClipboardEvent('paste',{bubbles:true,cancelable:true,clipboardData:data}));});
 assert.equal(await production.innerText(),'15','Fractional day paste is rejected without silently concatenating digits');
 for(const [value,key] of [['0','Enter'],['1.5','Enter'],['-2','Tab'],['16','Escape']]){
  await production.fill(value);await production.press(key);
  assert.equal(await production.innerText(),'15 w.days');
  assert.equal(JSON.parse(readFileSync(prices)).find(row=>row.field==='production_time_working_days').value,15);
 }
 const arch=core.getByRole('textbox',{name:'arch %',exact:true});
 const archLabel=core.getByText('arch %',{exact:true});
 const durationLabel=core.getByText('Estimated production time',{exact:true});
 const labelSize=label=>label.evaluate(node=>getComputedStyle(node).fontSize);
 assert.equal(await labelSize(archLabel),'18px');
 assert.equal(await labelSize(durationLabel),'22px');
 assert.equal(await archLabel.evaluate(node=>getComputedStyle(node).fontWeight),'400');
 const archBox=await arch.boundingBox(),saleBox=await core.locator('.objects-pricing-sale-cell .objects-pricing-price-input').first().boundingBox();
 assert.ok(Math.abs(archBox.x-saleBox.x)<1,'Arch % aligns with the sale-price input');
 assert.ok(archBox.width>=100,'Arch % has room for editing');
 const objectSaleTotal=core.locator('.objects-pricing-sale-total-cell').first();
 const installationPrice=core.locator('[data-object-key="installation"] .objects-pricing-price-input');
 const baseObjectTotal=await objectSaleTotal.innerText();
 const baseInstallation=await installationPrice.innerText();
 const archSaved=page.waitForResponse(response=>response.url().includes('/rfq_estimate_pricing_overrides')&&response.request().method()==='POST'&&response.request().postDataJSON()?.field==='architectural_percent');
 await arch.fill('10');await arch.press('Enter');assert.equal((await archSaved).status(),204);
 assert.equal(await arch.innerText(),'10%');
 assert.equal(await core.locator('.objects-pricing-arch-term .objects-pricing-suggestion').innerText(),'Optional');
 assert.notEqual(await objectSaleTotal.innerText(),baseObjectTotal);
 assert.notEqual(await installationPrice.innerText(),baseInstallation);
 await installationPrice.focus();assert.equal(await installationPrice.innerText(),baseInstallation.replace(/[^0-9]/g,''));
 await installationPrice.press('Escape');
 assert.equal(JSON.parse(readFileSync(prices)).some(row=>row.object_key==='installation'),false);
 assert.equal(JSON.parse(readFileSync(prices)).find(row=>row.field==='architectural_percent').value,10);
 assert.equal(JSON.parse(readFileSync(prices)).find(row=>row.field==='production_time_working_days').value,15);
 assert.notDeepEqual(await core.locator('[data-summary-field]').allTextContents(),financialBefore);
 const clearedArch=page.waitForResponse(response=>response.url().includes('/rfq_estimate_pricing_overrides')&&response.request().method()==='POST'&&response.request().postDataJSON()?.field==='architectural_percent');
 await arch.fill('0');await arch.press('Tab');assert.equal((await clearedArch).status(),204);
 assert.deepEqual(await core.locator('[data-summary-field]').allTextContents(),financialBefore);
 const totalStyles=await core.locator('[data-summary-field]').evaluateAll(nodes=>nodes.map(n=>({field:n.dataset.summaryField,font:getComputedStyle(n).fontFamily,size:getComputedStyle(n).fontSize,weight:getComputedStyle(n).fontWeight,color:getComputedStyle(n).color})));
 assert(totalStyles.every(s=>s.font===totalStyles[2].font&&s.size==='30px'));
 assert(totalStyles.slice(0,2).every(s=>s.weight==='400'&&s.color==='rgb(23, 19, 28)'));assert.equal(totalStyles[2].weight,'700');
 report.productionTime={saved:15,totalsUnchanged:true,styles:totalStyles};

 await page.screenshot({path:reportPath('objects-v2-initial.png'),fullPage:true});
 await move(core.getByRole('link',{name:/^review$/i}),'object_detail');
 await core.locator('.object-detail-title').first().waitFor();
 await move(core.locator('.object-detail-footer-button--primary'),'objects');
 await core.locator('.objects-pricing-table').waitFor();await set().waitFor();assert(await set().isEnabled());
 await frame.waitForFunction(()=>window.__costerlyObjectsActionsCleanup&&window.__costerlyObjectsPriceInputGuardCleanup);
 await core.getByRole('button',{name:'Expand technical metrics',exact:true}).waitFor();
 assert(!(await core.locator('.objects-cycle-metrics').isVisible()),'Collapsed metrics survive navigation/full render');
 const input=core.locator('.objects-pricing-row[data-object-key="object-001"] .objects-pricing-price-input');
 const cancelledWrites=[];
 const captureCancelledWrite=request=>{if(request.url().includes('/rest/v1/rpc/'))cancelledWrites.push(request.url());};
 page.on('request',captureCancelledWrite);
 await checkImmediateNumericReentry(input);
 report.cancelProjectPrice=await checkNumericCancellation(input);
 page.off('request',captureCancelledWrite);
 assert.deepEqual(cancelledWrites,[],'Cancelled numeric edits must not write a price override');
 async function editPrice(value){
  await input.fill(String(value));await input.press('Tab');
  const deadline=Date.now()+5000;
  while(!existsSync(prices)||JSON.parse(readFileSync(prices)).find(row=>row.object_key==='object-001')?.value!==value){
   if(Date.now()>deadline)throw new Error('Original price persistence did not complete');
   await new Promise(resolve=>setTimeout(resolve,20));
  }
 }
 for(const [key,value] of [['delivery',123],['installation',321]]){
  const field=core.locator('.objects-pricing-row[data-object-key="'+key+'"] .objects-pricing-price-input');
  await field.click();
  assert(await field.evaluate(n=>document.activeElement===n),'Service editing starts with an inside-field click');
  await field.fill(String(value));await field.press('Tab');
  const deadline=Date.now()+5000;
  while(!existsSync(prices)||JSON.parse(readFileSync(prices)).find(row=>row.object_key===key)?.value!==value){
   if(Date.now()>deadline)throw new Error('Original service-price persistence did not complete: '+key);
   await new Promise(resolve=>setTimeout(resolve,20));
  }
 }
 const unconfirmedColor=await set().evaluate(n=>getComputedStyle(n).backgroundColor);
 await editPrice(1750);
 await move(core.getByRole('link',{name:/^(Done|Review)$/i}),'object_detail');
 await move(core.getByRole('link',{name:'Back to Project',exact:true}),'objects');
 assert.equal((await core.locator('.objects-pricing-self-cost-cell').first().innerText()).replace(/[^0-9]/g,''),'1000','Commercial copies do not divide configured unit cost');
 assert.equal(await core.getByRole('textbox',{name:'Estimated production time',exact:true}).innerText(),'15 w.days');
 for(const [key,value] of [['delivery',123],['installation',321],['object-001',1750]]){
  const field=core.locator('.objects-pricing-row[data-object-key="'+key+'"] .objects-pricing-price-input');
  assert.equal((await field.innerText()).replace(/[^0-9]/g,''),String(value),key+' blur save survives Review/Back without Save prices');
 }
 const service=key=>core.locator('.objects-pricing-row[data-object-key="'+key+'"] .objects-pricing-price-input');
 async function waitPrice(key,value){
  const deadline=Date.now()+5000;
  while(!existsSync(prices)||JSON.parse(readFileSync(prices)).find(row=>row.object_key===key)?.value!==value){
   if(Date.now()>deadline){
    report.persistenceFailure=await frame.evaluate(()=>({
     inputs:[...document.querySelectorAll('.objects-pricing-price-input')].map(n=>n.outerHTML),
     writes:[...(window.__costerlyObjectsPriceWrites||new Map())].map(([key,x])=>({key,value:x.value,done:x.done,failed:x.failed}))
    }));
    writeFileSync(reportPath('persistence-failure.json'),JSON.stringify(report.persistenceFailure,null,2));
    throw new Error('Blur price not persisted: '+key);
   }
   await new Promise(resolve=>setTimeout(resolve,20));
  }
 }
 priceDelay=500;
 await service('delivery').fill('222');
 await move(core.getByRole('link',{name:/^(Done|Review)$/i}),'object_detail');
 await move(core.getByRole('link',{name:'Back to Project',exact:true}),'objects');
 assert.equal((await core.locator('.objects-pricing-self-cost-cell').first().innerText()).replace(/[^0-9]/g,''),'1000','Commercial copies do not divide configured unit cost');
 await waitPrice('delivery',222);
 assert.equal((await service('delivery').innerText()).replace(/[^0-9]/g,''),'222');
 priceDelay=0;priceFailure=true;
 await service('installation').fill('444');await service('installation').press('Tab');
 await frame.waitForFunction(()=>document.querySelector('[data-object-key="installation"] .objects-pricing-price-input')?.getAttribute('aria-invalid')==='true');
 assert.equal((await service('installation').innerText()).replace(/[^0-9]/g,''),'444');
 assert.equal(JSON.parse(readFileSync(prices)).find(row=>row.object_key==='installation').value,321);
 await move(core.getByRole('link',{name:/^(Done|Review)$/i}),'object_detail');
 await move(core.getByRole('link',{name:'Back to Project',exact:true}),'objects');
 assert.equal((await core.locator('.objects-pricing-self-cost-cell').first().innerText()).replace(/[^0-9]/g,''),'1000','Commercial copies do not divide configured unit cost');
 assert.equal((await service('installation').innerText()).replace(/[^0-9]/g,''),'444');
 priceFailure=false;
 await service('installation').click();await service('installation').press('Tab');await waitPrice('installation',444);
 await service('delivery').fill('333');await service('delivery').press('Tab');
 await service('delivery').fill('555');await service('delivery').press('Tab');await waitPrice('delivery',555);
 await service('delivery').fill('123');await service('delivery').press('Tab');await waitPrice('delivery',123);
 await service('installation').fill('321');await service('installation').press('Tab');await waitPrice('installation',321);
 priceDelay=300;
 await input.fill('1750');await set().click();
 await frame.waitForFunction(()=>document.querySelector('.objects-workflow-stages [data-stage="2"]')?.dataset.state==='complete');
 await waitPrice('object-001',1750);priceDelay=0;
 const quantity=core.locator('.objects-pricing-row[data-object-key="object-001"] [data-object-quantity-input]');
 report.cancelProjectQuantity=await checkNumericCancellation(quantity);
 await quantity.fill('2');await quantity.press('Tab');
 await core.locator('.objects-quantity-saving-overlay.is-visible').waitFor({state:'hidden'});
 await move(core.getByRole('link',{name:/^(Done|Review)$/i}),'object_detail');
 assert.equal(await core.locator('.object-detail-quantity-input').innerText(),'2','Object Detail must show the saved quantity, including a warm cached card');
 await move(core.getByRole('link',{name:'Back to Project',exact:true}),'objects');
 assert.equal((await core.locator('.objects-pricing-self-cost-cell').first().innerText()).replace(/[^0-9]/g,''),'1000','Commercial copies do not divide configured unit cost');
 assert.equal(await quantity.innerText(),'2','Quantity blur save survives Review/Back');
 quantityDelay=500;
 await quantity.fill('3');await quantity.press('Tab');
 await core.getByRole('link',{name:/^(Done|Review)$/i}).press('Enter');
 await core.locator('.object-detail-quantity-input').waitFor();
 assert.equal(await core.locator('.object-detail-quantity-input').innerText(),'3','Keyboard Review waits for its pending quantity write');
 quantityDelay=0;
 await move(core.getByRole('link',{name:'Back to Project',exact:true}),'objects');
 assert.equal((await core.locator('.objects-pricing-self-cost-cell').first().innerText()).replace(/[^0-9]/g,''),'1000','Commercial copies do not divide configured unit cost');
 await quantity.fill('4');await quantity.press('Tab');
 await quantity.fill('5');await quantity.press('Tab');
 await core.locator('.objects-quantity-saving-overlay.is-visible').waitFor({state:'hidden'});
 assert.equal(JSON.parse(readFileSync(statePath('object-quantities.json')))['estimate-ui-saved:object-001'],5,'A delayed older quantity cannot overwrite the latest edit');
 quantityFailure=true;
 const nextFieldSelection=await frame.evaluate(async()=>{
  const price=document.querySelector('.objects-pricing-price-input');
  const quantity=document.querySelector('[data-object-quantity-input]');
  price.focus();quantity.focus();
  const selection=getSelection(),range=document.createRange();
  range.selectNodeContents(quantity);selection.removeAllRanges();selection.addRange(range);
  await new Promise(resolve=>setTimeout(resolve,10));
  return {value:quantity.textContent,selected:selection.toString(),active:document.activeElement===quantity};
 });
 assert.equal(nextFieldSelection.selected,nextFieldSelection.value,'Previous price blur must preserve selection in the next active quantity field');
 assert(nextFieldSelection.active,'Previous price blur must preserve the next active field');
 await quantity.fill('6');await quantity.press('Tab');
 await frame.waitForFunction(()=>document.querySelector('[data-object-quantity-input]')?.getAttribute('aria-invalid')==='true');
 assert.equal(await quantity.innerText(),'6','Failed quantity save retains the requested value');
 assert.equal(JSON.parse(readFileSync(statePath('object-quantities.json')))['estimate-ui-saved:object-001'],5);
 await core.getByRole('link',{name:/^(Done|Review)$/i}).press('Enter');
 assert.equal(await core.locator('.object-detail-quantity-input').count(),0,'Review must not proceed after a rejected quantity write');
 quantityFailure=false;
 await quantity.press('Tab');
 await core.locator('.objects-quantity-saving-overlay.is-visible').waitFor({state:'hidden'});
 await move(core.getByRole('link',{name:/^(Done|Review)$/i}),'object_detail');
 assert.equal(await core.locator('.object-detail-quantity-input').innerText(),'6','Retry publishes the accepted canonical quantity');
 await move(core.getByRole('link',{name:'Back to Project',exact:true}),'objects');
 assert.equal((await core.locator('.objects-pricing-self-cost-cell').first().innerText()).replace(/[^0-9]/g,''),'1000','Commercial copies do not divide configured unit cost');
 await quantity.fill('1');await quantity.press('Tab');
 await core.locator('.objects-quantity-saving-overlay.is-visible').waitFor({state:'hidden'});
 await move(core.getByRole('link',{name:/^(Done|Review)$/i}),'object_detail');
 assert.equal(await core.locator('.object-detail-quantity-input').innerText(),'1','The card also reflects quantity reduced back to one');
 await move(core.locator('.object-detail-footer-button--primary'),'objects');
 const reopened=await browser.newPage({viewport:{width:390,height:1000}});
 await reopened.goto('http://127.0.0.1:8798/');await reopened.locator('iframe.is-ready').waitFor();
 const reopenedCore=reopened.frameLocator('#costerly-app-frame');
 await reopenedCore.getByRole('button',{name:'Last Estimate',exact:true}).click();
 await reopenedCore.getByRole('button',{name:/^continue to project$/i}).click();
 await reopenedCore.locator('.objects-pricing-table').waitFor();
 for(const [key,value] of [['delivery',123],['installation',321],['object-001',1750]]){
  assert.equal((await reopenedCore.locator('.objects-pricing-row[data-object-key="'+key+'"] .objects-pricing-price-input').innerText()).replace(/[^0-9]/g,''),String(value),'New browser context reads saved '+key);
 }
 await reopened.close();
 report.blurPersistence={roundTripWithoutSetPrices:true,slowWrite:true,failedWriteRetained:true,retry:true,
  latestEditWins:true,quantityRoundTrip:true,detailQuantity:true,pendingQuantityReview:true,
  latestQuantityWins:true,quantityFailureRetry:true,realDetailPrefetch:true,newBrowserContext:true,confirmationWaitsForWrite:true};
 await editPrice(1750);await set().click();
 await frame.waitForFunction(()=>{const button=document.querySelector('[class*="st-key-objects_generate_proposal_"] button');return button&&!button.disabled;});
 assert.equal(await core.locator('.objects-workflow-stages [data-stage="2"]').getAttribute('data-state'),'complete');
 await page.mouse.move(0,0);
 await frame.waitForFunction(()=>{
  const set=document.querySelector('.st-key-objects_set_prices button'),done=document.querySelector('.objects-pricing-review-button--done');
  return set&&done&&getComputedStyle(set).backgroundColor===getComputedStyle(done).backgroundColor;
 });
 const confirmedColor=await set().evaluate(n=>getComputedStyle(n).backgroundColor);
 assert.equal(confirmedColor,await core.locator('.objects-pricing-review-button--done').evaluate(n=>getComputedStyle(n).backgroundColor),'Confirmed Save prices reuses Done green');
 const checks=await core.locator('.objects-workflow-stages [data-state="complete"] .objects-stage-marker').evaluateAll(ns=>ns.map(n=>{
  const c=getComputedStyle(n,'::before');return{width:c.width,height:c.height,right:c.borderRightWidth,bottom:c.borderBottomWidth};
 }));
 assert.equal(checks.length,2);assert(checks.every(c=>parseFloat(c.width)>0&&parseFloat(c.height)>0&&c.right==='2px'&&c.bottom==='2px'));
 await core.locator('.objects-workflow-stages').screenshot({path:reportPath('objects-v26-checkmarks.png')});
 await editPrice(1850);assert(await generate().isDisabled());
 // The original base stylesheet animates background for140ms. Persistence
 // and disabled state can complete before the first painted animation frame.
 // Require the full original color back, retaining the original assertion.
 await frame.waitForFunction(expected=>{
  const button=document.querySelector('.st-key-objects_set_prices button');
  return button&&getComputedStyle(button).backgroundColor===expected;
 },unconfirmedColor,{timeout:1000});
 assert.notEqual(await set().evaluate(n=>getComputedStyle(n).backgroundColor),confirmedColor,'Editing revokes the confirmed green');
 const priceSaving=core.getByRole('button',{name:'Saving Prices…',exact:true});
 async function assertSavingLayout(button) {
  const geometry = await button.evaluate(node => {
   const label = node.querySelector('p');
   const text = document.createRange();
   text.selectNodeContents(label);
   const rect = text.getBoundingClientRect();
   const container = node.getBoundingClientRect();
   const spinner = getComputedStyle(label, '::before');
   const width = parseFloat(spinner.width);
   const gap = parseFloat(getComputedStyle(label).columnGap);
   return {animation:spinner.animationName, width, gap,
    offset:(rect.left - gap - width + rect.right - container.left - container.right) / 2};
  });
  assert.equal(geometry.animation, 'object-detail-saving-spin');
  assert.equal(geometry.width, 14);
  assert.equal(geometry.gap, 9);
  assert.ok(Math.abs(geometry.offset) <= 3, JSON.stringify(geometry));
 }
 async function observeSavingPrices(mode) {
  writeFileSync(statePath('save-prices-response'),mode);
  await set().click();
  await priceSaving.waitFor({timeout:500});
  assert(await priceSaving.isDisabled());
  await assertSavingLayout(priceSaving);
 }
 await observeSavingPrices('error');
 await core.getByText('Controlled price confirmation failure',{exact:true}).waitFor();
 await set().waitFor();
 assert(await set().isEnabled());
 await observeSavingPrices('success');
 await frame.waitForFunction(()=>{const button=document.querySelector('[class*="st-key-objects_generate_proposal_"] button');return button&&!button.disabled;});
 writeFileSync(statePath('generation-failure'),'fail');await generate().click();await core.getByText('Controlled proposal failure',{exact:true}).waitFor();assert(await generate().isEnabled());
 rmSync(statePath('generation-failure'));
 writeFileSync(statePath('proposal-delay'),'0.8');
 const firstDownloadPromise=page.waitForEvent('download',{timeout:10000});
 await generate().click();
 await core.getByRole('button',{name:'SAVING PROJECT…',exact:true}).waitFor({timeout:500});
 const projectSaving=core.getByRole('button',{name:'SAVING PROJECT…',exact:true});
 assert(await projectSaving.isDisabled());
 await assertSavingLayout(projectSaving);
 const firstDownload=await firstDownloadPromise;
 rmSync(statePath('proposal-delay'));
 assert.equal(await firstDownload.failure(),null);
 report.firstProposalDownload={name:firstDownload.suggestedFilename()};
 await frame.waitForFunction(()=>document.querySelector('.objects-workflow-stages [data-stage="3"]')?.dataset.state==='complete');
 // The stage table is emitted before native footer actions. Assert the
 // completed native render, not the outgoing button between Streamlit deltas.
 const completedDownload=core.locator('.st-key-final_approval_approved').getByRole('link',{name:'Download Proposal',exact:true});
 await completedDownload.waitFor({timeout:1000});
 assert.equal(await generate().count(),0,'Successful Generate becomes Download');
 await frame.waitForFunction(expected=>getComputedStyle(document.querySelector('.st-key-objects_set_prices button')).backgroundColor===expected,unconfirmedColor,{timeout:1000});
 assert.equal(await set().evaluate(n=>getComputedStyle(n).backgroundColor),unconfirmedColor,'After success Save prices returns to its ordinary appearance');
 await page.mouse.move(0,0);
 await frame.waitForFunction(()=>getComputedStyle(document.querySelector('.st-key-final_approval_approved a')).color==='rgb(47, 141, 72)',{},{timeout:1000});
 assert.equal(await completedDownload.evaluate(n=>getComputedStyle(n).color),'rgb(47, 141, 72)','Completed Download uses accepted green');
 const proposal=JSON.parse(readFileSync(statePath('generated-proposal.json')));assert.equal(proposal.rows[0].sale_price_unit,1850);assert.equal(proposal.production_time_working_days,15);
 assert.equal((readFileSync(statePath('browser-journal'),'utf8').match(/proposal generated/g)||[]).length,1);
 const download=core.locator('.objects-pricing-downloads').getByRole('link',{name:'Download Proposal',exact:true});await download.waitFor();
 const availableIcons=await iconState();report.documentIcons.available=availableIcons;
 assert.equal(availableIcons[0].x,availableIcons[1].x);
 assert.equal(availableIcons[0].color,'rgb(40, 121, 76)','Issued Summary is green');
 assert.equal(availableIcons[1].color,'rgb(180, 59, 70)','Available PDF is red');
 const summaryLink=core.getByRole('link',{name:'Download Summary',exact:true});
 const summaryDownloadPromise=page.waitForEvent('download',{timeout:10000});await summaryLink.click();
 const summaryDownload=await summaryDownloadPromise;assert.equal(await summaryDownload.failure(),null);
 assert.equal(summaryDownload.suggestedFilename(),'V1_Summary.xlsx');
 const summaryBytes=readFileSync(await summaryDownload.path());assert.equal(summaryBytes.subarray(0,2).toString(),'PK');
 const repeatSummaryPromise=page.waitForEvent('download',{timeout:10000});await summaryLink.click();
 const repeatSummary=await repeatSummaryPromise;assert.deepEqual(readFileSync(await repeatSummary.path()),summaryBytes);
 assert.equal(await download.getAttribute('href'),'http://127.0.0.1:8798/generated-proposal.pdf');
 assert.equal(await completedDownload.getAttribute('href'),await download.getAttribute('href'));
 const greenDownloadPromise=page.waitForEvent('download',{timeout:10000});await completedDownload.click();
 const greenDownload=await greenDownloadPromise;assert.equal(await greenDownload.failure(),null);
 assert.equal(readFileSync(await firstDownload.path(),'utf8'),readFileSync(await greenDownload.path(),'utf8'));
 const repeatDownloadPromise=page.waitForEvent('download',{timeout:10000});
 await download.click();
 const repeatedDownload=await repeatDownloadPromise;
 assert.equal(await repeatedDownload.failure(),null);
 assert.equal(readFileSync(await firstDownload.path(),'utf8'),readFileSync(await repeatedDownload.path(),'utf8'));
 assert.equal((readFileSync(statePath('browser-journal'),'utf8').match(/proposal generated/g)||[]).length,1,'Repeat download does not regenerate');
 assert.equal(firstDownload.suggestedFilename(),'Proposal_V1.pdf');
 const issuedV1=readFileSync(statePath('generated-proposal.json'),'utf8');
 await editPrice(1900);
 const revokedDownload=core.locator('.st-key-final_approval_approved a');
 assert.equal(await revokedDownload.getAttribute('href'),null,'An input edit immediately revokes the issued action');
 assert.equal(await revokedDownload.getAttribute('aria-disabled'),'true');
 assert.equal(await revokedDownload.innerText(),'SAVE PROJECT');
 assert.equal(await core.locator('.objects-pricing-downloads .objects-document-button:has(.objects-document-icon--pdf)').getAttribute('href'),null,'The secondary old PDF is also inactive');
 assert.equal(await core.locator('.objects-pricing-downloads .objects-document-button:has(.objects-document-icon--excel)').getAttribute('href'),null,'Summary is revoked by the same edit');
 await set().click();await generate().waitFor();assert(await generate().isEnabled());
 const version2Promise=page.waitForEvent('download',{timeout:10000});await generate().click();
 const version2=await version2Promise;assert.equal(version2.suggestedFilename(),'Proposal_V2.pdf');
 await completedDownload.waitFor();
 assert.equal(JSON.parse(readFileSync(statePath('generated-proposal.json'))).version_number,2);
 assert.equal(JSON.parse(issuedV1).rows[0].sale_price_unit,1850,'Issued V1 snapshot is preserved');
 const days=core.locator('[data-commercial-term="production_time_working_days"] .objects-pricing-price-input');
 await days.fill('16');await days.press('Tab');
 assert.equal(await revokedDownload.getAttribute('href'),null,'Production time is also a proposal input');
 await set().click();await generate().waitFor();assert(await generate().isEnabled());
 const version3Promise=page.waitForEvent('download',{timeout:10000});await generate().click();
 const version3=await version3Promise;assert.equal(version3.suggestedFilename(),'Proposal_V3.pdf');
 await completedDownload.waitFor();
 assert.equal(JSON.parse(readFileSync(statePath('generated-proposal.json'))).production_time_working_days,16);
 assert.equal((readFileSync(statePath('browser-journal'),'utf8').match(/proposal generated/g)||[]).length,3);
 const currentV3=await completedDownload.getAttribute('href');
 await move(core.getByRole('link',{name:/^(Done|Review)$/i}),'object_detail');
 await move(core.getByRole('link',{name:'Back to Project',exact:true}),'objects');
 await completedDownload.waitFor();
 assert.equal(await completedDownload.getAttribute('href'),currentV3,'Viewing a card without edits keeps the issued version');
 await arch.fill('10');await arch.press('Tab');
 assert.equal(await revokedDownload.getAttribute('href'),null,'Arch % invalidates the issued proposal like other commercial edits');
 await arch.fill('0');await arch.press('Tab');
 await days.fill('17');await days.fill('16');await days.press('Tab');
 assert.equal(await revokedDownload.getAttribute('href'),null,'Reverting an edit still requires explicit confirmation');
 await set().click();await generate().waitFor();assert(await generate().isEnabled());
 const version4Promise=page.waitForEvent('download',{timeout:10000});await generate().click();
 const version4=await version4Promise;assert.equal(version4.suggestedFilename(),'Proposal_V4.pdf');
 await completedDownload.waitFor();
 assert.equal(JSON.parse(readFileSync(statePath('generated-proposal.json'))).version_number,4);
 report.revisions={versions:[1,2,3,4],priceEditRevoked:true,productionTimeEditRevoked:true,oldSnapshotPreserved:true,revertedEditReconfirmed:true,unchangedViewKeepsVersion:true};
 assert.deepEqual(errors,[]);report.errors=errors;
 await page.screenshot({path:reportPath('objects-v2-generated.png'),fullPage:true});
 writeFileSync(config,JSON.stringify({objects_v2:true,admin:false,project_name:'A3'}));
 const member=await browser.newPage({viewport:{width:1440,height:1000}}),memberCore=member.frameLocator('#costerly-app-frame');
 await member.goto('http://127.0.0.1:8798/');await member.locator('iframe.is-ready').waitFor();
 await memberCore.getByRole('button',{name:'Last Estimate',exact:true}).click();
 await memberCore.getByRole('button',{name:/continue to project/i}).waitFor();await memberCore.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 await memberCore.getByRole('button',{name:/continue to project/i}).click();await memberCore.locator('.objects-pricing-table').waitFor();await memberCore.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 assert.equal(await memberCore.locator('.objects-cycle-metrics,.objects-metrics-toggle').count(),0,'Technical metrics reuse existing platform-admin visibility');
 assert.equal((await memberCore.locator('h1 .workflow-title-text').textContent()).replace(/\s+/g,' '),'Project: A3');
 assert.equal(await memberCore.getByRole('textbox',{name:'Estimated production time',exact:true}).innerText(),'16 w.days','Reopening reads the newly saved production time');
 await member.setViewportSize({width:390,height:1000});
 assert(await memberCore.getByRole('textbox',{name:'Estimated production time',exact:true}).isVisible());
 await member.close();report.nonAdminMetricsHidden=true;
 const longName='A very long custom furniture project name for a complete residential interior and multiple display cabinets';
 writeFileSync(config,JSON.stringify({objects_v2:true,admin:false,project_name:longName}));
 const longPage=await browser.newPage({viewport:{width:1280,height:1000}}),longCore=longPage.frameLocator('#costerly-app-frame');
 await longPage.goto('http://127.0.0.1:8798/');await longPage.locator('iframe.is-ready').waitFor();
 await longCore.getByRole('button',{name:'Last Estimate',exact:true}).click();await longCore.getByRole('button',{name:/continue to project/i}).click();
 await longCore.locator('.objects-pricing-table').waitFor();
 await longCore.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 assert.equal(await longCore.locator('.project-title-name').innerText(),longName);
 const longFrame=await(await longPage.locator('#costerly-app-frame').elementHandle()).contentFrame();
 const {nameBox,labelBox,markBox}=await longFrame.evaluate(async()=>{
  await document.fonts.ready;await new Promise(requestAnimationFrame);
  const box=selector=>{const r=document.querySelector(selector).getBoundingClientRect();return{x:r.x,y:r.y,width:r.width,height:r.height};};
  return{nameBox:box('.project-title-name'),labelBox:box('.project-title-label'),markBox:box('.workflow-title-mark')};
 });
 assert(nameBox.y>=labelBox.y+labelBox.height-1,'Long names start below Project');
 assert(markBox.y+markBox.height/2>=labelBox.y&&markBox.y+markBox.height/2<=labelBox.y+labelBox.height,
        'The mark stays on the Project line: '+JSON.stringify({markBox,labelBox,nameBox}));
 report.longTitle={markBox,labelBox,nameBox};
 await longPage.screenshot({path:reportPath('project-long-title.png'),fullPage:true});await longPage.close();
 writeFileSync(config,JSON.stringify({objects_v2:true,project_name:longName}));
 const adminTitlePage=await browser.newPage({viewport:{width:1280,height:1000}}),adminTitleCore=adminTitlePage.frameLocator('#costerly-app-frame');
 await adminTitlePage.goto('http://127.0.0.1:8798/');await adminTitlePage.locator('iframe.is-ready').waitFor();
 await adminTitleCore.getByRole('button',{name:'Last Estimate',exact:true}).click();
 await adminTitleCore.getByRole('button',{name:/continue to project/i}).click();
 await adminTitleCore.locator('.objects-pricing-table').waitFor();
 await adminTitleCore.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 const adminTitleFrame=await(await adminTitlePage.locator('#costerly-app-frame').elementHandle()).contentFrame();
 assert.equal(await adminTitleCore.locator('.objects-cycle-metrics').isVisible(),false,'Fresh Project defaults closed');
 await adminTitleCore.getByRole('button',{name:'Expand technical metrics',exact:true}).click();
 report.adminTitleClearance=[];
 for(const width of [1280,901,390,1440]){
  await adminTitlePage.setViewportSize({width,height:1000});
  const clearance=await adminTitleFrame.evaluate(async()=>{
   await document.fonts.ready;await new Promise(requestAnimationFrame);await new Promise(requestAnimationFrame);
   const name=document.querySelector('.project-title-name'),range=document.createRange();range.selectNodeContents(name);
   const box=r=>({x:r.x,y:r.y,width:r.width,height:r.height});
   return {lines:[...range.getClientRects()].map(box),toolbar:box(document.querySelector('.st-key-objects_header_toolbar').getBoundingClientRect()),text:name.textContent};
  });
  assert.equal(clearance.text,longName);
  assert(clearance.lines.every(line=>line.x+line.width<=clearance.toolbar.x-8 || line.x>=clearance.toolbar.x+clearance.toolbar.width+8 || line.y+line.height<=clearance.toolbar.y-1 || line.y>=clearance.toolbar.y+clearance.toolbar.height+1),
         'Project text must wrap clear of the menu and technical dashboard: '+JSON.stringify({width,...clearance}));
  report.adminTitleClearance.push({width,...clearance});
  if(width===1280){
   await adminTitleCore.getByRole('button',{name:'Collapse technical metrics',exact:true}).click();
   assert.equal(await adminTitleCore.locator('.objects-metrics-toggle').getAttribute('aria-expanded'),'false');
   await adminTitleCore.getByRole('button',{name:'Expand technical metrics',exact:true}).click();
  }
 }
 await adminTitlePage.screenshot({path:reportPath('project-admin-long-title.png'),fullPage:true});await adminTitlePage.close();
 writeFileSync(config,JSON.stringify({objects_v2:true,project_name:'Before edit',project_name_edit:true}));
 const editPage=await browser.newPage({viewport:{width:1280,height:1000}}),editCore=editPage.frameLocator('#costerly-app-frame');
 await editPage.goto('http://127.0.0.1:8798/');await editPage.locator('iframe.is-ready').waitFor();
 await editCore.getByRole('button',{name:'Last Estimate',exact:true}).click();
 await editCore.getByRole('button',{name:/continue to project/i}).click();await editCore.locator('.objects-pricing-table').waitFor();
 await editCore.getByRole('button',{name:'Back to File Review',exact:true}).click();
 await editCore.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 const projectName=editCore.getByRole('textbox',{name:'Project name',exact:true});
 await projectName.fill('ADA renamed');await projectName.press('Tab');
 for(let attempt=0;attempt<30&&!existsSync(statePath('project-metadata.json'));attempt++)await new Promise(resolve=>setTimeout(resolve,100));
 assert.equal(JSON.parse(readFileSync(statePath('project-metadata.json'))).project_name,'ADA renamed','File Review acknowledged the rename before Continue');
 await editCore.getByRole('button',{name:/continue to project/i}).click();
 await editCore.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 assert.equal((await editCore.locator('h1 .workflow-title-text').innerText()).replace(/\s+/g,' '),'Project: ADA renamed','Renaming a completed project appears on the first ready Project render');
 assert.equal(JSON.parse(readFileSync(statePath('project-metadata.json'))).project_name,'ADA renamed');
 report.projectRename={saved:true,completedEstimate:true,immediateReadyTitle:true};
 await editPage.setViewportSize({width:3840,height:3000});
 const tallProject=await editCore.locator('.st-key-objects_actions').evaluate(node=>({top:node.getBoundingClientRect().top,summary:document.querySelector('.objects-pricing-summary').getBoundingClientRect().bottom}));
 assert(tallProject.top-tallProject.summary<120,'Zoomed-out Project must not stretch the gap: '+JSON.stringify(tallProject));
 report.tallProject=tallProject;await editPage.close();
 writeFileSync(config,JSON.stringify({objects_v2:true,project_history:true}));
 await page.setViewportSize({width:1440,height:1000});
 await core.getByRole('button',{name:'All Projects',exact:true}).click();
 await core.locator('.projects-table-card').waitFor();await core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 const authCount=()=>((readFileSync(statePath('browser-journal'),'utf8').match(/auth checked/g)||[]).length);
 const runsBefore=authCount();
 await clickDisclosure(core.locator('.projects-partner:not([data-partner-id="unknown"]) > summary'));
 const historyProject=core.locator('[data-project-id="history-project"]');
 await clickDisclosure(historyProject.locator(':scope > summary'));
 assert.equal(await historyProject.locator('.projects-project-name').innerText(),'Version workspace (Customer & Co)');
 assert.equal(await historyProject.locator('.projects-file').count(),2,'Different contents with the same filename stay distinct');
 const sourceA=historyProject.locator('[data-source-file-id="source-a"]');
 const collapsedHeader=sourceA.locator(':scope > summary');
 assert.equal(await sourceA.evaluate(n=>n.open),false);
 const collapsedMenu=collapsedHeader.locator('.projects-version-menu > summary');
 await collapsedMenu.press('Enter');
 assert.equal(await collapsedMenu.evaluate(node=>node.parentElement.open),true);
 assert.equal(await sourceA.evaluate(n=>n.open),false,'The estimate menu keeps the file collapsed');
 await collapsedMenu.click();
 assert.equal(await collapsedMenu.evaluate(node=>node.parentElement.open),false);
 const quickDownload=page.waitForEvent('download',{timeout:10000});
 await collapsedHeader.getByRole('link',{name:'PDF',exact:true}).click();
 assert.equal((await quickDownload).suggestedFilename(),'Proposal_V2.pdf');
 assert.equal(await sourceA.evaluate(n=>n.open),false,'Downloading from the header keeps the file collapsed');
 await clickDisclosure(sourceA.locator(':scope > summary'));
 assert.equal(await sourceA.locator('.projects-calculation').count(),0,'No extra Calculation group');
 assert.equal(await sourceA.locator('.projects-version').count(),2,'One calculation retains all issued versions');
 const oldVersion=sourceA.locator('[data-version-number="1"]');
 assert.equal(await oldVersion.locator(':scope > summary').count(),0,'No arrow on a version without subversions');
 assert.equal(await oldVersion.locator('tbody tr').count(),1);
 const historyDownloadPromise=page.waitForEvent('download',{timeout:10000});await oldVersion.getByRole('link',{name:'PDF',exact:true}).click();
 const historyDownload=await historyDownloadPromise;assert.equal(historyDownload.suggestedFilename(),'Proposal_V1.pdf');
 assert.equal(readFileSync(await historyDownload.path(),'utf8'),readFileSync(await firstDownload.path(),'utf8'),'Historical PDF remains the issued bytes');
 const generatedProject=core.locator('[data-project-id="generated-project"]');
 await clickDisclosure(generatedProject.locator(':scope > summary'));
 assert.equal(await generatedProject.locator('.projects-project-name').innerText(),'Generated project');
 await clickDisclosure(generatedProject.locator('.projects-file > summary'));
 assert.equal(await generatedProject.locator('.projects-version').count(),4,'Every generated proposal is visible in All Projects');
 const issuedFirst=generatedProject.locator('[data-version-number="1"]');
 assert((await issuedFirst.locator('tbody').innerText()).includes('1\u00a0850'),'Old inputs are retained and prices retain their visible thousands separator');
 assert.equal(authCount(),runsBefore,'Native history expansion/download requires no Python rerun');
 assert.equal((readFileSync(statePath('browser-journal'),'utf8').match(/proposal generated/g)||[]).length,4,'History browsing never creates a version');
 const unknown=core.locator('.projects-partner[data-partner-id="unknown"]');
 assert.equal(await unknown.locator('.projects-partner-name').innerText(),'Unknown');
 assert.equal(await core.locator('.projects-partner:not([data-partner-id="unknown"]) [data-project-id="partnerless"]').count(),0);
 await clickDisclosure(unknown.locator(':scope > summary'));
 const noPartner=unknown.locator('[data-project-id="partnerless"]');
 await clickDisclosure(noPartner.locator(':scope > summary'));
 assert.equal(await noPartner.locator('.projects-version').count(),1,'Partnerless legacy history remains available');
 assert.equal(authCount(),runsBefore,'Unknown expansion also stays local');
 await page.screenshot({path:reportPath('all-projects-version-history.png'),fullPage:true});
 await page.setViewportSize({width:390,height:1000});assert(await oldVersion.getByRole('link',{name:'PDF',exact:true}).isVisible());
 report.allProjects={twoSameNameSources:true,allVersionsVisible:true,oldInputsRetained:true,downloadUnchanged:true,noRerun:true,partnerless:true,unknownSeparate:true,mobile:true};
 await page.setViewportSize({width:1440,height:1000});
 await move(core.getByRole('button',{name:'New Estimate',exact:true}),'upload');
 await move(core.getByRole('button',{name:'Last Estimate',exact:true}),'file_review');
 await move(core.getByRole('button',{name:/continue to project/i}),'objects');
 await completedDownload.waitFor();
 await core.getByRole('button',{name:'Back to File Review',exact:true}).click();
 await core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 const objectName=core.getByRole('textbox',{name:'Object name',exact:true});
 await objectName.fill('Renamed reception');await objectName.press('Tab');
 await frame.waitForFunction(()=>document.querySelector('[aria-label="Object name"]')?.value==='Renamed reception');
 for(let attempt=0;attempt<50&&!existsSync(statePath('object-names.json'));attempt++)await new Promise(resolve=>setTimeout(resolve,100));
 assert.equal(JSON.parse(readFileSync(statePath('object-names.json')))['object-001'],'Renamed reception');
 await core.getByRole('button',{name:/continue to project/i}).click();
 await core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 assert.equal(await core.locator('.objects-pricing-name').first().innerText(),'Renamed Reception');
 assert(await generate().isDisabled(),'A name change also requires Save prices');
 await set().click();
 await frame.waitForFunction(()=>document.querySelector('.objects-workflow-stages [data-stage="3"]')?.dataset.state==='current');
 assert(await generate().isEnabled());
 const renamedDownloadPromise=page.waitForEvent('download',{timeout:10000});await generate().click();
 const renamedDownload=await renamedDownloadPromise;assert.equal(renamedDownload.suggestedFilename(),'Proposal_V5.pdf');
 const savedHistory=JSON.parse(readFileSync(statePath('generated-proposal-history.json')));
 assert.equal(savedHistory.at(-1).rows[0].name,'Renamed reception');
 assert.equal(savedHistory[0].rows[0].name,'Saved bench','Renaming never rewrites an issued snapshot');
 report.objectRename={persisted:true,reconfirmed:true,version:5,oldNameRetained:true};
 writeFileSync(config,JSON.stringify({objects_v2:true,project_history:true,history_restore:true}));
 await core.getByRole('button',{name:'All Projects',exact:true}).click();
 await core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 await clickDisclosure(core.locator('.projects-partner:not([data-partner-id="unknown"]) > summary'));
 const restoreProject=core.locator('[data-project-id="history-project"]');
 await clickDisclosure(restoreProject.locator(':scope > summary'));
 const restoreFile=restoreProject.locator('[data-source-file-id="source-a"]');await clickDisclosure(restoreFile.locator(':scope > summary'));
 const revisionLeaf=restoreFile.locator('.projects-version[data-version-id="history-revision"]');
 assert.equal(await revisionLeaf.locator(':scope > summary').count(),0);
 const indent=await revisionLeaf.evaluate(n=>getComputedStyle(n.closest('.projects-version-list')).marginLeft);assert.equal(indent,'22px');
 const revisionMenu=restoreFile.locator('[data-menu-version="history-revision"]');
 await revisionMenu.locator(':scope > summary').click();
 const opening=await revisionMenu.locator('.projects-open-project').evaluate(n=>{n.click();const label=document.querySelector('#costerly-workflow-transition .costerly-workflow-status');const dots=label?.querySelector('.costerly-waiting-dots');return {text:label?.textContent,animation:dots&&getComputedStyle(dots).animationName};});
 assert.deepEqual(opening,{text:'Opening Project…',animation:'costerly-waiting-dots'});
 await core.getByText('This saved project could not be opened. Please try again.',{exact:true}).waitFor();
 await core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 const retryProject=core.locator('[data-project-id="history-project"]');
 if(!(await retryProject.evaluate(n=>n.open)))await clickDisclosure(retryProject.locator(':scope > summary'));
 const retryFile=retryProject.locator('[data-source-file-id="source-a"]');if(!(await retryFile.evaluate(n=>n.open)))await clickDisclosure(retryFile.locator(':scope > summary'));
 const retryMenu=retryFile.locator('[data-menu-version="history-revision"]');
 await retryMenu.locator(':scope > summary').click();
 await retryMenu.locator('.projects-open-project').click();
 await core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 await core.locator('.objects-pricing-table').waitFor();
 await core.getByRole('button',{name:'Back to File Review',exact:true}).click();
 await core.locator('.file-review-summary-card-marker').waitFor({state:'attached'});
 await core.locator('.file-review-detected-title').waitFor();
 assert.equal(JSON.parse(readFileSync(statePath('history-restore-selected.json'))).version_id,'history-revision');
 assert.ok(readFileSync(statePath('browser-journal'),'utf8').includes('history-real-file-review-loader'));
 report.historyRestore={selectedRevision:true,leafHasNoArrow:true,indent:22,nativeBridge:true,oneCover:true,failureActionable:true,retrySameRequest:true,realFileReviewLoader:true};
 await core.getByRole('button',{name:'All Projects',exact:true}).click();
 await core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 const combinePartner=core.locator('.projects-partner:not([data-partner-id="unknown"])');
 async function checkDisclosureHitAreas(row) {
  const summary=row.locator(':scope > summary');
  if(await row.evaluate(n=>n.open))await clickDisclosure(summary);
  await summary.scrollIntoViewIfNeeded();
  const blank=await summary.evaluate(n=>{
   const box=n.getBoundingClientRect(), title=n.querySelector('[data-disclosure-title]');
   const range=document.createRange();range.selectNodeContents(title);
   const titleRight=range.getBoundingClientRect().right;
   for(const fraction of [.75,.60,.90,.97]){
    const x=box.width*fraction,y=box.height/2;
    const target=document.elementFromPoint(box.left+x,box.top+y);
    if(box.left+x>titleRight+8 && target?.closest('summary')===n && !target.closest('button,input,a'))return {x,y};
   }
   return null;
  });
  assert(blank,'Disclosure row has a point outside its title and controls');
  await summary.click({position:blank});
  assert.equal(await row.evaluate(n=>n.open),true);
  await summary.click({position:blank});
  assert.equal(await row.evaluate(n=>n.open),true,'Click outside the title keeps the row open');
  await clickDisclosure(summary);
  assert.equal(await row.evaluate(n=>n.open),false,'Clicking the title closes the row');
  await summary.press('Enter');
  assert.equal(await row.evaluate(n=>n.open),true,'Keyboard retains native activation');
 }
 await checkDisclosureHitAreas(combinePartner);
 const combineProject=core.locator('[data-project-id="history-project"]');
 await checkDisclosureHitAreas(combineProject);
 assert.equal(await combineProject.locator(':scope > summary .projects-total, :scope > summary a').count(),0);
 assert.equal(await core.locator('.projects-project-head').count(),0);
 const savedCombination=combineProject.locator('.projects-file').filter({hasText:'Furniture 2.pdf + Furniture detailed revision'});
 const savedCombinationTable=savedCombination.locator('.projects-objects');
 assert.equal(await savedCombination.evaluate(n=>n.open),false);
 assert.equal(await savedCombinationTable.isVisible(),false);
 await clickDisclosure(savedCombination.locator(':scope > summary'));
 assert.match(await savedCombinationTable.innerText(),/₪4\s137/);
 assert.match(await savedCombination.innerText(),/₪25\s561/);
 const savedBreakdown=savedCombination.locator('.projects-price-breakdown');
 assert.match(await savedBreakdown.innerText(),/Arch 20%\s+₪3\s610/);
 assert.equal(await savedCombination.getByText('Visible panels: MDF').count(),0);
 const compactLayout=await savedCombination.evaluate(node=>{
  const body=node.closest('.projects-project');
  const table=node.querySelector('.projects-objects');
  const check=node.querySelector('.projects-combine-choice');
  const footer=node.querySelector('.projects-price-breakdown');
  const bounds=element=>element.getBoundingClientRect();
  return {axis:Math.abs(bounds(table).left-bounds(check).left),
    vertical:bounds(body).bottom-bounds(footer).bottom,
    horizontal:bounds(body).right-bounds(footer).right,
    header:bounds(table.tHead).height};
 });
 assert(compactLayout.axis<1 && compactLayout.header<36);
 assert(Math.abs(compactLayout.vertical-compactLayout.horizontal)<1,JSON.stringify(compactLayout));

 const shortGroup=combineProject.locator('[data-source-file-id="source-b"]');
 const openGroup=async group=>{
  if(!(await group.evaluate(n=>n.open))) await clickDisclosure(group.locator(':scope > summary'));
  assert.equal(await combineProject.locator('.projects-file[open]').count(),1);
 };
 const sourceGroup=source=>combineProject.locator(`[data-source-file-id="${source}"]`);
 await openGroup(shortGroup);
 assert(!(await savedCombinationTable.isVisible()));
 assert.match(await shortGroup.locator('.projects-price-breakdown').innerText(),/Arch 0%\s+₪0/);
 const shortRow=shortGroup.locator(':scope > summary');
 const longRow=savedCombination.locator(':scope > summary');
 for(const width of [1440,390]) {
  await page.setViewportSize({width,height:1000});
  for(const track of ['.projects-version-date','.projects-total','.projects-pdf-link','.projects-version-menu']){
   const cell=':scope > .projects-version-meta > '+track;
   const short=await shortRow.locator(cell).boundingBox(), long=await longRow.locator(cell).boundingBox();
   assert(Math.abs(short.x+short.width-long.x-long.width)<1,track+' stays on the same axis');
  }
  for(const row of [shortRow,longRow]) {
   assert.equal(await row.locator('.projects-version-date').innerText(),'27.11.26 10:00');
   const layout=await row.evaluate(n=>{
    const date=n.querySelector('.projects-version-date'), total=n.querySelector('.projects-total');
    const file=n.querySelector('.projects-file-name');
    const bounds=element=>element.getBoundingClientRect();
    return {dateBeforeTotal:bounds(date).right<=bounds(total).left,
      controlsFit:bounds(n.querySelector('.projects-version-menu')).right<=bounds(n).right+1,
      rightAligned:bounds(date).left>bounds(n).left,
      dateMuted:getComputedStyle(date).color!==getComputedStyle(file).color,
      fileBold:Number(getComputedStyle(file).fontWeight)>=700};
   });
   assert.deepEqual(layout,{dateBeforeTotal:true,controlsFit:true,rightAligned:true,dateMuted:true,fileBold:true});
  }
 }
 await openGroup(savedCombination);
 await page.setViewportSize({width:320,height:1000});
 assert(await savedCombinationTable.locator('thead th').evaluateAll(cells=>cells.every(cell=>{
  const range=document.createRange();
  range.selectNodeContents(cell);
  const text=range.getBoundingClientRect(), column=cell.getBoundingClientRect();
  return text.left>=column.left && text.right<=column.right;
 })), 'Each compact header stays in its column at 320px');
 await page.setViewportSize({width:1440,height:1000});
 assert(await savedCombination.locator('.projects-object-name').evaluate(n=>Number(getComputedStyle(n).fontWeight)>=700));
 assert(await savedCombination.locator('.projects-file-name').evaluate(n=>Number(getComputedStyle(n).fontWeight)>=700));
 await clickDisclosure(savedCombination.locator(':scope > summary'));
 for (const source of ['source-a','source-b']) {
  const group=combineProject.locator('[data-source-file-id="'+source+'"]');
  await checkDisclosureHitAreas(group);
 }
 const columnWidths = async source => {
  const group=sourceGroup(source);
  await openGroup(group);
  return group.locator('.projects-objects').first().locator('thead th')
   .evaluateAll(cells=>cells.map(cell=>cell.getBoundingClientRect().width));
 };
 assert.deepEqual(await columnWidths('source-a'),await columnWidths('source-b'),'Object length does not move price columns');
 const checkbox = (version) => combineProject.locator(`.projects-combine-choice[data-version-id="${version}"]`);
 for (const version of ['history-revision','history-2','history-3','history-combined']) {
  await openGroup(checkbox(version).locator('xpath=ancestor::details[contains(@class,"projects-file")][1]'));
  assert(await checkbox(version).isVisible(), `Checkbox remains in place for ${version}`);
  assert(await checkbox(version).isDisabled(), `No new combination is available for ${version}`);
  assert.equal(await checkbox(version).evaluate(node=>getComputedStyle(node).appearance),'none');
 }
 writeFileSync(config,JSON.stringify({objects_v2:true,project_history:true,history_restore:true,history_third_file:true}));
 await core.getByRole('button',{name:'Last Estimate',exact:true}).click();
 await core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 await core.getByRole('button',{name:'All Projects',exact:true}).click();
 await core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 await clickDisclosure(combinePartner.locator(':scope > summary'));
 await clickDisclosure(combineProject.locator(':scope > summary'));
 await openGroup(savedCombination);
 for (const version of ['history-revision','history-2','history-3','history-combined','history-4']) {
  assert(await checkbox(version).isEnabled(), `Third file gives ${version} a valid combination`);
 }
 await checkbox('history-combined').check();
 assert(await checkbox('history-2').isDisabled() && await checkbox('history-3').isDisabled());
 assert(await checkbox('history-4').isEnabled());
 await checkbox('history-combined').uncheck();
 const combineButton=combineProject.locator('.projects-combine');
 const selectionCount=combineProject.locator('.projects-combine-count');
 const selectedMarker=group=>group.locator(':scope > summary .projects-file-selected');
 const renderId=await combineProject.evaluate(node=>node.ownerDocument.querySelector('[data-costerly-render-id]').dataset.costerlyRenderId);
 await openGroup(sourceGroup('source-a'));
 await checkbox('history-2').check();
 assert(await checkbox('history-revision').isDisabled());
 assert.equal(await selectionCount.innerText(),'1 selected');
 assert(await combineButton.isDisabled());
 await openGroup(shortGroup);
 assert(await selectedMarker(sourceGroup('source-a')).isVisible());
 assert(await checkbox('history-2').isChecked());
 await checkbox('history-3').check();
 assert.equal(await selectionCount.innerText(),'2 selected');
 assert(await combineButton.isDisabled());
 await openGroup(sourceGroup('source-c'));
 await checkbox('history-4').check();
 assert.equal(await selectionCount.innerText(),'3 selected');
 assert(await selectedMarker(shortGroup).isVisible());
 assert(await combineButton.isEnabled());
 assert.equal(await combineProject.evaluate(node=>node.ownerDocument.querySelector('[data-costerly-render-id]').dataset.costerlyRenderId),renderId);
 const buttonStyle=()=>combineButton.evaluate(n=>{const s=getComputedStyle(n);return {height:s.minHeight,border:s.borderColor,bg:s.backgroundColor};});
 const normal=await buttonStyle();
 assert.equal(normal.height,'56px');assert.equal(normal.bg,'rgb(255, 255, 255)');
 await combineButton.hover();
 await frame.waitForFunction(normal=>getComputedStyle(document.querySelector('.projects-combine')).borderColor!==normal,normal.border);
 await combineButton.press('Enter');
 const combineCover=core.locator('#costerly-workflow-transition');
 await combineCover.getByText('Combining Estimates…',{exact:true}).waitFor();
 assert.equal(await combineButton.getAttribute('aria-busy'),'true');
 assert.equal(await combineButton.evaluate(n=>getComputedStyle(n,'::before').animationName),'object-detail-saving-spin');
 await combineButton.evaluate(n=>n.click());
 await core.getByText('Could not combine these estimates. Please try again',{exact:true}).waitFor();
 await combineCover.waitFor({state:'hidden'});
 await combineProject.locator('.projects-combine-choice[data-version-id="history-2"]:checked').waitFor({state:'attached'});
 assert.equal(await selectionCount.innerText(),'3 selected');
 assert.equal(await combineProject.locator('.projects-file[open]').count(),1);
 assert(await checkbox('history-revision').isDisabled());
 assert(await combineButton.isEnabled());
 const combinedReceipt=page.waitForRequest(request=>request.url().endsWith('/api/runtime-events') &&
  request.postDataJSON()?.some(event=>event.event_name==='browser.transition_ready' &&
   event.metadata.transition==='combine_estimates' && event.screen==='objects' && event.duration_ms>15000),{timeout:35000});
 await combineButton.click();
 await combineCover.getByText('Combining Estimates…',{exact:true}).waitFor();
 await delay(15500);
 assert(await combineCover.getByText('Combining Estimates…',{exact:true}).isVisible());
 assert.equal(await combineCover.getByRole('button',{name:'Reload page'}).count(),0);
 await combineCover.waitFor({state:'hidden',timeout:15000});
 await core.locator('.objects-pricing-table').waitFor();
 await combinedReceipt;
 assert.deepEqual(JSON.parse(readFileSync(statePath('history-combine-selected.json'))).sort(),['history-2','history-3','history-4']);
 assert.equal(readFileSync(statePath('browser-journal'),'utf8').match(/history-combine-request/g).length,2);
 report.historyRestore.combinationUsesNativeBridge=true;
 report.historyRestore.slowCombinationCompletesWithoutReload=true;

 writeFileSync(config,JSON.stringify({objects_v2:true,project_history:true,history_restore:true}));
 await core.getByRole('button',{name:'All Projects',exact:true}).click();
 await core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 const remainingUnknown=core.locator('[data-partner-id="unknown"]');
 await clickDisclosure(remainingUnknown.locator(':scope > summary'));
 const lastProject=remainingUnknown.locator('[data-project-id="partnerless"]');
 await clickDisclosure(lastProject.locator(':scope > summary'));
 const deleteMenu=lastProject.locator('.projects-version-menu > summary');
 const dialog=core.getByRole('dialog',{name:'Delete Estimate',exact:true});
 async function openDeleteConfirmation() {
  await deleteMenu.click();
  await lastProject.getByRole('button',{name:'Delete Estimate',exact:true}).click();
  await dialog.getByText('This action cannot be undone',{exact:true}).waitFor();
 }
 await openDeleteConfirmation();
 await dialog.getByRole('button',{name:'Cancel',exact:true}).click();
 await dialog.waitFor({state:'hidden'});
 await openDeleteConfirmation();
 await dialog.getByRole('button',{name:'Cancel',exact:true}).press('Escape');
 await dialog.waitFor({state:'hidden'});
 assert(await lastProject.isVisible());
 const deleteWrites=()=> (readFileSync(statePath('browser-journal'),'utf8').match(/write project_versions/g)||[]).length;
 assert.equal(deleteWrites(),0,'Cancel and Escape keep the original estimate');
 await openDeleteConfirmation();
 await dialog.getByRole('button',{name:'Delete Estimate',exact:true}).click();
 await remainingUnknown.waitFor({state:'detached'});
 assert.equal(await lastProject.count(),0);
 assert.equal(await core.locator('[data-project-id="history-project"]').count(),1);
 assert.equal(deleteWrites(),1);
 report.historyRestore.deleteHidesOnlyEmptyBranch=true;

 // Removing the issued A+B leaves A and B eligible on the same screen.
 await clickDisclosure(combinePartner.locator(':scope > summary'));
 await clickDisclosure(combineProject.locator(':scope > summary'));
 assert(await checkbox('history-2').isDisabled() && await checkbox('history-3').isDisabled());
 const combinedHeader=savedCombination.locator(':scope > summary');
 await combinedHeader.locator('.projects-version-menu > summary').click();
 await combinedHeader.getByRole('button',{name:'Delete Estimate',exact:true}).click();
 await dialog.getByRole('button',{name:'Delete Estimate',exact:true}).click();
 await savedCombination.waitFor({state:'detached'});
 for(const group of [combinePartner,combineProject]){
  if(!await group.evaluate(n=>n.open))await clickDisclosure(group.locator(':scope > summary'));
 }
 await openGroup(sourceGroup('source-a'));
 await checkbox('history-2').check();
 assert(await checkbox('history-revision').isDisabled());
 await openGroup(shortGroup);
 await checkbox('history-3').check();
 assert.equal(await selectionCount.innerText(),'2 selected');
 assert(await combineButton.isEnabled());
 assert.equal(deleteWrites(),2);
 assert.equal(readFileSync(statePath('browser-journal'),'utf8').match(/history-combine-request/g).length,2);
 report.historyRestore.reselectAfterCombinationRemoved=true;

 writeFileSync(config,JSON.stringify({objects_v2:true,approval_pair:true}));
 writeFileSync(prices,JSON.stringify([['object-001',9503.47],['object-002',32097.71],['delivery',4160.12],['installation',6240.18]].map(([object_key,value])=>({estimate_id:'estimate-ui-saved',object_key,field:'sale_price_unit',value}))));
 writeFileSync(statePath('object-quantities.json'),JSON.stringify({'estimate-ui-saved:object-001':1,'estimate-ui-saved:object-002':1}));
 const exactPage=await browser.newPage({viewport:{width:1440,height:1000}});
 await exactPage.goto('http://127.0.0.1:8798/');await exactPage.locator('iframe.is-ready').waitFor();
 const exactCore=exactPage.frameLocator('#costerly-app-frame');
 await exactCore.getByRole('button',{name:'Last Estimate',exact:true}).click();
 await exactCore.getByRole('button',{name:/^continue to project$/i}).click();
 await exactCore.locator('.objects-pricing-table').waitFor();
 const exactTotal=exactCore.locator('[data-summary-field="total"]');
 const exactPrice=exactCore.locator('[data-object-key="object-001"] .objects-pricing-price-input');
 assert.equal(await exactTotal.innerText(),'₪61\u202f362');
 const exactSaved=readFileSync(prices,'utf8');
 await exactPrice.click();await exactPrice.press('Tab');
 assert.equal(await exactTotal.innerText(),'₪61\u202f362');
 await exactPrice.fill('123');await exactPrice.press('Escape');
 assert.equal(await exactTotal.innerText(),'₪61\u202f362');
 assert.equal(readFileSync(prices,'utf8'),exactSaved,'Untouched focus/blur and Escape preserve exact cents without writes');
 report.exactPrices={total:61361.75,display:'61362',focusBlur:true,escape:true};
 await exactPage.close();
 await page.close();
 report.lateProjectNaming=await checkLateProjectNaming(browser);
 report.fastManualProjectNaming=await checkFastManualProjectNaming(browser);
 writeFileSync(reportPath('objects-v2.json'),JSON.stringify(report,null,2));
 console.log('Objects V2.4 passed: approved26px body lift, original geometry/field boundaries, top-right menu+metrics with4px offset, stacked half-width documents, local metrics toggle and original pricing/approval/proposal flow.');
}catch(error){
 console.error('Original Objects V2 failure:',error);
 for(const page of browser.contexts().flatMap(context=>context.pages())){
  try{
  try{await page.screenshot({path:reportPath('objects-v2-latest-failure.png'),fullPage:true});}
  catch(captureError){console.error('Failure screenshot unavailable:',captureError.message);}
  const handle=await page.locator('#costerly-app-frame').elementHandle();const frame=handle&&await handle.contentFrame();
  if(frame)writeFileSync(reportPath('objects-v2-latest-failure.json'),JSON.stringify(await frame.evaluate(()=>({text:document.body.innerText,confirmationId:document.querySelector('.objects-workflow-stages')?.dataset.confirmationId,dirtyDrafts:[...(window.__costerlyProposalDrafts||new Map())],issuedAction:{hasHref:!!document.querySelector('.st-key-final_approval_approved a')?.getAttribute('href'),disabled:document.querySelector('.st-key-final_approval_approved a')?.getAttribute('aria-disabled')},receipt:document.getElementById('objects-actions-error')?.outerHTML,pending:[...(window.__costerlyObjectsPricingWrites?.latest||new Map())].map(([key,entry])=>({key,ok:entry.ok})),serviceInputs:[...document.querySelectorAll('.objects-pricing-project-cost-cell .objects-pricing-price-input')].map(n=>({key:n.closest('.objects-pricing-row')?.dataset.objectKey,text:n.textContent,active:document.activeElement===n,dirty:n.dataset.editDirty})),buttons:[...document.querySelectorAll('.st-key-objects_actions button')].map(button=>({text:button.innerText,disabled:button.disabled,busy:button.getAttribute('aria-busy'),phase:button.dataset.objectsPhase}))})),null,2));
  }catch(captureError){console.error('Failure DOM unavailable:',captureError.message);}
 }
 throw error;
}finally{await browser.close();server.close();}
