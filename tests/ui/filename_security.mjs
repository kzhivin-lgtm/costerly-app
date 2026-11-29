import {spawnSync} from 'node:child_process';
import {resolve} from 'node:path';
import assert from 'node:assert/strict';
export async function checkFilenameText(browser){
 const python=process.env.VIRTUAL_ENV?process.env.VIRTUAL_ENV+'/bin/python':resolve('.venv/bin/python');
 const result=spawnSync(python,['-c',`import json
from ui.js_guards import install_price_source_file_selection_guard
name='</script><script>parent.__filenameCanary=1</script> иврит עברית " quote.png'
print(install_price_source_file_selection_guard(markup_only=True,file_previews=[{'name':name,'data_uri':'data:image/png;base64,AA=='}]))`],{encoding:'utf8'});
 assert.equal(result.status,0,result.error?.message||result.stderr);
 const context=await browser.newContext(),page=await context.newPage();
 try{
  await page.route('**/*',route=>route.abort());
  await page.setContent(result.stdout);
  assert.equal(await page.evaluate(()=>Boolean(window.__filenameCanary)),false,'Filename must not terminate its enclosing script');
  const encoded=result.stdout.match(/const FILE_PREVIEWS = (.*);/)[1];
  assert.equal(JSON.parse(encoded)[0].name,'</script><script>parent.__filenameCanary=1</script> иврит עברית " quote.png');
  return {scriptDidNotExecute:true,exactFilenamePreserved:true};
 }finally{await context.close();}
}
