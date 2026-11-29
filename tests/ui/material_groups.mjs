import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {statePath} from './support.mjs';

export async function checkMaterialGroupTotals(frame) {
 const value=await frame.evaluate(()=>{
  const host=document.querySelector('.object-detail-materials-band');
  const rows=[...host.querySelectorAll('[data-material-preview]')];
  const groups=[...host.querySelectorAll('.object-detail-material-group')];
  const legacy=rows.filter(row=>row.dataset.materialGroup==='other');
  const base=row=>JSON.parse(row.dataset.materialPreview);
  const known=rows.filter(row=>base(row).total!=null);
  const original=known.reduce((sum,row)=>sum+Number(base(row).total),0);
  const main=host.querySelector('[data-material-section-total]');
  const precise=main.dataset.overheadMaterialCost!==undefined?Number(main.dataset.overheadMaterialCost):original;
  const grouped=groups.reduce((sum,group)=>{
   const raw=group.querySelector('[data-material-group-total]').dataset.materialGroupCost;
   return sum+(raw!==''?Number(raw):0);
  },0)+legacy.reduce((sum,row)=>sum+Number(base(row).total||0),0);
  return {precise,grouped,rows:rows.length,visibleGroups:groups.filter(g=>!g.hidden).map(g=>g.dataset.materialGroupKey),
   misrouted:rows.filter(row=>row.dataset.materialGroup!=='other'&&row.closest('[data-material-group-key]')?.dataset.materialGroupKey!==row.dataset.materialGroup).length};
 });
 assert.equal(value.misrouted,0,'Receipts keep each material row inside its category');
 assert(Math.abs(value.precise-value.grouped)<0.000001,JSON.stringify(value));
 return value;
}

export async function checkMaterialGroupDisclosures(core,frame){
 const host=core.locator('.object-detail-materials-band');
 const groups=host.locator('.object-detail-material-group');
 assert.equal(await groups.count(),5,'Four standard groups and conditional structural Metal');
 assert.equal(await groups.locator('details').count(),0,'Exactly one new category level');
 assert.equal(await groups.evaluateAll(nodes=>nodes.every(n=>!n.open)),true,'Categories start collapsed');
 const before=readFileSync(statePath('browser-journal'),'utf8');
 const total=await host.locator('[data-material-section-total]').innerText();
 const visible=await host.locator('.object-detail-material-group:not([hidden])').all();
 assert(visible.length>0);
 for(const group of visible.slice(0,2))await group.locator(':scope > summary').click();
 const open=await groups.evaluateAll(nodes=>nodes.filter(n=>n.open).map(n=>n.dataset.materialGroupKey));
 await host.locator(':scope > summary').click();
 await host.locator(':scope > summary').click();
 assert.deepEqual(await groups.evaluateAll(nodes=>nodes.filter(n=>n.open).map(n=>n.dataset.materialGroupKey)),open,'Parent collapse retains child disclosure states');
 const first=visible[0];
 await first.locator(':scope > summary').press('Enter');
 assert.equal(await first.evaluate(n=>n.open),false);
 await first.locator(':scope > summary').press('Enter');
 assert.equal(await first.evaluate(n=>n.open),true);
 assert.equal(await host.locator('[data-material-section-total]').innerText(),total);
 assert.equal(readFileSync(statePath('browser-journal'),'utf8'),before,'Disclosure does not rerun/read/write');
 const receipt=await checkMaterialGroupTotals(frame);
 for(const group of visible)if(await group.evaluate(n=>n.open))await group.locator(':scope > summary').click();
 return {...receipt,localToggle:true,parentRetainsChild:true,keyboard:true};
}
