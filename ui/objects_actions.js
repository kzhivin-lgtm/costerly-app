(() => {
    const host = window.parent;
    const doc = host.document;
    const estimateId = __ESTIMATE_ID__;
    const key = "__costerlyObjectsActionsCleanup";
    if (host[key]) host[key]();
    const dirty = host.__costerlyProposalDrafts ||= new Map();
    function revoke() {
        const generate = doc.querySelector('[class*="st-key-objects_generate_proposal_"] button');
        const set = doc.querySelector('.st-key-objects_set_prices button');
        if (generate) generate.disabled = true;
        const download = doc.querySelector('.st-key-final_approval_approved a');
        if (download) {
            download.removeAttribute('href');
            download.setAttribute('aria-disabled', 'true');
            const label = download.querySelector('p');
            if (label) label.textContent = 'SAVE PROJECT';
        }
        for (const secondary of doc.querySelectorAll('.objects-pricing-downloads a.objects-document-button')) {
            secondary.removeAttribute('href');
            secondary.setAttribute('aria-disabled', 'true');
        }
        const steps = doc.querySelector('.objects-workflow-stages');
        const allReviewed = steps?.querySelector('[data-stage="1"]')?.dataset.state === "complete";
        if (set) set.disabled = !allReviewed;
        if (steps) {
            const second = steps.querySelector('[data-stage="2"]');
            const third = steps.querySelector('[data-stage="3"]');
            if (second && third) {
                second.dataset.state = allReviewed ? "current" : "future";
                second.removeAttribute("aria-current");
                third.removeAttribute("aria-current");
                if (allReviewed) second.setAttribute("aria-current", "step");
                second.querySelector('.objects-stage-marker').textContent = "2";
                third.dataset.state = "future";
                third.querySelector('.objects-stage-marker').textContent = "3";
            }
        }
    }
    function invalidate(event) {
        const input = event.target.closest?.('.objects-pricing-price-input, .objects-pricing-quantity-input');
        if (!input || input.closest('.objects-pricing-row, .objects-pricing-commercial-term')?.dataset.estimateId !== estimateId) return;
        dirty.set(estimateId, doc.querySelector('.objects-workflow-stages')?.dataset.confirmationId);
        revoke();
    }
    // Observe existing input events only to update the new header/footer.
    // Original input handlers, requests, normalization and rows stay untouched.
    doc.addEventListener("input", invalidate, true);
    const confirmationId = doc.querySelector('.objects-workflow-stages')?.dataset.confirmationId;
    if (dirty.has(estimateId)) {
        if (dirty.get(estimateId) === confirmationId) revoke();
        else dirty.delete(estimateId);
    }
    const actionButtons = '.st-key-objects_set_prices button, [class*="st-key-objects_generate_proposal_"] button';
    const receiptHost = doc.querySelector('.st-key-objects_header_stages');
    let pending;
    function savePending(event) {
        const button = event.target.closest?.(actionButtons);
        if (!button || button.disabled || button.getAttribute('aria-busy') === 'true') return;
        // This listener runs after React dispatches the native action.
        const label = button.querySelector('p');
        const previous = label?.textContent;
        const savingPrices = !!button.closest('.st-key-objects_set_prices');
        const saving = savingPrices ? 'Saving Prices…' : 'SAVING PROJECT…';
        pending = {button, label, previous, saving, savingPrices,
                   id: receiptHost?.querySelector('.objects-workflow-stages')?.dataset.confirmationId};
        button.disabled = true;
        button.setAttribute('aria-busy', 'true');
        if (label) label.textContent = saving;
    }
    function clearPending() {
        if (!pending) return;
        const {button, label, previous, saving, savingPrices} = pending;
        button.removeAttribute('aria-busy');
        if (label?.textContent === saving) label.textContent = previous;
        if (savingPrices) {
            button.disabled = receiptHost?.querySelector('[data-stage="1"]')?.dataset.state !== 'complete';
        }
        pending = undefined;
    }
    const receiptObserver = receiptHost ? new host.MutationObserver(() => {
        const id = receiptHost.querySelector('.objects-workflow-stages')?.dataset.confirmationId;
        if (pending && id !== undefined && id !== pending.id) clearPending();
    }) : null;
    receiptObserver?.observe(receiptHost, {childList: true, subtree: true, attributes: true,
                                          attributeFilter: ['data-confirmation-id']});
    // The native form sends one snapshot on submit. Keep the preview local
    // and reject a fractional paste as a whole rather than changing its value.
    const editorSelector = '.st-key-project_object_editor';
    function numericField(target) {
        return target.matches?.('input') && target.closest(editorSelector)
            && target.closest('[data-testid="stColumn"]');
    }
    function wholeInput(event) {
        if (!numericField(event.target)) return;
        const text = event.clipboardData?.getData('text/plain') ?? event.data;
        if (text && !/^(?:[0-9]+|[0-9]{1,3}(?:\u202f[0-9]{3})+)$/.test(text)) event.preventDefault();
    }
    function updateTotal(event) {
        if (!numericField(event.target)) return;
        const field = event.target;
        const editor = field.closest(editorSelector);
        const plain = value => value.replace(/\u202f/g, "");
        const group = value => value.replace(/\B(?=(\d{3})+(?!\d))/g, "\u202f");
        const raw = plain(field.value);
        if (/^\d{0,9}$/.test(raw) && group(raw) !== field.value) {
            // Format before React reads the edit. Preserve the digit position.
            const digits = plain(field.value.slice(0, field.selectionStart)).length;
            const formatted = group(raw);
            Object.getOwnPropertyDescriptor(host.HTMLInputElement.prototype, "value").set.call(field, formatted);
            let pos = 0, seen = 0;
            while (seen < digits && pos < formatted.length) if (formatted[pos++] !== "\u202f") seen++;
            field.setSelectionRange(pos, pos);
        }
        const qty = plain(editor.querySelector('[class*="_qty"] input')?.value || "");
        const unit = plain(editor.querySelector('[class*="_unit"] input')?.value || "");
        const output = editor.querySelector('output');
        if (output) output.textContent = /^[0-9]{1,5}$/.test(qty) && +qty > 0 && /^[0-9]{1,9}$/.test(unit)
            ? group(String(Number(qty) * Number(unit))) : '—';
    }
    doc.addEventListener('beforeinput', wholeInput, true);
    doc.addEventListener('paste', wholeInput, true);
    doc.addEventListener('input', updateTotal, true);
    function openItem(event) {
        const trigger = event.target.closest?.('button[data-project-item]');
        if (!trigger || trigger.closest('.objects-pricing-card')?.dataset.estimateId !== estimateId) return;
        const key = trigger.dataset.projectItem;
        if (key !== 'add' && !/^manual-[a-f0-9]{32}$/.test(key)) return;
        const bridge = doc.querySelector('.st-key-project_item_' + key + ' button');
        if (bridge && !bridge.disabled) bridge.click();
    }
    doc.addEventListener('click', openItem);
    doc.addEventListener('click', savePending);

    const metricsHost = doc.querySelector('.st-key-objects_header_metrics');
    const metricsCollapsed = () => host.__costerlyObjectsMetricsCollapsed ??
        !metricsHost?.querySelector('[data-metrics-default-open="true"]');
    function applyMetricsView() {
        if (!metricsHost) return;
        const collapsed = metricsCollapsed();
        metricsHost.dataset.metricsCollapsed = String(collapsed);
        const button = metricsHost.querySelector('.objects-metrics-toggle');
        if (button) {
            button.setAttribute('aria-expanded', String(!collapsed));
            button.setAttribute('aria-label', collapsed ? 'Expand technical metrics' : 'Collapse technical metrics');
        }
    }
    function toggleMetrics(event) {
        if (!event.target.closest?.('.objects-metrics-toggle') || !metricsHost?.contains(event.target)) return;
        host.__costerlyObjectsMetricsCollapsed = !metricsCollapsed();
        applyMetricsView();
    }
    // Only reconcile the existing metrics subtree when its 1.5s progress
    // fragment replaces markup. No timer, request, persistence or Python rerun.
    const metricsObserver = metricsHost ? new host.MutationObserver(applyMetricsView) : null;
    metricsObserver?.observe(metricsHost, {childList: true, subtree: true});
    doc.addEventListener('click', toggleMetrics);
    applyMetricsView();
    host[key] = () => {
        doc.removeEventListener('beforeinput', wholeInput, true);
        doc.removeEventListener('paste', wholeInput, true);
        doc.removeEventListener('input', updateTotal, true);
        doc.removeEventListener("input", invalidate, true);
        doc.removeEventListener('click', openItem);
        doc.removeEventListener('click', savePending);
        receiptObserver?.disconnect();
        clearPending();
        doc.removeEventListener('click', toggleMetrics);
        metricsObserver?.disconnect();
    };
})();
