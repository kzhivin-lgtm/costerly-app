function showConfirmationDialog(doc, {title, description, cancelLabel, confirmLabel, opener, onConfirm}) {
    doc.querySelector('.object-detail-discard-modal')?.remove();
    const modal = doc.createElement('div');
    modal.className = 'object-detail-discard-modal';
    modal.innerHTML = `<div class="object-detail-discard-dialog" role="dialog" aria-modal="true"
        aria-labelledby="object-detail-discard-title" aria-describedby="object-detail-discard-copy">
        <div id="object-detail-discard-title" class="object-detail-discard-title"></div>
        <div id="object-detail-discard-copy" class="object-detail-discard-copy"></div>
        <div class="object-detail-discard-actions">
            <button type="button" class="object-detail-discard-action" data-discard-stay></button>
            <button type="button" class="object-detail-discard-action object-detail-discard-action--leave"
                data-discard-leave></button>
        </div></div>`;
    modal.querySelector('#object-detail-discard-title').textContent = title;
    modal.querySelector('#object-detail-discard-copy').textContent = description;
    const cancel = modal.querySelector('[data-discard-stay]');
    const confirm = modal.querySelector('[data-discard-leave]');
    cancel.textContent = cancelLabel;
    confirm.textContent = confirmLabel;

    function dismiss() {
        modal.remove();
        opener?.focus({preventScroll: true});
    }
    cancel.addEventListener('click', dismiss);
    confirm.addEventListener('click', () => {
        modal.remove();
        onConfirm();
    }, {once: true});
    modal.addEventListener('click', event => {
        if (event.target === modal) dismiss();
    });
    modal.addEventListener('keydown', event => {
        if (event.key === 'Escape') {
            event.preventDefault();
            dismiss();
        } else if (event.key === 'Tab') {
            event.preventDefault();
            (doc.activeElement === cancel ? confirm : cancel).focus();
        }
    });
    doc.body.append(modal);
    cancel.focus({preventScroll: true});
    return modal;
}
