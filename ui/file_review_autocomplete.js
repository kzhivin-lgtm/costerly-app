(function () {
  'use strict';
  const cyrillic = {
    а:'a',б:'b',в:'v',г:'g',д:'d',е:'e',ё:'yo',ж:'zh',з:'z',и:'i',й:'y',к:'k',л:'l',
    м:'m',н:'n',о:'o',п:'p',р:'r',с:'s',т:'t',у:'u',ф:'f',х:'kh',ц:'ts',ч:'ch',ш:'sh',
    щ:'shch',ъ:'',ы:'y',ь:'',э:'e',ю:'yu',я:'ya',і:'i',ї:'yi',є:'ye',ґ:'g'
  };
  const ruKeys='йцукенгшщзхъфывапролджэячсмитьбю';
  const enKeys="qwertyuiop[]asdfghjkl;'zxcvbnm,.";
  const visual={а:'a',в:'b',е:'e',к:'k',м:'m',н:'h',о:'o',р:'p',с:'c',т:'t',у:'y',х:'x'};
  const normalize = value => String(value || '').normalize('NFKC').toLowerCase()
    .replace(/[\p{M}]/gu, '').replace(/[^\p{L}\p{N}]+/gu, ' ').trim().replace(/\s+/g, ' ');
  const transliterate = value => Array.from(normalize(value), c => cyrillic[c] ?? c).join('');
  function forms(value, query=false) {
    const normalized=normalize(value);
    const values=[normalized,transliterate(normalized),Array.from(normalized,c=>visual[c]??c).join('')];
    if(query) {
      values.push(transliterate(Array.from(normalized,c=>{
        const i=ruKeys.indexOf(c); return i>=0?enKeys[i]:c;
      }).join('')));
      values.push(transliterate(Array.from(normalized,c=>{
        const i=enKeys.indexOf(c); return i>=0?ruKeys[i]:c;
      }).join('')));
    }
    return [...new Set(values.filter(Boolean))];
  }
  function oneEdit(a,b) {
    if(Math.abs(a.length-b.length)>1)return false;
    let i=0,j=0,errors=0;
    while(i<a.length && j<b.length) {
      if(a[i]===b[j]) {i++;j++;continue;}
      if(++errors>1)return false;
      if(a.length>=b.length)i++;
      if(b.length>=a.length)j++;
    }
    return errors+(i<a.length || j<b.length?1:0)<=1;
  }
  function rank(query,candidates) {
    const queries=forms(query,true);
    if(!queries.length)return [];
    return candidates.map(item=>{
      let score=Infinity;
      for(const [qi,q] of queries.entries())for(const [ni,n] of forms(item.name).entries()) {
        const starts=[n,...n.split(' ').slice(1).map((_,i)=>n.split(' ').slice(i+1).join(' '))];
        for(const candidate of starts) {
          if(candidate.startsWith(q))score=Math.min(score,qi+ni/10+(candidate===q?-1:0));
          else if(q.length>=3 && [q.length-1,q.length,q.length+1].some(length=>oneEdit(q,candidate.slice(0,length))))
            score=Math.min(score,10+qi+ni/10);
        }
      }
      return {...item,score};
    }).filter(item=>Number.isFinite(item.score)).sort((a,b)=>a.score-b.score || a.name.localeCompare(b.name));
  }
  if(typeof module!=='undefined' && module.exports)module.exports={normalize,forms,oneEdit,rank};
  if(typeof window==='undefined')return;
  const win=window.parent,doc=win.document,key='__costerlyFileReviewAutocomplete';
  if(win[key])win[key]();
  const snapshots=new WeakMap();
  let active=null,menu=null,choices=[],selected=-1;
  function metadata(input) {
    if(!input?.matches?.('input'))return null;
    const row=input.closest('[class*="st-key-file_review_metadata_row_"]');
    if(!row)return null;
    return row.className.includes('project_name')?'project_name':row.className.includes('partner')?'partner':'client';
  }
  function setValue(input,value) {
    const setter=Object.getOwnPropertyDescriptor(win.HTMLInputElement.prototype,'value').set;
    setter.call(input,value);
    input.dispatchEvent(new win.Event('input',{bubbles:true}));
  }
  function close() {
    menu?.remove();menu=null;choices=[];selected=-1;
    if(active){active.setAttribute('aria-expanded','false');active.removeAttribute('aria-activedescendant');}
  }
  function catalog() {
    const marker=Array.from(doc.querySelectorAll('[data-file-review-suggestions]')).reverse()
      .find(node=>!node.closest('[data-stale="true"]'));
    try{return JSON.parse(marker?.dataset.fileReviewSuggestions || '{}');}catch{return {};}
  }
  function candidates(input) {
    const data=catalog(),field=metadata(input);
    if(field==='partner')return (data.organizations || []).map(row=>({id:row.organization_id,name:row.name}));
    if(field!=='project_name')return [];
    const parentInput=doc.querySelector('[class*="st-key-file_review_metadata_row_partner"] input');
    const parentName=normalize(parentInput?.value || snapshots.get(parentInput)?.original || data.partner);
    const parents=(data.organizations || []).filter(row=>normalize(row.name)===parentName);
    if(parents.length>1 || (parentName && parentName!=='unknown' && !parents.length))return [];
    const parent=parents[0]?.organization_id || '';
    return (data.projects || []).filter(row=>(row.partner_organization_id || '')===parent)
      .map(row=>({id:row.project_id,name:row.name}));
  }
  function choose(index) {
    const choice=choices[index];if(!choice || !active)return;
    const input=active;setValue(input,choice.name);close();input.blur();
  }
  function paintSelection() {
    Array.from(menu?.children || []).forEach((option,index)=>{
      option.setAttribute('aria-selected',String(index===selected));
      option.style.background=index===selected?'#F2ECF8':'#FFFFFF';
    });
    if(menu && selected>=0){active?.setAttribute('aria-activedescendant',menu.children[selected].id);menu.children[selected].scrollIntoView({block:'nearest'});}
  }
  function show(input) {
    close();active=input;
    choices=rank(input.value,candidates(input)).slice(0,8);
    if(!choices.length)return;
    const rect=input.getBoundingClientRect(),font=win.getComputedStyle(input);
    menu=doc.createElement('div');menu.id='costerly-file-review-options';menu.setAttribute('role','listbox');
    Object.assign(menu.style,{position:'fixed',top:(rect.bottom+3)+'px',left:rect.left+'px',width:rect.width+'px',
      maxHeight:'256px',overflowY:'auto',background:'#FFFFFF',border:'1px solid #CDBADE',borderRadius:'6px',
      boxShadow:'0 4px 16px #3B2E481A',zIndex:'9999',fontFamily:font.fontFamily,fontSize:font.fontSize,color:font.color});
    choices.forEach((choice,index)=>{
      const option=doc.createElement('div');option.id='costerly-file-review-option-'+index;
      option.setAttribute('role','option');option.setAttribute('aria-selected','false');
      option.textContent=choice.name;Object.assign(option.style,{padding:'7px 12px',cursor:'pointer'});
      option.addEventListener('pointerdown',event=>{event.preventDefault();choose(index);});
      option.addEventListener('pointerenter',()=>{selected=index;paintSelection();});
      menu.appendChild(option);
    });
    doc.body.appendChild(menu);input.setAttribute('aria-controls',menu.id);input.setAttribute('aria-expanded','true');
  }
  function focus(event) {
    const input=event.target;if(!metadata(input))return;
    input.setAttribute('autocomplete','off');
    close();active=input;snapshots.set(input,{original:input.value});
    input.setAttribute('aria-autocomplete','list');input.setAttribute('aria-expanded','false');
    if(input.value==='Unknown')setValue(input,'');
  }
  function change(event) {if(metadata(event.target) && event.target===doc.activeElement)show(event.target);}
  function blur(event) {
    const input=event.target;if(!metadata(input))return;
    if(!input.value.trim())setValue(input,snapshots.get(input)?.original || 'Unknown');
    close();active=null;
  }
  function keydown(event) {
    const input=event.target;if(!metadata(input))return;
    if(event.key==='Escape') {
      event.preventDefault();event.stopImmediatePropagation();
      setValue(input,snapshots.get(input)?.original || 'Unknown');close();input.blur();return;
    }
    if(menu && ['ArrowDown','ArrowUp'].includes(event.key)) {
      event.preventDefault();event.stopImmediatePropagation();
      selected=(selected+(event.key==='ArrowDown'?1:-1)+choices.length)%choices.length;paintSelection();
    } else if(menu && event.key==='Enter' && selected>=0) {
      event.preventDefault();event.stopImmediatePropagation();choose(selected);
    }
  }
  function outside(event){if(menu && !menu.contains(event.target) && event.target!==active)close();}
  function reposition(){if(menu)close();}
  doc.addEventListener('focusin',focus,true);doc.addEventListener('input',change,true);
  doc.addEventListener('focusout',blur,true);doc.addEventListener('keydown',keydown,true);
  doc.addEventListener('pointerdown',outside,true);win.addEventListener('resize',reposition,{passive:true});
  doc.addEventListener('scroll',reposition,true);
  const cleanup=()=>{
    close();doc.removeEventListener('focusin',focus,true);doc.removeEventListener('input',change,true);
    doc.removeEventListener('focusout',blur,true);doc.removeEventListener('keydown',keydown,true);
    doc.removeEventListener('pointerdown',outside,true);win.removeEventListener('resize',reposition);
    doc.removeEventListener('scroll',reposition,true);if(win[key]===cleanup)delete win[key];
  };
  win[key]=cleanup;window.addEventListener('pagehide',cleanup,{once:true});
})();
