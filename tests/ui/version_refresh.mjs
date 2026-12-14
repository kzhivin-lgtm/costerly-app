// Real wrapper/controller/auth component, with synthetic screen markup only.
import { reportPath, fixturePath, chromeOptions } from './support.mjs';
import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { chromium } from 'playwright';
const source=readFileSync('cloudflare/index.html','utf8');
const initialBuild=source.match(/const BUILD_VERSION = "([^"]+)"/)[1];
const controller=readFileSync('ui/workflow_transition.js','utf8');
const auth=readFileSync('ui/browser_session_component/index.html','utf8').replace('<script src="session_storage.js"></script>','<script>'+readFileSync('ui/browser_session_component/session_storage.js','utf8')+'</script>');
const legacy=readFileSync(fixturePath('legacy_wrapper.html'),'utf8');
let serverBuild=initialBuild, publishedBuild=initialBuild, scenario='matching', screen='upload', deliveries=0, versionReads=0;
const coreServer=createServer((req,res)=>{
 if(req.url==='/auth')return res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(auth);
 const legacyCore=scenario==='old_core_wait'||(scenario==='old_core'&&deliveries===1);
 const trace=new URL(req.url,'http://127.0.0.1:8796').searchParams.get('obs_trace');
 const markup=`<!doctype html><body><div id="content"></div><iframe id="auth" src="/auth" hidden></iframe><script>
 ${controller}
 let sequence=0; window.acceptedUploads=0;window.coreLegacy=${JSON.stringify(legacyCore)};
 addEventListener('change',e=>{if(e.target.type==='file'){acceptedUploads++;top.postMessage({type:'costerly:rfq-upload-selected',source:'input-change',cycleId:'fixture-cycle'},'*');}});
 window.restoredSession=undefined;
 addEventListener('message',e=>{
  if(e.source===document.querySelector('#auth').contentWindow&&e.data.type==='streamlit:setComponentValue')
   window.restoredSession=JSON.parse(e.data.value).session;
 });
 const authArgs=args=>document.querySelector('#auth').contentWindow.postMessage({type:'streamlit:render',args},location.origin);
 window.storeAuth=session=>authArgs({action:'store',session});
 document.querySelector('#auth').onload=()=>authArgs({action:'read',requestId:'restore'});
 window.render=(screen,build=${JSON.stringify(serverBuild)})=>{
  const id='ready-'+(++sequence);
  const keep=document.querySelector('[data-costerly-screen]')?.dataset.costerlyScreen===screen;
  if(!keep)document.querySelector('#content').innerHTML='<div class="stApp"><div class="st-key-costerly_header_controls"><button>New Estimate</button></div>'+
    '<div data-costerly-render-id="'+id+'" data-costerly-screen="'+screen+'"></div>'+
    (screen==='upload'?'<div class="upload-screen__hero">Upload</div><div data-testid="stFileUploader"><input type="file"><div data-testid="stFileUploaderDropzone">Drop file</div></div>':
     screen==='object_detail'?'<div class="object-detail-title">Object</div><div class="object-detail-final"></div><div class="object-detail-footer-actions"></div><input id="draft" value="saved">':'<div id="processing">Calculating</div>')+'</div>';
  document.querySelector('[data-costerly-render-id]').dataset.costerlyRenderId=id;
  const receipt={type:'costerly:app-ready',traceId:${JSON.stringify(trace)},runId:id,screen,
   metrics:{server_build_version:window.coreLegacy?'previous-core':build},route:{},workflowNavigationProtocol:1};
  if(!window.coreLegacy)receipt.versionRefreshSafe=['upload','login'].includes(screen);
  const workflow=window.__costerlyWorkflowTransition||workflowTransitionController(window,receipt.traceId,'test-source',receipt);
  if(!workflow.ready(receipt)){top.postMessage(receipt,'*');workflow.announceBuild(receipt);}
 };
 ${scenario==='delayed_ready'?'setTimeout(()=>render('+JSON.stringify(screen)+'),9000);':'render('+JSON.stringify(screen)+');'}
 </script>`;
 res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(markup);
});
const progressTraces=[];
const wrapperServer=createServer((req,res)=>{
 if(req.url==='/api/runtime-events'){
   let body='';
   req.on('data',chunk=>body+=chunk);
   req.on('end',()=>{
     const rows=JSON.parse(body);
     for (const row of rows) if(row.event_name==='browser.detection_progress') progressTraces.push(row);
     res.writeHead(202).end();
   });
   return;
 }
 if(req.url.startsWith('/api/'))return res.writeHead(202).end();
 if(new URL(req.url,'http://localhost').pathname==='/version.json'){versionReads++;return res.writeHead(scenario==='unavailable'?503:200,{'Content-Type':'application/json'}).end(JSON.stringify({build:publishedBuild}));}
 if(new URL(req.url,'http://localhost').pathname!=='/')return res.writeHead(204).end();
 deliveries++;
 const outdated=['forever','guard_failure'].includes(scenario)||(['stale','legacy'].includes(scenario)&&deliveries===1);
 let html=scenario==='legacy'&&outdated?legacy:source;
 html=html.replace(/const BUILD_VERSION = "[^"]+"/,`const BUILD_VERSION = "${outdated?initialBuild.replace(/-b([0-9]{14})-/,(_,v)=>'-b'+String(BigInt(v)-1n)+'-'):publishedBuild}"`)
  .replace('data-src="https://core.costerly.ai/?embed=true"','data-src="http://127.0.0.1:8796/?embed=true"');
 if(scenario==='no_ack')html=html.replace('event.data.workflowNavigationProtocol === 1','false');
 html=html.replace('<script>', '<script>window.fixtureWrapperBuild='+JSON.stringify(outdated?initialBuild.replace(/-b([0-9]{14})-/,(_,v)=>'-b'+String(BigInt(v)-1n)+'-'):publishedBuild)+';</script><script>');
 res.writeHead(200,{'Content-Type':'text/html','Cache-Control':'no-store'}).end(html);
});
await Promise.all([new Promise(r=>coreServer.listen(8796,'127.0.0.1',r)),new Promise(r=>wrapperServer.listen(8797,'127.0.0.1',r))]);
const browser=await chromium.launch(chromeOptions), results=[];let lastPage=null;
const core=page=>page.frameLocator('#costerly-app-frame');
async function coreFrame(page){return (await page.locator('#costerly-app-frame').elementHandle()).contentFrame();}
async function ready(page){
 await page.locator('iframe.is-ready').waitFor();
 await core(page).locator('[data-costerly-render-id]').waitFor({state:'attached'});
}
async function matched(page){
 await page.waitForFunction(build=>window.fixtureWrapperBuild===build,publishedBuild);
 await ready(page);
}
const nextBuild=(n=1)=>initialBuild.replace(/-b([0-9]{14})-/,(_,stamp)=>'-b'+String(BigInt(stamp)+BigInt(n))+'-');
async function detect(page){
 await (await coreFrame(page)).evaluate(build=>render(document.querySelector('[data-costerly-screen]').dataset.costerlyScreen,build),serverBuild);
 await page.evaluate(()=>new Promise(requestAnimationFrame));
}
async function boot(mode='matching',initialScreen='upload'){
 scenario=mode;screen=initialScreen;deliveries=0;versionReads=0;serverBuild=publishedBuild=initialBuild;
 const page=await browser.newPage();lastPage=page;page.setDefaultTimeout(10000);
 page.on('pageerror',e=>{throw e;});
 if(mode==='guard_failure')await page.addInitScript(()=>{
  if(window!==top)return;
  const original=Storage.prototype.setItem;
  Storage.prototype.setItem=function(key,value){if(key==='costerly.deploy-refresh.v1')throw Error('storage blocked');return original.call(this,key,value);};
 });
 await page.goto('http://127.0.0.1:8797/');
 await core(page).locator('[data-costerly-render-id]').waitFor({state:'attached'});
 return page;
}
function passed(message){results.push(message);console.log('Passed scenario',results.length,message);}
// Use the actual Upload controller inside Core. Synthetic postMessage tests
// below cannot detect a missing producer after a Streamlit remount.
async function repeatedDrop() {
 const python = process.env.VIRTUAL_ENV ? resolve(process.env.VIRTUAL_ENV, 'bin/python') : resolve('.venv/bin/python');
 const fixture = JSON.parse(execFileSync(python, ['tests/ui/processing_fixture.py'], { encoding: 'utf8' }));
 const page = await boot();
 await matched(page);
 const frame = await coreFrame(page);
 await page.evaluate(() => {
   Object.defineProperty(document, 'hidden', {configurable:true, value:true});
   document.dispatchEvent(new Event('visibilitychange'));
   window.uploadCycles = [];
   addEventListener('message', ({data}) => {
     if (data?.type === 'costerly:rfq-upload-selected') window.uploadCycles.push(data.cycleId);
   });
 });
 for (const attempt of [1, 2, 3]) {
   await frame.evaluate(async ({script, attempt}) => {
     const root = document.querySelector('#content');
     root.innerHTML = '<div class="upload-screen-active"><section data-testid="stFileUploaderDropzone"><input type="file"></section></div><div id="stage"></div>';
     const guard = document.createElement('iframe');
     guard.hidden = true;
     await new Promise(resolve => {
       guard.onload = resolve;
       guard.srcdoc = script;
       root.appendChild(guard);
     });
     const files = new DataTransfer();
     files.items.add(new File(['offline'], 'upload-' + attempt + '.pdf', {type:'application/pdf'}));
     root.querySelector('section').dispatchEvent(new DragEvent('drop', {bubbles:true, dataTransfer:files}));
   }, {script:fixture.script, attempt});
   const shell = frame.locator('#costerly-upload-processing-shell');
   assert.equal(await shell.count(), 1, 'Missing immediate loading shell on drop ' + attempt);
   const stage = name => frame.evaluate(html => {
     document.querySelector('#stage').innerHTML = html;
     document.querySelector('#stage .post-upload-stage').dataset.processingStageStartedAtMs = String(Date.now());
   }, fixture.stages[name]);
   await stage('membership_review');
   await page.waitForFunction(() => />[1-9][0-9]?<\/text>/.test(decodeURIComponent(document.querySelector('link[rel="icon"]').href)));
   if (attempt === 1) {
     await stage('failed');
     await shell.waitFor({state:'detached'});
     await page.waitForFunction(() => decodeURIComponent(document.querySelector('link[rel="icon"]').href).includes('#D93025'));
   } else {
     if (attempt === 2) await stage('complete');
     await frame.evaluate(() => {
       document.querySelector('#stage').replaceChildren();
       document.querySelector('.upload-screen-active').remove();
       document.querySelector('#content').insertAdjacentHTML('beforeend',
         '<div id="costerly-file-review-screen-active"></div><div class="file-review-summary-card-marker" data-file-review-run-id="processing-run-1"></div>' +
         '<div class="file-review-detected-title" data-review-ready="processing-run-1" data-processing-run-token="processing-fixture-1">Items</div><div class="st-key-costerly_header_controls"><button>New Estimate</button><button>Profile</button></div>');
     });
     await shell.waitFor({state:'detached'});
     await page.waitForFunction(() => decodeURIComponent(document.querySelector('link[rel="icon"]').href).includes('#188038'));
   }
 }
 const cycles = await page.evaluate(() => window.uploadCycles);
 assert.equal(cycles.length, 3);
 assert.equal(new Set(cycles).size, 3);
 assert(cycles[0] && cycles[1] && cycles[0] !== cycles[1]);
 await page.close();
 passed('Repeated drops after remount send real progress, failure and matching success to the hidden tab');
}
try{
 await repeatedDrop();
 const tab = await boot('matching', 'processing');
 await matched(tab);
 const rfqFrame = await coreFrame(tab);
 const visibleTitle = await tab.title();
 async function visibility(hidden) {
   await tab.evaluate(value => {
     Object.defineProperty(document, 'hidden', {configurable:true, value});
     document.dispatchEvent(new Event('visibilitychange'));
   }, hidden);
 }
 await rfqFrame.evaluate(() => top.postMessage({type:'costerly:detection-progress', value:47}, '*'));
 await visibility(true);
 async function progress(value) {
   await tab.waitForFunction(({title,value}) => document.title === title &&
     decodeURIComponent(document.querySelector('link[rel="icon"]').href).includes('>'+value+'</text>'),
     {title:visibleTitle,value});
 }
 await progress(47);
 await visibility(false);
 assert.equal(await tab.title(), visibleTitle);
 await visibility(true);
 await rfqFrame.evaluate(() => top.postMessage({type:'costerly:detection-progress', value:65}, '*'));
 await progress(65);
 // Match the apartment trace: the correlated review DOM arrives without app-ready.
 const send = data => rfqFrame.evaluate(message => top.postMessage(message, '*'), data);
 await send({type:'costerly:rfq-upload-selected',cycleId:'apt'});
 const tick=value=>send({type:'costerly:detection-progress',cycleId:'apt',value});
 await tick(26);
 await progress(26);
 await send({type:'costerly:detection-progress',cycleId:'old',value:70});
 await tick(24);
 await tick(26);
 await visibility(false);
 await visibility(true);
 await progress(26);
 assert.ok(!progressTraces.some(row=>row.metadata.cycle_id==='apt'));
 await tab.waitForTimeout(80); await tick(99);
 await send({type:'costerly:detection-progress',cycleId:'old',value:'complete',runId:'old-run'});
 await progress(99);

 assert.ok(!progressTraces.some(row=>row.metadata.cycle_id==='apt'));
 const receipt=tab.waitForResponse(response=>response.url().endsWith('/api/runtime-events') &&
   response.request().postData()?.includes('apt-run'));
 await send({type:'costerly:detection-progress',cycleId:'apt',value:'complete',runId:'apt-run'});
 await receipt;
 const traces=progressTraces.filter(row=>row.metadata.cycle_id==='apt');
 assert.equal(traces.length,1);
 const trace=traces[0], meta=trace.metadata;
 assert.equal(meta.outcome,'complete');
 assert.equal(meta.server_run_id,'apt-run');
 assert.ok(Object.keys(meta).length<=30 && Object.values(meta).every(v=>String(v).length<=300));
 const slots=Array.from({length:10},(_,i)=>meta['p'+i*10+'_ms'].split(',')).flat();
 assert.equal(slots.length,100);
 assert.deepEqual(slots.flatMap((v,i)=>v?[i]:[]),[0,26,99]);
 assert.match(slots[26],/^\d+h$/);
 assert.match(meta.visibility_ms,/v,\d+h/);
 assert.equal(meta.longest_hold_ms,Math.max(parseInt(slots[26])-parseInt(slots[0]),
   parseInt(slots[99])-parseInt(slots[26]),trace.duration_ms-parseInt(slots[99])));
 assert.ok(meta.longest_hold_ms>=70);

 async function checkStatusIcon(color) {
   await tab.waitForFunction(({title,color}) => document.title === title &&
     decodeURIComponent(document.querySelector('link[rel="icon"]').href).includes('stroke="'+color+'"'),
     {title:visibleTitle,color});
 }
 await checkStatusIcon('#188038');
 await rfqFrame.evaluate(()=>render('processing'));
 await send({type:'costerly:detection-progress',cycleId:'apt',value:90});
 await checkStatusIcon('#188038');
 await visibility(false);
 await visibility(true);
 await rfqFrame.evaluate(build=>render('file_review',build),initialBuild);
 const favicon = () => tab.locator('link[rel="icon"]').first().getAttribute('href');
 assert.ok(!(await favicon()).startsWith('data:image/svg+xml,'), 'Acknowledged success must stay cleared');
 // A failed Processing receipt can immediately be followed by File Review.
 // Its red cross survives the handoff and is acknowledged only on return.
 await rfqFrame.evaluate(() => {
   top.postMessage({type:'costerly:rfq-upload-selected',cycleId:'next'}, '*');
   top.postMessage({type:'costerly:detection-progress',value:'failed'}, '*');
   render('file_review');
 });
 await checkStatusIcon('#D93025');
 await visibility(false);
 await visibility(true);
 assert.equal(await tab.title(), visibleTitle);
 await rfqFrame.evaluate(()=>render('objects'));
 for (const [value, suffix] of [['47','47%'], ['failed','#D93025'], ['12','12%'], ['complete','#188038']]) {
   await rfqFrame.evaluate(value=>top.postMessage({type:'costerly:calculation-progress',estimateId:'test',value},'*'),value);
   if(suffix.startsWith('#'))await checkStatusIcon(suffix);
   else await progress(parseInt(suffix,10));
 }
 await tab.close();
 passed("Background tab reports progress, success and failure for both stages");
 let delayed=await browser.newPage();lastPage=delayed;scenario='delayed_ready';deliveries=0;publishedBuild=serverBuild=initialBuild;
 await delayed.goto('http://127.0.0.1:8797/');
 assert.equal(await delayed.locator('#app-loading-mask').getAttribute('role'),'status');
 assert.equal(await delayed.locator('#app-loading-mask').innerText(),'Loading…');
 await delayed.waitForTimeout(8150);
 assert.equal(await delayed.locator('#app-loading-mask').getAttribute('class'),'app-loading-mask');
 assert.equal(await delayed.locator('iframe.is-ready').count(),0,'Eight elapsed seconds cannot uncover an unready app');
 await ready(delayed);assert.equal(await delayed.locator('#app-loading-mask').getAttribute('aria-hidden'),'true');
 await delayed.close();passed('Startup keeps visible shared loading feedback until actual ready, including beyond8s');
 let page=await boot();await matched(page);assert.equal(deliveries,1);
 let frame=await coreFrame(page);await frame.waitForFunction(()=>window.restoredSession!==undefined);
 const tokens={access_token:'synthetic-access',refresh_token:'synthetic-refresh',expires_at:4102444800};
 await frame.evaluate(tokens=>storeAuth(tokens),tokens);
 await frame.waitForFunction(()=>sessionStorage.getItem('costerly.supabase.session.v1'));
 scenario='stale';deliveries=0;
 await page.goto('http://127.0.0.1:8797/');await matched(page);frame=await coreFrame(page);
 await frame.waitForFunction(()=>window.restoredSession?.access_token==='synthetic-access');
 assert.deepEqual(await frame.evaluate(()=>restoredSession),tokens);assert.equal(deliveries,2);
 passed('One Core build event forced one reload; browser auth tokens retained');await page.close();
 for(const state of ['upload','login']){
  page=await boot('legacy',state);await matched(page);assert.equal(deliveries,2);
  passed('Already-open legacy wrapper migrated from '+state+' without an auth prerequisite');await page.close();
 }
 page=await boot('old_core_wait');await matched(page);assert.equal(deliveries,1);frame=await coreFrame(page);
 await frame.evaluate(()=>{window.coreLegacy=false;render('upload');});
 await ready(page);assert.equal(deliveries,1);
 passed('Current published wrapper does not reload or gate Upload on an older Core build');await page.close();
 // Offline presentation must keep the current calculation document alive and
 // reuse the busy-work guard when the network returns.
 page=await boot();await matched(page);frame=await coreFrame(page);
 await frame.evaluate(build=>{window.calculationCanary='running';render('processing',build);},serverBuild);
 await ready(page);
 await page.context().setOffline(true);
 await page.locator('#app-loading-mask.is-offline').waitFor({state:'visible'});
 await page.context().setOffline(false);
 await page.locator('#app-loading-mask.is-offline').waitFor({state:'detached'});
 assert.equal(deliveries,1);assert.equal(await frame.evaluate(()=>window.calculationCanary),'running');
 assert.equal(await page.locator('#costerly-app-frame').evaluate(n=>n.inert),false);
 passed('Offline/online artwork retained the active calculation without reload');await page.close();
 for(const state of ['processing','object_detail']){
  page=await boot('matching',state);await matched(page);frame=await coreFrame(page);
  if(state==='object_detail')await core(page).locator('#draft').fill('unsaved 42');
  publishedBuild=serverBuild=nextBuild();await detect(page);
  assert.equal(deliveries,1);
  if(state==='object_detail')assert.equal(await core(page).locator('#draft').inputValue(),'unsaved 42');
  screen='upload';await frame.evaluate(build=>render('upload',build),serverBuild);await matched(page);
  assert.equal(deliveries,2);passed('Published update deferred in '+state+', then reloaded on empty Upload');await page.close();
 }
 page=await boot();await matched(page);frame=await coreFrame(page);
 const chooser=page.waitForEvent('filechooser');await core(page).locator('input[type=file]').click();const selected=await chooser;
 publishedBuild=serverBuild=nextBuild(2);await detect(page);assert.equal(deliveries,1);
 await selected.setFiles({name:'test.pdf',mimeType:'application/pdf',buffer:Buffer.from('synthetic upload')});
 await frame.waitForFunction(()=>acceptedUploads===1);assert.equal(deliveries,1);
 await frame.evaluate(build=>render('processing',build),serverBuild);await ready(page);assert.equal(deliveries,1);
 screen='upload';await frame.evaluate(build=>render('upload',build),serverBuild);await matched(page);assert.equal(deliveries,2);
 passed('File picker, accepted transfer and current calculation survived the pending update');await page.close();
 page=await boot('forever');await page.getByRole('button',{name:'Reload page',exact:true}).waitFor();
 assert.equal(deliveries,2);assert.notEqual(await page.locator('#costerly-app-frame').getAttribute('inert'),null);
 await detect(page);assert.equal(deliveries,2);assert.equal(versionReads,0);
 scenario='matching';const navigation=page.waitForEvent('framenavigated',{predicate:f=>f===page.mainFrame()});
 await page.getByRole('button',{name:'Reload page',exact:true}).click();await navigation;await matched(page);assert.equal(deliveries,3);
 passed('One automatic attempt, no reload loop, explicit retry recovered');await page.close();
 for(const mode of ['no_ack','unavailable']){
  page=await boot(mode);await matched(page);
  await core(page).locator('input[type=file]').setInputFiles({name:'test.pdf',mimeType:'application/pdf',buffer:Buffer.from('synthetic upload')});
  await (await coreFrame(page)).waitForFunction(()=>acceptedUploads===1);assert.equal(deliveries,1);
  passed(mode+': ordinary upload needs no version/auth precheck');await page.close();
 }
 page=await boot('guard_failure');await page.getByRole('button',{name:'Reload page',exact:true}).waitFor();assert.equal(deliveries,1);
 const updateStyle=await page.locator('#app-loading-mask .costerly-workflow-status').evaluate(n=>{
  const s=getComputedStyle(n);return {family:s.fontFamily,size:s.fontSize,weight:s.fontWeight,spacing:s.letterSpacing,line:s.lineHeight,color:s.color};
 });
 assert.equal(updateStyle.size,'24px');assert.equal(updateStyle.weight,'400');
 assert.ok(updateStyle.family.includes('IBM Plex Mono'));assert.equal(updateStyle.color,'rgb(59, 46, 72)');
 await page.screenshot({path:reportPath('updating-app-shared.png')});
 passed('Unavailable reload-guard storage offered manual retry without a loop');
 const beforeFade=await page.locator('#app-loading-mask .costerly-workflow-status').evaluate(n=>{
  const r=n.getBoundingClientRect();return {centerX:r.x+r.width/2,centerY:r.y+r.height/2};
 });
 frame=await coreFrame(page);await frame.evaluate(()=>render('processing'));
 await page.waitForFunction(()=>document.querySelector('#app-loading-mask').classList.contains('is-hidden'));
 const fading=await page.locator('#app-loading-mask .costerly-workflow-status').evaluate(n=>{
  const r=n.getBoundingClientRect(),mask=n.parentElement;
  return {centerX:r.x+r.width/2,centerY:r.y+r.height/2,width:innerWidth,height:innerHeight,
   display:getComputedStyle(mask).display,pointerEvents:getComputedStyle(mask).pointerEvents};
 });
 assert.equal(fading.display,'flex');assert.equal(fading.pointerEvents,'none');
 assert(Math.abs(fading.centerX-fading.width/2)<1&&Math.abs(fading.centerX-beforeFade.centerX)<1&&
        Math.abs(fading.centerY-beforeFade.centerY)<1,JSON.stringify({beforeFade,fading}));
 passed('Deploy-cover label stays centered through fade and hidden cover cannot intercept input');await page.close();
 assert.equal(versionReads,0,'No periodic or startup version-file request');
 writeFileSync(reportPath('version-refresh.json'),JSON.stringify(results,null,2));console.log(JSON.stringify(results));
}catch(error){
 if(lastPage&&!lastPage.isClosed()){await lastPage.screenshot({path:reportPath('version-refresh-failure.png')}).catch(()=>{});console.error({scenario,deliveries,body:await lastPage.locator('body').innerText().catch(()=>'(navigating)')});}
 throw error;
}finally{await browser.close();await Promise.all([new Promise(r=>coreServer.close(r)),new Promise(r=>wrapperServer.close(r))]);}
