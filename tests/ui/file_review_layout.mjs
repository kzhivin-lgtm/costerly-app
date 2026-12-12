import assert from 'node:assert/strict';
import {checkBrandAlignment, statePath} from './support.mjs';
import {createRequire} from 'node:module';
import {existsSync,readFileSync} from 'node:fs';
const {rank}=createRequire(import.meta.url)('../../ui/file_review_autocomplete.js');
const projects=[{id:'latin',name:'Tverskaya'},{id:'cyrillic',name:'Тверская'}];
for(const query of ['T','TV','TVD','Т','ТВ','Ему'])assert.equal(rank(query,projects).length,2,query);
assert.equal(rank('TVDX',projects).length,0,'A second incorrect character exhausts the one-error budget');


export async function checkFileReviewLayout(core, frame, width) {
  await core.getByRole('button',{name:'ADD DETAILS',exact:true}).waitFor();
  for(const name of ['Project name','Partner','Client','QTY']) await core.getByRole('textbox',{name,exact:true}).waitFor();
  await core.locator('.file-review-timing-row').waitFor();
  for(const name of ['Project name','Partner','Client'])assert.equal(await core.getByRole('textbox',{name,exact:true}).getAttribute('autocomplete'),'off');
  assert.equal(await core.getByRole('textbox',{name:'Object name',exact:true}).first().evaluate(n=>getComputedStyle(n).textAlign),'left');
  assert.equal(await core.getByRole('textbox',{name:'QTY',exact:true}).first().evaluate(n=>getComputedStyle(n).textAlign),'center');
  await checkBrandAlignment(core,'file_review');
  const geometry=await frame.evaluate(async()=>{
    await document.fonts.ready;
    await new Promise(requestAnimationFrame);
    const box=n=>{const r=n.getBoundingClientRect();return{x:r.x,y:r.y,width:r.width,height:r.height,bottom:r.bottom,right:r.right};};
    const rows=[...document.querySelectorAll('[class*="st-key-file_review_metadata_row_"]')];
    const inputs=rows.map(row=>box(row.querySelector('[data-testid="stTextInputRootElement"], [data-baseweb="input"]')));
    const labels=rows.map(row=>box(row.querySelector('.file-review-label')));
    const preview=box(document.querySelector('.file-review-preview-box, .file-review-preview-placeholder'));
    const main=box(document.querySelector('[class*="st-key-file_review_object_main_"]'));
    const buttons=[...document.querySelectorAll('button')];
    const ignore=box(buttons.find(n=>n.innerText==='IGNORE'));
    const detailsButton=buttons.find(n=>n.innerText==='ADD DETAILS');
    const searchButton=buttons.find(n=>n.innerText==='SEARCH AGAIN');
    const details=box(detailsButton);
    const search=box(searchButton);
    const appearance=n=>{const s=getComputedStyle(n);return [s.fontFamily,s.fontSize,s.fontWeight,s.color,s.backgroundColor,s.border,s.borderRadius,s.opacity,s.cursor];};
    const qty=box(document.querySelector('input[aria-label="QTY"]').closest('[data-testid="stTextInputRootElement"], [data-baseweb="input"]'));
    const metadata=document.querySelector('.file-review-meta-summary');
    const timing=document.querySelector('.file-review-timing-row');
    const summary=document.querySelector('.file-review-summary-card-marker').closest('[data-testid="stVerticalBlock"]');
    return {inputs,labels,preview,main,ignore,details,search,qty,
      disabledAppearances:[appearance(detailsButton),appearance(searchButton)],
      nativeSearch:!!searchButton.closest('[data-testid="stButton"]'),
      metadata:box(metadata), timing:box(timing), summary:box(summary),
      markerSize:getComputedStyle(metadata,'::before').fontSize,
      overflow:document.documentElement.scrollWidth>innerWidth,
      timingText:timing.textContent,
      forecast:timing.querySelector('[data-costerly-total-lap]').getAttribute('data-costerly-forecast-seconds'),
      hasDivider:!!summary.querySelector('.file-review-divider')};
  });
  const near=(a,b,message)=>assert(Math.abs(a-b)<1,`${message}: ${a}, ${b}`);
  assert(!geometry.overflow);
  assert(!geometry.hasDivider);
  if(width>540){
    near(geometry.inputs[1].y-geometry.inputs[0].bottom,16,'Metadata row gap');
    near(geometry.inputs[2].y-geometry.inputs[1].bottom,16,'Metadata row gap');
    for(let i=0;i<3;i++)near(geometry.labels[i].y+geometry.labels[i].height/2,geometry.inputs[i].y+geometry.inputs[i].height/2,'Caption center');
    assert(geometry.preview.right<geometry.main.x);
    near(geometry.preview.y+geometry.preview.height/2,geometry.main.y+geometry.main.height/2,'Preview center');
    near(geometry.summary.bottom-geometry.timing.bottom-1,24,'Dashboard closing padding');
  } else {
    near(geometry.labels[1].y-geometry.inputs[0].bottom,16,'Mobile metadata row gap');
    near(geometry.labels[2].y-geometry.inputs[1].bottom,16,'Mobile metadata row gap');
  }
  near(geometry.preview.width,145,'Saved preview width');
  near(geometry.preview.height,145,'Saved preview height');
  near(geometry.ignore.width,144,'Compact Ignore');
  near(geometry.details.width,geometry.ignore.width,'Matching Add details width');
  near(geometry.details.height,geometry.ignore.height,'Matching Add details height');
  near(geometry.ignore.height,46,'Matching control height');
  near(geometry.search.width,geometry.details.width,'Same Search/Add details width');
  near(geometry.search.height,geometry.details.height,'Same Search/Add details height');
  assert.deepEqual(geometry.disabledAppearances[0],geometry.disabledAppearances[1]);
  assert.equal(geometry.disabledAppearances[0].at(-1),'not-allowed');
  assert(geometry.nativeSearch,'Search again uses the same native button');
  near(geometry.qty.width,96,'Compact QTY');
  near(geometry.timing.y-geometry.metadata.bottom,12,'Compact Metadata/dashboard gap');
  assert.equal(geometry.markerSize,'28px');
  assert(!geometry.timingText.includes('background') && !geometry.timingText.includes('(F'));
  assert(geometry.timingText.includes('Naming') && geometry.timingText.includes('48s'));
  assert.equal(geometry.forecast,null,'Retired forecast stays out of the DOM');
  assert.equal(await core.getByRole('textbox',{name:'Project name',exact:true}).inputValue(),'Unknown');
  assert.equal(await core.getByRole('textbox',{name:'Partner',exact:true}).inputValue(),'Unknown');
  assert.equal(await core.getByRole('textbox',{name:'Client',exact:true}).inputValue(),'Unknown');
  assert(await core.getByRole('button',{name:'ADD DETAILS',exact:true}).isDisabled());
  assert(await core.getByRole('button',{name:'SEARCH AGAIN',exact:true}).isDisabled());
  const renderId=await core.locator('[data-costerly-render-id]').last().getAttribute('data-costerly-render-id');
  const disclosure=core.locator('.file-review-meta-summary');
  await disclosure.click();
  assert(await core.locator('.file-review-meta-details').evaluate(n=>n.open));
  await disclosure.click();
  assert.equal(await core.locator('[data-costerly-render-id]').last().getAttribute('data-costerly-render-id'),renderId,'Disclosure is local, without a rerun');
  const metadataPath=statePath('project-metadata.json');
  const before=existsSync(metadataPath)?readFileSync(metadataPath,'utf8'):null;
  for(const name of ['Project name','Partner','Client']) {
    const field=core.getByRole('textbox',{name,exact:true});
    await field.click();assert.equal(await field.inputValue(),'','Clicking the Unknown default starts an empty editor');
    await field.press('Tab');assert.equal(await field.inputValue(),'Unknown','Empty blur restores the value');
    await field.focus();await field.fill('Cancelled draft');await field.press('Escape');
    assert.equal(await field.inputValue(),'Unknown','Escape restores the prior canonical value');
  }
  assert.equal(existsSync(metadataPath)?readFileSync(metadataPath,'utf8'):null,before,'Cancellation performs no metadata write');
  const project=core.getByRole('textbox',{name:'Project name',exact:true});
  await project.focus();
  for(const query of ['T','TV','TVD','Т','Ему']) {
    await project.fill(query);
    await core.locator('#costerly-file-review-options').getByRole('option',{name:'Tverskaya',exact:true}).waitFor();
    assert.equal(await core.locator('#costerly-file-review-options').getByRole('option',{name:'Тверская',exact:true}).count(),0,'Other-parent projects remain hidden');
  }
  await project.fill('TVDX');assert.equal(await core.locator('#costerly-file-review-options').count(),0);
  await project.press('Escape');assert.equal(await project.inputValue(),'Unknown');
  async function acknowledgedProjectName(value) {
    // A native metadata commit has no navigation cover. Observe its actual
    // server receipt, completed Streamlit render, visible value and persistence.
    await frame.waitForFunction(value=>{
      const marker=[...document.querySelectorAll('[data-file-review-suggestions]')].reverse()
        .find(n=>!n.closest('[data-stale="true"]'));
      const ack=JSON.parse(marker?.dataset.fileReviewSuggestions||'{}')._fixture_metadata_ack;
      const input=document.querySelector('input[aria-label="Project name"]');
      return ack?.project_name===value && input?.value===value &&
        document.querySelector('.stApp')?.getAttribute('data-test-script-state')==='notRunning' &&
        !document.querySelector('[data-stale="true"]');
    },value);
    assert.equal(await project.inputValue(),value);
    assert.equal(JSON.parse(readFileSync(metadataPath,'utf8')).project_name,value,'Metadata is durably committed');
  }
  await project.focus();await project.fill('T');
  await core.locator('#costerly-file-review-options').getByRole('option',{name:'Tverskaya',exact:true}).click();
  await acknowledgedProjectName('Tverskaya');
  assert.equal(await project.inputValue(),'Tverskaya','Explicit option commits the canonical name');
  await project.focus();assert.equal(await project.inputValue(),'Tverskaya','A saved name remains editable in place');
  await project.press('Home');await project.press('ArrowRight');await project.press('X');
  assert.equal(await project.inputValue(),'TXverskaya','A real name can be edited at the caret');
  await project.press('Escape');assert.equal(await project.inputValue(),'Tverskaya','Escape restores a real name');
  await project.focus();await project.fill('');await project.press('Tab');
  assert.equal(await project.inputValue(),'Tverskaya','An empty blur restores the previous real name');
  await project.focus();await project.fill('Unknown');await project.press('Enter');
  await acknowledgedProjectName('Unknown');
  return geometry;
}
