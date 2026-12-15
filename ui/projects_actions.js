(() => {
    const doc = parent.document;
    const prior = parent.__costerlyProjectsCleanup;
    if (prior) prior();
    let deleteDialog;
    const protectOpenDisclosure = createOpenDisclosureGuard('[data-projects-disclosure]', '[data-disclosure-title]');
    const choices = project => [...project.querySelectorAll('.projects-combine-choice')];
    function update(project) {
        const inputs = choices(project);
        const sources = new Map(inputs.map(input => [input, JSON.parse(input.dataset.fileIds)]));
        const selected = inputs.filter(input => input.checked);
        const selectedFiles = new Set(selected.flatMap(input => sources.get(input)));
        const key = files => [...files].sort().join(',');
        const available = new Map();
        const combined = new Set();
        for (const files of sources.values()) {
            if (files.length) available.set(key(files), files);
            if (files.length > 1) combined.add(key(files));
        }
        const memo = new Map();
        function canExtend(files) {
            const current = key(files);
            if (!memo.has(current)) {
                memo.set(current, [...available.values()].some(other => canAdd(files, other)));
            }
            return memo.get(current);
        }
        function canAdd(files, other) {
            if (!other.length || other.some(file => files.has(file))) return false;
            const union = new Set([...files, ...other]);
            return !combined.has(key(union)) || canExtend(union);
        }
        for (const input of inputs) {
            const files = sources.get(input);
            input.disabled = !input.checked && (selected.length
                ? !canAdd(selectedFiles, files)
                : !files.length || !canExtend(new Set(files)));
        }
        const ready = selected.length >= 2 && !combined.has(key(selectedFiles));
        const selectedGroups = new Set(selected.map(input => input.closest('.projects-file')));
        for (const marker of project.querySelectorAll('.projects-file-selected')) {
            marker.hidden = !selectedGroups.has(marker.closest('.projects-file'));
        }
        const actions = project.querySelector('.projects-combine-actions');
        actions.hidden = !selected.length;
        const count = actions.querySelector('.projects-combine-count');
        const label = selected.length + ' selected';
        if (count.textContent !== label) count.textContent = label;
        const button = actions.querySelector('.projects-combine');
        button.disabled = !ready || button.hasAttribute('aria-busy');
        return ready ? selected.map(input => input.dataset.versionId) : [];
    }
    function change(event) {
        if (event.target.matches('.projects-combine-choice')) update(event.target.closest('.projects-project'));
    }
    function click(event) {
        protectOpenDisclosure(event);
        // Streamlit can replace the history while keeping this script mounted.
        // Refresh only the project being opened, before its choices are visible.
        const summary = event.target.closest('summary[data-projects-disclosure]');
        if (summary && !summary.parentElement.open && !event.target.closest('a,button,.projects-version-menu')) {
            const project = summary.closest('.projects-project');
            if (project) update(project);
        }
        const menu = event.target.closest('.projects-version-menu');
        if (menu && event.target.closest('.projects-version-menu > summary') &&
            menu.closest('.projects-file > summary')) {
            // The nested menu and file disclosure have independent activation.
            event.preventDefault();
            menu.open = !menu.open;
        }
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
    doc.querySelectorAll('.projects-project').forEach(update);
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
