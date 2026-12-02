import assert from 'node:assert/strict';
import { readFileSync, rmSync, existsSync } from 'node:fs';
import { statePath, reportPath, expandMaterials } from './support.mjs';

export async function checkApprovalScenarios({boot,settings,journal,openFrontEditor,chooseFront}) {
 const reports=[];
 const clean=()=>{for(const name of ['front-choice','full-cost-totals.json','full-cost-lines.json','labor-hours.json','object-approvals.json','object-quantities.json','objects-prices.json'])rmSync(statePath(name),{force:true});};
 const log=()=>existsSync(journal)?readFileSync(journal,'utf8'):'';
 const count=(text,pattern)=>(text.match(pattern)||[]).length;
 async function project(ctx){
  await ctx.core.getByRole('button',{name:'Last Estimate',exact:true}).click();
  await ctx.core.getByRole('button',{name:/^continue to project$/i}).click();
  await ctx.core.locator('.objects-pricing-table').waitFor();
  await ctx.core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 }
 async function open(ctx,id='object-001'){
  await ctx.core.locator(`a.objects-pricing-review-button[data-object-id="${id}"]`).click();
  await ctx.core.locator('.object-detail-shell').waitFor();
  await ctx.core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
  await ctx.core.locator('[data-overhead-ready="true"]').waitFor();
 }
 async function confirm(ctx,expectSaveCover=false){
  const started=Date.now();
  const approve=ctx.core.getByRole('link',{name:'APPROVE',exact:true});
  if(expectSaveCover){
   const state=await approve.evaluate(n=>{n.click();const cover=document.querySelector('.object-detail-material-changing');return {text:cover?.textContent,count:document.querySelectorAll('.object-detail-material-changing').length};});
   assert.ok(state.text.startsWith('Approving: '));assert.equal(state.count,1);
  }else await approve.click();
  await ctx.core.locator('.objects-pricing-table').waitFor();
  await ctx.core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
  return Date.now()-started;
 }
 for(const order of [['object-001','object-002'],['object-002','object-001']]){
  clean();const ctx=await boot({approval_pair:true});await project(ctx);
  assert.equal(await ctx.core.getByRole('link',{name:'Review',exact:true}).count(),2);
  await ctx.frame.evaluate(()=>{
   window.approvalEstimatingFrames=[];
   const inspect=()=>{for(const n of document.querySelectorAll('.objects-pricing-review-button'))
    if(n.textContent.trim()==='Estimating')window.approvalEstimatingFrames.push(n.outerHTML);};
   window.approvalStatusObserver=new MutationObserver(inspect);
   window.approvalStatusObserver.observe(document.body,{childList:true,subtree:true,characterData:true});inspect();
  });
  const approveMs=[];
  for(const id of order){await open(ctx,id);approveMs.push(await confirm(ctx));}
  assert.equal(await ctx.core.getByRole('link',{name:'Done',exact:true}).count(),2);
  assert.deepEqual(JSON.parse(readFileSync(statePath('object-approvals.json'))),Object.fromEntries(order.map(id=>[id,true])));
  const baseline=log(),backMs=[];
  const prices=await ctx.core.locator('.objects-pricing-row').allTextContents();
  for(let index=0;index<10;index++){
   await open(ctx,order[index%2]);const started=Date.now();
   await ctx.core.getByRole('link',{name:'Back to Project',exact:true}).click();
   await ctx.core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
   await ctx.core.getByRole('link',{name:'Done',exact:true}).first().waitFor();
   backMs.push(Date.now()-started);
   assert.equal(await ctx.core.getByRole('link',{name:'Done',exact:true}).count(),2);
   assert.deepEqual(await ctx.core.locator('.objects-pricing-row').allTextContents(),prices);
  }
  const after=log().slice(baseline.length);
  assert.equal(count(after,/prepare Object|overhead read|approve object|front save|save material/g),0,'No new calculation, preparation or approval on no-edit navigation');
  assert.deepEqual(await ctx.frame.evaluate(()=>window.approvalEstimatingFrames),[]);
  reports.push({scenario:'unchanged pair',order,approveMs,backMs,noEstimating:true,noNewPreparation:true});
  await ctx.page.close();
 }
 for(const direct of [false,true]){
  clean();const ctx=await boot({front_panels:true,labor_ready:true});await project(ctx);await open(ctx);
  await expandMaterials(ctx.core);await chooseFront(ctx.core,'mdf');
  const save=ctx.core.locator('.object-detail-material-save');
  await ctx.frame.waitForFunction(()=>!document.querySelector('.object-detail-material-save')?.disabled);
  const before=log();
  if(!direct){await save.click();await ctx.core.getByRole('button',{name:'Saved',exact:true}).waitFor();}
  const approvedMs=await confirm(ctx,direct);
  const after=log().slice(before.length);
  assert.equal(count(after,/front save/g),1,'Changed configuration is saved exactly once');
  assert.equal(count(after,/approve object/g),1,'Saved configuration is confirmed exactly once');
  const confirmationTail=after.slice(after.indexOf('approve object'));
  assert.equal(count(confirmationTail,/front save|prepare Object|overhead read/g),0,'No second preparation after confirmation');
  assert.equal(await ctx.core.getByRole('link',{name:'Done',exact:true}).count(),1);
  assert.equal(readFileSync(statePath('front-choice'),'utf8'),'mdf');
  reports.push({scenario:direct?'dirty Approve':'Save then Approve',approvedMs,oneSave:true,oneConfirmation:true});
  await ctx.page.close();
 }
 clean();{
  const ctx=await boot({front_panels:true,labor_ready:true,front_save_failure:true});await project(ctx);await open(ctx);
  await expandMaterials(ctx.core);const picker=await openFrontEditor(ctx.core);
  await picker.selectOption('mdf');await ctx.core.locator('[data-sheet-editor-action="done"]').click();await ctx.frame.waitForFunction(()=>!document.querySelector('.object-detail-material-save')?.disabled);
  const before=log();await ctx.core.getByRole('link',{name:'APPROVE',exact:true}).click();
  await ctx.core.getByRole('button',{name:'Retry Save',exact:true}).waitFor();
  assert.equal(await (await openFrontEditor(ctx.core)).inputValue(),'mdf');assert.equal(count(log().slice(before.length),/approve object/g),0);
  assert.equal(await ctx.core.locator('.object-detail-material-save').getAttribute('data-saving'),null);
  assert.equal(existsSync(statePath('front-choice')),false,'A failed dirty Save must not claim persistence or approval');
  settings({front_panels:true,labor_ready:true});await confirm(ctx);
  assert.equal(count(log().slice(before.length),/approve object/g),1);
  assert.equal(readFileSync(statePath('front-choice'),'utf8'),'mdf');
  reports.push({scenario:'dirty Save failure and retry',retainedEdits:true,noPrematureConfirmation:true,oneConfirmation:true});
  await ctx.page.close();
 }
 // The server write succeeds, but the browser deliberately loses the Project
 // readiness receipt. The unchanged 15s watchdog must recover by read-only GET.
 clean();const ctx=await boot({});await project(ctx);await open(ctx);
 await ctx.frame.evaluate(()=>{
  const runtime=window.__costerlyWorkflowTransition,ready=runtime.ready;
  runtime.ready=message=>message.screen==='objects'?true:ready(message);
 });
 const before=log();await ctx.core.getByRole('link',{name:'APPROVE',exact:true}).click();
 const retry=ctx.core.getByRole('button',{name:'Reload page',exact:true});
 await retry.waitFor({timeout:21000});
 assert.equal(JSON.parse(readFileSync(statePath('object-approvals.json')))['object-001'],true);
 // Project already exists behind the swallowed ready receipt. Await the
 // actual outer reload before observing its replacement document.
 await Promise.all([
  ctx.page.waitForEvent('framenavigated',{predicate:frame=>frame===ctx.page.mainFrame()}),
  retry.click(),
 ]);
 await ctx.page.waitForLoadState('domcontentloaded');
 await ctx.core.getByRole('link',{name:'Done',exact:true}).waitFor();
 await ctx.page.locator('iframe.is-ready').waitFor();
 assert.equal(await ctx.core.locator('.object-detail-shell').count(),0,'Recovery opens Project instead of Approved Object');
 assert.equal(count(log().slice(before.length),/approve object/g),1,'Recovery must not repeat the accepted write');
 reports.push({scenario:'lost ready receipt',watchdogMs:15000,recoveredProject:true,oneConfirmation:true});
 console.log('Recovered Project capture state',JSON.stringify({viewport:ctx.page.viewportSize(),
  surface:await ctx.page.evaluate(()=>({width:innerWidth,height:innerHeight,dpr:devicePixelRatio,
   visibility:document.visibilityState,scrollWidth:document.documentElement.scrollWidth,
   scrollHeight:document.documentElement.scrollHeight,iframes:document.querySelectorAll('iframe').length}))}));
 await ctx.page.screenshot({path:reportPath('approval-v54-recovered-project.png')});await ctx.page.close();
 clean();return reports;
}
