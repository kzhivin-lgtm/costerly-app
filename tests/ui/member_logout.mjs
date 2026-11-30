import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {statePath} from './support.mjs';

export async function checkMemberLogout(browser,build){
 const config=statePath('auth-scenario.json');
 writeFileSync(config,JSON.stringify({build,member_logout:true}));
 writeFileSync(statePath('auth-provider.json'),JSON.stringify({generation:0,refreshes:0}));
 const clients=[];
 try{
  for(const actor of ['owner','member','member','other']){
   const context=await browser.newContext(),page=await context.newPage();
   page.setDefaultTimeout(15000);clients.push({actor,context,page});
   await page.goto('http://127.0.0.1:8789/?actor='+actor);
   await page.getByRole('button',{name:'Fixture sign in',exact:true}).click();
   await page.locator('[data-auth-user="fixture-'+actor+'"]').waitFor();
   await page.waitForFunction(()=>Boolean(sessionStorage.getItem('costerly.supabase.session.v1')));
  }
  const stale=await clients[1].page.evaluate(()=>sessionStorage.getItem('costerly.supabase.session.v1'));
  // No action in either member browser after the owner's removal click.
  const started=Date.now(),deadline=started+15000;
  const remaining=()=>Math.max(1,deadline-Date.now());
  await clients[0].page.getByRole('button',{name:'Fixture remove member',exact:true}).click();
  for(const {page} of clients.slice(1,3)){
   await page.getByRole('button',{name:'Fixture sign in',exact:true}).waitFor({timeout:remaining()});
   await page.waitForFunction(()=>sessionStorage.getItem('costerly.supabase.session.v1')===null,null,{timeout:remaining()});
   // Streamlit emits the form before removing the previous run's stale DOM.
   // Observe completed logout, keeping the original zero-marker assertion and
   // one existing 15s budget for both idle sessions, tokens and cookie checks.
   await page.locator('[data-auth-user]').waitFor({state:'detached',timeout:remaining()});
   assert.equal(await page.locator('[data-auth-user]').count(),0);
   assert.ok(!(await page.context().cookies()).some(c=>c.name==='__Host-costerly-resume-v1'));
  }
  const kickoutMs=Date.now()-started;
  assert.ok(kickoutMs<15000,'Both idle sessions must finish logout within the existing timeout');
  for(const i of [0,3])assert.equal(await clients[i].page.locator('[data-auth-user="fixture-'+clients[i].actor+'"]').count(),1);
  // Restoring old tokens/forged browser expiry cannot restore company membership.
  await clients[1].page.evaluate(stale=>{
   const data=JSON.parse(stale);data.expires_at=9999999999;
   sessionStorage.setItem('costerly.supabase.session.v1',JSON.stringify(data));
  },stale);
  await clients[1].page.goto('http://127.0.0.1:8789/?actor=member');
  await clients[1].page.getByRole('button',{name:'Fixture sign in',exact:true}).waitFor();
  assert.equal(await clients[1].page.locator('[data-auth-user]').count(),0);
  await clients[1].page.getByRole('button',{name:'Fixture sign in',exact:true}).click();
  await clients[1].page.getByRole('button',{name:'Fixture sign in',exact:true}).waitFor();
  assert.equal(await clients[1].page.locator('[data-auth-user]').count(),0);
  return {twoIdleSessionsKicked:true,ownerAndOtherRetained:true,staleTokensRejected:true,reloginCannotRestoreMembership:true,kickoutMs};
 }finally{for(const c of clients)await c.context.close();}
}
