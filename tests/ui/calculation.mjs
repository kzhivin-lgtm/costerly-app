import {clickDisclosure} from './disclosure.mjs';
import { statePath, reportPath, chromeOptions, checkClosingGap, expandMaterials, checkBrandAlignment, checkInputAxes } from './support.mjs';
import assert from 'node:assert/strict';
import { checkApprovalScenarios } from './approval_confirmation.mjs';
import {readFileSync, writeFileSync, rmSync, existsSync} from 'node:fs';
import {createServer} from 'node:http';
import {chromium} from 'playwright';
import {checkNumericCancellation} from './numeric_cancel.mjs';
import {checkMaterialGroupTotals} from './material_groups.mjs';
const config=statePath('scenario.json'), journal=statePath('browser-journal');
const settings=value=>writeFileSync(config,JSON.stringify(value));
const server=createServer(async(req,res)=>{
 if(req.url.startsWith('/rest/v1/rpc/save_rfq_object_quantity')){
  const headers={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'authorization,apikey,content-type,prefer','Access-Control-Allow-Methods':'POST,OPTIONS'};
  if(req.method==='OPTIONS')return res.writeHead(204,headers).end();
  let body='';for await(const chunk of req)body+=chunk;
  const row=JSON.parse(body),file=statePath('object-quantities.json');
  const saved=existsSync(file)?JSON.parse(readFileSync(file)):{};
  saved[row.p_estimate_id+':'+row.p_object_id]=row.p_quantity;writeFileSync(file,JSON.stringify(saved));
  return res.writeHead(200,{...headers,'Content-Type':'application/json'}).end(JSON.stringify({quantity:row.p_quantity}));
 }
 if(req.url.startsWith('/api/'))return res.writeHead(202).end();
 const html=readFileSync('cloudflare/index.html','utf8').replace('data-src="https://core.costerly.ai/?embed=true"','data-src="http://127.0.0.1:8789/?embed=true"');
 res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(html);
});
await new Promise(resolve=>server.listen(8796,'127.0.0.1',resolve));
const browser=await chromium.launch(chromeOptions), report={};
async function boot(value={},width=1280,height=1000,holdPlaceholders=false){
 settings(value);
 const page=await browser.newPage({viewport:{width,height}});
 if(value.fresh_progress)await page.addInitScript(()=>{
  if(window!==top)return;
  window.calculationTabValues=[];
  addEventListener('message',e=>{
   if(e.source===document.querySelector('#costerly-app-frame')?.contentWindow&&e.data?.type==='costerly:calculation-progress')
    calculationTabValues.push(e.data.value);
  });
 });
 page.on('pageerror',error=>console.error('browser error',error.message));
 page.setDefaultTimeout(12000);
 let releasePlaceholder;
 const placeholderHold=new Promise(resolve=>{releasePlaceholder=resolve;});
 if(holdPlaceholders)await page.route('**/component/ui.object_detail_material_bridge.*/index.html*',async route=>{
  await placeholderHold;await route.continue();
 });
 await page.goto('http://127.0.0.1:8796/');
 const core=page.frameLocator('#costerly-app-frame');
 await page.locator('iframe.is-ready').waitFor();
 const frame=await (await page.locator('#costerly-app-frame').elementHandle()).contentFrame();
 return {page,core,frame,releasePlaceholder};
}

async function checkReferenceRows(work){
 const rows=await work.locator(':scope > .object-detail-work-body > .object-detail-reference-list > li').evaluateAll(nodes=>nodes.map(n=>{
  const row=n.closest('.object-detail-work-row'),title=row.querySelector(':scope > summary .object-detail-cost-title');
  const ts=getComputedStyle(title),arrow=getComputedStyle(title,'::before'),s=getComputedStyle(n);
  const axis=title.getBoundingClientRect().left+parseFloat(ts.paddingLeft)+parseFloat(arrow.width)/2;
  const text=document.createRange();text.selectNodeContents(n);
  const material=getComputedStyle(document.querySelector('.object-detail-material-group-body .object-detail-table-cell'));
  return {offset:text.getBoundingClientRect().left-axis,marker:s.listStyleType,font:s.fontFamily,size:s.fontSize,
   referenceFont:material.fontFamily,referenceSize:material.fontSize,height:n.getBoundingClientRect().height,border:s.borderBottomWidth};
 }));
 assert.ok(rows.length,JSON.stringify(rows));
 for(const r of rows){assert.ok(Math.abs(r.offset)<1,JSON.stringify(r));assert.equal(r.marker,'none');assert.equal(r.font,r.referenceFont);assert.equal(r.size,r.referenceSize);assert.ok(r.height>=42);assert.equal(r.border,'1px');}
}

async function checkAllDetailRows(core,width,requireAssemblyDetails=false){
 const root=core.locator('[data-cost-band="labor"]');
 for(const detail of await root.locator('details').all()){
  if(await detail.isVisible()&&!await detail.evaluate(n=>n.open)){
   const title=detail.locator(':scope > summary').locator('.object-detail-cost-title,.object-detail-disclosure-title,.object-detail-group-title').first();
   await title.click();
  }
 }
 const audit=await root.evaluate(root=>{
  const material=getComputedStyle(document.querySelector('.object-detail-material-group-body .object-detail-table-cell'));
  const axis=detail=>{
   const title=detail.querySelector(':scope > summary .object-detail-cost-title,:scope > summary .object-detail-disclosure-title');
   const s=getComputedStyle(title),p=getComputedStyle(title,'::before');
   if(detail.dataset.costBand==='assembly'){
    const text=[...title.childNodes].find(n=>n.nodeType===Node.TEXT_NODE&&n.textContent.trim());
    const range=document.createRange();range.selectNodeContents(text);return range.getBoundingClientRect().left;
   }
   return title.getBoundingClientRect().left+parseFloat(s.paddingLeft)+parseFloat(p.width)/2;
  };
  const result=[];
  for(const container of root.querySelectorAll('.object-detail-work-body > .object-detail-table,.object-detail-elements-table,.object-detail-reference-list')){
   if(!container.getBoundingClientRect().height)continue;
   const parent=container.closest('details'),expected=axis(parent),cs=getComputedStyle(container);
   const cells=[...container.querySelectorAll(':scope > li, :scope > .object-detail-table-row > :first-child, :scope > .object-detail-table-head-row > :first-child, :scope > table > tbody > tr > :first-child, :scope > table > thead > tr > :first-child')];
   const rows=cells.map(n=>{const s=getComputedStyle(n);return {text:n.textContent,offset:n.getBoundingClientRect().left+parseFloat(s.paddingLeft)-expected,
    font:s.fontFamily,size:s.fontSize,height:n.getBoundingClientRect().height,border:s.borderBottomWidth,marker:s.listStyleType,
    header:n.matches('th,.object-detail-table-head')};});
   result.push({kind:container.className,parent:parent.dataset.costBand||parent.querySelector(':scope > summary').textContent,
    border:cs.borderLeftWidth,radius:cs.borderTopLeftRadius,referenceFont:material.fontFamily,referenceSize:material.fontSize,rows});
  }
  return result;
 });
 assert.ok(audit.some(a=>a.parent==='cnc-operator'),JSON.stringify(audit));
 assert.ok(audit.some(a=>a.parent==='assembly'),JSON.stringify(audit));
 assert.ok(audit.some(a=>a.kind.includes('elements-table')),JSON.stringify(audit));
 if(requireAssemblyDetails)assert.equal(audit.some(a=>a.parent.includes('Assembly details')),false,JSON.stringify(audit));
 for(const a of audit){
  assert.equal(a.border,'0px',JSON.stringify(a));assert.equal(a.radius,'0px',JSON.stringify(a));
  assert.ok(a.rows.length,JSON.stringify(a));
  for(const row of a.rows){
   assert.ok(Math.abs(row.offset)<1,JSON.stringify({width,parent:a.parent,...row}));
   assert.ok(row.height>=42,JSON.stringify({width,parent:a.parent,...row}));
   assert.equal(row.size,a.referenceSize);assert.equal(row.border,'1px');
   if(!row.header)assert.equal(row.font,a.referenceFont,JSON.stringify(row));
   if(a.kind.includes('reference-list'))assert.equal(row.marker,'none');
  }
 }
 const suffix=width+(requireAssemblyDetails?'-operations':'');
 report['allDetailRows'+suffix]=audit;
 await core.locator('[data-cost-band="cnc-operator"]').screenshot({path:reportPath('nested-cnc-'+suffix+'.png')});
 await core.locator('[data-cost-band="assembly"]').screenshot({path:reportPath('nested-assembly-'+suffix+'.png')});
 await core.locator('.object-detail-cnc-elements').screenshot({path:reportPath('nested-elements-'+suffix+'.png')});
}

async function assertApprovedObjectHeader(core,width){
 await core.locator('[data-costerly-screen="object_detail"][data-costerly-render-id]').waitFor({state:'attached'});
 const header=core.locator('.object-detail-header-card');await header.waitFor();
 await checkBrandAlignment(core,'object');
 assert.equal(await core.locator('[data-object-quantity-input]').count(),1);
 assert.equal(await core.locator('.object-detail-final').count(),1);
 const original=await header.evaluate(node=>{
  const name=node.querySelector('.object-detail-object-name'),values=[...node.querySelectorAll('[data-final]')];
  return {name:name.textContent,values:values.map(n=>n.textContent)};
 });
 for(const name of ['Booth seat with upholstered backrest','Reception booth seat, upholstered backrest and drawers']){
  await header.evaluate((node,name)=>{
   node.querySelector('.object-detail-object-name').textContent=name;
   [...node.querySelectorAll('[data-final]')].forEach((n,i)=>n.textContent=['₪763\u202f558','₪137\u202f441','₪900\u202f999'][i]);
  },name);
  const layout=await header.evaluate(node=>{
   const values=[...node.querySelectorAll('[data-final]')],labels=[...node.querySelectorAll('.object-detail-final-label')],rect=values.map(n=>n.getBoundingClientRect());
   const title=node.querySelector('.object-detail-title--name'),n=title.getBoundingClientRect(),card=node.getBoundingClientRect();
   const actions=document.querySelector('.object-detail-footer-actions'),a=actions.getBoundingClientRect(),band=document.querySelector('.object-detail-materials-band').getBoundingClientRect();
   return {gap:[rect[1].left-rect[0].right,rect[2].left-rect[1].right],captions:labels.map(n=>n.getBoundingClientRect().top),right:labels.map((n,i)=>n.getBoundingClientRect().right-rect[i].right),
    fonts:values.map(n=>({size:getComputedStyle(n).fontSize,weight:getComputedStyle(n).fontWeight})),
    nameFont:getComputedStyle(title).fontSize,nameColor:getComputedStyle(title.querySelector('.object-detail-object-name')).color,nameLines:n.height/parseFloat(getComputedStyle(title).lineHeight),
    after:a.top>=card.bottom&&band.top>=a.bottom,width:Math.abs(card.width-a.width),fits:rect[2].right<=card.right&&rect[0].left>=card.left&&node.scrollWidth<=node.clientWidth,
    qtyColor:getComputedStyle(node.querySelector('[data-object-quantity-input]')).color,buttonFonts:[...actions.querySelectorAll('a,button')].map(n=>getComputedStyle(n).fontFamily)};
  });
  assert.equal(layout.after,true,JSON.stringify(layout));assert.ok(layout.width<1,JSON.stringify(layout));assert.equal(layout.fits,true,JSON.stringify(layout));
  assert.deepEqual(layout.fonts,[{size:'18px',weight:'400'},{size:'18px',weight:'400'},{size:'26px',weight:'700'}]);
  assert.ok(layout.buttonFonts.every(n=>n.includes('IBM Plex Mono')),JSON.stringify(layout));
  assert.equal(layout.nameFont,'24px');assert.equal(layout.nameColor,'rgb(42, 31, 44)',JSON.stringify({width,layout}));assert.equal(layout.qtyColor,'rgb(42, 31, 44)',JSON.stringify({width,layout}));
  assert.ok(layout.right.every(n=>Math.abs(n)<1),JSON.stringify(layout));assert.ok(Math.max(...layout.captions)-Math.min(...layout.captions)<1,JSON.stringify(layout));
  if(width>=1000)assert.ok(layout.gap.every(n=>Math.abs(n-40)<1),JSON.stringify(layout));
 }
 await header.evaluate((node,original)=>{node.querySelector('.object-detail-object-name').textContent=original.name;[...node.querySelectorAll('[data-final]')].forEach((n,i)=>n.textContent=original.values[i]);},original);
}

async function openFrontEditor(core){
 const group=core.locator('[data-material-group-key="fronts"]');
 await group.waitFor({state:'attached'});
 if(!await group.evaluate(n=>n.open))await clickDisclosure(group.locator(':scope > summary'));
 const picker=core.getByRole('combobox',{name:'Material',exact:true});
 if(!await picker.count())await group.locator('[data-sheet-edit]').first().dispatchEvent('click');
 await picker.waitFor();
 await picker.locator('option').first().waitFor({state:'attached'});
 return picker;
}

async function chooseFront(core,value){
 await (await openFrontEditor(core)).selectOption(value);
 await core.locator('[data-sheet-editor-action="done"]').dispatchEvent('click');
}

