import {clickDisclosure} from './disclosure.mjs';
import { mkdirSync } from 'node:fs';
import assert from 'node:assert/strict';
import { resolve, join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const stateDir = resolve(process.env.COSTERLY_UI_STATE_DIR || '.ui-artifacts/state');
export const reportDir = resolve(process.env.COSTERLY_UI_REPORT_DIR || '.ui-artifacts/browser');
mkdirSync(stateDir, { recursive: true });
mkdirSync(reportDir, { recursive: true });
export const statePath = name => join(stateDir, name);
export const reportPath = name => join(reportDir, name);
export const fixturePath = name => fileURLToPath(new URL('./fixtures/' + name, import.meta.url));

export async function checkInputAxes(core){
 const audit=await core.locator('body').evaluate(body=>[...body.querySelectorAll(
  'input:not([type="checkbox"]):not([type="radio"]):not([type="file"]):not([type="range"]):not([type="hidden"]), textarea, select, [contenteditable="true"][role="textbox"]'
 )].flatMap(node=>{
  const box=node.getBoundingClientRect(),style=getComputedStyle(node);
  if(box.width<12||box.height<10||style.visibility==='hidden')return [];
  const field=node.getAttribute('aria-label')||node.dataset.field||node.name||node.className;
  const formattedProfileNumber=node.closest('.st-key-company_profile_tab') &&
   (/\((m|mm|t|kW|°C)\)\s*\*?$|wage|^operator rate|^(monthly salary|employment factor|total monthly cost|hourly rate|average hours per month|total hourly cost)$|^(source )?price \(/i.test(field));
  const centered=Boolean(node.matches('select,input[type="number"],[inputmode="numeric"],[inputmode="decimal"],[aria-label="QTY"]')||formattedProfileNumber);
  const result={field,align:style.textAlign,centered};
  if(node.isContentEditable&&node.textContent.trim()){
   const range=document.createRange();range.selectNodeContents(node);const text=range.getBoundingClientRect();
   const expectedX=centered?box.x+box.width/2:box.x+parseFloat(style.paddingLeft)+parseFloat(style.borderLeftWidth);
   result.x=Math.abs((centered?text.x+text.width/2:text.x)-expectedX);
   result.y=Math.abs(text.y+text.height/2-box.y-box.height/2);
  } else if(['INPUT','SELECT'].includes(node.tagName)){
   result.paddingX=Math.abs(parseFloat(style.paddingLeft)-parseFloat(style.paddingRight));
   result.paddingY=Math.abs(parseFloat(style.paddingTop)-parseFloat(style.paddingBottom));
  }
  return [result];
 }));
 for(const field of audit){
  assert.equal(field.align,field.centered?'center':'left',JSON.stringify(field));
  if(field.x!=null)assert.ok(field.x<1&&field.y<2,JSON.stringify(field));
  if(field.paddingX!=null)assert.ok(field.paddingX<1&&field.paddingY<1,JSON.stringify(field));
 }
 return audit.length;
}
export const chromeOptions = { headless: true, ...(process.env.COSTERLY_CHROME ? { executablePath: process.env.COSTERLY_CHROME } : {}) };

// V3.2: actions follow content at every zoom. Retain26px clearance at scroll end;
// short pages may leave unused viewport below, never between business content/actions.
export async function checkClosingGap(frame,selector){
 await frame.locator(selector).waitFor({state:selector==='.object-detail-page-end'?'attached':'visible'});
 await frame.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 const result=await frame.evaluate(async selector=>{
  // A viewport resize can update innerHeight before the scroll container is
  // laid out. Measure the promised scroll end, not a stale pre-resize offset.
  await new Promise(requestAnimationFrame);
  const main=document.querySelector('[data-testid="stMain"]');
  main.scrollTop=main.scrollHeight;await new Promise(requestAnimationFrame);
  if(main.scrollHeight-main.clientHeight-main.scrollTop>1){
   main.scrollTop=main.scrollHeight;await new Promise(requestAnimationFrame);
  }
  const node=document.querySelector(selector),rect=node.getBoundingClientRect();
  const previous=selector.includes('file_review')?'.st-key-file_review_missing_card':selector.includes('objects_actions')?'.objects-pricing-summary':'.object-detail-overhead-band';
  const content=document.querySelector(previous).getBoundingClientRect();
  const closing=selector.includes('object-detail')?document.querySelector('.object-detail-page-end').getBoundingClientRect():rect;
  const result={gap:innerHeight-46-rect.bottom,bottom:rect.bottom,height:innerHeight,
   scrollable:main.scrollHeight-main.clientHeight>1,remainingScroll:main.scrollHeight-main.clientHeight-main.scrollTop,contentGap:closing.top-content.bottom};
  main.scrollTop=0;await new Promise(requestAnimationFrame);return result;
 },selector);
 if((result.scrollable&&Math.abs(result.gap-26)>2)||result.gap<24||result.contentGap<0||result.contentGap>=100||
    (selector.includes('file_review')&&Math.abs(result.contentGap-28)>2))
  throw new Error('Closing content/Privacy gap '+JSON.stringify({selector,...result}));
 return result;
}


// V4.3 retains all previous business checks inside explicitly opened categories.
export async function expandMaterials(core, keys=null) {
 const band=core.locator('.object-detail-materials-band');
 if(!await band.evaluate(node=>node.open))await clickDisclosure(band.locator(':scope > summary'));
 const groups=keys?keys.map(key=>band.locator(`[data-material-group-key="${key}"]`))
   :await band.locator('.object-detail-material-group:not([hidden])').all();
 for(const group of groups){
  await group.waitFor({state:'visible'});
  if(!await group.evaluate(node=>node.open))await clickDisclosure(group.locator(':scope > summary'));
 }
}

// V4.5: one role contract across the three existing workflow action bars.
export async function checkWorkflowActionTypography(core,screen){
 const selector={file_review:'.st-key-file_review_actions',objects:'.st-key-objects_actions',object_detail:'.object-detail-footer-actions'}[screen];
 if(!selector)return null;
 const bar=core.locator(selector);await bar.waitFor();
 const rows=await bar.locator('button,a').evaluateAll(async nodes=>{
  nodes.forEach(n=>getComputedStyle(n).backgroundColor);
  await Promise.allSettled(nodes.flatMap(n=>n.getAnimations({subtree:true})).map(animation=>animation.finished));
  return nodes.filter(n=>n.getClientRects().length).map(n=>{
  const s=getComputedStyle(n.querySelector('p')||n);
  return {text:n.textContent.trim(),primary:n.matches('[kind="primary"],.object-detail-footer-button--primary'),font:s.fontFamily,size:s.fontSize,weight:s.fontWeight,case:s.textTransform,bg:getComputedStyle(n).backgroundColor};
 });});
 assert.equal(rows.length,screen==='file_review'?2:3,JSON.stringify({screen,rows}));
 for(const r of rows){
  assert.match(r.font,/IBM Plex Mono/,JSON.stringify({screen,r}));assert.equal(r.size,'16px');
  assert.equal(r.weight,r.primary?'700':'400',JSON.stringify({screen,r}));
  assert.equal(r.case,r.primary?'uppercase':'none',JSON.stringify({screen,r}));
  if(['CONTINUE TO PROJECT','SAVE PROJECT','APPROVE'].includes(r.text))assert.ok(['rgb(128, 73, 198)','rgb(111, 60, 180)'].includes(r.bg),JSON.stringify({screen,r}));
 }
 return rows;
}
export async function checkHeaderButtonTypography(core,baseline=null){
 const rows=await core.locator('[class*="st-key-costerly_header_controls"] button').evaluateAll(nodes=>nodes.filter(n=>n.getClientRects().length&&n.innerText.trim()).map(n=>{
  const s=getComputedStyle(n.querySelector('p')||n);return {text:n.innerText,font:s.fontFamily,size:s.fontSize,weight:s.fontWeight,case:s.textTransform};
 }).filter(n=>parseFloat(n.size)>0));
 assert.ok(rows.length);assert.ok(rows.every(n=>!n.font.includes('IBM Plex Mono')),JSON.stringify(rows));
 const reference=(baseline||rows)[0];
 for(const r of rows)for(const key of ['font','size','weight','case'])assert.equal(r[key],reference[key],JSON.stringify({reference,r}));
 return rows;
}


// Compare the SVG's visible artwork with the real content axis, preserving
// the established mark-to-title spacing rather than measuring its empty artboard.
export async function checkBrandAlignment(core,screen){
 const result=await core.locator(screen==='profile'?'.company-profile-heading':screen==='projects'?'.projects-title':screen==='object'?'.object-detail-title.workflow-title':'.post-upload-shell:has(> #costerly-file-review-screen-active) h1').first().evaluate(async(node,screen)=>{
  await document.fonts.ready;
  const section=screen==='profile'||screen==='projects';
  const image=node.querySelector(section?'.costerly-section-mark svg':'.workflow-title-mark img');
  const title=node.querySelector(section?'h1':'.workflow-title-text');
  const r=image.getBoundingClientRect(),text=title.getBoundingClientRect();
  const axis=screen==='profile'?document.querySelector('.st-key-company_metrics_card'):screen==='object'?document.querySelector('.object-detail-header-card'):screen==='projects'?document.querySelector('.projects-table-card'):document.querySelector('.file-review-summary-card-marker').closest('[data-testid="stVerticalBlock"]');
  const a=axis.getBoundingClientRect();
  const rail=node.closest('.st-key-costerly_screen_header_primary')?.querySelector('[class*="st-key-costerly_header_controls"]')?.getBoundingClientRect();
  return {inkLeft:r.left+r.width*19.4823/120,axis:a.left,gap:text.left-r.left-r.width*105/120,
   expectedGap:section?8+r.width*15/120:parseFloat(getComputedStyle(node).fontSize)*.4,
   titleTop:text.top, titleHeight:text.height, markTop:r.top, railTop:rail?.top};
 },screen);
 assert(Math.abs(result.inkLeft-result.axis)<1.1,JSON.stringify({screen,...result}));
 assert(Math.abs(result.gap-result.expectedGap)<1,JSON.stringify({screen,...result}));
 return result;
}
