import {clickDisclosure} from './disclosure.mjs';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {statePath} from './support.mjs';

export async function checkMaterialGroupTotals(frame) {
 const value=await frame.evaluate(()=>{
  const host=document.querySelector('.object-detail-materials-band');
  const rows=[...host.querySelectorAll('[data-material-preview]')];
  const groups=[...host.querySelectorAll('.object-detail-material-group')];
  const base=row=>JSON.parse(row.dataset.materialPreview);
  const known=rows.filter(row=>base(row).total!=null);
  const original=known.reduce((sum,row)=>sum+Number(base(row).total),0);
  const main=host.querySelector('[data-material-section-total]');
  const precise=main.dataset.overheadMaterialCost!==undefined?Number(main.dataset.overheadMaterialCost):original;
  const grouped=groups.reduce((sum,group)=>{
   const raw=group.querySelector('[data-material-group-total]').dataset.materialGroupCost;
   return sum+(raw!==''?Number(raw):0);
  },0);
  return {precise,grouped,rows:rows.length,visibleGroups:groups.filter(g=>!g.hidden).map(g=>g.dataset.materialGroupKey),
   misrouted:rows.filter(row=>row.closest('[data-material-group-key]')?.dataset.materialGroupKey!==row.dataset.materialGroup).length};
 });
 assert.equal(value.misrouted,0,'Receipts keep each material row inside its category');
 assert(Math.abs(value.precise-value.grouped)<0.000001,JSON.stringify(value));
 return value;
}

export async function checkMaterialGroupDisclosures(core,frame){
 const host=core.locator('.object-detail-materials-band');
 const groups=host.locator('.object-detail-material-group');
 assert.equal(await groups.count(),6,'Four standard groups, conditional Metal and conditional untyped legacy group');
 assert.equal(await groups.locator('details').count(),0,'Exactly one new category level');
 assert.equal(await groups.evaluateAll(nodes=>nodes.every(n=>!n.open)),true,'Categories start collapsed');
 const presentation=await checkLaborMaterialPresentation(core,frame);
 const before=readFileSync(statePath('browser-journal'),'utf8');
 const total=await host.locator('[data-material-section-total]').innerText();
 const visible=await host.locator('.object-detail-material-group:not([hidden])').all();
 assert(visible.length>0);
 for(const group of visible.slice(0,2))await clickDisclosure(group.locator(':scope > summary'));
 const open=await groups.evaluateAll(nodes=>nodes.filter(n=>n.open).map(n=>n.dataset.materialGroupKey));
 await clickDisclosure(host.locator(':scope > summary'));
 await clickDisclosure(host.locator(':scope > summary'));
 assert.deepEqual(await groups.evaluateAll(nodes=>nodes.filter(n=>n.open).map(n=>n.dataset.materialGroupKey)),open,'Parent collapse retains child disclosure states');
 const first=visible[0];
 await first.locator(':scope > summary').press('Enter');
 assert.equal(await first.evaluate(n=>n.open),false);
 await first.locator(':scope > summary').press('Enter');
 assert.equal(await first.evaluate(n=>n.open),true);
 assert.equal(await host.locator('[data-material-section-total]').innerText(),total);
 assert.equal(readFileSync(statePath('browser-journal'),'utf8'),before,'Disclosure does not rerun/read/write');
 const receipt=await checkMaterialGroupTotals(frame);
 for(const group of visible)if(await group.evaluate(n=>n.open))await clickDisclosure(group.locator(':scope > summary'));
 return {...receipt,localToggle:true,parentRetainsChild:true,keyboard:true,presentation};
}


async function checkLaborMaterialPresentation(core,frame){
 const labor=core.locator('[data-cost-band="labor"]');
 const wasOpen=await labor.evaluate(n=>n.open);
 if(!wasOpen)await clickDisclosure(labor.locator(':scope > summary'));
 const result=await frame.evaluate(()=>{
  const material=document.querySelector('.object-detail-material-group:not([hidden]) > summary');
  const labor=document.querySelector('.object-detail-labor-table .object-detail-work-row > summary');
  const read=summary=>{
   const title=summary.querySelector('.object-detail-cost-title');
   const value=summary.querySelector('[data-labor-column="total"] .object-detail-cost-value') || summary.querySelector('.object-detail-cost-value');
   const css=n=>{const s=getComputedStyle(n);return Object.fromEntries(['fontFamily','fontSize','fontWeight','lineHeight','letterSpacing','textTransform','color'].map(k=>[k,s[k]]));};
   const t=getComputedStyle(title),a=getComputedStyle(title,'::before'),r=value.parentElement.getBoundingClientRect();
   return {title:css(title),value:css(value),height:summary.getBoundingClientRect().height,
    padding:[t.paddingLeft,t.paddingRight,t.paddingTop,t.paddingBottom],
    background:getComputedStyle(summary).backgroundColor,
    arrow:Object.fromEntries(['content','fontSize','width','height','marginRight','color','transform'].map(k=>[k,a[k]])),
    totalAxis:r.x+r.width/2};
  };
  return {material:read(material),labor:read(labor),ungrouped:document.querySelectorAll('.object-detail-material-ungrouped').length};
 });
 for(const key of ['title','value','height','padding','background','arrow'])assert.deepEqual(result.material[key],result.labor[key],key+' must use the Labor presentation: '+JSON.stringify(result));
 assert.equal(result.material.height,42);
 assert.equal(result.material.title.textTransform,'uppercase');
 assert.equal(result.ungrouped,0,'Every row belongs to a disclosure category');
 assert(Math.abs(result.material.totalAxis-result.labor.totalAxis)<1,JSON.stringify(result));
 if(!wasOpen)await clickDisclosure(labor.locator(':scope > summary'));
 return result;
}
