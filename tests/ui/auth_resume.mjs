import {statePath,reportPath,chromeOptions} from './support.mjs';
import {readFileSync,writeFileSync} from 'node:fs';
import {createServer} from 'node:http';
import assert from 'node:assert/strict';
import {chromium} from 'playwright';
import {checkMemberLogout} from './member_logout.mjs';
import {checkFilenameText} from './filename_security.mjs';
const source=readFileSync('cloudflare/index.html','utf8');
const firstBuild=source.match(/const BUILD_VERSION = "([^"]+)"/)[1];
const config=statePath('auth-scenario.json'),provider=statePath('auth-provider.json');
let deliveries=0,versionReads=0;
const settings=value=>writeFileSync(config,JSON.stringify(value));
settings({build:firstBuild});
const server=createServer((req,res)=>{
 if(req.url.startsWith('/api/'))return res.writeHead(202).end();
 if(req.url.startsWith('/version.json')){versionReads++;return res.writeHead(404).end();}
 const requestPath=new URL(req.url,'http://localhost').pathname;
 if(requestPath!=='/'&&!/^\/start\/[A-Za-z0-9_-]{43}$/.test(requestPath))return res.writeHead(204).end();
 deliveries++;
 const build=JSON.parse(readFileSync(config,'utf8')).build;
 const html=source.replaceAll(firstBuild,build).replace('data-src="https://core.costerly.ai/?embed=true"','data-src="http://127.0.0.1:8789/?embed=true"');
 res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}).end(html);
});
await new Promise(r=>server.listen(8797,'127.0.0.1',r));
const browser=await chromium.launch(chromeOptions),page=await browser.newPage();page.setDefaultTimeout(15000);
const core=page.frameLocator('#costerly-app-frame');
const frame=async()=> (await page.locator('#costerly-app-frame').elementHandle()).contentFrame();
try{
 await page.goto('http://127.0.0.1:8797/');
 await core.getByRole('button',{name:'Fixture sign in',exact:true}).click();
 await core.locator('[data-auth-user="fixture-user"]').waitFor();
 await page.locator('iframe.is-ready').waitFor();
 await (await frame()).waitForFunction(()=>JSON.parse(sessionStorage.getItem('costerly.supabase.session.v1')||'null')?.refresh_token==='synthetic-refresh-1');
 const staleCookie=(await page.context().cookies()).find(c=>c.name==='__Host-costerly-resume-v1');
 assert.ok(staleCookie,'initial sealed resume cookie');
 const report=[];
 for(let n=1;n<=2;n++){
  const build=firstBuild.replace(/-b([0-9]{14})-/,(_,v)=>'-b'+String(BigInt(v)+BigInt(n))+'-');
  settings({build,offset:3601*n});
  await core.getByRole('button',{name:'Fixture rerun',exact:true}).click();
  await page.waitForFunction(build=>[...document.scripts].some(s=>s.textContent.includes('const BUILD_VERSION = "'+build+'"')),build);
  await core.locator('[data-auth-user="fixture-user"]').waitFor();
  await page.locator('iframe.is-ready').waitFor();
  const expected='synthetic-refresh-'+(n+1);
  await (await frame()).waitForFunction(expected=>JSON.parse(sessionStorage.getItem('costerly.supabase.session.v1')||'null')?.refresh_token===expected,expected);
  const data=JSON.parse(readFileSync(provider,'utf8'));
  assert.equal(data.generation,n+1);assert.equal(data.refreshes,n);assert.equal(deliveries,n+1);
  assert.equal(await core.getByRole('button',{name:'Fixture sign in',exact:true}).count(),0);
  report.push({round:n,signedIn:true,generation:data.generation,refreshes:data.refreshes,outerLoads:deliveries,restore:await core.getByText(/^restore:/).innerText()});
 }
 // A shared cookie can lag this tab's rotated session (for example another tab).
 // The rejected cookie must not erase the newer valid tab session.
 await page.context().addCookies([staleCookie]);
 await page.reload();
 await core.locator('[data-auth-user="fixture-user"]').waitFor();
 assert.equal(await core.getByRole('button',{name:'Fixture sign in',exact:true}).count(),0);
 assert.equal(JSON.parse(readFileSync(provider,'utf8')).generation,3);
 // A revoked session must still be rejected, rather than bypass auth.
 const lastBuild=JSON.parse(readFileSync(config,'utf8')).build;
 settings({build:lastBuild,offset:10803,revoked:true});
 await core.getByRole('button',{name:'Fixture rerun',exact:true}).click();
 await core.getByRole('button',{name:'Fixture sign in',exact:true}).waitFor();
 assert.equal(await core.locator('[data-auth-user]').count(),0);
 assert.equal(versionReads,0);
 // Owner sequence: fresh real sign_in callback, then a newer Core on the old wrapper.
 await page.close();
 const oldBuild=firstBuild.replace(/-b([0-9]{14})-/,(_,v)=>'-b'+String(BigInt(v)-1n)+'-');
 writeFileSync(provider,JSON.stringify({generation:0,refreshes:0}));
 settings({build:oldBuild,build_after_signin:firstBuild});deliveries=0;
 const freshContext=await browser.newContext();const fresh=await freshContext.newPage();
 const freshCore=fresh.frameLocator('#costerly-app-frame');
 await fresh.goto('http://127.0.0.1:8797/');
 await freshCore.getByRole('button',{name:'Fixture sign in',exact:true}).click();
 await fresh.waitForFunction(build=>[...document.scripts].some(s=>s.textContent.includes('const BUILD_VERSION = "'+build+'"')),firstBuild);
 await freshCore.locator('[data-auth-user="fixture-user"]').waitFor();
 await fresh.locator('iframe.is-ready').waitFor();
 assert.equal(deliveries,2);assert.equal(JSON.parse(readFileSync(provider,'utf8')).signins,1);
 assert.equal(await freshCore.getByRole('button',{name:'Fixture sign in',exact:true}).count(),0);
 await freshContext.close();
 const registration=await browser.newPage();
 await registration.goto('http://127.0.0.1:8789/?auth_controls_fixture=1');
 const password=registration.getByLabel('Password',{exact:true});
 const confirmation=registration.getByLabel('Confirm Password',{exact:true});
 const eyes=registration.getByRole('button',{name:'Show password',exact:true});
 await registration.locator('button[aria-label="Show password"][tabindex="-1"]').nth(1).waitFor();
 for (const field of [registration.getByLabel('Your company name'),registration.getByLabel('Email'),password,confirmation]) {
  assert.equal(await field.evaluate(input=>getComputedStyle(input).textAlign),'left');
 }
 await password.focus();
 await registration.keyboard.press('Tab');
 assert.equal(await confirmation.evaluate(input=>document.activeElement===input),true);
 await registration.keyboard.press('Tab');
 assert.equal(await registration.locator('.auth-terms-disclosure summary').evaluate(node=>document.activeElement===node),true);
 await registration.keyboard.press('Shift+Tab');
 await registration.keyboard.press('Shift+Tab');
 assert.equal(await password.evaluate(input=>document.activeElement===input),true);
 await eyes.nth(1).click();
 assert.equal(await confirmation.getAttribute('type'),'text');
 const hide=registration.getByRole('button',{name:'Hide password',exact:true});
 assert.equal(await hide.getAttribute('tabindex'),'-1');
 assert.deepEqual(await hide.evaluate(button=>{
  button.focus();
  const style=getComputedStyle(button);
  return [style.outlineStyle,style.boxShadow];
 }),['none','none']);
 await hide.click();
 assert.equal(await confirmation.getAttribute('type'),'password');
 await registration.close();
 const filenameText=await checkFilenameText(browser);
 const memberLogout=await checkMemberLogout(browser,firstBuild);

 settings({build:firstBuild,signup_code_flow:true});
 const signupContext=await browser.newContext({viewport:{width:1280,height:900}});
 const signupPage=await signupContext.newPage();
 const signupCore=signupPage.frameLocator('#costerly-app-frame');
 const invitePath='/start/'+'A'.repeat(43);
 await signupPage.goto('http://127.0.0.1:8797'+invitePath);
 await signupCore.getByLabel('Your company name',{exact:true}).fill('Fixture workshop');
 await signupCore.getByLabel('Email',{exact:true}).fill('owner@example.invalid');
 await signupCore.getByLabel('Password',{exact:true}).fill('Example123');
 await signupCore.getByLabel('Confirm Password',{exact:true}).fill('Example123');
 const termsLabel='I have read and agree to the Terms of Service';
 await signupCore.getByText(termsLabel,{exact:true}).click();
 assert.equal(await signupCore.getByRole('checkbox',{name:termsLabel}).isChecked(),true);
 await signupCore.getByRole('button',{name:'Create Company Account',exact:true}).click();
 const codeInput=signupCore.getByLabel('Verification code',{exact:true});
 await codeInput.waitFor();
 await signupCore.locator('#costerly-auth-sign-in-shell').waitFor({state:'detached',timeout:2000});
 await signupPage.waitForURL(url=>Boolean(url.searchParams.get('signup_attempt')));
 assert.equal(new URL(signupPage.url()).pathname,invitePath);
 await signupPage.reload();
 await codeInput.waitFor();
 await codeInput.fill('111111');
 await signupCore.getByRole('button',{name:'Confirm email',exact:true}).click();
 await signupCore.getByText('That code is invalid or expired. Try again or request a new one',{exact:true}).waitFor();
 await signupCore.getByRole('button',{name:'Send a new code',exact:true}).click();
 await signupCore.getByText('We sent a new verification code',{exact:true}).waitFor();
 await codeInput.fill('065432');
 await signupCore.getByRole('button',{name:'Confirm email',exact:true}).click();
 await signupCore.getByRole('heading',{name:'Company Profile',exact:true}).waitFor();
 await signupPage.waitForURL(url=>url.pathname==='/'&&url.searchParams.get('screen')==='account');
 assert.equal(signupContext.pages().length,1);
 assert.equal(JSON.parse(readFileSync(statePath('auth-signup.json'),'utf8')).confirmed,true);
 await signupContext.close();
 writeFileSync(reportPath('auth-resume.json'),JSON.stringify({rounds:report,staleCookieRecoveredFromNewerTabSession:true,revokedSessionRejected:true,freshSignInThenVersionReloadRetained:true,versionFileRequests:versionReads,memberLogout,filenameText,sameTabSignupCode:true},null,2));
 console.log(JSON.stringify(report));
}catch(error){await page.screenshot({path:reportPath('auth-resume-failure.png')}).catch(()=>{});console.error(await core.locator('body').innerText().catch(()=>'(navigating)'));throw error;}
finally{await browser.close();await new Promise(r=>server.close(r));}
