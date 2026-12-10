// Preserve native pointer toggles under the owner-approved asymmetric hit area.
export async function clickDisclosure(summary) {
 const options=await summary.evaluate(node=>{
  if(!node.parentElement.open)return {};
  const title=node.querySelector('.object-detail-cost-title,.object-detail-disclosure-title,.object-detail-group-title,[data-disclosure-title]');
  if(!title)return {};
  const range=document.createRange();range.selectNodeContents(title);
  const ink=range.getBoundingClientRect(),box=node.getBoundingClientRect();
  return {position:{x:(ink.left+ink.right)/2-box.left,y:(ink.top+ink.bottom)/2-box.top}};
 });
 await summary.click(options);
}
