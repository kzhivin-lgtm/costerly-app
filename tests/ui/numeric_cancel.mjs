import assert from 'node:assert/strict';

// Same native events as keyboard editing. Cancelling must retain the value
// present at focus entry, including an earlier unsaved edit and explicit zero.
export async function checkNumericCancellation(field,{native=false}={}){
 const read=()=>native?field.inputValue():field.innerText();
 const number=value=>String(value).replace(/[^0-9.,-]/g,'').replace(',','.');
 const initial=number(await read());
 await field.click();await field.fill('');await field.press('Tab');
 assert.equal(number(await read()),initial,'Empty blur restores the focus-entry number');
 await field.click();await field.fill('9123');await field.press('Escape');
 assert.equal(number(await read()),initial,'Escape restores the focus-entry number');
 assert.notEqual(await field.getAttribute('aria-invalid'),'true');
 return {initial,emptyBlur:true,escape:true};
}

export async function checkImmediateNumericReentry(field){
 const initial=(await field.innerText()).replace(/[^0-9]/g,'');
 await field.click();
 await field.evaluate(n=>{
  // Keyboard reentry after a click outside a price leaves the original
  // zero-delay blur cleanup active. Keep that actual input-mode distinction.
  document.body.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,button:0}));
  const put=value=>{n.textContent=value;n.dispatchEvent(new Event('input',{bubbles:true}));};
  n.focus();put('');n.blur();n.focus();put('9123');
 });
 await field.page().waitForTimeout(50);
 assert.equal(await field.evaluate(n=>n===document.activeElement),true,
  'Earlier blur cleanup must preserve a new edit of the same field');
 await field.press('Escape');
 assert.equal((await field.innerText()).replace(/[^0-9]/g,''),initial);
}
