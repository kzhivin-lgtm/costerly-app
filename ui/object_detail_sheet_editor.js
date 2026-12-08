// Included in the existing Object input guard. One delegated click/change path,
// prepared owned choices, a cold-read fallback, no polling or added observers.
const sheetEditor = (() => {
    const states = new Map();
    const touched = new Map();
    const options = new Map();
    let open = null;
    let optionRequest = null;
    const selectorFields = new Set(['sheet_material', 'material_excluded']);
    const keyFor = id => states.get(id)?.lineId || '__sheet_scope__:' + id;
    const stateFor = row => {
        const data = rowPreview(row), group = data.sheet_scope || data.purchase_scope;
        if (!group) return null;
        if (!states.has(group.id)) {
            const base = String(group.choice || group.source_choice || 'source').split('@')[0];
            const choice = `${base}@${Number(group.thickness_mm)}`;
            states.set(group.id, {id:group.id, lineId:(data.sheet_scope?'__sheet_scope__:':'__purchase_scope__:')+group.id, choice, excluded:!!data.purchase_excluded,
                originalChoice:choice, originalExcluded:!!data.purchase_excluded});
        }
        if (group.options) options.set(group.id,{choices:group.options});
        return states.get(group.id);
    };
    const rowFor = id => materialRows().find(row => (rowPreview(row).sheet_scope||rowPreview(row).purchase_scope)?.id === id);
    const setEdit = (state, field, value) => {
        state[field === 'sheet_material' ? 'choice' : 'excluded'] = value;
        const edit = {field, lineId:keyFor(state.id), value};
        const original = field === 'sheet_material' ? state.originalChoice : state.originalExcluded;
        if (value === original) draft.delete(editKey(edit));
        else draft.set(editKey(edit), edit);
        if (!touched.has(state.id)) touched.set(state.id, new Set());
        touched.get(state.id).add(field);
    };
    const pending = () => [...touched].flatMap(([id, fields]) => [...fields].map(field => ({
        field, lineId:keyFor(id), value:field === 'sheet_material' ? states.get(id).choice : states.get(id).excluded,
    })));
    function reflect(state) {
        const row = rowFor(state.id); if (!row) return;
        row.dataset.purchaseExcluded = String(state.excluded);
        const toggle = row.querySelector('[data-sheet-exclude]');
        if (toggle) {
            toggle.setAttribute('aria-pressed', String(state.excluded));
            toggle.innerHTML = purchaseIcon(state.excluded);
            toggle.setAttribute('aria-label', `${state.excluded ? 'Restore' : 'Exclude'} purchase ${rowPreview(row).item}`);
        }
        const pencil = row.querySelector('[data-sheet-edit]');
        if (pencil) {
            pencil.disabled=state.excluded;
            const loading=optionRequest?.group===state.id;
            pencil.toggleAttribute('data-options-pending',loading);
            if(loading)pencil.setAttribute('aria-busy','true');else pencil.removeAttribute('aria-busy');
        }
        for (const input of row.querySelectorAll('[contenteditable]')) {
            input.contentEditable=String(!state.excluded);
            if (state.excluded) input.setAttribute('aria-disabled','true'); else input.removeAttribute('aria-disabled');
        }
    }
    function purchaseIcon(restore) {
        return '<svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+
            (restore?'<path d="M3 3v4h4M3.4 6.5A5 5 0 1 1 3.5 11"/>':'<path d="m4 4 8 8M12 4l-8 8"/>')+'</svg>';
    }
    function render() {
        parentDoc.querySelectorAll('.object-detail-sheet-editor[data-sheet-editor-for]').forEach(node=>node.remove());
        materialRows().forEach(row=>{const state=stateFor(row);if(state)reflect(state);});
        if (!open) return;
        const row=rowFor(open.id); if (!row) {open=null;return;}
        const data=options.get(open.id);
        if (!data&&!open.error) return;
        const editor=parentDoc.createElement('div');editor.className='object-detail-sheet-editor';editor.dataset.sheetEditorFor=open.id;
        if (open.error||!data.choices.length) {
            const text=parentDoc.createElement('span');text.textContent=open.error||'No compatible catalog material is available';editor.appendChild(text);
        } else {
            const [base,thickness]=open.choice.split('@');
            for (const [kind,label] of [['family','Material'],['thickness','Thickness']]) {
                const host=parentDoc.createElement('span');host.className='object-detail-sheet-select';
                const input=parentDoc.createElement('select');input.dataset.sheetSelect=kind;input.setAttribute('aria-label',label);
                const items=kind==='family'?data.choices.map(c=>[c.value,c.label]):
                    (data.choices.find(c=>c.value===base)?.thicknesses||[]).map(n=>[String(n),`${n} mm`]);
                for (const [value,text] of items) {
                    const option=parentDoc.createElement('option');option.value=value;option.textContent=text;input.appendChild(option);
                    const size=parentDoc.createElement('span');size.className='object-detail-sheet-select-size';size.textContent=text;size.setAttribute('aria-hidden','true');host.appendChild(size);
                }
                input.value=kind==='family'?base:String(Number(thickness));host.appendChild(input);editor.appendChild(host);
            }
        }
        const actions=parentDoc.createElement('span');actions.className='object-detail-sheet-editor-actions';
        for (const [kind,label] of [['cancel','Cancel'],['done','Done']]) {
            const button=parentDoc.createElement('button');button.type='button';button.dataset.sheetEditorAction=kind;button.textContent=label;button.disabled=kind==='done'&&(!data?.choices.length);actions.appendChild(button);
        }
        editor.appendChild(actions);row.after(editor);
    }
    function requestOptions(id) {
        const submit=parentWindow.__costerlySubmitMaterialEdit;
        if (typeof submit!=='function') {open.error='The editor is connecting';render();return;}
        const request={id:crypto.randomUUID(),scope,preview:true,edits:[{field:'sheet_options',lineId:keyFor(id)}]};
        optionRequest={id:request.id,group:id};render();submit(request);
    }
    function click(event) {
        if(additions.click(event))return;
        const edit=event.target.closest('[data-sheet-edit]');
        const exclude=event.target.closest('[data-sheet-exclude]');
        const action=event.target.closest('[data-sheet-editor-action]');
        if (!edit&&!exclude&&!action) return;
        event.preventDefault();event.stopImmediatePropagation();
        if (action&&open) {
            const state=states.get(open.id),next=open.choice;
            const apply=action.dataset.sheetEditorAction==='done'&&next!==state.choice;
            open=null;
            if (apply) setEdit(state,'sheet_material',next);
            render();updateSaveControls();
            if (apply) {if(activeSave)activeSave.frontMaterialPending=true;updateSaveControls();submitDraft(false,true);}
            return;
        }
        const row=(edit||exclude).closest('[data-material-preview]'),state=stateFor(row);
        if (edit) {
            if (edit.disabled) return;
            if(open?.id===state.id){open=null;render();return;}
            open={id:state.id,choice:state.choice};render();
            if (!options.has(state.id)) requestOptions(state.id);
        } else {
            setEdit(state,'material_excluded',!state.excluded);if(open?.id===state.id)open=null;
            reflect(state);render();previewMaterials();updateSaveControls();
        }
    }
    function change(event) {
        if(additions.change(event))return;
        const input=event.target.closest('[data-sheet-select]');if (!input||!open) return;
        event.stopImmediatePropagation();let [base,thickness]=open.choice.split('@');
        if (input.dataset.sheetSelect==='family') {
            base=input.value;const values=options.get(open.id).choices.find(c=>c.value===base).thicknesses;
            thickness=[...values].sort((a,b)=>Math.abs(a-Number(thickness))-Math.abs(b-Number(thickness))||b-a)[0];
        } else thickness=input.value;
        open.choice=`${base}@${Number(thickness)}`;render();
        parentDoc.querySelector(`[data-sheet-select="${input.dataset.sheetSelect}"]`)?.focus();
    }
    function receive(result) {
        if (!optionRequest||result.id!==optionRequest.id) return false;
        const id=optionRequest.group;optionRequest=null;
        if (result.error) {if(open?.id===id)open.error=result.error;}
        else options.set(id,result.sheet_options || {choices:[]});
        render();return true;
    }
    function stale(edit) {
        if (!selectorFields.has(edit.field)) return false;
        const id=edit.lineId.replace('__sheet_scope__:','').replace('__purchase_scope__:','');const state=states.get(id);
        return !!state && edit.value!==(edit.field==='sheet_material' ? state.choice : state.excluded);
    }
    function afterReceipt(result) {
        for (const row of materialRows()) {
            const base=rowPreview(row);if (!base.sheet_scope&&!base.purchase_scope) continue;
            const state=stateFor(row);
            if (!result.preview) {
                if(base.sheet_scope)state.originalChoice=`${String(base.sheet_scope.choice||base.sheet_scope.source_choice||'source').split('@')[0]}@${Number(base.sheet_scope.thickness_mm)}`;
                state.originalExcluded=!!base.purchase_excluded;
                for (const field of selectorFields) if (!draft.has(editKey({field,lineId:keyFor(state.id)}))) touched.get(state.id)?.delete(field);
            }
            reflect(state);
        }
        render();
    }
    function sheetUnits(total, members) {
        const key=m=>String(m.base.sheet_scope?.id||m.base.purchase_quantity_line_id);
        const priority=(a,b)=>Number(!a.base.sheet_scope?.front)-Number(!b.base.sheet_scope?.front)
            ||b.requiredValue-a.requiredValue||key(a).localeCompare(key(b));
        const ordered=[...members].sort(priority), units=new Map(members.map(m=>[m,0]));
        let remaining=Math.max(0,Math.trunc(total));
        for(const m of ordered){if(!remaining)break;units.set(m,1);remaining--;}
        const area=members.reduce((n,m)=>n+m.requiredValue,0);
        if(remaining&&area>0){
            const shares=new Map(members.map(m=>[m,remaining*m.requiredValue/area]));
            for(const m of members)units.set(m,units.get(m)+Math.floor(shares.get(m)));
            const residue=remaining-[...shares.values()].reduce((n,v)=>n+Math.floor(v),0);
            ordered.sort((a,b)=>(shares.get(b)%1)-(shares.get(a)%1)||Number(!a.base.sheet_scope?.front)-Number(!b.base.sheet_scope?.front)||key(a).localeCompare(key(b)));
            for(const m of ordered.slice(0,residue))units.set(m,units.get(m)+1);
        }else if(remaining&&ordered.length)units.set(ordered[0],units.get(ordered[0])+remaining);
        return units;
    }
    function previewRows(nextCount,count,quantityEdit) {
        const groups=new Map(), result=new Map();
        for (const row of materialRows()) {
            const base=rowPreview(row);
            if(!base.sheet_scope&&!base.scoped_purchase){
                const state=stateFor(row);
                if(state&&(state.excluded||state.excluded!==!!base.purchase_excluded))result.set(row,{row,base,cost:state.excluded?0:Number(base.excluded_display_total??base.total??0)});
                continue;
            }
            const state=stateFor(row), required=rowField(row,'required_material'), purchase=rowField(row,'purchase_quantity');
            const req=required&&draft.get(editKey(contextFor(required))), buy=purchase&&draft.get(editKey(contextFor(purchase)));
            const requiredValue=req?Number(req.value):Number(base.required_material_value)*nextCount/count;
            const key=base.sheet_stock_key;
            if (!groups.has(key)) groups.set(key,[]);
            groups.get(key).push({row,base,state,required,purchase,req,buy,requiredValue});
        }
        for (const members of groups.values()) {
            const active=members.filter(m=>!m.state.excluded), base=members[0].base;
            const priceChanged=members.some(m=>draft.has(editKey({field:"unit_price",lineId:m.base.unit_price_line_id})));
            const changed=members.some(m=>m.req||m.state.excluded!==!!m.base.purchase_excluded)||quantityEdit;
            const rounded=n=>['sheet','piece','linear_stock'].includes(base.purchase_kind)?Math.ceil(n-1e-10):n;
            let total=Number(base.sheet_parent_quantity||0);
            if (changed&&base.stock_coverage>0) total=Math.max(0,rounded(((base.prior_required||0)+active.reduce((n,m)=>n+m.requiredValue,0))/base.stock_coverage)-(base.prior_purchase_quantity||0));
            const manual=active.filter(m=>m.buy||(m.base.purchase_is_manual&&!m.req));
            if (manual.length) total+=manual.reduce((n,m)=>n+Number(m.buy?.value??m.base.purchase_quantity_value)-Number(m.base.sheet_scope_quantity),0);
            let remaining=Math.max(0,total-manual.reduce((n,m)=>n+Number(m.buy?.value??m.base.purchase_quantity_value),0)), prior=0;
            const automatic=active.filter(m=>!manual.includes(m));
            const units=base.purchase_kind==='sheet'&&base.sheet_cost_pool?sheetUnits(remaining,automatic):null;
            const area=active.reduce((n,m)=>n+m.requiredValue,0), pool=base.sheet_cost_pool;
            const projectArea=area+Number(pool?.other_required||0);
            const allocated=pool&&projectArea>0
                ? (total+Number(pool.other_quantity||0))*unitPriceFor(base)*area/projectArea : null;
            const areaCents=allocated==null?0:Math.round(allocated*100);
            let remainingCents=areaCents;
            for (const m of members) {
                let bought=Number(m.base.purchase_quantity_value||0);
                if (m.state.excluded) {result.set(m.row,{row:m.row,base:m.base,cost:0});continue;}
                if (manual.includes(m)) bought=Number(m.buy?.value??m.base.purchase_quantity_value);
                else if (changed||manual.length) {
                    bought=units?units.get(m):m===automatic.at(-1)?remaining:Math.min(remaining,Math.max(0,rounded((prior+m.requiredValue)/m.base.stock_coverage)-rounded(prior/m.base.stock_coverage)));
                    remaining-=bought;prior+=m.requiredValue;
                }
                if (m.required&&parentDoc.activeElement!==m.required&&!m.req) setEditableValue(m.required,quantityText(m.requiredValue,m.required));
                if(m.purchase)m.purchase.dataset.sharedZero=String(m.base.purchase_kind==='sheet'&&!manual.includes(m)&&m.requiredValue>0);
                if (m.purchase&&parentDoc.activeElement!==m.purchase&&!m.buy) setEditableValue(m.purchase,quantityText(bought,m.purchase));
                let cost=Number(m.base.total||0);
                if (changed||manual.length||priceChanged) {
                    if (pool&&area>0) {
                        const cents=m===active.at(-1)?remainingCents:Math.round(areaCents*m.requiredValue/area);
                        remainingCents-=cents;cost=cents/100;
                    } else cost=bought*unitPriceFor(m.base);
                }
                result.set(m.row,{row:m.row,base:m.base,cost});
            }
        }
        return result;
    }
    function keydown(event){if(additions.keydown(event))return;if(event.key==='Escape'&&open){event.preventDefault();event.stopImmediatePropagation();open=null;render();}}
    materialRows().forEach(stateFor);
    parentDoc.addEventListener('keydown',keydown,true);
    parentDoc.addEventListener('click',click,true);parentDoc.addEventListener('change',change,true);
    return {pending,receive,stale,afterReceipt,previewRows,render,
        cleanup(){parentDoc.removeEventListener('keydown',keydown,true);parentDoc.removeEventListener('click',click,true);parentDoc.removeEventListener('change',change,true);parentDoc.querySelectorAll('.object-detail-sheet-editor:not([data-work-route])').forEach(n=>n.remove());optionRequest=null;}};
})();
