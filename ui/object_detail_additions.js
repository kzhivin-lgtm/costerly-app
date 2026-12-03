// The existing Object guard delegates only explicit Add/Cancel/Done events here.
// Done saves only the submitted addition through the existing save bridge.
// Unrelated edits stay in the local draft. Cleanup removes only these forms.
const additions = (() => {
    let catalog = null, request = null;
    const forms = {material:null,work:null};
    const trigger = kind => parentDoc.querySelector(`[data-add-${kind}]`);
    const readCatalog = () => {
        const raw=trigger('material')?.dataset.additionalCatalog;
        if(raw&&!catalog){try{catalog=JSON.parse(raw);}catch{}}
        return catalog;
    };
    const label = value => String(value).replace(/_/g,' ').replace(/\b\w/g,c=>c.toUpperCase());
    const display = (code,value) => ['thickness','thickness_mm','length_mm','height_mm','diameter_mm','nominal_length'].includes(code)
        ? `${value} mm` : ['mdf','hdf','hpl','led','pvc','abs'].includes(value)?value.toUpperCase():label(value);
    function close(kind){forms[kind]?.node.remove();forms[kind]=null;const button=trigger(kind);if(button)button.hidden=false;}
    function button(text,action,kind){const n=parentDoc.createElement('button');n.type='button';n.textContent=text;n.dataset.additionAction=action;n.dataset.additionKind=kind;return n;}
    function quantity(unit,kind){
        const wrap=parentDoc.createElement('span');wrap.className='object-detail-material-input object-detail-material-input--required object-detail-composer-quantity';
        const input=parentDoc.createElement('div');input.className='object-detail-cell-input object-detail-cell-input--number';input.contentEditable='true';input.tabIndex=0;input.inputMode='decimal';input.setAttribute('role','textbox');input.setAttribute('aria-label',kind==='work'?'Additional Work hours':'Required material');
        input.dataset.additionQuantity=kind;const suffix=parentDoc.createElement('span');suffix.className='object-detail-material-input-unit';suffix.textContent=unit;suffix.setAttribute('aria-hidden','true');wrap.append(input,suffix);return wrap;
    }
    function select(kind,code,title,items,value){
        const wrap=parentDoc.createElement('span');wrap.className='object-detail-sheet-select';
        const input=parentDoc.createElement('select');input.dataset.additionSelect=code;input.dataset.additionKind=kind;input.setAttribute('aria-label',title);
        for(const [key,text,company] of items){const option=parentDoc.createElement('option');option.value=key;option.textContent=text+(company?' Ⓒ':'');if(company)option.dataset.additionCompany='';if(!key){option.disabled=true;option.hidden=true;}input.append(option);const size=parentDoc.createElement('span');size.className='object-detail-sheet-select-size';size.textContent=text+(company?' Ⓒ':'');size.setAttribute('aria-hidden','true');wrap.append(size);}
        input.value=String(value);wrap.append(input);return wrap;
    }
    function shell(kind){
        const node=parentDoc.createElement('div');node.className='object-detail-sheet-editor object-detail-addition-editor';node.dataset.additionEditor=kind;
        const actions=parentDoc.createElement('span');actions.className='object-detail-sheet-editor-actions';actions.append(button('Cancel','cancel',kind),button('Done','done',kind));
        const q=quantity(kind==='work'?'h':'',kind);node.append(q,actions);return {node,q,input:q.querySelector('[data-addition-quantity]'),actions};
    }
    function materialFields(){
        const form=forms.material;if(!form||!readCatalog())return;
        form.node.querySelectorAll('.object-detail-sheet-select,[data-addition-company]').forEach(n=>n.remove());
        const family=catalog.families.find(f=>f.code===form.family);
        const fields=catalog.groups.length>1?[select('material','group','Material group',[['','Group'],...catalog.groups.map(g=>[g.code,g.label])],form.group||'')]:[];
        const families=catalog.families.filter(f=>f.group===form.group);
        if(families.length>1)fields.push(select('material','family','Material family',[['','Family'],...families.map(f=>[f.code,f.label,!f.attributes.length&&catalog.choices.some(c=>c.family===f.code&&c.company)])],form.family||''));
        let rows=catalog.choices.filter(c=>c.family===form.family);
        for(const code of family?.attributes||[]){
            const values=[...new Set(rows.map(r=>r.values[code]))].filter(v=>v!=null).sort((a,b)=>String(a).localeCompare(String(b),undefined,{numeric:true}));
            if(!values.includes(form.values[code]))form.values[code]=values[0];
            if(values.length>1)fields.push(select('material',code,label(code),values.map(v=>[v,display(code,v)]),form.values[code]));
            rows=rows.filter(r=>r.values[code]===form.values[code]);
        }
        const last=fields.at(-1)?.querySelector('select');
        if(last&&!['group','family'].includes(last.dataset.additionSelect)){
            const code=last.dataset.additionSelect,sizes=last.parentElement.querySelectorAll('.object-detail-sheet-select-size');
            [...last.options].forEach((option,index)=>{
                const matching=catalog.choices.filter(r=>r.family===form.family&&r.values[code]===option.value&&
                    Object.entries(form.values).every(([k,v])=>k===code||r.values[k]===v));
                const owned=matching.some(r=>r.company);option.toggleAttribute('data-addition-company',owned);const text=display(code,option.value)+(owned?' Ⓒ':'');option.textContent=text;sizes[index].textContent=text;
            });
        }
        form.choice=rows.find(r=>r.company)||rows[0];
        if(form.choice?.company&&!fields.at(-1)?.querySelector('select')?.selectedOptions[0]?.hasAttribute('data-addition-company')){const mark=parentDoc.createElement('span');mark.className='object-detail-material-source';mark.dataset.additionCompany='';mark.textContent='C';mark.title='In company catalog';mark.setAttribute('aria-label','In company catalog');fields.push(mark);}
form.q.querySelector('span').textContent=form.choice?.unit||'';
        form.input.contentEditable=String(Boolean(form.choice));form.input.tabIndex=form.choice?0:-1;form.input.setAttribute('aria-disabled',String(!form.choice));form.actions.querySelector('[data-addition-action="done"]').disabled=!form.choice;
        for(const field of fields)form.node.insertBefore(field,form.q);
    }
    function openMaterial(){
        if(forms.material)return;
        if(!readCatalog()){
            if(request)return;
            const submit=parentWindow.__costerlySubmitMaterialEdit;if(typeof submit!=='function')return;
            request={id:crypto.randomUUID(),scope,preview:true,edits:[{field:'additional_options',lineId:'__additional_options__'}]};
            trigger('material')?.setAttribute('data-options-pending','');submit(request);return;
        }
        const group=catalog.groups.length===1?catalog.groups[0].code:'';
        const families=catalog.families.filter(f=>f.group===group);
        const form=forms.material={...shell('material'),group,family:families.length===1?families[0].code:'',values:{}};
        trigger('material').after(form.node);trigger('material').hidden=true;materialFields();form.node.querySelector('select')?.focus();
    }
    function openWork(){
        if(forms.work)return;
        const form=forms.work=shell('work');
        const title=parentDoc.createElement('span');title.className='object-detail-addition-work-title';title.textContent='Additional Work';form.node.prepend(title);
        trigger('work').before(form.node);trigger('work').hidden=true;
        const target=parentDoc.querySelector('[data-cost-band="labor"] > .object-detail-labor-body > .object-detail-cost-column-headings [data-labor-column="hours"]');
        if(target){const h=target.getBoundingClientRect(),r=form.node.getBoundingClientRect(),q=form.q.getBoundingClientRect();
            const padding=parseFloat(parentWindow.getComputedStyle(form.node).paddingLeft)||0;
            form.node.style.setProperty('--addition-work-offset',Math.max(0,h.left+h.width/2-r.left-padding-q.width/2)+'px');}
        form.input.focus();
    }
    function done(kind){
        const form=forms[kind];if(!form)return;
        const raw=form.input.textContent.trim().replace(',','.');const value=Number(raw);
        const valid=/^(?:\d+(?:\.\d{0,4})?|\.\d{1,4})$/.test(raw)&&value>0&&value<=1000000
            &&(kind!=='work'||Math.abs(value*10-Math.round(value*10))<1e-8);
        form.input.setAttribute('aria-invalid',String(!valid));if(!valid){form.input.focus();return;}
        if(kind==='work'){
            const row=parentDoc.querySelector('[data-cost-band="additional-work"]');
            const input=row?.querySelector('[data-field="labor_hours"]');if(!input)return;
            const edit={field:'labor_hours',lineId:'additional-work'};
            const saved=Number(input.dataset.originalValue??0);
            const before=Number(draft.get(editKey(edit))?.value??saved);
            edit.value=Math.round((saved+value)*10)/10;
            draft.set(editKey(edit),{...edit,value:Math.round((before+value)*10)/10});row.hidden=false;row.dataset.costUnknown='false';setEditableValue(input,String(Math.round((before+value)*10)/10));
            close(kind);previewLabor();updateSaveControls();submitDraft(false,false,'adding_work',[edit]);return;
        }
        if(!form.choice)return;
        const edit={field:'additional_material',lineId:'__additional_material__:additional-material-'+crypto.randomUUID(),value:{choice_id:form.choice.id,quantity:value}};
        draft.set(editKey(edit),edit);close(kind);updateSaveControls();submitDraft(false,false,'adding_material',[edit]);
    }
    function click(event){
        const addMaterial=event.target.closest('[data-add-material]'),addWork=event.target.closest('[data-add-work]'),action=event.target.closest('[data-addition-action]');
        if(!addMaterial&&!addWork&&!action)return false;
        event.preventDefault();event.stopImmediatePropagation();
        if(action){const kind=action.dataset.additionKind;if(action.dataset.additionAction==='cancel')close(kind);else done(kind);}
        else if(addMaterial)openMaterial();else openWork();
        return true;
    }
    function change(event){
        const input=event.target.closest('[data-addition-select]');if(!input)return false;
        event.stopImmediatePropagation();const form=forms.material;if(!form)return true;
        const code=input.dataset.additionSelect;
        if(code==='group'){form.group=input.value;const families=catalog.families.filter(f=>f.group===form.group);form.family=families.length===1?families[0].code:'';form.values={};form.input.textContent='';}
        else if(code==='family'){form.family=input.value;form.values={};form.input.textContent='';}
        else{form.values[code]=input.value;const family=catalog.families.find(f=>f.code===form.family);for(const next of family.attributes.slice(family.attributes.indexOf(code)+1))delete form.values[next];}
        materialFields();form.node.querySelector(`[data-addition-select="${code}"]`)?.focus();return true;
    }
    function keydown(event){const form=event.target.closest('[data-addition-editor]');if(!form)return false;
        if(event.key==='Escape'){event.preventDefault();event.stopImmediatePropagation();close(form.dataset.additionEditor);return true;}
        if(event.key==='Enter'){event.preventDefault();event.stopImmediatePropagation();done(form.dataset.additionEditor);return true;}return false;}
    function receive(result){if(!request||result.id!==request.id)return false;request=null;const button=trigger('material');button?.removeAttribute('data-options-pending');
        if(result.error){if(button)button.title=result.error;return true;}catalog=result.additional_catalog;openMaterial();return true;}
    return {click,change,keydown,receive,pending:()=>[...draft.values()].filter(e=>e.field==='additional_material'),
        afterReceipt:result=>{if(result.additional_catalog)catalog=result.additional_catalog;},
        cleanup(){for(const kind of ['material','work'])close(kind);request=null;}};
})();
