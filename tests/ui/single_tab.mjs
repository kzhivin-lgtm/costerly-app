import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {statePath,reportPath} from './support.mjs';

// Same browser context means the same user/profile, unlike independent-user
// fixtures made through browser.newPage(). The real wrapper owns every check.
export async function checkSingleTab(browser,boot,settings,holdWrapperBoot){
 const result={};
 const context=await browser.newContext({viewport:{width:1280,height:900}});
 // A gate-less rollback can leave a legacy reload record with no live owner.
 await context.addInitScript(()=>{
  if(localStorage.getItem('fixture-legacy-reservation-seeded'))return;
  localStorage.setItem('fixture-legacy-reservation-seeded','yes');
  localStorage.setItem('costerly:working-tab-owner:v1',JSON.stringify({tabId:'closed-legacy-tab',docId:'closed',order:1,ticket:'old',phase:'reload'}));
 });
 let ctx=await boot({public_entry:true},'',context);
 result.rollbackLegacyReservationCannotBlockFirstEntry=true;
 let primary=ctx.page;
 const requests=new Map();
 context.on('request',request=>{
  if(!request.url().startsWith('http://127.0.0.1:8789'))return;
  try{const p=request.frame().page();requests.set(p,(requests.get(p)||0)+1);}catch{}
 });
 const authCount=()=>((readFileSync(statePath('browser-journal'),'utf8').match(/auth checked/g)||[]).length);
 const blocked=async page=>{
  await page.locator('#secondary-tab-view').waitFor();
  assert.equal(await page.locator('#secondary-tab-heading').innerText(),'costerly.ai is already open in another tab');
  assert.equal(await page.locator('#secondary-tab-subtitle').innerText(),'Please continue working in original tab :)');
  assert.equal(await page.locator('#secondary-tab-view button').count(),0);
  assert.equal(await page.locator('#costerly-app-frame').count(),0);
  assert.equal(requests.get(page)||0,0,'Blocked tab must not start Core');
 };
 const make=async(path='/')=>{const p=await context.newPage();p.setDefaultTimeout(15000);await p.goto('http://127.0.0.1:8796'+path);return p;};
 try{
  const before=authCount();
  const second=await make('/o/objectDetail1234');await blocked(second);
  const third=await make('/?screen=projects');await blocked(third);
  assert.equal(authCount(),before,'Blocked entry does not read auth');
  result.noCoreOrAuthBeforeGrant=true;
  await second.setViewportSize({width:390,height:900});
  const geometry=await second.locator('#secondary-tab-view').evaluate(node=>({scroll:document.documentElement.scrollWidth,width:innerWidth,buttons:node.querySelectorAll('button').length,marks:node.querySelectorAll('img').length}));
  assert.equal(geometry.buttons,0);assert.equal(geometry.marks,1);assert(geometry.scroll<=geometry.width);
  await second.screenshot({path:reportPath('second-tab-390.png')});
  await second.setViewportSize({width:1280,height:900});await second.screenshot({path:reportPath('second-tab-1280.png')});
  result.layout=geometry;
  await primary.reload();await primary.locator('iframe.is-ready').waitFor();await blocked(second);
  result.ordinaryReloadRetainsPrimary=true;
  await second.reload();await blocked(second);await blocked(third);
  result.reloadingWaiterRetainsItsPlaceAndCannotTakeOver=true;
  const hold=holdWrapperBoot();
  const reloading=primary.reload();await hold.requested;
  // Deliberately exceed the rejected1500ms lease. The first inline gate holds
  // real ownership while the later wrapper bootstrap is delayed.
  await second.waitForTimeout(2300);await blocked(second);
  hold.release();await reloading;await primary.locator('iframe.is-ready').waitFor();await blocked(second);
  result.delayedGuardReloadRetainsPrimary=true;
  await blocked(third);
  // Closing a waiting tab removes only its native presence and keeps the others inert.
  await third.close();
  await context.setOffline(true);await blocked(second);
  const reconnect=primary.waitForEvent('framenavigated',frame=>frame===primary.mainFrame());
  await context.setOffline(false);await reconnect;await primary.locator('iframe.is-ready').waitFor();
  result.offlineDoesNotReleasePrimary=true;
  const oldCore=await context.newPage();oldCore.setDefaultTimeout(15000);
  const authBeforeLegacy=authCount();
  await oldCore.goto('http://127.0.0.1:8789/?screen=object_detail&route_token=objectDetail1234');
  await oldCore.waitForURL('http://127.0.0.1:8796/o/objectDetail1234');
  await oldCore.locator('#secondary-tab-view').waitFor();
  assert.equal(authCount(),authBeforeLegacy,'Legacy Core entry redirects before auth');
  assert.equal(await oldCore.locator('#costerly-app-frame').count(),0);
  result.legacyCoreEntryBeforeAuth=true;await oldCore.close();
  await second.close();
  const core=primary.frameLocator('#costerly-app-frame');
  await core.getByRole('button',{name:'Last Estimate',exact:true}).click();
  await core.getByRole('button',{name:/^continue to project$/i}).click();
  await core.locator('#costerly-workflow-transition').waitFor({state:'hidden'});
  const review=core.getByRole('link',{name:/^(Review|Done)$/i});
  const reviewHref=await review.getAttribute('href');
  assert.equal(new URL(reviewHref).origin,'http://127.0.0.1:8796');
  const routeBefore=primary.url();const popupPromise=context.waitForEvent('page');
  await review.click({modifiers:[process.platform==='darwin'?'Meta':'Control']});
  const popup=await popupPromise;popup.setDefaultTimeout(15000);await blocked(popup);
  assert.equal(primary.url(),routeBefore,'Cmd/Ctrl leaves the original Project in place');
  assert.equal(popup.url(),reviewHref,'Public token or legacy-id destination must remain exact');
  result.modifiedReviewUsesPublicGate=true;await popup.close();
  // Ordinary navigation still uses the existing in-page bridge, without reload.
  await review.click();await core.locator('.object-detail-object-name').waitFor();
  const approve=core.getByRole('link',{name:'APPROVE',exact:true});
  const approvalHref=new URL(await approve.getAttribute('href'));
  assert.equal(approvalHref.origin,'http://127.0.0.1:8796');
  assert.equal(approvalHref.searchParams.has('od_approve_after'),false);
  const approvalsBefore=(readFileSync(statePath('browser-journal'),'utf8').match(/approve object/g)||[]).length;
  const approvePopupPromise=context.waitForEvent('page');await approve.click({modifiers:[process.platform==='darwin'?'Meta':'Control']});
  const approvalPopup=await approvePopupPromise;await blocked(approvalPopup);
  assert.equal((readFileSync(statePath('browser-journal'),'utf8').match(/approve object/g)||[]).length,approvalsBefore);
  result.modifiedApproveNeverWrites=true;await approvalPopup.close();
  // A legacy embedded Core document also returns to the public route, rather
  // than rendering/login-refreshing independently of the wrapper.
  const frame=await (await primary.locator('#costerly-app-frame').elementHandle()).contentFrame();
  await frame.goto('http://127.0.0.1:8789/?screen=projects');
  await primary.waitForURL('http://127.0.0.1:8796/?screen=projects');
  await primary.frameLocator('#costerly-app-frame').locator('.projects-title').waitFor();
  await primary.locator('iframe.is-ready').waitFor();result.legacyEmbeddedEntry=true;
  const b=await make(),c=await make();await blocked(b);await blocked(c);
  await primary.reload();await primary.locator('iframe.is-ready').waitFor();
  await blocked(b);await blocked(c);
  await primary.close();
  await b.locator('iframe.is-ready').waitFor();
  const winner=b,loser=c;
  await blocked(loser);result.closeAutomaticallyStartsExactlyOne=true;result.handoffUsesOpeningOrderAfterOwnerReload=true;
  // Close the replacement owner while its main wrapper is still loading.
  const closeHold=holdWrapperBoot();
  const pendingReload=winner.reload().catch(()=>{});await closeHold.requested;
  await winner.waitForFunction(()=>document.documentElement.dataset.costerlyTabState==='active');
  await winner.close();closeHold.release();await pendingReload;
  await loser.locator('iframe.is-ready').waitFor();
  result.closeDuringReloadAutomaticallyStartsRemaining=true;
  await loser.close();
 }catch(error){
  for(const [index,page] of context.pages().entries()){
   console.error('single-tab page',index,page.url(),await page.locator('html').getAttribute('data-costerly-tab-state').catch(()=>null));
   await page.screenshot({path:reportPath('single-tab-failure-'+index+'.png')}).catch(()=>{});
  }
  throw error;
 }finally{await context.close();}
 const historyContext=await browser.newContext({viewport:{width:1280,height:900}});
 try{
  const first=(await boot({},'',historyContext)).page;
  const next=await historyContext.newPage();await next.goto('http://127.0.0.1:8796/');await next.locator('#secondary-tab-view').waitFor();
  await first.goto('about:blank');
  await next.locator('iframe.is-ready').waitFor();
  const before=authCount();let returnedCoreRequests=0;
  first.on('request',req=>{if(req.url().startsWith('http://127.0.0.1:8789'))returnedCoreRequests++;});
  await first.goBack();await first.locator('#secondary-tab-view').waitFor();
  assert.equal(await first.locator('#costerly-app-frame').count(),0);
  assert.equal(authCount(),before);assert.equal(returnedCoreRequests,0,'Back/BFCache must pass the gate before Core resumes');
  result.historyReturnCannotResumeBehindNewOwner=true;
 }finally{await historyContext.close();}
 const failedContext=await browser.newContext({viewport:{width:1280,height:900}});
 try{
  const owner=(await boot({},'',failedContext)).page;
  const next=await failedContext.newPage();await next.goto('http://127.0.0.1:8796/');await next.locator('#secondary-tab-view').waitFor();
  await owner.route('http://127.0.0.1:8796/**',route=>route.abort('internetdisconnected'));
  await owner.reload().catch(()=>{});
  await next.locator('iframe.is-ready').waitFor();await owner.close();
  assert.equal(await next.locator('html').getAttribute('data-costerly-tab-state'),'active');
  result.failedOuterReloadDoesNotLeaveAnOrphanReservation=true;
 }finally{await failedContext.close();}
 const skippedContext=await browser.newContext({viewport:{width:1280,height:900}});
 try{
  const owner=(await boot({},'',skippedContext)).page;
  const next=await skippedContext.newPage();await next.goto('http://127.0.0.1:8796/');await next.locator('#secondary-tab-view').waitFor();
  const third=await skippedContext.newPage();await third.goto('http://127.0.0.1:8796/');await third.locator('#secondary-tab-view').waitFor();
  const fourth=await skippedContext.newPage();await fourth.goto('http://127.0.0.1:8796/');await fourth.locator('#secondary-tab-view').waitFor();
  await next.close();await owner.reload();await owner.locator('iframe.is-ready').waitFor();
  await owner.close();await third.locator('iframe.is-ready').waitFor();
  assert.equal(await fourth.locator('#costerly-app-frame').count(),0);
  await third.close();await fourth.locator('iframe.is-ready').waitFor();
  result.closedWaiterIsSkippedWithoutBreakingOpeningOrder=true;
 }finally{await skippedContext.close();}
 const fallbackContext=await browser.newContext({viewport:{width:1280,height:900}});
 try{
  // Emulate Firefox/older Safari: native exclusivity exists, reload signaling does not.
  await fallbackContext.addInitScript(()=>Object.defineProperty(window,'PageSwapEvent',{value:class PageSwapEvent{}}));
  const first=(await boot({},'',fallbackContext)).page;
  assert.equal(await first.locator('html').getAttribute('data-costerly-tab-mode'),'static');
  const waiting=await fallbackContext.newPage();await waiting.goto('http://127.0.0.1:8796/');
  await waiting.locator('#secondary-tab-view').waitFor();
  assert.equal(await waiting.locator('#secondary-tab-view button').count(),0);
  let waitingCore=0;waiting.on('request',r=>{if(r.url().startsWith('http://127.0.0.1:8789'))waitingCore++;});
  await first.reload();await first.locator('iframe.is-ready').waitFor();
  assert.equal(await waiting.locator('#costerly-app-frame').count(),0);
  await first.close();await waiting.waitForTimeout(1800);
  assert.equal(await waiting.locator('#costerly-app-frame').count(),0);
  assert.equal(waitingCore,0,'Static fallback never starts Core automatically');
  await waiting.reload();await waiting.locator('iframe.is-ready').waitFor();
  const another=await fallbackContext.newPage();await another.goto('http://127.0.0.1:8796/');
  await another.locator('#secondary-tab-view').waitFor();
  await waiting.close();
  const fresh=await fallbackContext.newPage();await fresh.goto('http://127.0.0.1:8796/');
  await fresh.locator('iframe.is-ready').waitFor();
  assert.equal(await another.locator('#costerly-app-frame').count(),0);
  result.unsupportedReloadSignalKeepsFirstWorkingAndOthersStatic=true;
  result.staticFallbackRefreshAndFreshTabAcquireReleasedRight=true;
 }finally{await fallbackContext.close();}
 const unsupported=await browser.newContext();
 try{
  await unsupported.addInitScript(()=>Object.defineProperty(navigator,'locks',{value:undefined}));
  const page=await unsupported.newPage();let coreLoads=0;page.on('request',req=>{if(req.url().startsWith('http://127.0.0.1:8789'))coreLoads++;});
  await page.goto('http://127.0.0.1:8796/');await page.locator('#secondary-tab-heading').filter({hasText:'Something went wrong.'}).waitFor();
  assert.equal(coreLoads,0);assert.equal(await page.locator('#costerly-app-frame').count(),0);
  result.lockUnavailableFailsClosedTruthfully=true;
 }finally{await unsupported.close();settings({});}
 return result;
}
