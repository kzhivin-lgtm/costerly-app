import assert from 'node:assert/strict';

// Same native events as keyboard editing. Cancelling must retain the value
// present at focus entry, including an earlier unsaved edit and explicit zero.
export async function checkNumericCancellation(field,{native=false}={}){
 const read=()=>native?field.inputValue():field.innerText();
 const number=value=>String(value).replace(/[^0-9.,-]/g,'').replace(',','.');
 const initial=number(await read());
 await field.fill('');await field.press('Tab');
 assert.equal(number(await read()),initial,'Empty blur restores the focus-entry number');
 await field.fill('9123');await field.press('Escape');
 assert.equal(number(await read()),initial,'Escape restores the focus-entry number');
 assert.notEqual(await field.getAttribute('aria-invalid'),'true');
 return {initial,emptyBlur:true,escape:true};
}
