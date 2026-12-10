(() => {
    const doc = parent.document;
    const prior = parent.__costerlyProjectsCleanup;
    if (prior) prior();
    let deleteDialog;
    const protectOpenDisclosure = createOpenDisclosureGuard('[data-projects-disclosure]', '[data-disclosure-title]');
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
        protectOpenDisclosure(event);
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
        const remove = event.target.closest('[data-delete-estimate]');
        if (remove) {
            const key = CSS.escape(remove.dataset.deleteEstimate);
            menu.open = false;
            deleteDialog = showConfirmationDialog(doc, {
                title: 'Delete Estimate',
                description: 'This action cannot be undone',
                cancelLabel: 'Cancel', confirmLabel: 'Delete Estimate',
                opener: menu.querySelector(':scope > summary'),
                onConfirm: () => doc.querySelector('.st-key-projects_delete_' + key + ' button')?.click(),
            });
        }
    }
    function submitCombination(event) {
        const button = event.target.closest('.projects-combine');
        if (!button || button.disabled) return;
        const values = update(button.closest('.projects-project'));
        const input = doc.querySelector('.st-key-projects_combine_versions input');
        if (!input || values.length < 2) return;
        event.preventDefault();
        button.disabled = true;
        button.setAttribute('aria-busy', 'true');
        button.textContent = 'Combining Estimates…';
        const setter = Object.getOwnPropertyDescriptor(parent.HTMLInputElement.prototype,'value').set;
        // Streamlit ignores an unchanged text value, even after a failed request.
        setter.call(input, JSON.stringify({versions: values, submission: parent.crypto.randomUUID()}));
        input.dispatchEvent(new parent.Event('input', {bubbles:true}));
        input.dispatchEvent(new parent.KeyboardEvent('keydown', {key:'Enter',code:'Enter',keyCode:13,which:13,bubbles:true}));
    }

    const failed = doc.querySelector('[data-project-combine-failed]:not([data-stale="true"] [data-project-combine-failed])');
    if (failed) {
        const selected = new Set(JSON.parse(failed.dataset.projectCombineFailed));
        const projects = new Set();
        for (const box of doc.querySelectorAll('.projects-combine-choice')) {
            if (!selected.has(box.dataset.versionId)) continue;
            box.checked = true;
            const project = box.closest('.projects-project');
            projects.add(project);
            for (let details = box.closest('details'); details; details = details.parentElement.closest('details')) {
                details.open = true;
            }
        }
        for (const project of projects) {
            const button = project.querySelector('.projects-combine');
            button.disabled = false;
            button.removeAttribute('aria-busy');
            button.textContent = 'Combine Estimates';
            update(project);
        }
    }
    doc.addEventListener('change',change);
    doc.addEventListener('click',click,true);
    doc.addEventListener('costerly:combine-estimates', submitCombination);
    parent.__costerlyProjectsCleanup = () => {
        deleteDialog?.remove();
        doc.removeEventListener('change',change);
        doc.removeEventListener('click',click,true);
        doc.removeEventListener('costerly:combine-estimates', submitCombination);
    };
})();
