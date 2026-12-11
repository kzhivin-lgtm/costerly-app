import assert from 'node:assert/strict';
import {writeFileSync,rmSync,readFileSync} from 'node:fs';
import {statePath,reportPath} from './support.mjs';

export async function checkLateProjectNaming(browser){
 for(const file of ['object-names.json','objects-prices.json','object-quantities.json','release-project-naming'])rmSync(statePath(file),{force:true});
 writeFileSync(statePath('scenario.json'),JSON.stringify({objects_v2:true,late_project_naming:true}));
 const page=await browser.newPage({viewport:{width:1440,height:1000}});page.setDefaultTimeout(15000);
 await page.goto('http://127.0.0.1:8798/');await page.locator('iframe.is-ready').waitFor();
 const core=page.frameLocator('#costerly-app-frame');
 await core.getByRole('button',{name:'Last Estimate',exact:true}).click();
 await core.locator('[data-costerly-screen="file_review"][data-costerly-render-id]').waitFor({state:'attached'});
 await core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 assert.equal(await core.getByRole('textbox',{name:'Object name',exact:true}).inputValue(),'Object 1');
 await core.getByRole('button',{name:/^continue to project$/i}).click();
 const name=core.locator('[data-object-key="object-001"] .objects-pricing-name');await name.waitFor();
 assert.equal(await name.innerText(),'Object 1');
 const price=core.locator('[data-object-key="object-001"] .objects-pricing-price-input');
 await price.click();await price.fill('1751');
 writeFileSync(statePath('release-project-naming'),'released');
 await core.getByText('Late Named Bench',{exact:true}).waitFor();
 assert.equal((await price.innerText()).replace(/[^0-9]/g,''),'1751','Naming preserves the active price edit');
 assert.equal(await price.evaluate(n=>n===document.activeElement),true,'Naming preserves input focus');
 const saved=page.waitForResponse(r=>r.url().includes('rfq_estimate_pricing_overrides')&&r.request().method()==='POST');
 await price.press('Tab');assert.equal((await saved).status(),204);
 assert.equal(JSON.parse(readFileSync(statePath('objects-prices.json'))).find(r=>r.object_key==='object-001').value,1751);
 assert.equal(readFileSync(statePath('browser-journal'),'utf8').split('late-naming-terminal-read').length-1,1);
 await page.screenshot({path:reportPath('late-project-naming.png'),fullPage:true});
 await page.close();return {lateNames:true,fastContinue:true,activePricePreserved:true,focusPreserved:true,oneTerminalRead:true};
}


export async function checkFastManualProjectNaming(browser){
 for(const file of ['object-names.json','objects-prices.json','object-quantities.json'])rmSync(statePath(file),{force:true});
 writeFileSync(statePath('scenario.json'),JSON.stringify({objects_v2:true}));
 const page=await browser.newPage({viewport:{width:1440,height:1000}});page.setDefaultTimeout(15000);
 await page.goto('http://127.0.0.1:8798/');await page.locator('iframe.is-ready').waitFor();
 const core=page.frameLocator('#costerly-app-frame');
 await core.getByRole('button',{name:'Last Estimate',exact:true}).click();
 await core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 const field=core.getByRole('textbox',{name:'Object name',exact:true});
 await field.fill('Kitchen cabinet');
 // No Tab, blur wait or separate acknowledgement before this real click.
 await core.getByRole('button',{name:/^continue to project$/i}).click();
 await core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 assert.equal(await core.locator('[data-object-key="object-001"] .objects-pricing-name').innerText(),'Kitchen Cabinet');
 await core.getByRole('button',{name:'Back to File Review',exact:true}).click();
 await core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
 assert.equal(await core.getByRole('textbox',{name:'Object name',exact:true}).inputValue(),'Kitchen Cabinet');
 assert.equal(JSON.parse(readFileSync(statePath('object-names.json')))['object-001'],'Kitchen cabinet');
 await page.screenshot({path:reportPath('fast-manual-project-name.png'),fullPage:true});
 await page.close();return {noTab:true,projectName:true,persisted:true,reopened:true};
}
