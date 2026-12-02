// Included in the existing Object input guard. One delegated click/change path,
// lazy owned catalog reads on pencil only, no polling or additional observers.
const sheetEditor = (() => {
    const states = new Map();
    const touched = new Map();
    const options = new Map();
    let open = null;
    let optionRequest = null;
    const selectorFields = new Set(['sheet_material', 'material_excluded']);
    const keyFor = id => '__sheet_scope__:' + id;
    const stateFor = row => {
        const data = rowPreview(row), group = data.sheet_scope;
        if (!group) return null;
        if (!states.has(group.id)) {
            const base = String(group.choice || group.source_choice || 'source').split('@')[0];
            const choice = `${base}@${Number(group.thickness_mm)}`;
            states.set(group.id, {id:group.id, choice, excluded:!!data.purchase_excluded,
                originalChoice:choice, originalExcluded:!!data.purchase_excluded});
        }
        return states.get(group.id);
    };
    const rowFor = id => materialRows().find(row => rowPreview(row).sheet_scope?.id === id);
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
            toggle.setAttribute('aria-label', `${state.excluded ? 'Restore' : 'Exclude'} purchase ${rowPreview(row).item}`);
        }
        const pencil = row.querySelector('[data-sheet-edit]'); if (pencil) pencil.disabled=state.excluded;
        for (const input of row.querySelectorAll('[contenteditable]')) {
            input.contentEditable=String(!state.excluded);
            if (state.excluded) input.setAttribute('aria-disabled','true'); else input.removeAttribute('aria-disabled');
        }
    }
    function render() {
        parentDoc.querySelectorAll('.object-detail-sheet-editor').forEach(node=>node.remove());
        if (!open) return;
        const row=rowFor(open.id); if (!row) {open=null;return;}
        const state=stateFor(row), data=options.get(open.id);
        const editor=parentDoc.createElement('div');
        editor.className='object-detail-sheet-editor';
        editor.dataset.sheetEditorFor=open.id;
        if (!data) {
            const text=parentDoc.createElement('span');text.textContent=open.error || 'Loading…';
            editor.appendChild(text);
        } else if (!data.choices.length) {
            const text=parentDoc.createElement('span');text.textContent='No compatible catalog material is available';
            editor.appendChild(text);
        } else {
            const [base,thickness]=state.choice.split('@');
            for (const [kind,label] of [['family','Material'],['thickness','Thickness']]) {
                const host=parentDoc.createElement('label');host.textContent=label;
                const input=parentDoc.createElement('select');input.dataset.sheetSelect=kind;
                input.setAttribute('aria-label',label);
                const items=kind==='family' ? data.choices.map(c=>[c.value,c.label]) :
                    (data.choices.find(c=>c.value===base)?.thicknesses || []).map(n=>[String(n),`${n} mm`]);
                for (const [value,text] of items) {const option=parentDoc.createElement('option');option.value=value;option.textContent=text;input.appendChild(option);}
                input.value=kind==='family' ? base : String(Number(thickness));host.appendChild(input);editor.appendChild(host);
            }
        }
        const actions=parentDoc.createElement('span');
        for (const [kind,label] of [['cancel','Cancel'],['done','Done']]) {
            const button=parentDoc.createElement('button');button.type='button';button.dataset.sheetEditorAction=kind;button.textContent=label;actions.appendChild(button);
        }
        editor.appendChild(actions);row.after(editor);
    }
    function requestOptions(id) {
        const submit=parentWindow.__costerlySubmitMaterialEdit;
        if (typeof submit!=='function') {open.error='The editor is connecting';render();return;}
        const request={id:crypto.randomUUID(),scope,preview:true,edits:[{field:'sheet_options',lineId:keyFor(id)}]};
        optionRequest={id:request.id,group:id};submit(request);
    }
    function click(event) {
        const edit=event.target.closest('[data-sheet-edit]');
        const exclude=event.target.closest('[data-sheet-exclude]');
        const action=event.target.closest('[data-sheet-editor-action]');
        if (!edit&&!exclude&&!action) return;
        event.preventDefault();event.stopImmediatePropagation();
        if (action&&open) {
            if (action.dataset.sheetEditorAction==='cancel') {
                const state=states.get(open.id);
                if (state.choice!==open.before.choice) {setEdit(state,'sheet_material',open.before.choice);submitDraft(false,true);}
            }
            open=null;render();updateSaveControls();return;
        }
        const row=(edit||exclude).closest('[data-material-preview]'), state=stateFor(row);
        if (edit) {
            if (edit.disabled) return;
            open={id:state.id,before:{...state}};render();
            if (!options.has(state.id)) requestOptions(state.id);
        } else {
            setEdit(state,'material_excluded',!state.excluded);reflect(state);updateSaveControls();submitDraft(false,true);
        }
    }
    function change(event) {
        const input=event.target.closest('[data-sheet-select]');if (!input||!open) return;
        event.stopImmediatePropagation();
        const state=states.get(open.id);let [base,thickness]=state.choice.split('@');
        if (input.dataset.sheetSelect==='family') {
            base=input.value;
            const values=options.get(open.id).choices.find(c=>c.value===base).thicknesses;
            thickness=[...values].sort((a,b)=>Math.abs(a-Number(thickness))-Math.abs(b-Number(thickness))||b-a)[0];
        } else thickness=input.value;
        setEdit(state,'sheet_material',`${base}@${Number(thickness)}`);render();
        parentDoc.querySelector(`[data-sheet-select="${input.dataset.sheetSelect}"]`)?.focus();
        if (activeSave) activeSave.frontMaterialPending=true;
        updateSaveControls();submitDraft(false,true);
    }
    function receive(result) {
        if (!optionRequest||result.id!==optionRequest.id) return false;
        const id=optionRequest.group;optionRequest=null;
        if (!open||open.id!==id) return true;
        if (result.error) open.error=result.error;
        else options.set(id,result.sheet_options || {choices:[]});
        render();return true;
    }
    function stale(edit) {
        if (!selectorFields.has(edit.field)) return false;
        const id=edit.lineId.replace('__sheet_scope__:','');const state=states.get(id);
        return !!state && edit.value!==(edit.field==='sheet_material' ? state.choice : state.excluded);
    }
    function afterReceipt(result) {
        for (const row of materialRows()) {
            const base=rowPreview(row);if (!base.sheet_scope) continue;
            const state=stateFor(row);
            if (!result.preview) {
                state.originalChoice=`${String(base.sheet_scope.choice||base.sheet_scope.source_choice||'source').split('@')[0]}@${Number(base.sheet_scope.thickness_mm)}`;
                state.originalExcluded=!!base.purchase_excluded;
                for (const field of selectorFields) if (!draft.has(editKey({field,lineId:keyFor(state.id)}))) touched.get(state.id)?.delete(field);
            }
            reflect(state);
        }
        render();
    }
    function previewRows(nextCount,count,quantityEdit) {
        const groups=new Map(), result=new Map();
        for (const row of materialRows()) {
            const base=rowPreview(row);if (!base.sheet_scope) continue;
            const state=stateFor(row), required=rowField(row,'required_material'), purchase=rowField(row,'purchase_quantity');
            const req=required&&draft.get(editKey(contextFor(required))), buy=purchase&&draft.get(editKey(contextFor(purchase)));
            const requiredValue=req?Number(req.value):Number(base.required_material_value)*nextCount/count;
            const key=base.sheet_stock_key;
            if (!groups.has(key)) groups.set(key,[]);
            groups.get(key).push({row,base,state,required,purchase,req,buy,requiredValue});
        }
        for (const members of groups.values()) {
            const active=members.filter(m=>!m.state.excluded), base=members[0].base;
            const changed=members.some(m=>m.req||m.state.excluded!==!!m.base.purchase_excluded)||quantityEdit;
            let total=Number(base.sheet_parent_quantity||0);
            if (changed&&base.stock_coverage>0) total=Math.max(0,Math.ceil(((base.prior_required||0)+active.reduce((n,m)=>n+m.requiredValue,0))/base.stock_coverage-1e-10)-(base.prior_purchase_quantity||0));
            const manual=active.filter(m=>m.buy);
            if (manual.length) total+=manual.reduce((n,m)=>n+Number(m.buy.value)-Number(m.base.sheet_scope_quantity),0);
            let remaining=Math.max(0,total-manual.reduce((n,m)=>n+Number(m.buy.value),0)), prior=0;
            const automatic=active.filter(m=>!m.buy);
            for (const m of members) {
                let bought=Number(m.base.purchase_quantity_value||0);
                if (m.state.excluded) {result.set(m.row,{row:m.row,base:m.base,cost:0});continue;}
                if (m.buy) bought=Number(m.buy.value);
                else if (changed||manual.length) {
                    bought=m===automatic.at(-1)?remaining:Math.min(remaining,Math.max(0,Math.ceil((prior+m.requiredValue)/m.base.stock_coverage)-Math.ceil(prior/m.base.stock_coverage)));
                    remaining-=bought;prior+=m.requiredValue;
                }
                if (m.required&&parentDoc.activeElement!==m.required&&!m.req) setEditableValue(m.required,quantityText(m.requiredValue,m.required));
                if (m.purchase&&parentDoc.activeElement!==m.purchase&&!m.buy) setEditableValue(m.purchase,quantityText(bought,m.purchase));
                result.set(m.row,{row:m.row,base:m.base,cost:!changed&&!manual.length?Number(m.base.total||0):bought*Number(m.base.purchase_unit_cost||0)});
            }
        }
        return result;
    }
    materialRows().forEach(stateFor);
    parentDoc.addEventListener('click',click,true);parentDoc.addEventListener('change',change,true);
    return {pending,receive,stale,afterReceipt,previewRows,render,
        cleanup(){parentDoc.removeEventListener('click',click,true);parentDoc.removeEventListener('change',change,true);parentDoc.querySelectorAll('.object-detail-sheet-editor').forEach(n=>n.remove());optionRequest=null;}};
})();