async function frontPanelChecks(){
 for(const width of [1280,390]){
  for(const name of ['front-choice','full-cost-totals.json','full-cost-lines.json'])rmSync(statePath(name),{force:true});
  const {page,core,frame,releasePlaceholder}=await boot({front_panels:true,front_delay:0.6},width,1000,width===1280);
  await core.getByRole('button',{name:'Last Estimate',exact:true}).click();
  await core.getByRole('button',{name:/^continue to project$/i}).click();
  await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
  if(width===1280){
   const bridge=core.locator('.st-key-object_detail_material_edit');
   await bridge.locator('[data-testid="stSkeleton"]').waitFor({state:'attached'});
   const pending=await bridge.locator('[data-testid="stSkeleton"]').evaluateAll(ns=>ns.map(n=>({
    display:getComputedStyle(n).display,height:n.getBoundingClientRect().height,
    iframe:!!n.parentElement.querySelector('iframe')})));
   assert(pending.length>0,'Hold a real native bridge loading state');
   for(const row of pending){assert.equal(row.display,'none');assert.equal(row.height,0);}
   report.objectPlaceholders={realPendingBridge:true,hidden:pending};
   releasePlaceholder();
  }
  await assertApprovedObjectHeader(core,width);
  await expandMaterials(core);
  const picker=await openFrontEditor(core);
  await picker.waitFor();
  const origins=await core.locator('[data-material-group-key="fronts"]').evaluate(group=>{
   const title=group.querySelector(':scope > summary .object-detail-cost-title');
   const ts=getComputedStyle(title),arrow=getComputedStyle(title,'::before');
   const axis=title.getBoundingClientRect().left+parseFloat(ts.paddingLeft)+parseFloat(arrow.width)/2;
   return [...group.querySelectorAll('.object-detail-material-source')].map(badge=>{
    const cell=badge.parentElement,buttons=[...cell.querySelectorAll('.object-detail-sheet-action')];
    const rect=badge.getBoundingClientRect(),b=buttons.map(n=>n.getBoundingClientRect());
    return {offset:rect.left-axis,buttons:b.map(r=>({left:r.left-rect.right,width:r.width,height:r.height})),
      height:cell.getBoundingClientRect().height,center:Math.abs((rect.top+rect.bottom)/2-(cell.getBoundingClientRect().top+cell.getBoundingClientRect().bottom)/2)};
   });
  });
  assert.ok(origins.length);
  for(const row of origins){
   // Retain the existing compact-mobile 14px inset; desktop starts on the arrow axis.
   assert.ok(Math.abs(row.offset-(width>=1000?0:14))<1,JSON.stringify({width,row}));
   assert.ok(row.height>=48,JSON.stringify(row));assert.ok(row.center<1,JSON.stringify(row));
   assert.equal(row.buttons.length,2);assert.ok(row.buttons[0].left>=0);assert.ok(row.buttons.every(b=>b.width<=17&&b.height<=17));
  }
  assert.equal(await core.locator('[data-front-panels]').count(),0,'Standalone front picker is replaced by the scoped row editor');
  assert.equal(await core.locator('.object-detail-material-usage').first().evaluate(n=>getComputedStyle(n).fontStyle),'italic');
  assert.equal(await (await openFrontEditor(core)).inputValue(),'ldsp');
  assert.equal(await picker.locator('option').count(),7);
  assert.deepEqual(await picker.locator('option').allTextContents(),['MFC / LDSP','MDF Veneered · Lacquer','MDF Veneered · Oil','MDF Raw · Enamel/Lacquer','Laminated Plywood','Plywood · Lacquer','Plywood · Oil']);
  const initialPrice=await core.locator('[data-material-group-key="fronts"] [data-field="unit_price"]').first().innerText();
  const initialCost=await core.locator('.object-detail-final [data-final="excl_vat"]').innerText();
  assert.equal(initialCost,'₪1\u202f000','Each replacement scenario starts from its saved LDSP source');
  const originalDocument=await frame.evaluate(()=>{
   window.frontPanelDocumentWitness=crypto.randomUUID();return window.frontPanelDocumentWitness;
  });
  const save=core.locator('.object-detail-material-save');
  const optionReadsBefore=(readFileSync(journal,'utf8').match(/sheet options request/g)||[]).length;
  await picker.selectOption('plywood');
  assert.equal(await core.locator('[data-material-group-key="fronts"] .object-detail-material-name').first().innerText(),'MFC / LDSP 17 mm');
  assert.equal(await core.locator('.object-detail-material-changing').count(),0);
  assert.equal(await save.isDisabled(),true,'Select changes stay inside the editor until Done');
  await core.locator('[data-sheet-editor-action="cancel"]').click();
  const immediateOpen=await core.locator('[data-material-group-key="fronts"] [data-sheet-edit]').first().evaluate(n=>{n.click();return !!document.querySelector('[data-sheet-select="family"]');});
  assert.equal(immediateOpen,true,'Prepared choices open in the same client event without a request');
  assert.equal((readFileSync(journal,'utf8').match(/sheet options request/g)||[]).length,optionReadsBefore);
  const editorGeometry=await core.locator('.object-detail-sheet-editor').evaluate(n=>{const s=[...n.querySelectorAll('select')].map(x=>x.getBoundingClientRect().width),b=[...n.querySelectorAll('button')].map(x=>x.getBoundingClientRect());return {selects:s,gap:b[1].left-b[0].right,labels:n.querySelectorAll('label').length};});
  assert.equal(editorGeometry.labels,0);assert.equal(editorGeometry.gap,12);assert.ok(editorGeometry.selects[0]<320);assert.ok(editorGeometry.selects[1]<110);
  const immediate=await picker.evaluate(input=>{
   input.value='mdf';input.dispatchEvent(new Event('change',{bubbles:true}));
   const before=document.querySelectorAll('.object-detail-material-changing').length;
   if(before)throw new Error('Choosing an option must remain local until Done');
   document.querySelector('[data-sheet-editor-action="done"]').click();
   const overlays=document.querySelectorAll('.object-detail-material-changing'),node=overlays[0];
   const label=node?.querySelector('.costerly-workflow-status'),style=label&&getComputedStyle(label);
   const reference=document.createElement('span');reference.className='costerly-workflow-status';document.body.append(reference);
   const shared=getComputedStyle(reference);
   const typography=Boolean(style)&&['fontFamily','fontSize','fontWeight','letterSpacing','lineHeight'].every(key=>style[key]===shared[key]);
   reference.remove();
   const rect=node?.getBoundingClientRect();
   return {count:overlays.length,text:node?.textContent,role:node?.getAttribute('role'),
    color:node&&getComputedStyle(node).backgroundColor,
    covers:rect?.left===0&&rect?.top===0&&rect?.width===innerWidth&&rect?.height===innerHeight,
    typography,background:style?.backgroundColor,shadow:style?.boxShadow,padding:style?.padding,border:style?.borderWidth};
  });
  assert.equal(immediate.count,1);assert.equal(immediate.text,'Changing material…');
  assert.equal(immediate.role,'status');assert.equal(immediate.covers,true);
  assert.equal(immediate.color,'rgb(241, 239, 239)','Opaque shared loading background prevents underlying table text from showing through');
  assert.equal(immediate.typography,true);assert.equal(immediate.background,'rgba(0, 0, 0, 0)');
  assert.equal(immediate.shadow,'none');assert.equal(immediate.padding,'0px');assert.equal(immediate.border,'0px');
  await core.getByRole('button',{name:'Saving…',exact:true}).waitFor();
  await page.screenshot({path:reportPath('front-material-changing-'+width+'.png')});
  await core.getByRole('button',{name:'Save Changes',exact:true}).waitFor();
  assert.equal(await core.locator('.object-detail-material-changing').count(),0);
  assert.equal(await (await openFrontEditor(core)).inputValue(),'mdf');
  assert.equal(await core.locator('[data-material-group-key="fronts"] .object-detail-material-name').first().innerText(),'MDF 17 mm');
  assert.notEqual(await core.locator('[data-material-group-key="fronts"] [data-field="unit_price"]').first().innerText(),initialPrice);
  assert.notEqual(await core.locator('.object-detail-final [data-final="excl_vat"]').innerText(),initialCost);
  assert.equal(await frame.evaluate(()=>window.frontPanelDocumentWitness),originalDocument);
  assert.ok(!existsSync(statePath('front-choice')));
  assert.equal(await save.isEnabled(),true);
  if(width===1280){
   settings({front_panels:true,front_failure:true});
   await chooseFront(core,'veneered_mdf');
   await core.getByText('Controlled front material failure.',{exact:true}).waitFor();
   assert.equal(await core.locator('.object-detail-material-changing').count(),0);
   assert.equal(await (await openFrontEditor(core)).inputValue(),'veneered_mdf');
   settings({front_panels:true,front_delay:0.3});
   await chooseFront(core,'ldsp');
   await chooseFront(core,'mdf');
   assert.equal(await core.locator('.object-detail-material-changing').count(),1);
   await core.getByRole('button',{name:'Save Changes',exact:true}).waitFor();
   await frame.waitForFunction(()=>!document.querySelector('.object-detail-material-save')?.disabled);
  }
  await save.click();
  if(width===1280){
   await core.getByRole('button',{name:'Saving…',exact:true}).waitFor();
   await chooseFront(core,'plywood');
   assert.equal(await core.locator('.object-detail-material-changing').count(),1);
   await core.getByRole('button',{name:'Save Changes',exact:true}).waitFor();
   await frame.waitForFunction(()=>!document.querySelector('.object-detail-material-save')?.disabled);
   assert.equal(readFileSync(statePath('front-choice'),'utf8'),'mdf');
   await checkMaterialGroupTotals(frame);
   assert.equal(await (await openFrontEditor(core)).inputValue(),'plywood');
   await chooseFront(core,'mdf');
  }
  await core.getByRole('button',{name:'Saved',exact:true}).waitFor();
  assert.equal(readFileSync(statePath('front-choice'),'utf8'),'mdf');
  await core.getByRole('link',{name:'Back to Project',exact:true}).click();
  await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
  await expandMaterials(core);
  assert.equal(await (await openFrontEditor(core)).inputValue(),'mdf');
  if(width===1280){
   const row=core.locator('[data-material-group-key="fronts"] [data-material-preview]').first();
   const before=await row.locator('[data-field="unit_price"]').innerText();
   const totalBefore=await core.locator('.object-detail-final [data-final="excl_vat"]').innerText();
   assert.equal(await core.locator('.object-detail-extra-placeholder').filter({hasText:'Add Material'}).isEnabled(),true);
   assert.equal(await core.locator('.object-detail-extra-placeholder').filter({hasText:'Add Work'}).isEnabled(),true);
   await row.locator('[data-sheet-exclude]').click();
   assert.equal(await core.locator('.object-detail-material-changing').count(),0,'Cross is an inline draft, without page cover');
   const grey=await row.evaluate(n=>({label:getComputedStyle(n.querySelector('.object-detail-material-name')).color,input:getComputedStyle(n.querySelector('.object-detail-cell-input')).color,icon:n.querySelector('[data-sheet-exclude]').innerHTML}));
   assert.equal(grey.label,grey.input);assert.ok(grey.icon.includes('svg'));
   await core.getByRole('button',{name:'Save Changes',exact:true}).waitFor();
   await row.locator('[data-sheet-exclude][aria-pressed="true"]').waitFor();
   assert.equal(await row.locator('[data-sheet-edit]').isDisabled(),true);
   assert.notEqual(await core.locator('.object-detail-final [data-final="excl_vat"]').innerText(),totalBefore);
   await core.getByRole('button',{name:'Save Changes',exact:true}).click();
   await core.getByRole('button',{name:'Saved',exact:true}).waitFor();
   await core.getByRole('link',{name:'Back to Project',exact:true}).click();
   await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
   await expandMaterials(core);
   await row.locator('[data-sheet-exclude][aria-pressed="true"]').waitFor();
   await row.locator('[data-sheet-exclude]').click();
   await core.getByRole('button',{name:'Save Changes',exact:true}).waitFor();
   await row.locator('[data-sheet-exclude][aria-pressed="false"]').waitFor();
   assert.equal(await row.locator('[data-field="unit_price"]').innerText(),before);
   await (await openFrontEditor(core)).inputValue();
   await core.getByRole('combobox',{name:'Thickness',exact:true}).selectOption('21');
   await core.locator('[data-sheet-editor-action="done"]').click();
   await core.getByRole('button',{name:'Save Changes',exact:true}).waitFor();
   await core.getByRole('button',{name:'Save Changes',exact:true}).click();
   await core.getByRole('button',{name:'Saved',exact:true}).waitFor();
   await core.getByRole('link',{name:'Back to Project',exact:true}).click();
   await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
   await expandMaterials(core);await openFrontEditor(core);
   assert.equal(await core.getByRole('combobox',{name:'Thickness',exact:true}).inputValue(),'21');
   await core.getByRole('combobox',{name:'Thickness',exact:true}).selectOption('17');
   await core.locator('[data-sheet-editor-action="done"]').click();
   await core.getByRole('button',{name:'Save Changes',exact:true}).waitFor();
   await core.getByRole('button',{name:'Save Changes',exact:true}).click();
   await core.getByRole('button',{name:'Saved',exact:true}).waitFor();
   await page.screenshot({path:reportPath('sheet-editor-stable-desktop.png')});
  }
  if(width===390){
   await chooseFront(core,'plywood');
   await core.getByRole('button',{name:'Saving…',exact:true}).waitFor();
   await core.getByRole('link',{name:'APPROVE',exact:true}).click();
   await core.locator('.objects-pricing-table').waitFor();
   assert.equal(await core.locator('.object-detail-material-changing').count(),0);
   assert.equal(readFileSync(statePath('front-choice'),'utf8'),'plywood');
  }
  await page.close();
 }
 rmSync(statePath('object-approvals.json'),{force:true});
 rmSync(statePath('front-choice'),{force:true});
 const {page,core,frame}=await boot({front_panels:true,front_delay:1});
 await core.getByRole('button',{name:'Last Estimate',exact:true}).click();
 await core.getByRole('button',{name:/^continue to project$/i}).click();
 await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
 await expandMaterials(core);
 await frame.evaluate(()=>{
  const original=window.setTimeout;
  window.frontMaterialOriginalTimeout=original;
  window.setTimeout=function(fn,ms,...args){return original.call(this,fn,ms===90000?200:ms,...args);};
 });
 const picker=await openFrontEditor(core);
 await chooseFront(core,'mdf');
 await core.getByRole('button',{name:'Save Changes',exact:true}).waitFor();
 assert.equal(await core.locator('.object-detail-material-changing').count(),0);
 assert.equal(await (await openFrontEditor(core)).inputValue(),'mdf');
 assert.equal(await core.getByRole('button',{name:'Save Changes',exact:true}).isEnabled(),true);
 await frame.evaluate(()=>{window.setTimeout=window.frontMaterialOriginalTimeout;});
 settings({front_panels:true,front_delay:0.05});
 await chooseFront(core,'plywood');
 await frame.waitForFunction(()=>!document.querySelector('.object-detail-material-save')?.disabled);
 assert.equal(await core.locator('.object-detail-material-changing').count(),0);
 assert.equal(await core.locator('[data-material-group-key="fronts"] .object-detail-material-name').first().innerText(),'Plywood 17 mm');
 await page.close();
 const cold=await boot({front_panels:true,sheet_options_cold:true,sheet_options_delay:0.6});
 await cold.core.getByRole('button',{name:'Last Estimate',exact:true}).click();
 await cold.core.getByRole('button',{name:/^continue to project$/i}).click();
 await cold.core.getByRole('link',{name:/^(Done|Review)$/i}).click();await expandMaterials(cold.core);
 const coldPencil=cold.core.locator('[data-material-group-key="fronts"] [data-sheet-edit]').first();
 // Verify synchronous feedback within the click event, including a request
 // that finishes after the editor has been closed.
 const pending=await coldPencil.evaluate(n=>{n.click();const spinner=document.querySelector('[data-options-pending]');return {spinner:!!spinner,visible:!!spinner&&spinner.getBoundingClientRect().width>0,editors:document.querySelectorAll('.object-detail-sheet-editor').length,covers:document.querySelectorAll('.object-detail-material-changing').length};});
 assert.deepEqual(pending,{spinner:true,visible:true,editors:0,covers:0});
 await coldPencil.dispatchEvent('click');await cold.core.locator('[data-options-pending]').waitFor({state:'detached'});
 const afterCold=(readFileSync(journal,'utf8').match(/sheet options request/g)||[]).length;
 assert.equal(await coldPencil.evaluate(n=>{n.click();return !!document.querySelector('[data-sheet-select="family"]');}),true);
 assert.equal((readFileSync(journal,'utf8').match(/sheet options request/g)||[]).length,afterCold);
 await cold.page.close();
 report.frontPanels={viewports:[1280,390],previewOnDone:true,explicitSave:true,
  immediateChangingCover:true,timeoutRetainsDraft:true};
}

async function checkAdditionInput(core,form){
 const ref=core.locator('.object-detail-material-group-body .object-detail-material-input--required').first();
 const refInput=ref.locator('.object-detail-cell-input');
 const appearance=n=>{const s=getComputedStyle(n),q=getComputedStyle(n.parentElement),r=n.parentElement.getBoundingClientRect();
  return {font:s.fontFamily,size:s.fontSize,weight:s.fontWeight,outline:s.outlineStyle,ring:q.boxShadow,
   border:q.borderColor,radius:q.borderRadius,height:r.height,width:r.width};};
 await refInput.focus();const expected=await refInput.evaluate(appearance);
 const input=form.locator('[data-addition-quantity]');await input.focus();const actual=await input.evaluate(appearance);
 // A narrow table cell can clamp its field below the shared94px default; the free composer has that full width.
 const {width:referenceWidth,...expectedStyle}=expected,{width:actualWidth,...actualStyle}=actual;
 assert.deepEqual(actualStyle,expectedStyle,'Composer input uses the actual existing material input appearance, including focused ring');
 assert.equal(actualWidth,94,'Composer retains the shared numerical field default width');
 if(referenceWidth===94)assert.equal(actualWidth,referenceWidth);
 await input.blur();assert.equal(await form.locator('.object-detail-material-input-unit').isVisible(),true);
 await input.focus();assert.equal(await form.locator('.object-detail-material-input-unit').isVisible(),false);
 assert.equal(await input.evaluate(n=>{const s=getSelection(),r=document.createRange();r.selectNodeContents(n);r.setEnd(s.focusNode,s.focusOffset);return r.toString().length;}),await input.evaluate(n=>n.textContent.length),'Shared numeric focus puts the caret at the end');
}

