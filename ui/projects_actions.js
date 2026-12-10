(() => {
    const doc = parent.document;
    const prior = parent.__costerlyProjectsCleanup;
    if (prior) prior();
    const choices = project => [...project.querySelectorAll('.projects-combine-choice')];
    function update(project) {
        const inputs = choices(project);
        const selected = inputs.filter(input => input.checked);
        const files = new Set(selected.map(input => input.dataset.fileId));
        inputs.forEach(input => {
            input.disabled = !input.checked && files.has(input.dataset.fileId);
            input.closest('.projects-version').classList.toggle('projects-choice-locked', input.disabled);
        });
        project.querySelector('.projects-combine-actions').hidden = files.size < 2;
        return selected.map(input => input.dataset.versionId);
    }
    function change(event) {
        if (event.target.matches('.projects-combine-choice')) update(event.target.closest('.projects-project'));
    }
    function click(event) {
        const box = event.target.closest('.projects-combine-choice');
        const menu = event.target.closest('.projects-version-menu');
        if (event.target.closest('.projects-version-menu > summary') && event.target.closest('.projects-version > summary')) {
            event.preventDefault();
            menu.open = !menu.open;
        }
        if (box) event.stopPropagation();
        doc.querySelectorAll('.projects-version-menu[open]').forEach(other => {
            if (other !== menu) other.open = false;
        });
        const combine = event.target.closest('.projects-combine');
        const remove = event.target.closest('[data-delete-estimate]');
        if (combine) {
            const values = update(combine.closest('.projects-project'));
            const input = doc.querySelector('.st-key-projects_combine_versions input');
            if (!input || values.length < 2) return;
            const setter = Object.getOwnPropertyDescriptor(parent.HTMLInputElement.prototype,'value').set;
            setter.call(input,JSON.stringify(values));
            input.dispatchEvent(new parent.Event('input',{bubbles:true}));
            input.dispatchEvent(new parent.KeyboardEvent('keydown',{key:'Enter',code:'Enter',keyCode:13,which:13,bubbles:true}));
            combine.disabled = true;
        }
        if (remove && parent.confirm('Delete this estimate from All Projects?')) {
            const key = CSS.escape(remove.dataset.deleteEstimate);
            doc.querySelector('.st-key-projects_delete_' + key + ' button')?.click();
        }
    }
    doc.addEventListener('change',change);
    doc.addEventListener('click',click,true);
    parent.__costerlyProjectsCleanup = () => {
        doc.removeEventListener('change',change);
        doc.removeEventListener('click',click,true);
    };
})();