async function additionsChecks(){
 for(const name of ['labor-hours.json','full-cost-totals.json','full-cost-lines.json','object-approvals.json','front-choice','additions-plan.json'])rmSync(statePath(name),{force:true});
 const {page,core,frame}=await boot({additions:true,labor_ready:true});
 await core.getByRole('button',{name:'Last Estimate',exact:true}).click();
 await core.getByRole('button',{name:/^continue to project$/i}).click();
 await core.getByRole('link',{name:/^(Done|Review)$/i}).click();await expandMaterials(core);
 await clickDisclosure(core.locator('[data-cost-band="labor"] > summary'));
 const baseHours=await core.locator('[data-cost-band="labor"] > summary .object-detail-labor-hours-value').innerText();
 await core.getByRole('button',{name:'Add Work',exact:true}).click();
 const work=core.locator('[data-addition-editor="work"]');await work.locator('[data-addition-quantity]').fill('2.5');
 for(const width of [1280,960,390]){
  await page.setViewportSize({width,height:1000});
  await work.getByRole('button',{name:'Cancel',exact:true}).click();await core.getByRole('button',{name:'Add Work',exact:true}).click();
  await work.locator('[data-addition-quantity]').fill('2.5');await checkAdditionInput(core,work);
  assert.equal(await work.locator('.object-detail-addition-work-title').textContent(),'Additional Work');
  const geometry=await work.evaluate(n=>{const q=n.querySelector('.object-detail-composer-quantity').getBoundingClientRect(),buttons=[...n.querySelectorAll('button')].map(b=>b.getBoundingClientRect());
   const h=document.querySelector('[data-cost-band="labor"] > .object-detail-labor-body > .object-detail-cost-column-headings [data-labor-column="hours"]').getBoundingClientRect();
   return {center:q.x+q.width/2,expected:h.x+h.width/2,aligned:buttons.every(b=>Math.abs(b.y+b.height/2-q.y-q.height/2)<1),gap:buttons[0].x-q.right,buttonsGap:buttons[1].x-buttons[0].right};});
  assert.ok(geometry.aligned,JSON.stringify({width,...geometry}));assert.ok(Math.abs(geometry.gap-12)<1);assert.ok(Math.abs(geometry.buttonsGap-12)<1);
  if(width>760)assert.ok(Math.abs(geometry.center-geometry.expected)<1,JSON.stringify({width,...geometry}));
  await work.screenshot({path:reportPath('add-work-editor-'+width+'.png')});
 }
 await page.setViewportSize({width:1280,height:1000});
 assert.equal(await work.locator('.object-detail-composer-quantity span').isVisible(),false);
 await clickDisclosure(core.locator('[data-cost-band="preparation-packing"] > summary'));
 const unrelated=core.locator('[data-field="labor_hours"][contenteditable="true"]:not([data-line-id="additional-work"]):visible').first();
 const unrelatedKey=await unrelated.getAttribute('data-line-id');
 const storedHours=key=>{const values=existsSync(statePath('labor-hours.json'))?JSON.parse(readFileSync(statePath('labor-hours.json'),'utf8')):[];return values.find(r=>r.raw_agent_json?.block===key)?.raw_agent_json?.hours_per_item;};
 await unrelated.fill('3.7');await unrelated.press('Tab');
 const addingWork=await work.getByRole('button',{name:'Done',exact:true}).evaluate(n=>{n.click();return document.querySelector('.object-detail-material-changing')?.textContent;});assert.equal(addingWork,'Adding Work…');
 await core.locator('.object-detail-material-changing').waitFor({state:'hidden'});
 assert.equal(Number(storedHours('additional-work')),2.5,'Work Done persists without Save');
 assert.notEqual(Number(storedHours(unrelatedKey)),3.7,'Work Done must not save another dirty input');
 assert.equal(await unrelated.innerText(),'3.7');
 assert.equal(await core.getByRole('button',{name:'Save Changes',exact:true}).isEnabled(),true);
 assert.equal(await core.locator('[data-cost-band="additional-work"]').isVisible(),true);
 assert.notEqual(await core.locator('[data-cost-band="labor"] > summary .object-detail-labor-hours-value').innerText(),baseHours);
 let workedHours=await core.locator('[data-cost-band="labor"] > summary .object-detail-labor-hours-value').innerText();
 await core.getByRole('button',{name:'Add Material',exact:true}).click();
 const form=core.locator('[data-addition-editor="material"]');
 const placeholder=form.getByRole('combobox',{name:'Material family',exact:true}).locator('option[value=""]');
 assert.equal(await placeholder.getAttribute('hidden'),'');assert.equal(await placeholder.isDisabled(),true);
 await form.getByRole('combobox',{name:'Material family',exact:true}).selectOption('mdf_hdf');
 const catalog=await core.locator('[data-add-material]').evaluate(n=>JSON.parse(n.dataset.additionalCatalog));
 const choose=async choice=>{for(const code of catalog.families.find(f=>f.code===choice.family).attributes){const input=form.locator(`[data-addition-select="${code}"]`);if(await input.count())await input.selectOption(choice.values[code]);}};
 const owned=catalog.choices.find(r=>r.family==='mdf_hdf'&&r.company);assert.ok(owned);await choose(owned);
 assert.ok((await form.locator('select').last().evaluate(n=>n.selectedOptions[0].textContent)).includes('Ⓒ'));
 const reference=catalog.choices.find(r=>r.family==='mdf_hdf'&&!r.company);assert.ok(reference);await choose(reference);assert.equal(await form.locator('[data-addition-company]').count(),0);await choose(owned);
 const focus=form.getByRole('combobox').first();await focus.focus();const focusStyle=await focus.evaluate(n=>{const s=getComputedStyle(n);return {outline:s.outlineStyle,border:s.borderColor,ring:s.boxShadow};});
 assert.equal(focusStyle.outline,'none');assert.equal(focusStyle.border,'rgba(128, 73, 198, 0.58)');assert.ok(focusStyle.ring.includes('rgba(128, 73, 198, 0.14)'));
 const saveOpened=Date.now();await core.getByRole('button',{name:'Save Changes',exact:true}).click();
 await core.getByRole('button',{name:'Saved',exact:true}).waitFor();assert.equal(await form.isVisible(),true,'Saving another draft retains the open Add Material composer');
 report.additionSaveWhileOpenMs=Date.now()-saveOpened;

 await form.locator('[data-addition-quantity]').fill('2.5');await checkAdditionInput(core,form);assert.equal((await form.innerText()).includes('₪'),false);
 await form.screenshot({path:reportPath('add-material-editor-1280.png')});
 const geometry=await form.evaluate(n=>{const q=n.querySelector('.object-detail-composer-quantity').getBoundingClientRect(),a=n.querySelector('.object-detail-sheet-editor-actions').getBoundingClientRect();return a.left-q.right;});assert.ok(Math.abs(geometry-12)<1);
 await form.getByRole('button',{name:'Cancel',exact:true}).click();assert.equal(await core.locator('[data-addition-editor="material"]').count(),0);assert.equal(await core.getByRole('button',{name:'Add Material',exact:true}).isVisible(),true);
 await core.getByRole('button',{name:'Add Work',exact:true}).click();assert.equal(await work.locator('.object-detail-addition-work-title').textContent(),'Additional Work');await work.getByRole('button',{name:'Cancel',exact:true}).click();
 await unrelated.fill('4.7');await unrelated.press('Tab');workedHours=await core.locator('[data-cost-band="labor"] > summary .object-detail-labor-hours-value').innerText();
 await core.getByRole('button',{name:'Add Material',exact:true}).click();await form.getByRole('combobox',{name:'Material family',exact:true}).selectOption('mdf_hdf');await form.locator('[data-addition-quantity]').fill('2.5');
 const addingStarted=Date.now();const addingMaterial=await form.getByRole('button',{name:'Done',exact:true}).evaluate(n=>{n.click();return document.querySelector('.object-detail-material-changing')?.textContent;});assert.equal(addingMaterial,'Adding Material…');
 await core.locator('[data-material-preview*="additional-material-"]').first().waitFor();await core.locator('.object-detail-material-changing').waitFor({state:'hidden'});report.additionMaterialDoneMs=Date.now()-addingStarted;
 assert.ok(existsSync(statePath('additions-plan.json')),'Material Done persists without Save');
 assert.equal(Number(storedHours(unrelatedKey)),3.7,'Material Done must not save another dirty input');
 assert.equal(await unrelated.innerText(),'4.7');
 assert.equal(await core.locator('[data-cost-band="labor"] > summary .object-detail-labor-hours-value').innerText(),workedHours);
 assert.equal(await core.locator('[data-save-error]').count(),0);
 const savingStarted=Date.now();await core.getByRole('button',{name:'Save Changes',exact:true}).click();await core.getByRole('button',{name:'Saved',exact:true}).waitFor();report.additionSaveMs=Date.now()-savingStarted;
 assert.equal(await core.getByRole('button',{name:'Add Material',exact:true}).isVisible(),true);
 assert.ok(existsSync(statePath('additions-plan.json')));
 const saved=JSON.parse(readFileSync(statePath('full-cost-lines.json'),'utf8')).find(r=>r.raw_agent_json?.labor_work?.['additional-work']);
 assert.equal(Number(saved.raw_agent_json.labor_work['additional-work'].hours),2.5);
 assert.equal(Number(saved.raw_agent_json.labor_work['additional-work'].total),156.25);
 assert.ok(saved.raw_agent_json.summary_materials.some(r=>(r.purchase_scope?.id||'').startsWith('additional-material-')));
 await core.getByRole('link',{name:'Back to Project',exact:true}).click();await core.getByRole('link',{name:/^(Done|Review)$/i}).click();await expandMaterials(core);
 await core.locator('[data-material-preview*="additional-material-"]').first().waitFor();
 await clickDisclosure(core.locator('[data-cost-band="labor"] > summary'));
 assert.equal(await core.getByRole('textbox',{name:'Additional Work hours',exact:true}).innerText(),'2.5');
 await page.screenshot({path:reportPath('additional-material-work-saved.png')});
 const savedWork=core.locator('[data-cost-band="additional-work"] [data-field="labor_hours"]');
 await savedWork.fill('5');await savedWork.press('Tab');
 await core.getByRole('button',{name:'Add Work',exact:true}).click();await work.locator('[data-addition-quantity]').fill('1');
 await work.getByRole('button',{name:'Done',exact:true}).click();await core.locator('.object-detail-material-changing').waitFor({state:'hidden'});
 assert.equal(Number(storedHours('additional-work')),3.5,'Done adds to saved hours without committing the separate unsaved override');
 assert.equal(Number(await savedWork.innerText()),6,'The unsaved override plus new hours remains visible');
 await core.getByRole('button',{name:'Save Changes',exact:true}).click();await core.getByRole('button',{name:'Saved',exact:true}).waitFor();
 assert.equal(Number(storedHours('additional-work')),6);
 const approvingStarted=Date.now();await core.getByRole('link',{name:'APPROVE',exact:true}).click();await core.locator('.objects-pricing-table').waitFor();await core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});report.additionSavedApproveMs=Date.now()-approvingStarted;
 assert.equal((readFileSync(journal,'utf8').match(/addition save/g)||[]).length,1);
 report.additions={catalogOnly:true,sequentialButtons:true,inlineUnits:true,cancel:true,noAutomaticLabor:true,additionalHours:6,isolatedDone:true,sameFieldDraftRetained:true,saveReopen:true,fastSavedApprove:true};
 await page.close();
}

async function coatingChecks(){
 for(const width of [1280,390]){
  for(const name of ['front-choice','full-cost-totals.json','full-cost-lines.json','labor-hours.json','object-approvals.json'])rmSync(statePath(name),{force:true});
  const {page,core,frame}=await boot({front_panels:true,labor_ready:true,coating:true},width);
  await core.getByRole('button',{name:'Last Estimate',exact:true}).click();
  await core.getByRole('button',{name:/^continue to project$/i}).click();
  await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
  await expandMaterials(core);
  await clickDisclosure(core.locator('[data-cost-band="labor"] > summary'));
  assert.equal(await core.locator('[data-cost-band="part-coating"]').evaluate(n=>n.tagName),'DIV');
  assert.equal(await core.locator('[data-cost-band="part-coating"]').isVisible(),false,'LDSP has no Part Coating stage');
  assert.equal(await core.locator('[data-cost-band="edge-banding"]').count(),0,'No edge operation means no Edge Banding row');
  const picker=await openFrontEditor(core);
  const hours=core.getByRole('textbox',{name:'Part Coating hours',exact:true});
  const save=core.locator('.object-detail-material-save');
  const root=core.locator('[data-cost-band="labor"]');
  const other=await core.locator('[data-field="labor_hours"]:not([data-line-id="part-coating"])').evaluateAll(nodes=>nodes.map(n=>[n.dataset.lineId,n.dataset.originalValue]));
  await chooseFront(core,'veneered_mdf');
  await core.getByRole('button',{name:'Save Changes',exact:true}).waitFor();
  await frame.waitForFunction(()=>!document.querySelector('.object-detail-material-save')?.disabled);
  assert.equal(await core.locator('[data-cost-band="part-coating"]').isVisible(),true,'Finishing becomes visible after the existing material preview receipt');
  assert.equal(await hours.innerText(),'5.1');
  await expandMaterials(core,['finishes']);
  await core.locator('.object-detail-materials-band').getByText('Wood lacquer',{exact:true}).waitFor();
  await core.locator('[data-material-group-key="finishes"]').evaluate(n=>n.materialGroupWitness='retained');
  await checkMaterialGroupTotals(frame);
  await core.locator('[data-cost-band="part-coating"] > .object-detail-cost-summary .object-detail-cost-title').click();
  assert.equal(await core.locator('[data-cost-band="part-coating"]').evaluate(n=>n.open),true);
  const coatingTable=core.locator('[data-reference-list="coating"]');
  assert.equal(await coatingTable.count(),0,'Coating operation recipes are hidden');
  const boardPrice=await core.locator('[data-material-group-key="fronts"] [data-field="unit_price"]').first().innerText();
  await chooseFront(core,'veneered_mdf_oil');
  await core.getByRole('button',{name:'Save Changes',exact:true}).waitFor();
  await frame.waitForFunction(()=>!document.querySelector('.object-detail-material-save')?.disabled);
  assert.equal(await hours.innerText(),'1.2');
  assert.equal(await core.locator('[data-material-group-key="fronts"] [data-field="unit_price"]').first().innerText(),boardPrice);
  await expandMaterials(core,['finishes']);
  await core.locator('.object-detail-materials-band').getByText('Wood oil',{exact:true}).waitFor();
  assert.equal(await coatingTable.count(),0,'Material changes do not restore operation recipes');
  assert.equal(await core.locator('[data-material-group-key="finishes"]').evaluate(n=>n.open&&n.materialGroupWitness==='retained'),true,'Receipt retains the category and its open state');
  await checkMaterialGroupTotals(frame);
  assert.equal(await core.getByText('Coating consumables',{exact:true}).count(),1);
  assert.equal(await core.getByText('Paint consumables',{exact:true}).count(),0);
  assert.deepEqual(await core.locator('[data-field="labor_hours"]:not([data-line-id="part-coating"])').evaluateAll(nodes=>nodes.map(n=>[n.dataset.lineId,n.dataset.originalValue])),other);
  await hours.fill('2.0');await hours.press('Tab');
  assert.equal(await core.locator('[data-cost-band="part-coating"] > .object-detail-cost-summary [data-labor-column="pay"]').innerText(),'₪100');
  assert.equal(await core.locator('[data-cost-band="part-coating"] > .object-detail-cost-summary [data-labor-column="total"]').innerText(),'₪125');
  const exactHours=Number(await root.getAttribute('data-labor-total-hours'));
  await save.click();await core.getByRole('button',{name:'Saved',exact:true}).waitFor();
  const persisted=JSON.parse(readFileSync(statePath('full-cost-lines.json'),'utf8')).find(row=>row.source==='object_costs_v3_1').raw_agent_json;
  assert.equal(Number(persisted.labor.hours),exactHours);
  assert.equal(Number(persisted.overhead.labor_hours),exactHours);
  assert.equal(Number(persisted.labor_work['part-coating'].total),125);
  await core.getByRole('link',{name:'Back to Project',exact:true}).click();
  await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
  await expandMaterials(core);
  await clickDisclosure(core.locator('[data-cost-band="labor"] > summary'));
  assert.equal(await (await openFrontEditor(core)).inputValue(),'veneered_mdf_oil');
  assert.equal(await hours.innerText(),'2.0');
  assert.equal(Number(await root.getAttribute('data-labor-total-hours')),exactHours);
  assert.equal(await core.locator('[data-testid="stException"]').count(),0);
  await page.screenshot({path:reportPath('coating-'+width+'.png'),fullPage:true});
  await core.locator('[data-cost-band="part-coating"] > .object-detail-cost-summary .object-detail-cost-title').click();
  assert.equal(await core.locator('[data-cost-band="part-coating"]').evaluate(n=>n.open),true);
  await chooseFront(core,'mdf');
  await frame.waitForFunction(()=>!document.querySelector('.object-detail-material-save')?.disabled);
  assert.equal(await coatingTable.locator('[data-row-key="enamel"]').count(),0);
  assert.equal(await coatingTable.locator('[data-row-key="oil"]').count(),0);
  await save.click();await core.getByRole('button',{name:'Saved',exact:true}).waitFor();
  await core.locator('[data-cost-band="part-coating"]').screenshot({path:reportPath('coating-expanded-'+width+'.png')});
  const routes=core.getByRole('radiogroup',{name:'Part Coating route',exact:true});
  await routes.getByRole('radio',{name:'Subcontractor',exact:true}).check();
  await routes.getByRole('button',{name:'Done',exact:true}).click();
  const fee=core.locator('[data-field="subcontractor_unit_price"][data-line-id="part-coating"]');
  await fee.waitFor();
  assert.equal(await hours.count(),0);
  assert.equal(await core.locator('[data-material-preview]').filter({hasText:'Coating consumables'}).count(),0);
  await fee.fill('346');await fee.press('Enter');
  await save.click();await core.getByRole('button',{name:'Saved',exact:true}).waitFor();
  const external=JSON.parse(readFileSync(statePath('full-cost-lines.json'),'utf8')).find(row=>row.source==='object_costs_v3_1').raw_agent_json;
  const area=Number(await fee.evaluate(n=>n.closest('[data-coating-area]').dataset.coatingArea));
  assert.equal(external.subcontracted_work['part-coating'].amount,Math.round(346*area*100)/100);
  assert.equal(await core.locator('[data-cost-band="part-coating"] > .object-detail-cost-summary .object-detail-cnc-count').innerText(),'Subcontractor');
  assert.equal(await core.locator('[data-cost-band="part-coating"] > .object-detail-cost-summary .object-detail-cnc-count').isVisible(),true);
  assert.equal(Number(external.labor_work['part-coating'].hours),0);
  await core.locator('[data-cost-band="part-coating"]').screenshot({path:reportPath('coating-subcontractor-'+width+'.png')});
  await routes.getByRole('radio',{name:'In-house',exact:true}).check();
  await routes.getByRole('button',{name:'Done',exact:true}).click();
  await hours.waitFor();
  assert.equal(await hours.innerText(),'2.0');
  await core.getByRole('link',{name:'APPROVE',exact:true}).click();
  await core.locator('.objects-pricing-table').waitFor();
  await core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
  assert.equal(await core.locator('[data-testid="stException"]').count(),0);
  await page.close();
 }
 report.coating={viewports:[1280,390],finishOnlyPricePreserved:true,manualRate:50,payrollOnce:true,savedReopen:true};
}

async function materialRowGeometry(){
 for(const width of [1280,390]){
  settings({material_row_geometry:true,coating:true});
  const page=await browser.newPage({viewport:{width,height:900}});
  await page.goto('http://127.0.0.1:8789/');
  const rows=page.locator('[data-section="materials"]');
  await rows.filter({hasText:'Coating consumables'}).waitFor();
  const heights=await rows.evaluateAll(nodes=>nodes.map(n=>n.getBoundingClientRect().height));
  assert.equal(heights.length,4);
  assert(heights.every(h=>Math.abs(h-heights[0])<0.5),JSON.stringify({width,heights}));
  await page.screenshot({path:reportPath('material-formula-rows-'+width+'.png')});
  await page.close();
 }
}

async function detailSaveChecks(){
 for(const width of [1758,390]){
  for(const name of ['front-choice','object-quantities.json','full-cost-totals.json','full-cost-lines.json','labor-hours.json','object-approvals.json'])rmSync(statePath(name),{force:true});
  const {page,core,frame}=await boot({front_panels:true,labor_ready:true},width,933);
  await core.getByRole('button',{name:'Last Estimate',exact:true}).click();
  if(width===1758){
   await core.locator('.st-key-file_review_actions').waitFor();
   await core.locator('.st-key-file_review_missing_card').waitFor();
   report.fileReviewZoom=[];
   for(const viewport of [{width:2635,height:1398},{width:3840,height:2100},{width:5120,height:2800}]){
    await page.setViewportSize(viewport);
    const geometry=await frame.evaluate(async()=>{
     await new Promise(requestAnimationFrame);
     const main=document.querySelector('[data-testid="stMain"]');main.scrollTop=main.scrollHeight;await new Promise(requestAnimationFrame);
     const actions=document.querySelector('.st-key-file_review_actions').getBoundingClientRect();
     const content=document.querySelector('.st-key-file_review_missing_card').getBoundingClientRect();
     const result={gap:actions.top-content.bottom,actionHeight:actions.height,viewport:innerHeight};
     main.scrollTop=0;await new Promise(requestAnimationFrame);return result;
    });
    assert(Math.abs(geometry.gap-28)<2,'File Review must retain its normal28px gap before actions at every scale: '+JSON.stringify({viewport,...geometry}));
    report.fileReviewZoom.push({viewport,...geometry});
    if(viewport.height===1398)await page.screenshot({path:reportPath('file-review-50-percent.png'),fullPage:true});
   }
   await page.setViewportSize({width,height:933});
  }
  report['fileReviewFooter'+width]=await checkClosingGap(frame,'.st-key-file_review_actions');
  await core.getByRole('button',{name:/^continue to project$/i}).click();
  report['objectsFooter'+width]=await checkClosingGap(frame,'.st-key-objects_actions');
  // The Objects suite covers the real quantity RPC. This case begins with its
  // persisted quantity, then exercises the production detail editor end to end.
  writeFileSync(statePath('object-quantities.json'),JSON.stringify({'estimate-ui-saved:object-001':3}));
  await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
  await core.locator('[data-overhead-ready="true"]').waitFor();
  const net=core.locator('.object-detail-final [data-final="excl_vat"]');
  assert.equal(await net.innerText(),'₪1\u202f018');
  await page.waitForURL('**/o/**');
  const originalUrl=page.url();
  const bandSelectors=['.object-detail-materials-band','[data-cost-band="labor"]','.object-detail-overhead-band'];
  const collapseCases=[];
  for(let mask=0;mask<8;mask++) {
   for(let index=0;index<3;index++) {
    const band=core.locator(bandSelectors[index]);
    if(await band.evaluate(n=>n.open)!==Boolean(mask&(1<<index))) await clickDisclosure(band.locator(':scope > summary'));
   }
   const state=await frame.evaluate(()=>({
    summaryGap:document.querySelector('.object-detail-page-end').getBoundingClientRect().top-document.querySelector('.object-detail-overhead-band').getBoundingClientRect().bottom,
    final:document.querySelector('[data-final="excl_vat"]').textContent,
   }));
   if(mask===0)assert.ok(state.summaryGap>=0&&state.summaryGap<=40,JSON.stringify({width,mask,...state}));
   assert.equal(state.final,'₪1\u202f018');collapseCases.push({mask,...state});
  }
  for(const selector of bandSelectors) {
   const band=core.locator(selector);if(await band.evaluate(n=>n.open))await clickDisclosure(band.locator(':scope > summary'));
  }
  report['collapseStates'+width]=collapseCases;
  await expandMaterials(core);
  const picker=await openFrontEditor(core);
  await chooseFront(core,'mdf');
  const save=core.locator('.object-detail-material-save');
  await frame.waitForFunction(()=>!document.querySelector('.object-detail-material-save')?.disabled);
  const preview=await net.innerText();
  async function startSaveAndCheckLock(){
   const state=await save.evaluate(button=>{
    button.click();
    const footer=document.querySelector('.object-detail-footer-actions');
    const links=[...footer.querySelectorAll('a')];
    for(const link of links)link.click(); // Exercise the delegated guard, not only CSS hit testing.
    return {busy:footer.getAttribute('aria-busy'),links:links.map(n=>({
     text:n.textContent,disabled:n.getAttribute('aria-disabled'),tab:n.getAttribute('tabindex'),
     background:getComputedStyle(n).backgroundColor,color:getComputedStyle(n).color}))};
   });
   assert.equal(state.busy,'true');assert.equal(state.links.length,2);
   assert.ok(state.links.every(n=>n.disabled==='true'&&n.tab==='-1'&&n.background==='rgb(247, 247, 247)'&&n.color==='rgb(159, 155, 156)'),JSON.stringify(state));
   await core.getByRole('button',{name:'Saving…',exact:true}).waitFor();
   const spinner=await save.evaluate(n=>({busy:n.hasAttribute('data-saving'),aria:n.getAttribute('aria-busy'),
    content:getComputedStyle(n,'::before').content,color:getComputedStyle(n,'::before').borderTopColor,
    animation:getComputedStyle(n,'::before').animationName}));
   assert.equal(spinner.busy,true);assert.equal(spinner.aria,'true');assert.equal(spinner.content,'""');
   assert.equal(spinner.color,'rgb(33, 150, 243)');assert.equal(spinner.animation,'object-detail-saving-spin');
   const approve=core.locator('[data-object-detail-approve]');
   await approve.focus();await approve.press('Enter');
   await page.screenshot({path:reportPath('save-navigation-locked-'+width+'.png')});
   assert.equal(page.url(),originalUrl);
  }
  settings({front_panels:true,labor_ready:true,front_delay:0.7,front_save_failure:true});
  await startSaveAndCheckLock();await core.getByRole('button',{name:'Retry Save',exact:true}).waitFor();
  assert.equal(await core.locator('[data-object-detail-approve]').getAttribute('aria-disabled'),null);
  assert.equal(await core.locator('[data-streamlit-bridge-key="object_detail_back_bridge"]').getAttribute('aria-disabled'),null);
  assert.equal(page.url(),originalUrl);assert.equal(await (await openFrontEditor(core)).inputValue(),'mdf');
  assert.equal(await net.innerText(),preview);
  assert.equal(await save.getAttribute('data-save-error'),'');
  assert.equal(await save.getAttribute('data-saving'),null,'Failure stops the in-button spinner');
  assert.equal(await save.evaluate(n=>n.classList.contains('object-detail-material-save--saved')),false);
  assert.ok(await core.locator('.object-detail-material-edit-status').evaluate(n=>n.getBoundingClientRect().height<=1 && getComputedStyle(n).clipPath==='inset(50%)'));
  assert.equal(existsSync(statePath('front-choice')),false);
  settings({front_panels:true,labor_ready:true,front_delay:0.7});
  const started=Date.now();await startSaveAndCheckLock();await core.getByRole('button',{name:'Saved',exact:true}).waitFor();
  assert.equal(await core.locator('[data-object-detail-approve]').getAttribute('aria-disabled'),null);
  assert.equal(existsSync(statePath('object-approvals.json')),false,'Approve during explicit Save must not queue approval');
  assert.equal(page.url(),originalUrl);assert.equal(await core.locator('.object-detail-title--name').count(),1);
  assert.equal(await net.innerText(),preview,JSON.stringify(await frame.evaluate(()=>({inputs:[...document.querySelectorAll('[data-field="labor_hours"]')].map(n=>({key:n.dataset.lineId,original:n.dataset.originalValue,text:n.textContent})),pending:window.__costerlyObjectDetailDraft.pendingEdits(),root:document.querySelector('[data-cost-band="labor"]').dataset,overhead:document.querySelector('[data-overhead-summary]').dataset}))));assert.equal(readFileSync(statePath('front-choice'),'utf8'),'mdf');
  assert.equal(Number(await core.locator('[data-cost-band="labor"]').getAttribute('data-labor-cost-quantity')),1);
  assert.equal(await save.evaluate(n=>n.classList.contains('object-detail-material-save--saved')),true);
  const materialBand=core.locator('.object-detail-materials-band');
  if(await materialBand.evaluate(n=>n.open))await clickDisclosure(materialBand.locator(':scope > summary'));
  await save.scrollIntoViewIfNeeded();
  const gap=await frame.evaluate(()=>{
   const end=document.querySelector('.object-detail-page-end').getBoundingClientRect();
   return innerHeight-46-end.bottom;
  });
  const collapsed=await frame.evaluate(()=>{
   const overhead=document.querySelector('.object-detail-overhead-band').getBoundingClientRect();
   const end=document.querySelector('.object-detail-page-end').getBoundingClientRect();
   return {summaryGap:end.top-overhead.bottom,closed:[...document.querySelectorAll('.object-detail-materials-band,[data-cost-band="labor"],.object-detail-overhead-band')].every(n=>!n.open)};
  });
  assert.equal(collapsed.closed,true);assert.ok(collapsed.summaryGap>=0&&collapsed.summaryGap<=40,JSON.stringify({width,...collapsed}));
  assert.ok(gap>=24,JSON.stringify({width,gap})); // Fixed Privacy remains clear; collapsed summary is no longer bottom-pinned.
  await page.screenshot({path:reportPath('detail-save-'+width+'.png'),fullPage:true});
  report['detailSave'+width]={seconds:(Date.now()-started)/1000,footerGap:gap,quantity:3,net:preview};
  await expandMaterials(core);
  await save.scrollIntoViewIfNeeded();
  // New business rows can make this card scroll. Check the same closing edge
  // at the actual page bottom, using the shared existing geometry probe.
  const expandedFooter=await checkClosingGap(frame,'.object-detail-page-end');
  assert.ok(expandedFooter.scrollable?Math.abs(expandedFooter.gap-26)<2:expandedFooter.gap>=24,JSON.stringify({width,...expandedFooter}));
  await chooseFront(core,'plywood');
  await frame.waitForFunction(()=>!document.querySelector('.object-detail-material-save')?.disabled);
  assert.equal(await save.evaluate(n=>n.classList.contains('object-detail-material-save--saved')),false);
  await core.getByRole('link',{name:'Back to Project',exact:true}).click();
  await core.getByRole('button',{name:'Stay',exact:true}).click();
  assert.equal(await (await openFrontEditor(core)).inputValue(),'plywood');
  await core.getByRole('link',{name:'Back to Project',exact:true}).click();
  await core.getByRole('button',{name:'Leave Without Saving',exact:true}).click();
  await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
  await expandMaterials(core);
  assert.equal(await (await openFrontEditor(core)).inputValue(),'mdf');
  settings({front_panels:true,front_delay:0.15,approval_delay:0.6});
  const approvedObjectName=(await core.locator('.object-detail-object-name').textContent()).trim();
  const pending=await core.getByRole('link',{name:'APPROVE',exact:true}).evaluate(n=>{
   n.click();return {button:n.textContent,status:document.querySelector('#costerly-workflow-transition [role="status"]')?.textContent};
  });
  assert.equal(pending.button,'APPROVING');assert.equal(pending.status,'Approving: '+approvedObjectName.replace(/\b[a-z]/g,letter=>letter.toUpperCase()));
  await core.locator('.objects-pricing-table').waitFor();
  await core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
  assert.equal(await core.getByRole('link',{name:'Done',exact:true}).count(),1,'Acknowledged approval has a ready Done snapshot immediately on return');
  assert.equal(JSON.parse(readFileSync(statePath('object-approvals.json')))['object-001'],true);
  await core.getByRole('link',{name:'Done',exact:true}).click();
  const approved=core.getByRole('link',{name:'APPROVED',exact:true});
  await approved.waitFor();
  assert.deepEqual(await approved.evaluate(n=>({bg:getComputedStyle(n).backgroundColor,color:getComputedStyle(n).color,border:getComputedStyle(n).borderColor})),
   {bg:'rgb(228, 243, 236)',color:'rgb(31, 138, 91)',border:'rgb(31, 138, 91)'});
  assert.equal(await core.locator('.object-detail-material-save').evaluate(n=>n.classList.contains('object-detail-material-save--saved')),false,'Accepted approval keeps success emphasis only on APPROVED');
  const approvalCount=(readFileSync(journal,'utf8').match(/approve object/g)||[]).length;
  await approved.evaluate(n=>n.click());
  assert.equal(await core.locator('.object-detail-title--name').count(),1);
  assert.equal((readFileSync(journal,'utf8').match(/approve object/g)||[]).length,approvalCount,'Unchanged APPROVED does not submit another write');
  await expandMaterials(core);
  await chooseFront(core,'plywood');
  await core.getByRole('button',{name:'Save Changes',exact:true}).waitFor();
  await core.getByRole('link',{name:'APPROVE',exact:true}).waitFor();
  await save.click();await core.getByRole('button',{name:'Saved',exact:true}).waitFor();
  assert.equal(await core.getByRole('link',{name:'APPROVED',exact:true}).count(),0);
  await core.getByRole('link',{name:'Back to Project',exact:true}).click();
  await core.getByRole('link',{name:'Review',exact:true}).waitFor();
  report['approvalReopen'+width]={greenApproved:true,noDuplicateWrite:true,changedSaveReturnsReview:true};
  await core.getByRole('link',{name:'Review',exact:true}).click();
  await core.getByRole('link',{name:'APPROVE',exact:true}).click();
  await core.getByRole('link',{name:'Done',exact:true}).click();
  await approved.waitFor();
  // The common navigation bridge must also honor disabled links before the
  // Object-specific edit guard has installed. No later editing needs that guard.
  const acceptedCount=(readFileSync(journal,'utf8').match(/approve object/g)||[]).length;
  await frame.evaluate(()=>window.__costerlyObjectDetailInputGuardCleanup?.());
  await approved.evaluate(n=>n.click());
  assert.equal(await core.locator('.object-detail-title--name').count(),1);
  assert.equal((readFileSync(journal,'utf8').match(/approve object/g)||[]).length,acceptedCount);
  await page.close();
 }
 for(const name of ['front-choice','object-quantities.json','full-cost-totals.json','full-cost-lines.json','labor-hours.json','object-approvals.json'])rmSync(statePath(name),{force:true});
}
async function specialAssemblyChecks(){
 for(const width of [1280,390]){
  for(const name of ['labor-hours.json','full-cost-totals.json','full-cost-lines.json'])rmSync(statePath(name),{force:true});
  const {page,core,frame}=await boot({labor_ready:true,special_assembly:true},width);
  await core.getByRole('button',{name:'Last Estimate',exact:true}).click();
  await core.getByRole('button',{name:/continue to project/i}).click();await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
  await clickDisclosure(core.locator('[data-cost-band="labor"] > summary'));
  await clickDisclosure(core.locator('[data-cost-band="assembly-stage"] > summary'));
  const additional=core.getByRole('textbox',{name:'Additional Assembly hours',exact:true});
  const hardware=core.getByRole('textbox',{name:'Hardware Fitting hours',exact:true});
  await additional.waitFor();assert.equal(await additional.innerText(),'14.0');assert.equal(await hardware.innerText(),'0.6');
  assert.equal(await core.locator('[data-cost-band="additional-assembly"]').evaluate(n=>n.tagName),'DIV');
  assert.equal(await core.locator('[data-cost-band="additional-assembly"] .object-detail-work-body').count(),0);
  const base=await core.locator('[data-cost-band="labor"]').getAttribute('data-labor-total-hours');
  await hardware.fill('1.0');await hardware.press('Tab');
  const changed=Number(await core.locator('[data-cost-band="labor"]').getAttribute('data-labor-total-hours'));
  assert(Math.abs(changed-Number(base)-(1-.625))<.00001,'Hardware changes only its own share');
  await core.getByRole('button',{name:'Save Changes',exact:true}).click();await core.getByRole('button',{name:'Saved',exact:true}).waitFor();
  await core.getByRole('link',{name:'Back to Project',exact:true}).click();await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
  await clickDisclosure(core.locator('[data-cost-band="labor"] > summary'));await clickDisclosure(core.locator('[data-cost-band="assembly-stage"] > summary'));
  assert.equal(await hardware.innerText(),'1.0');assert.equal(await additional.innerText(),'14.0');
  assert.equal(await core.locator('[data-cost-band="hardware-fitting"]').evaluate(n=>n.tagName),'DIV');
  await checkAllDetailRows(core,width,true);
  await page.screenshot({path:reportPath('special-assembly-'+width+'.png'),fullPage:true});
  assert.equal(await core.locator('[data-testid="stException"]').count(),0);
  await page.close();
 }
 report.specialAssembly={viewports:[1280,390],automaticHours:14,hardwareSeparate:true,savedReopen:true};
}
async function unitPriceChecks(){
 for(const name of ['unit-prices-plan.json','full-cost-totals.json','full-cost-lines.json','labor-hours.json'])rmSync(statePath(name),{force:true});
 const {page,core,frame}=await boot({shared_sheet_costs:true,unit_prices:true,labor_ready:true,labor_hourly_rate:125,overlay_header:true});
 await core.getByRole('button',{name:'Last Estimate',exact:true}).click();
 await core.getByRole('button',{name:/continue to project/i}).click();await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
 await expandMaterials(core,['fronts','panels']);
 const prices=core.locator('[data-field="unit_price"][contenteditable="true"]');
 assert.ok(await prices.count()>=2);
 const first=prices.first(),lineId=await first.getAttribute('data-line-id');
 const peers=core.locator(`[data-field="unit_price"][data-line-id="${lineId}"]`);
 assert.ok(await peers.count()>=2);
 const base=await first.innerText();await checkNumericCancellation(first);assert.equal(await first.innerText(),base);
 await first.fill('175.5');await first.press('Tab');assert.equal(await first.innerText(),base,'Fractional money insertion is rejected without changing the value');
 const count=await first.locator('xpath=ancestor::*[@data-material-preview]').locator('[data-field="purchase_quantity"]').innerText();
 await first.fill('175');await first.press('Tab');
 assert((await peers.allTextContents()).every(text=>text==='₪175'));
 assert.equal(await first.locator('xpath=..').getAttribute('data-unit-price-edited'),'');
 assert.equal(await first.locator('xpath=ancestor::*[@data-material-preview]').locator('[data-field="purchase_quantity"]').innerText(),count);
 await core.getByRole('button',{name:'Save Changes',exact:true}).click();await core.getByRole('button',{name:'Saved',exact:true}).waitFor();
 const saved=JSON.parse(readFileSync(statePath('unit-prices-plan.json'),'utf8'));
 assert(saved.material_unit_price_overrides);assert(saved.lines.some(line=>line.price_per_purchase_unit===175));
 await core.getByRole('link',{name:'Back to Project',exact:true}).click();await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
 await expandMaterials(core,['fronts','panels']);
 assert((await peers.allTextContents()).every(text=>text==='₪175'));
 assert.equal(await peers.first().locator('xpath=..').getAttribute('data-unit-price-edited'),'');
 assert.equal(await core.locator('[data-cost-band="labor"]').getAttribute('data-labor-hourly-rate'),'125');
 await clickDisclosure(core.locator('[data-cost-band="labor"] > summary'));
 for(const width of [1280,390]){
  await page.setViewportSize({width,height:1000});
  const geometry=await core.locator('[data-cost-band="labor"] > summary').evaluate(node=>{
   const actions=node.querySelector('.object-detail-overlay-actions'),title=node.querySelector('.object-detail-cost-title');
   const a=actions.getBoundingClientRect(),t=title.getBoundingClientRect();
   const padding=[...document.querySelectorAll('.object-detail-cost-band > .object-detail-band-summary .object-detail-cost-title')].map(n=>getComputedStyle(n).paddingLeft);
   return {right:a.right,titleRight:t.right,padding,visible:a.height>0};
  });
  assert(geometry.visible&&geometry.right<=geometry.titleRight+1,JSON.stringify({width,...geometry}));
  assert(geometry.padding.every(value=>value===geometry.padding[0]),JSON.stringify(geometry));
  await checkInputAxes(core);
 }
 await page.setViewportSize({width:1280,height:1000});
 await page.screenshot({path:reportPath('unit-price-saved.png'),fullPage:true});await page.close();
 report.unitPrices={sharedScopes:true,purple:true,savedReopen:true,hourlyRate:125};
}
async function solidWoodChecks(){
 for(const width of [1280,390]){
  for(const name of ['full-cost-totals.json','full-cost-lines.json','labor-hours.json','object-approvals.json','object-quantities.json'])rmSync(statePath(name),{force:true});
  const {page,core,frame}=await boot({labor_ready:true,coating:true,solid_wood:true},width);
  await core.getByRole('button',{name:'Last Estimate',exact:true}).click();
  await core.getByRole('button',{name:/^continue to project$/i}).click();
  await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
  await expandMaterials(core);
  await clickDisclosure(core.locator('[data-cost-band="labor"] > summary'));
  await core.locator('[data-cost-band="part-production"] > summary .object-detail-cost-title').click();
  const solid=core.locator('[data-cost-band="solid-wood"]');
  const hours=core.getByRole('textbox',{name:'Solid Wood hours',exact:true});
  assert.equal(await hours.innerText(),'4.3');
  assert.equal(await solid.evaluate(n=>n.tagName),'DIV');
  assert.equal(await solid.locator('.object-detail-work-body').count(),0);
  const quantity=core.locator('[data-object-quantity-input]');
  await quantity.fill('2');await quantity.press('Tab');
  assert.equal(await hours.innerText(),'8.0','Quantity preview keeps batch setups once');
  await quantity.fill('1');await quantity.press('Tab');
  assert.equal(await hours.innerText(),'4.3');
  await hours.fill('5.0');await hours.press('Tab');
  assert.equal(await solid.locator(':scope > .object-detail-cost-summary [data-labor-column="total"]').innerText(),'₪313');
  await core.getByRole('button',{name:'Save Changes',exact:true}).click();
  await core.getByRole('button',{name:'Saved',exact:true}).waitFor();
  const saved=JSON.parse(readFileSync(statePath('full-cost-lines.json'),'utf8')).find(row=>row.source==='object_costs_v3_1').raw_agent_json;
  assert.equal(Number(saved.labor_work['solid-wood'].hours),5);
  assert.equal(Number(saved.labor_blocks.part_production.hours),Number(saved.labor_work['part-production'].hours));
  assert.equal(saved.solid_wood.parts.length,1);
  await core.getByRole('link',{name:'Back to Project',exact:true}).click();
  await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
  await expandMaterials(core);await clickDisclosure(core.locator('[data-cost-band="labor"] > summary'));
  await core.locator('[data-cost-band="part-production"] > summary .object-detail-cost-title').click();
  assert.equal(await hours.innerText(),'5.0','Acknowledged manual value survives reopen');
  assert.equal(await core.locator('[data-testid="stException"]').count(),0);
  await page.screenshot({path:reportPath('solid-wood-'+width+'.png'),fullPage:true});
  await page.close();
 }
 report.solidWood={viewports:[1280,390],batchPreview:true,manualSaveReopen:true};
}
async function panelSawRouteChecks(){
 for(const width of [1280,390]){
  for(const file of ['sheet-route-plan.json','route-policy-lines.json','labor-hours.json','full-cost-lines.json','full-cost-totals.json'])rmSync(statePath(file),{force:true});
  const {page,core}=await boot({labor_ready:true,sheet_route:true,panel_saw:true,route_delay:.3,labor_hourly_rate:125.0},width);
  await core.getByRole('button',{name:'Last Estimate',exact:true}).click();
  await core.getByRole('button',{name:/^continue to project$/i}).click();
  await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
  for(const key of ['labor','part-production','sheet-processing'])await clickDisclosure(core.locator(`[data-cost-band="${key}"] > summary`));
  const saw=core.locator('[data-cost-band="panel-saw"]');await saw.waitFor();
  const axes=await core.locator('[data-cost-band="part-production"]').evaluate(root=>{
   const start=n=>n.getBoundingClientRect().x+parseFloat(getComputedStyle(n).paddingLeft);
   return ['[data-cost-band="sheet-processing"] > summary .object-detail-cost-title',
    '[data-cost-band="panel-saw"] .object-detail-cost-title','.object-detail-cnc-elements .object-detail-elements > summary'].map(s=>start(root.querySelector(s)));
  });
  assert.ok(axes.every(x=>Math.abs(x-axes[0])<1),JSON.stringify(axes));
  const routes=core.getByRole('radiogroup',{name:'Sheet Processing route'});
  const routeAxis=await routes.evaluate(n=>n.querySelector('label').getBoundingClientRect().left);
  const sawAxis=await saw.locator('.object-detail-cost-title').evaluate(n=>{
   const r=document.createRange();r.selectNodeContents([...n.childNodes].find(c=>c.nodeType===Node.TEXT_NODE&&c.textContent.trim()));return r.getBoundingClientRect().left;
  });
  assert.ok(Math.abs(routeAxis-sawAxis)<1,JSON.stringify({width,routeAxis,sawAxis}));
  // The existing client guard owns radio selection, after the HTML is mounted.
  // Wait for its authoritative initialization, then assert the checked value.
  await core.locator('[data-work-route="sheet-processing"][data-route-initialized="in_house"]').waitFor();
  assert.equal(await routes.getByRole('radio',{name:'In-house',exact:true}).isChecked(),true);
  const sawHours=await saw.getByRole('textbox').innerText();
  for(const selected of ['Subcontractor','In-house']){
   await routes.getByRole('radio',{name:selected,exact:true}).check();
   await routes.getByRole('button',{name:'Done',exact:true}).click();
   await core.locator('.object-detail-material-changing').waitFor();
   await core.locator('.object-detail-material-changing').waitFor({state:'hidden'});
   assert.equal(await saw.count(),selected==='In-house'?1:0);
   assert.equal(await routes.getByRole('radio',{name:selected,exact:true}).isChecked(),true);
   const stored=JSON.parse(readFileSync(statePath('full-cost-lines.json'))).find(l=>l.source==='object_costs_v3_1').raw_agent_json;
   const hours=Number(await core.locator('[data-cost-band="labor"]').getAttribute('data-labor-total-hours'));
   assert.ok(Math.abs(hours-Number(stored.labor.hours))<.00001,JSON.stringify({selected,hours,saved:stored.labor.hours}));
   if(selected==='In-house')assert.equal(await saw.getByRole('textbox').innerText(),sawHours);
  }
  await page.close();
 }
 for(const file of ['sheet-route-plan.json','route-policy-lines.json','labor-hours.json','full-cost-lines.json','full-cost-totals.json'])rmSync(statePath(file),{force:true});
 report.panelSawRoute={siblingAxes:true,noStaleHours:true,restoredInHouse:true};
}

async function inputInitializationChecks(){
 for(const width of [1280,390]){
  for(const file of ['front-choice','full-cost-totals.json','full-cost-lines.json','labor-hours.json','object-approvals.json'])rmSync(statePath(file),{force:true});
  writeFileSync(statePath('front-choice'),'veneered_mdf');
  const {page,core}=await boot({labor_ready:true,coating:true,front_panels:true},width);
  await core.getByRole('button',{name:'Last Estimate',exact:true}).click();
  await core.getByRole('button',{name:/^continue to project$/i}).click();
  await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
  await clickDisclosure(core.locator('[data-cost-band="labor"] > summary'));
  const hours=core.getByRole('textbox',{name:'Part Coating hours',exact:true});
  await hours.fill('0');await hours.press('Tab');
  await core.getByRole('button',{name:'Save Changes',exact:true}).click();
  await core.getByRole('button',{name:'Saved',exact:true}).waitFor();
  await core.getByRole('link',{name:'Back to Project',exact:true}).click();
  await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
  await clickDisclosure(core.locator('[data-cost-band="labor"] > summary'));
  assert.equal(await hours.innerText(),'0.0');
  await expandMaterials(core);
  for(const input of [hours,core.locator('[data-field="unit_price"]').first()]){
   const shape=()=>input.evaluate(n=>{
    const wrap=n.closest('.object-detail-material-input'),s=getComputedStyle(wrap),r=wrap.getBoundingClientRect();
    return {width:r.width,height:r.height,border:s.border,borderRadius:s.borderRadius,shadow:s.boxShadow,background:s.backgroundColor};
   });
   await input.fill('0');await input.press('Tab');await input.focus();
   assert.equal(await input.innerText(),'');
   const empty=await shape();
   if(await input.getAttribute('data-field')==='labor_hours')
    assert.equal(await input.evaluate(n=>getComputedStyle(n,'::before').content),'none','Empty focus hides the dash beneath the caret');
   for(const value of ['0','88','0']){
    await input.fill(value);await input.press('Tab');
    assert.equal(Number((await input.innerText()).replace(/[^0-9.]/g,'')),Number(value));
    await checkInputAxes(core);
    await input.focus();
    if(await input.getAttribute('data-field')==='unit_price')assert.ok(!(await input.innerText()).includes('₪'),'Money focus shows only the editable number');
    if(value==='0')assert.equal(await input.innerText(),'');
    assert.deepEqual(await shape(),empty,'Focus outline and box match for empty/0/88');
    if(value==='0'){
     const line=await input.evaluate(n=>{
      const s=getComputedStyle(n),number=k=>parseFloat(s[k])||0;
      return {height:n.getBoundingClientRect().height-number('paddingTop')-number('paddingBottom')-number('borderTopWidth')-number('borderBottomWidth'),line:number('lineHeight')};
     });
     assert.ok(Math.abs(line.height-line.line)<2,JSON.stringify(line));
    }
   }
   const key=await input.getAttribute('data-field');
   await input.screenshot({path:reportPath(`empty-zero-${key}-${width}.png`),caret:'initial'});
  }
  await page.close();
 }
 for(const file of ['front-choice','full-cost-totals.json','full-cost-lines.json','labor-hours.json','object-approvals.json'])rmSync(statePath(file),{force:true});
 report.inputInitialization={widths:[1280,390],fields:['labor_hours','unit_price'],sequence:[0,88,0],sameOutline:true};
}

try{
await inputInitializationChecks();
await panelSawRouteChecks();
await unitPriceChecks();
await additionsChecks();
await solidWoodChecks();
await specialAssemblyChecks();
await detailSaveChecks();
await frontPanelChecks();
await coatingChecks();
await materialRowGeometry();
 const progressStages={geometry_ready:8,understanding_ready:40,locators_ready:50,inventory_ready:65,
  parts_ready:67,material_context_ready:74,material_plan_ready:82,materials_ready:88,
  parts_check_ready:90,allocations_published:98,plan_published:99};
 for(const name of ['fresh-active','fresh-done','fresh-shell-ready','fresh-allocated',...Object.keys(progressStages).map(stage=>'fresh-stage-'+stage),'labor-hours.json','full-cost-totals.json','full-cost-lines.json','object-quantities.json','auth-expired'])rmSync(statePath(name),{force:true});
 const fresh=await boot({fresh_calculation:true,fresh_progress:true,objects_v2:true,objects_refresh_delay:1.2});
 await fresh.core.locator('.objects-pricing-table').waitFor();
 await fresh.core.locator('.objects-progress-percent').waitFor();
 assert.deepEqual(await fresh.core.locator('.objects-progress-percent').first().evaluate(n=>({
  color:getComputedStyle(n).color,weight:getComputedStyle(n).fontWeight})),
  {color:'rgb(128, 73, 198)',weight:'700'});
 await fresh.frame.evaluate(()=>{
  window.calculationFrames=[];window.calculationSample=true;
  const sample=()=>{
   if(!window.calculationSample)return;
   const opacity=selector=>{let node=document.querySelector(selector),value=1;if(!node)return null;for(;node;node=node.parentElement)value*=Number(getComputedStyle(node).opacity);return value;};
   const percent=document.querySelector('.objects-progress-percent');
   calculationFrames.push({percent:percent?Number(percent.textContent.replace('%','')):null,
    tables:document.querySelectorAll('.objects-pricing-table').length,
    headerOpacity:opacity('.st-key-costerly_screen_header'),
    metricsOpacity:opacity('.objects-cycle-metrics'),
    stagesOpacity:opacity('.objects-workflow-stages'),
    footerOpacity:opacity('.st-key-objects_actions button'),
    error:document.body.innerText.includes('Estimate is not available to this company.')});
   requestAnimationFrame(sample);
  };sample();
 });
 await fresh.core.getByRole('button',{name:'Fixture rerender',exact:true}).click();
 report.progressStages=[];
 for(const [stage,percent] of Object.entries(progressStages)){
  await fresh.frame.waitForFunction(percent=>Number(document.querySelector('.objects-progress-percent')?.dataset.start)===percent,percent,{timeout:16000});
  assert.equal(await fresh.core.getByRole('link',{name:/^(Done|Review)$/i}).count(),0,'No actionable result before final plan readiness');
  assert.ok(!existsSync(statePath('fresh-done')));
  report.progressStages.push({stage,percent});
  if(stage==='material_plan_ready'){
   const quantity=fresh.core.locator('[data-object-quantity-input]').first();
   await quantity.fill('2');await quantity.press('Tab');
   for(let i=0;i<50&&!existsSync(statePath('object-quantities.json'));i++)await new Promise(resolve=>setTimeout(resolve,100));
   assert.ok(existsSync(statePath('object-quantities.json')),'Pending calculation quantity was durably accepted');
   const start=Number((await fresh.core.locator('.objects-progress-percent').innerText()).replace('%',''));
   await fresh.frame.waitForFunction(start=>Number(document.querySelector('.objects-progress-percent')?.textContent.replace('%',''))>=start+3,start,{timeout:12000});
   report.heldMaterialProgress={start,end:Number((await fresh.core.locator('.objects-progress-percent').innerText()).replace('%','')),unrelatedReadsRejected:true};
   assert.equal(await quantity.innerText(),'2','Accepted quantity survives progress-only fragment renders');
  }
  writeFileSync(statePath('fresh-stage-'+stage),'release');
 }
 await fresh.frame.waitForFunction(()=>document.querySelector('.objects-pricing-table')?.innerText.includes('₪1\u202f000'),null,{timeout:16000});
 await fresh.core.getByRole('button',{name:'Fixture rerender',exact:true}).click();
 await fresh.core.getByRole('link',{name:/^(Done|Review)$/i}).waitFor();
 assert.equal(await fresh.core.locator('[data-object-quantity-input]').first().innerText(),'2');
 report.fresh=await fresh.frame.evaluate(()=>{window.calculationSample=false;return calculationFrames;});
 assert.ok(report.fresh.every(row=>row.tables<=1&&!row.error));
 const displayed=report.fresh.map(row=>row.percent).filter(value=>value!==null);
 assert.ok(displayed.length>0&&displayed.every(value=>value<100));
 assert.ok(displayed.every((value,index)=>index===0||value>=displayed[index-1]),'Progress must never decrease across fragment rerenders');
 assert.ok(report.fresh.every(row=>['headerOpacity','metricsOpacity','stagesOpacity','footerOpacity'].every(key=>row[key]===null||row[key]===1)),JSON.stringify(report.fresh.filter(row=>Object.keys(row).some(key=>key.endsWith('Opacity')&&row[key]!==null&&row[key]<1)).slice(0,4)));
 assert.equal((readFileSync(journal,'utf8').match(/fresh worker started/g)||[]).length,1);
 assert.ok(!readFileSync(journal,'utf8').includes('ERROR ownership read before shell'));
 assert.ok(!readFileSync(journal,'utf8').includes('ERROR active progress waited for object reads'));
 assert.equal(await fresh.core.locator('[data-testid="stException"]').count(),0);
 await fresh.page.waitForFunction(()=>calculationTabValues.includes('complete'),null,{timeout:8000});
 assert.ok(new Set((await fresh.page.evaluate(()=>calculationTabValues)).filter(v=>/^\d+$/.test(v))).size>1,
  'The wrapper receives changing percentages from the calculation fragment');
 await fresh.page.close();
 rmSync(statePath('object-quantities.json'),{force:true});
 // Complete the same worker while File Review is mounted. Returning must
 // discard its prepared progress snapshot and reveal the persisted result.
 for(const name of ['fresh-active','fresh-done','fresh-shell-ready','fresh-release','fresh-allocated'])rmSync(statePath(name),{force:true});
 const starts=(readFileSync(journal,'utf8').match(/fresh worker started/g)||[]).length;
 const away=await boot({fresh_calculation:true,fresh_finish_away:true});
 await away.core.locator('.objects-pricing-table').waitFor();
 await away.core.getByRole('button',{name:'Profile',exact:true}).click();
 await away.core.getByRole('button',{name:'Last Estimate',exact:true}).click();
 await away.core.getByRole('button',{name:/^continue to project$/i}).waitFor();
 await away.core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 const projectName=away.core.getByRole('textbox',{name:'Project name',exact:true});
 await projectName.focus();
 const savedName=await projectName.inputValue();
 await projectName.fill('x'.repeat(240));
 assert.equal((await projectName.inputValue()).length,240);
 await projectName.fill('x'.repeat(241));
 assert.equal((await projectName.inputValue()).length,240,'Streamlit max_chars rejects over-limit edits');
 await projectName.fill(savedName);await projectName.press('Tab');
 assert.equal(await away.core.locator('[data-testid="InputInstructions"]:visible,[data-testid="stInputInstructions"]:visible').count(),0);
 writeFileSync(statePath('fresh-release'),'release');
 for(let i=0;i<100&&!existsSync(statePath('fresh-done'));i++)await new Promise(r=>setTimeout(r,100));
 assert.ok(existsSync(statePath('fresh-done')),'Worker completed while File Review remained mounted');
 await away.core.getByRole('button',{name:/^continue to project$/i}).click();
 await away.core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 assert.match(await away.core.locator('.objects-pricing-table').innerText(),/₪1\u202f000/);
 await away.core.getByRole('link',{name:/^(Done|Review)$/i}).waitFor();
 assert.equal((readFileSync(journal,'utf8').match(/fresh worker started/g)||[]).length,starts+1);
 assert.equal(await away.core.locator('[data-testid="stException"]').count(),0);
 report.completedAway={profileThenFileReview:true,readyOnReturn:true,oneWorker:true,metadataCounterHidden:true,maxLengthPreserved:240};
 await away.page.close();
 for(const width of [1280,390]){
  for(const file of ['sheet-route-plan.json','route-policy-lines.json','labor-hours.json','full-cost-lines.json','full-cost-totals.json'])rmSync(statePath(file),{force:true});
  const {page,core}=await boot({labor_ready:true,sheet_route:true,route_delay:.7},width);
  await core.getByRole('button',{name:'Last Estimate',exact:true}).click();
  await core.getByRole('button',{name:/^continue to project$/i}).click();
  await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
  for(const key of ['labor','part-production','sheet-processing','preparation-packing']){
   const band=core.locator(`[data-cost-band="${key}"]`);
   if(!await band.evaluate(n=>n.open))await band.locator(':scope > summary .object-detail-cost-title').click();
  }
  const routes=core.getByRole('radiogroup',{name:'Sheet Processing route'});
  assert.equal(await routes.getByRole('radio',{name:'In-house',exact:true}).isChecked(),true);
  const packing=core.getByRole('textbox',{name:'Packing hours',exact:true});
  await packing.fill('2.3');await packing.press('Enter');
  const stockBefore=await core.locator('[data-material-preview]').count();
  await routes.getByRole('radio',{name:'Subcontractor',exact:true}).check();
  assert.equal(existsSync(statePath('sheet-route-plan.json')),false);
  await routes.getByRole('button',{name:'Cancel',exact:true}).click();
  assert.equal(await routes.getByRole('radio',{name:'In-house',exact:true}).isChecked(),true);
  await routes.getByRole('radio',{name:'Subcontractor',exact:true}).check();
  await routes.getByRole('button',{name:'Done',exact:true}).click();
  await core.locator('.object-detail-material-changing').waitFor();
  assert.match(await core.locator('.object-detail-material-changing').innerText(),/Switching to Subcontractor/);
  assert.equal(await routes.getByRole('radio',{name:'In-house',exact:true}).isDisabled(),true);
  await core.locator('[data-sheet-route-saved="subcontractor"]').waitFor();
  await core.locator('.object-detail-material-changing').waitFor({state:'hidden'});
  assert.equal(await packing.innerText(),'2.3');
  assert.equal(await core.locator('[data-cost-band="sheet-processing"]').getAttribute('data-sheet-external-hours')!==null,true);
  assert.ok(existsSync(statePath('sheet-route-plan.json')));
  assert.equal(JSON.parse(readFileSync(statePath('sheet-route-plan.json'))).sheet_processing_choices['object-001'],'subcontractor');
  assert.equal(existsSync(statePath('labor-hours.json')),false);
  const stored=JSON.parse(readFileSync(statePath('full-cost-lines.json'))).find(line=>line.source==='object_costs_v3_1').raw_agent_json;
  assert.equal(stored.sheet_procurement.amount,269);
  assert.equal(stored.summary_materials.some(row=>row.item.includes('LDSP')),false);
  assert.equal(stored.subcontracted_work['sheet-processing'].amount,269);
  assert.equal(Number((await core.locator('[data-material-section-total]').innerText()).replace(/[^0-9]/g,'')),0);
  const supplier=core.getByRole('textbox',{name:'Sheet Processing subcontractor total before VAT',exact:true});
  assert.equal(await supplier.innerText(),'₪269');
  await page.screenshot({path:reportPath(`sheet-route-${width}.png`)});
  await routes.getByRole('radio',{name:'In-house',exact:true}).check();
  await routes.getByRole('button',{name:'Done',exact:true}).click();
  await core.locator('[data-sheet-route-saved="in_house"]').waitFor();
  assert.equal(await packing.innerText(),'2.3');
  assert.equal(await core.locator('[data-material-preview]').count(),stockBefore);
  settings({labor_ready:true,sheet_route:true,route_write_failure:true});
  await routes.getByRole('radio',{name:'Subcontractor',exact:true}).check();
  await routes.getByRole('button',{name:'Done',exact:true}).click();
  await core.getByRole('button',{name:'Retry Save',exact:true}).waitFor();
  assert.equal(await routes.getByRole('radio',{name:'In-house',exact:true}).isChecked(),true);
  assert.equal(await packing.innerText(),'2.3');
  settings({labor_ready:true,sheet_route:true});
  await routes.getByRole('radio',{name:'Subcontractor',exact:true}).check();
  await routes.getByRole('button',{name:'Done',exact:true}).click();
  await core.locator('[data-sheet-route-saved="subcontractor"]').waitFor();
  assert.equal(await packing.innerText(),'2.3');
  await supplier.fill('351');await supplier.press('Enter');
  await core.locator('.object-detail-material-save').click();
  await core.getByRole('button',{name:'Saved',exact:true}).waitFor();
  const manual=JSON.parse(readFileSync(statePath('full-cost-lines.json'))).find(line=>line.source==='object_costs_v3_1').raw_agent_json;
  assert.equal(manual.subcontracted_work['sheet-processing'].amount,351);
  assert.equal(manual.subcontracted_work['sheet-processing'].manual,true);
  assert.equal(Number((await core.locator('[data-material-section-total]').innerText()).replace(/[^0-9]/g,'')),0);
  await page.close();
 }
 for(const file of ['sheet-route-plan.json','route-policy-lines.json','labor-hours.json','full-cost-lines.json','full-cost-totals.json'])rmSync(statePath(file),{force:true});
 for(const width of [1280,390]){
  rmSync(statePath('labor-hours.json'),{force:true});
  const {page,core,frame}=await boot({labor_ready:true,overhead_delay:1.5,edge_applicable:true},width);
  await core.getByRole('button',{name:'Last Estimate',exact:true}).click();
  await core.getByRole('button',{name:/^continue to project$/i}).click();
  await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
  await clickDisclosure(core.locator('[data-cost-band="labor"] > summary'));
  const stages=core.locator('[data-cost-band="labor"] > .object-detail-labor-body > .object-detail-work-row');
  assert.deepEqual(await stages.evaluateAll(nodes=>nodes.map(n=>n.dataset.costBand)),['part-production','part-coating','assembly-stage','preparation-packing','additional-work']);
  assert.equal(await core.locator('[data-cost-band="additional-work"]').isVisible(),false,'Additional Work appears only when hours are added');
  assert.equal(await core.locator('[data-cost-band="part-coating"]').isVisible(),false,'No coating demand in LDSP fixture');
  const zero=core.getByRole('textbox',{name:'Additional Assembly hours',exact:true});
  await clickDisclosure(core.locator('[data-cost-band="assembly-stage"] > summary'));
  await zero.focus();assert.equal(await zero.innerText(),'');
  const caretLine=await zero.evaluate(n=>({height:n.getBoundingClientRect().height,
   line:parseFloat(getComputedStyle(n).lineHeight),display:getComputedStyle(n).display,
   selection:n.ownerDocument.getSelection().anchorNode===n}));
  assert.equal(caretLine.display,'block');assert.equal(caretLine.selection,true);
  assert.ok(Math.abs(caretLine.height-caretLine.line)<2,JSON.stringify(caretLine));
  await zero.screenshot({path:reportPath('empty-hours-caret-'+width+'.png')});
  await zero.press('Tab');assert.equal(await zero.innerText(),'0.0');
  assert.equal(await core.getByRole('button',{name:'Save Changes',exact:true}).isDisabled(),true,'Focus and untouched blur do not create a material draft');
  await clickDisclosure(core.locator('[data-cost-band="assembly-stage"] > summary'));
  const preparation=core.locator('[data-cost-band="preparation-packing"]');
  assert.equal(await preparation.locator(':scope > summary [data-labor-column="total"]').innerText(),'₪16');
  await clickDisclosure(preparation.locator(':scope > summary'));
  const packing=core.locator('[data-cost-band="packing"]');
  assert.equal(await packing.getByRole('textbox',{name:'Packing hours',exact:true}).innerText(),'0.3');
  assert.equal(await packing.locator('[contenteditable="true"]').count(),1);
  const packingOpen=await packing.evaluate(n=>n.open);
  await packing.getByRole('textbox',{name:'Packing hours',exact:true}).click();
  assert.equal(await packing.evaluate(n=>n.open),packingOpen);
  assert.equal(await packing.evaluate(n=>n.tagName),'DIV');
  assert.doesNotMatch(await packing.innerText(),/B01 · M · 1 × 15 min/);
  for(const key of ['part-production','assembly-stage'])await clickDisclosure(core.locator(`[data-cost-band="${key}"] > summary`));
  const openCnc=async()=>{
   const sheet=core.locator('[data-cost-band="sheet-processing"]');
   if(!await sheet.evaluate(n=>n.open))await sheet.locator(':scope > summary .object-detail-cost-title').click();
   const cnc=sheet.locator('[data-labor-detail="cnc"]');
   if(!await cnc.evaluate(n=>n.open))await clickDisclosure(cnc.locator(':scope > summary'));
  };
  await openCnc();
  const disclosures=core.locator('[data-cost-band="part-production"] .object-detail-disclosure-summary');
  const elements=core.locator('[data-cost-band="part-production"] > .object-detail-work-body > .object-detail-cnc-elements .object-detail-elements');
  await clickDisclosure(elements.locator(':scope > summary'));
  const group=elements.locator('.object-detail-element-group').first();
  if(await group.count()){
   await group.locator(':scope > summary').focus();await group.locator(':scope > summary').press('Enter');
   assert.equal(await group.evaluate(n=>n.open),true);
  }
  const disclosureGeometry=await disclosures.evaluateAll(nodes=>nodes.filter(n=>n.getClientRects().length).map(n=>{
   const title=n.querySelector('.object-detail-disclosure-title'),style=getComputedStyle(title),box=n.getBoundingClientRect();
   return {text:title.textContent,height:box.height,font:style.font,background:getComputedStyle(n).backgroundColor,
    marker:getComputedStyle(n).listStyleType,chevron:getComputedStyle(title,'::before').borderRightWidth};
  }));
  assert.equal(await core.locator('[data-labor-detail="cnc"] > summary .object-detail-cost-title').innerText(),'CNC');
  assert(disclosureGeometry.some(n=>n.text==='Elements'));
  const reference=await core.locator('.object-detail-overhead-band .object-detail-group-title').first().evaluate(n=>getComputedStyle(n).font);
  for(const row of disclosureGeometry){assert.equal(row.height,42,JSON.stringify(row));assert.equal(row.font,reference);assert.equal(row.marker,'none');assert.equal(row.chevron,'0px');}
  assert.equal(await core.locator('[data-labor-detail="cnc"] > summary .object-detail-cost-title').innerText(),'CNC');
  await clickDisclosure(elements.locator(':scope > summary'));
  const assertCncRollup=async()=>{
   const sheet=core.locator('[data-cost-band="sheet-processing"]');
   const cnc=sheet.locator('[data-labor-detail="cnc"]');
   const values=node=>node.locator(':scope > summary .object-detail-cost-value').allTextContents();
   const before=await core.locator('[data-cost-band="labor"]').getAttribute('data-labor-total-hours');
   assert.equal(await cnc.locator(':scope > summary [contenteditable]').count(),0);
   assert(await sheet.evaluate(node=>node.parentElement.querySelector(':scope > .object-detail-cnc-elements')!=null));
   if(await cnc.evaluate(n=>n.open))await cnc.locator(':scope > summary .object-detail-cost-title').click();
   assert.deepEqual(await values(cnc),await values(sheet));
   for(const key of ['hours','pay','taxes','total'])assert(await cnc.locator(`:scope > summary [data-labor-column="${key}"] > span`).isVisible());
   assert.equal(await cnc.locator(':scope > summary .object-detail-cost-title').evaluate(n=>getComputedStyle(n,'::before').content),'"▸"');
   await cnc.locator(':scope > summary .object-detail-cost-title').click();
   for(const key of ['hours','pay','taxes','total'])assert.equal(await cnc.locator(`:scope > summary [data-labor-column="${key}"] > span`).isVisible(),false);
   const hierarchy=await core.locator('[data-cost-band="labor"]').evaluate(root=>{
    const start=node=>node.getBoundingClientRect().x+parseFloat(getComputedStyle(node).paddingLeft);
    return {work:['part-production','sheet-processing','cnc','cnc-operator'].map(key=>start(root.querySelector(`[data-cost-band="${key}"] > summary .object-detail-cost-title`))),
     reference:start(root.querySelector('.object-detail-cnc-elements .object-detail-elements > summary'))};
   });
   assert(hierarchy.work.every((x,i,a)=>i===0||x>a[i-1]),JSON.stringify(hierarchy));
   assert(Math.abs(hierarchy.reference-hierarchy.work[1])<1,JSON.stringify(hierarchy));
   assert.equal(await core.locator('[data-cost-band="labor"]').getAttribute('data-labor-total-hours'),before);
  };
  await assertCncRollup();
  const leafGeometry=await core.locator('.object-detail-leaf-summary').evaluateAll(nodes=>nodes.map(n=>({key:n.parentElement.dataset.costBand,tag:n.parentElement.tagName,arrow:getComputedStyle(n.querySelector('.object-detail-cost-title'),'::before').visibility})));
  assert.ok(leafGeometry.some(n=>n.key==='file-preparation'),JSON.stringify(leafGeometry));
  assert.ok(leafGeometry.every(n=>n.tag==='DIV'&&n.arrow==='hidden'),JSON.stringify(leafGeometry));
  const parts=core.locator('.object-detail-cnc-elements .object-detail-element-group');
  for(const part of await parts.all()){
   if(!await part.evaluate(n=>n.open))await clickDisclosure(part.locator(':scope > summary'));
   const origin=await part.evaluate(node=>{
    const summary=node.querySelector(':scope > summary'),title=summary.querySelector('.object-detail-disclosure-title'),p=getComputedStyle(title,'::before');
    const axis=title.getBoundingClientRect().left+parseFloat(p.width)/2;
    const cells=[...node.querySelectorAll('.object-detail-elements-table :is(.object-detail-table-head-row,.object-detail-table-row)>:first-child')];
    return cells.map(n=>n.getBoundingClientRect().left+parseFloat(getComputedStyle(n).paddingLeft)-axis);
   });
   assert.ok(origin.every(x=>Math.abs(x)<1),JSON.stringify({width,origin}));
  }
  assert.equal(await core.getByRole('textbox',{name:'Sheet Processing hours',exact:true}).count(),0);
  for(const title of ['Labor','Part Production','Assembly','Preparation and Packing'])
   assert.equal(await core.getByRole('textbox',{name:title+' hours',exact:true}).count(),0);
  const cncSheet=core.locator('[data-cost-band="sheet-processing"]');
  const routeChoices=cncSheet.locator('.object-detail-sheet-route');
  assert.equal(await routeChoices.count(),1);
  assert.deepEqual((await routeChoices.locator('label').allTextContents()).map(text=>text.trim()),['In-house','Subcontractor']);
  assert.equal(await routeChoices.locator('input[type="radio"]').count(),2);
  const breakdownText=await cncSheet.evaluate(node=>{
   const copy=node.cloneNode(true);copy.querySelector('.object-detail-sheet-route').remove();return copy.textContent;
  });
  assert.ok(!/In-house|Subcontractor|Materials \+ labor|Subcontractor sheet rates/.test(breakdownText));
  assert.match(await core.locator('.object-detail-cost-column-headings').innerText(),/SOCIAL \+25%/);

  await checkAllDetailRows(core,width);
  const hours=core.getByRole('textbox',{name:'Block Assembly hours',exact:true});
  await hours.waitFor();
  report['cancelObjectHours'+width]=await checkNumericCancellation(hours);
  assert.equal(await core.getByRole('button',{name:'Save Changes',exact:true}).isDisabled(),true);
  await frame.waitForFunction(()=>window.__costerlyObjectDetailDraft?.context?.objectId==='object-001');
  const assembly=core.locator('[data-cost-band="assembly"]');
  const inputOpen=await assembly.evaluate(node=>node.open);
  await hours.click();
  assert.equal(await assembly.evaluate(node=>node.open),inputOpen);
  const total=assembly.locator(':scope > summary [data-labor-column="total"]');
  const save=core.locator('.object-detail-material-save');
  await hours.fill('40.5');
  assert.equal(await hours.innerText(),'40.5');
  assert.equal((await frame.evaluate(()=>window.__costerlyObjectDetailDraft.pendingEdits()))[0].value,'40.5');
  await hours.press('Tab');
  const overhead=core.locator('[data-overhead-summary][data-overhead-ready="true"]');
  await checkNumericCancellation(hours);
  assert.equal((await frame.evaluate(()=>window.__costerlyObjectDetailDraft.pendingEdits()))[0].value,'40.5','Cancel retains an earlier unsaved edit');
  await overhead.waitFor();
  assert.equal(await overhead.locator('[contenteditable="true"]').count(),0);
  assert.equal(await hours.innerText(),'40.5');
  assert.equal(await assembly.evaluate(node=>node.open),inputOpen);
  assert.equal(await total.innerText(),'₪2\u202f531');
  assert.equal(await core.locator('[data-cost-band="assembly-stage"] > summary [data-labor-column="total"]').textContent(),'₪2\u202f531');
  assert.notEqual(await core.locator('.object-detail-final [data-final="excl_vat"]').innerText(),'₪1\u202f000');
  if(width===1280){
   settings({labor_ready:true,hours_write_failure:true,edge_applicable:true});
   await save.click();
   await core.getByRole('button',{name:'Retry Save',exact:true}).waitFor();
   assert.equal(await save.getAttribute('data-save-error'),'');
   assert.equal(await hours.innerText(),'40.5');
   settings({labor_ready:true,edge_applicable:true});
  }
  await save.click();await core.getByRole('button',{name:'Saved',exact:true}).waitFor();
  const sheetHours=core.getByRole('textbox',{name:'Operator hours',exact:true});
  await sheetHours.fill('100.0');await sheetHours.press('Enter');
  assert.equal(await core.locator('[data-cost-band="sheet-processing"] > summary [data-labor-column="total"]').textContent(),'₪6\u202f250');
  assert.equal(await core.locator('[data-cost-band="labor"] > summary [data-labor-column="total"] .object-detail-cost-value').innerText(),'₪8\u202f797');
  assert.equal(await preparation.locator(':scope > summary [data-labor-column="total"]').textContent(),'₪16');
  const laborRoot=core.locator('[data-cost-band="labor"]');
  const assertSharedHours=async(expected)=>{
   assert.equal(await laborRoot.locator(':scope > summary .object-detail-labor-hours-value').innerText(),expected.toFixed(1)+' h');
   assert.ok(Math.abs(Number(await laborRoot.getAttribute('data-labor-total-hours'))-expected)<1e-9);
   assert.ok(Math.abs(Number(await overhead.getAttribute('data-overhead-labor-hours'))-expected)<1e-9);
   await overhead.locator('details').first().evaluate(node=>{node.open=true;});
   await overhead.locator('details.object-detail-group').first().evaluate(node=>{node.open=true;});
   const overheadAxis=await overhead.locator('details.object-detail-group').first().evaluate(group=>{
    const title=group.querySelector(':scope > summary .object-detail-group-title');
    const text=[...title.childNodes].find(n=>n.nodeType===Node.TEXT_NODE&&n.textContent.trim());
    const range=document.createRange();range.selectNodeContents(text);const axis=range.getBoundingClientRect().left;
    return [...group.querySelectorAll(':scope > .object-detail-table-row > :first-child')].map(n=>n.getBoundingClientRect().left+parseFloat(getComputedStyle(n).paddingLeft)-axis);
   });
   assert.ok(overheadAxis.every(x=>Math.abs(x)<1),JSON.stringify(overheadAxis));
   const allocation=await overhead.locator('.object-detail-table-row[data-line-id]').first().locator(':scope > div').nth(2).innerText();
   assert.ok(allocation.includes(expected.toFixed(1).replace(/[.]0$/,'')+'h /'),JSON.stringify({expected,allocation}));
   const group=overhead.locator('details.object-detail-group').first();
   await clickDisclosure(group.locator(':scope > summary'));
   const monthly=await group.locator(':scope > summary [data-overhead-group-column="monthly"]').innerText();
   const monthlySum=await group.locator('.object-detail-table-row[data-line-id]').evaluateAll(rows=>rows.reduce((n,r)=>n+Number(r.dataset.overheadMonthly),0));
   assert.equal(Number(monthly.replace(/[^0-9.-]/g,'')),Math.round(monthlySum));
   assert.equal(await group.locator(':scope > summary [data-overhead-group-column="allocation"]').innerText(),allocation);
   for(const key of ['monthly','allocation','cost'])assert(await group.locator(`:scope > summary [data-overhead-group-column="${key}"]`).isVisible());
   await clickDisclosure(group.locator(':scope > summary'));
   for(const key of ['monthly','allocation','cost'])assert.equal(await group.locator(`:scope > summary [data-overhead-group-column="${key}"]`).isVisible(),false);
  };
  await assertSharedHours(140.75);
  await clickDisclosure(laborRoot.locator(':scope > summary'));
  assert.equal(await laborRoot.locator(':scope > summary .object-detail-labor-hours-value').isVisible(),true);
  await clickDisclosure(laborRoot.locator(':scope > summary'));
  assert.equal(await overhead.locator('[data-metric="cost"] .object-detail-section-value').innerText(),'₪1\u202f408',
   JSON.stringify(await overhead.evaluate(node=>({host:{...node.dataset},rows:[...node.querySelectorAll('[data-line-id]')].map(row=>({...row.dataset})),context:window.__costerlyObjectDetailDraft?.context}))));
  await save.click();await core.getByRole('button',{name:'Saved',exact:true}).waitFor();
  assert.equal(JSON.parse(readFileSync(statePath('labor-hours.json'),'utf8')).find(row=>row.raw_agent_json.block==='block-assembly').raw_agent_json.hours_per_item,'40.5');
  await hours.fill('1.25');await hours.press('Tab');
  assert.equal(await hours.getAttribute('aria-invalid'),'true');
  await hours.fill('0');await hours.press('Tab');
  assert.equal(await total.innerText(),'₪0');
  assert.equal(await core.locator('[data-cost-band="labor"] > summary [data-labor-column="total"] .object-detail-cost-value').innerText(),'₪6\u202f266');
  assert.equal(await overhead.locator('[data-metric="cost"] .object-detail-section-value').innerText(),'₪1\u202f003');
  assert.equal(await core.locator('.object-detail-final [data-final="excl_vat"]').innerText(),'₪8\u202f268');
  await assertSharedHours(100.25);
  await save.click();await core.getByRole('button',{name:'Saved',exact:true}).waitFor();
  await core.getByRole('link',{name:'Back to Project',exact:true}).click();
  await core.getByText('₪8\u202f268',{exact:true}).first().waitFor();
  await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
  await clickDisclosure(core.locator('[data-cost-band="labor"] > summary'));
  for(const key of ['part-production','assembly-stage'])await clickDisclosure(core.locator(`[data-cost-band="${key}"] > summary`));
  await openCnc();
  await hours.waitFor();assert.equal(await hours.innerText(),'0.0');
  assert.equal(await sheetHours.innerText(),'100.0');
  await overhead.waitFor();
  await assertSharedHours(100.25);
  await clickDisclosure(core.locator('[data-cost-band="preparation-packing"] > summary'));
  // LDSP has no coating editor; coatingChecks above retains coating overrides/payroll/reopen coverage.
  const extraHours={'File Preparation': '1.0','Edge Banding':'2.0',
    'Additional Assembly':'0.4','Trial Installation':'0.5','Packing':'0.7'};
  for(const [title,value] of Object.entries(extraHours)){
   const input=core.getByRole('textbox',{name:title+' hours',exact:true});
   await input.fill(value);await input.press('Tab');
  }
  await assertSharedHours(104.6);
  await assertCncRollup();
  assert.equal(await core.locator('[data-cost-band="labor"] > summary [data-labor-column="total"] .object-detail-cost-value').innerText(),'₪6\u202f538');
  assert.equal(await overhead.locator('[data-metric="cost"] .object-detail-section-value').innerText(),'₪1\u202f046');
  assert.equal(await core.locator('.object-detail-final [data-final="excl_vat"]').innerText(),'₪8\u202f584');
  await save.click();await core.getByRole('button',{name:'Saved',exact:true}).waitFor();
  await assertSharedHours(104.6);
  await core.getByRole('link',{name:'Back to Project',exact:true}).click();
  await core.getByText('₪8\u202f584',{exact:true}).first().waitFor();
  await core.getByRole('link',{name:/^(Done|Review)$/i}).click();
  await clickDisclosure(core.locator('[data-cost-band="labor"] > summary'));
  for(const key of ['part-production','assembly-stage','preparation-packing'])await clickDisclosure(core.locator(`[data-cost-band="${key}"] > summary`));
  await openCnc();
  for(const [title,value] of Object.entries(extraHours))
   assert.equal(await core.getByRole('textbox',{name:title+' hours',exact:true}).innerText(),value);
  await overhead.waitFor();await assertSharedHours(104.6);await assertCncRollup();
  await frame.evaluate(()=>{document.querySelector('[data-cost-band="labor"]').scrollLeft=0;});
  await frame.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
  const workGeometry=await frame.evaluate(()=>{
   const head=document.querySelector('.object-detail-cost-column-headings');
   const cx=n=>{const b=n.getBoundingClientRect();return b.x+b.width/2;};
   const axes=Object.fromEntries(['hours','pay','taxes','total'].map(c=>[c,cx(head.querySelector(`[data-labor-column="${c}"] > span`))]));
   return [...document.querySelectorAll('.object-detail-work-row > .object-detail-cost-summary')].filter(n=>n.getClientRects().length).map(row=>{
    const b=row.getBoundingClientRect();
    return {key:row.parentElement.dataset.costBand,height:b.height,hasInput:!!row.querySelector('.object-detail-material-input'),cells:[...row.querySelectorAll('[data-labor-column]')]
     .filter(n=>getComputedStyle(n.firstElementChild).visibility==='visible').map(n=>{
      const value=n.querySelector('[contenteditable],.object-detail-cost-value');const range=document.createRange();range.selectNodeContents(value);const t=range.getBoundingClientRect();
      return {column:n.dataset.laborColumn,x:Math.abs(cx(value)-axes[n.dataset.laborColumn]),y:Math.abs(t.y+t.height/2-(b.y+(b.height-1)/2))};
     })};
   });
  });
  assert.deepEqual(workGeometry.map(row=>row.key),['part-production','sheet-processing','cnc',
   'cnc-operator','file-preparation','edge-banding','assembly-stage','assembly','hardware-fitting',
   'additional-assembly','preparation-packing','trial-fit','packing'],JSON.stringify(workGeometry));
  assert.ok(workGeometry.every(row=>Math.abs(row.height-(row.hasInput?51:42))<1 && row.cells.every(c=>c.x<1&&c.y<2)),JSON.stringify(workGeometry));
  console.log('editable work geometry',width,JSON.stringify(workGeometry));
  const body=await core.locator('body').innerText();
  assert.ok(!/Some work needs review|outside this estimate/.test(body));
  assert.equal(await core.locator('[data-testid="stException"]').count(),0);
  await page.screenshot({path:reportPath(`labor-edit-${width}.png`),fullPage:true});
  report[width]={savedHours:await hours.innerText(),total:await total.innerText()};
  await page.close();
 }
 for(const name of ['labor-hours.json','full-cost-totals.json','full-cost-lines.json'])rmSync(statePath(name),{force:true});
 const unknown=await boot({labor_ready:true,labor_unknown:true},1280);
 await unknown.core.getByRole('button',{name:'Last Estimate',exact:true}).click();
 await unknown.core.getByRole('button',{name:/^continue to project$/i}).click();
 await unknown.core.getByRole('link',{name:/^(Done|Review)$/i}).click();
 await clickDisclosure(unknown.core.locator('[data-cost-band="labor"] > summary'));
 await clickDisclosure(unknown.core.locator('[data-cost-band="preparation-packing"] > summary'));
 const manual=unknown.core.getByRole('textbox',{name:'Trial Installation hours',exact:true});
 const unknownRoot=unknown.core.locator('[data-cost-band="labor"]');
 const unknownSave=unknown.core.locator('.object-detail-material-save');
 assert.equal(await manual.getAttribute('data-original-value'),null);
 await manual.click();await manual.press('Tab');
 assert.equal(await manual.getAttribute('aria-invalid'),null);
 assert.equal(await unknownRoot.locator(':scope > summary .object-detail-labor-hours-value').innerText(),'—');
 await manual.fill('0');await manual.press('Tab');
 assert.equal(await unknownRoot.locator(':scope > summary .object-detail-labor-hours-value').innerText(),'0.0 h');
 await manual.fill('');await manual.press('Tab');
 assert.equal(await unknownRoot.locator(':scope > summary .object-detail-labor-hours-value').innerText(),'—');
 assert.equal(await unknownSave.isDisabled(),true);
 await manual.fill('1.0');await manual.press('Tab');await unknownSave.click();
 await unknown.core.getByRole('button',{name:'Saved',exact:true}).waitFor();
 const recovered=unknown.core.locator('[data-overhead-summary][data-overhead-ready="true"]');await recovered.waitFor();
 assert.equal(await recovered.locator('[data-metric="cost"] .object-detail-section-value').innerText(),'₪10');
 assert.equal(await unknown.core.locator('.object-detail-final [data-final="excl_vat"]').innerText(),'₪1\u202f073');
 assert.equal(await manual.innerText(),'1.0');
 assert.equal(await unknown.core.locator('[data-cost-band="assembly-stage"] > summary [data-labor-column="hours"]').textContent(),'—');
 await clickDisclosure(recovered.locator('.object-detail-overhead-band > summary'));
 const readyGroup=recovered.locator('details.object-detail-group').first();await clickDisclosure(readyGroup.locator(':scope > summary'));
 await manual.fill('2.0');await manual.press('Tab');await unknownSave.click();
 await unknown.core.getByRole('button',{name:'Saved',exact:true}).waitFor();
 assert.equal(await readyGroup.evaluate(n=>n.open),true,'Healthy Overhead keeps native disclosure state on later saves');
 assert.equal(await recovered.locator('[data-metric="cost"] .object-detail-section-value').innerText(),'₪20');
 assert.equal(await unknown.core.locator('.object-detail-final [data-final="excl_vat"]').innerText(),'₪1\u202f145');
 await unknown.page.setViewportSize({width:3840,height:3000});
 const tallObject=await unknown.core.locator('.object-detail-page-end').evaluate(node=>({top:node.getBoundingClientRect().top,body:document.querySelector('.object-detail-overhead-band').getBoundingClientRect().bottom}));
 assert(tallObject.top-tallObject.body<100,'Zoomed-out Object must not stretch the gap: '+JSON.stringify(tallObject));
 report.tallObject=tallObject;
 await unknown.page.close();
 console.log(JSON.stringify({freshFrames:report.fresh.length,...report[1280],mobile:report[390]}));
 report.approvalV54=await checkApprovalScenarios({boot,settings,journal,openFrontEditor,chooseFront});
 const shared=await boot({shared_sheet_costs:true},1280);
 await shared.core.getByRole('button',{name:'Last Estimate',exact:true}).click();
 await shared.core.getByRole('button',{name:/^continue to project$/i}).click();
 await shared.core.getByRole('link',{name:/^(Done|Review)$/i}).first().click();
 await expandMaterials(shared.core);
 const sheetRows=shared.core.locator('[data-material-preview]').filter({has:shared.core.locator('[data-sheet-edit]')});
 assert.equal(await sheetRows.count(),2);
 const shares=await sheetRows.evaluateAll(rows=>rows.map(n=>JSON.parse(n.dataset.materialPreview)));
 assert.ok(shares.every(row=>row.required_material_value>0&&row.total>0));
 assert.ok(shares.some(row=>row.purchase_quantity_value===0),'Zero physical top-up still carries its material cost share');
 const sharedTotal=shares.reduce((sum,row)=>sum+row.total,0);
 assert.equal(shares.find(row=>row.sheet_scope.front).purchase_quantity_value,1);
 const sharedId=shares.find(row=>row.purchase_quantity_value===0).purchase_quantity_line_id;
 const sharedField=sheetRows.locator('[data-field="purchase_quantity"][data-line-id="'+sharedId+'"]');
 assert.equal(await sharedField.count(),1);
 assert.equal(await sharedField.innerText(),'shared');
 await sharedField.click();assert.equal(await sharedField.innerText(),'');await sharedField.press('Tab');
 assert.equal(await sharedField.innerText(),'shared');
 const acknowledgedCosts=await sheetRows.locator('.object-detail-row-cost').allTextContents();
 const quantity=sheetRows.first().locator('[data-field="purchase_quantity"]');
 await quantity.fill('2');
 const previewCosts=await sheetRows.locator('.object-detail-row-cost').allTextContents();
 assert.ok(previewCosts.every(value=>!/^₪0$/.test(value)),JSON.stringify(previewCosts));
 await quantity.press('Escape');
 assert.deepEqual(await sheetRows.locator('.object-detail-row-cost').allTextContents(),acknowledgedCosts);
 const restoredShares=await sheetRows.evaluateAll(rows=>rows.map(n=>JSON.parse(n.dataset.materialPreview)));
 assert.equal(restoredShares.reduce((sum,row)=>sum+row.total,0),sharedTotal);
 const sharedGroups=await checkMaterialGroupTotals(shared.frame);
 await shared.page.screenshot({path:reportPath('shared-sheet-area-costs.png'),fullPage:true});
 report.sharedSheetCosts={positiveBodyAndFront:true,zeroPhysicalTopup:true,manualPreview:true,cancelRestores:true,total:sharedTotal};
 await shared.page.close();

 const separate=await boot({shared_sheet_costs:true,separate_plinth:true},1280);
 await separate.core.getByRole('button',{name:'Last Estimate',exact:true}).click();
 await separate.core.getByRole('button',{name:/^continue to project$/i}).click();
 await separate.core.getByRole('link',{name:/^(Done|Review)$/i}).first().click();
 await expandMaterials(separate.core);
 const plinth=separate.core.locator('[data-material-group-key="plinth"]');
 const exterior=separate.core.locator('[data-material-group-key="fronts"]');
 assert.equal(await plinth.locator('summary .object-detail-cost-title').textContent(),'Plinth');
 assert.equal(await exterior.locator('summary .object-detail-cost-title').textContent(),'Visible panels');
 for(const category of [plinth,exterior]){
  if(!await category.evaluate(node=>node.open))await clickDisclosure(category.locator(':scope > summary'));
  await category.locator('[data-sheet-edit]').click();
  await category.getByRole('combobox',{name:'Material',exact:true}).waitFor();
  await category.locator('[data-sheet-editor-action="cancel"]').click();
  assert.equal(await separate.core.getByRole('combobox',{name:'Material',exact:true}).count(),0);
 }
 const separateTotals=await checkMaterialGroupTotals(separate.frame);
 assert.ok(Math.abs(separateTotals.grouped-sharedGroups.grouped)<0.000001,'Separate plinth keeps the shared purchase');
 report.separatePlinth={independentEditors:true,sharedPurchaseTotal:sharedTotal};
 await separate.page.close();

 for(const width of [1280,390]){
  const safe=await boot({},width,1000);
  await safe.core.getByRole('button',{name:'Last Estimate',exact:true}).click();
  await safe.core.getByRole('button',{name:/^continue to project$/i}).click();
  await safe.core.getByRole('link',{name:/^(Done|Review)$/i}).first().click();
  const root=safe.core.locator('.object-detail-materials-band');
  await root.waitFor();
  if(!await root.evaluate(n=>n.open))await clickDisclosure(root.locator(':scope > summary'));
  await safe.frame.waitForFunction(()=>!!window.__costerlyObjectDetailDraft);
  const group=root.locator('.object-detail-material-group:not([hidden])').first();
  const summary=group.locator(':scope > summary');
  assert.equal(await group.evaluate(n=>n.open),false);
  const before=readFileSync(journal,'utf8');
  // The far-right part of a CLOSED strip opens it.
  await summary.click({position:await summary.evaluate(n=>({x:n.clientWidth-12,y:n.clientHeight/2}))});
  assert.equal(await group.evaluate(n=>n.open),true);
  // That same area is inert while open, including the middle of the strip.
  for(const fraction of [.55,.95]){
   await summary.click({position:await summary.evaluate((n,f)=>({x:n.clientWidth*f,y:n.clientHeight/2}),fraction)});
   assert.equal(await group.evaluate(n=>n.open),true);
  }
  await clickDisclosure(summary);
  assert.equal(await group.evaluate(n=>n.open),false);
  await summary.press('Enter');assert.equal(await group.evaluate(n=>n.open),true);
  await summary.press('Enter');assert.equal(await group.evaluate(n=>n.open),false);
  assert.equal(readFileSync(journal,'utf8'),before,'Disclosure must not rerun or write');
  report['safeDisclosure'+width]={closedFullWidth:true,openTitleOnly:true,keyboard:true,noWrites:true};
  await safe.page.close();
 }
 writeFileSync(reportPath('calculation.json'),JSON.stringify(report,null,2));
}catch(error){
 let index=0;
 for(const context of browser.contexts())for(const page of context.pages()){
  try{
   const frames=[];
   for(const frame of page.frames())frames.push({url:frame.url(),dom:await frame.evaluate(()=>({
    text:document.body.innerText,render:document.querySelector('[data-costerly-render-id]')?.outerHTML,
    cover:document.querySelector('#costerly-workflow-transition')?.outerHTML,
    actions:[...document.querySelectorAll('.objects-pricing-review-button,a.objects-pricing-review-button')].map(n=>n.outerHTML),
    rows:[...document.querySelectorAll('.objects-pricing-row')].map(n=>({...n.dataset})),
   }))});
   writeFileSync(reportPath('calculation-failure-'+index+'.json'),JSON.stringify(frames,null,2));
   await page.screenshot({path:reportPath('calculation-failure-'+index+'.png'),fullPage:true});index++;
  }catch(captureError){console.error('Failure capture:',captureError.message);}
 }
 throw error;
}finally{
 rmSync(config,{force:true});
 await browser.close();await new Promise(resolve=>server.close(resolve));
}
