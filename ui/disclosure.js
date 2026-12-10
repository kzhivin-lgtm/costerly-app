function createOpenDisclosureGuard(summarySelector, titleSelector) {
    return function protectOpenDisclosure(event) {
        // Keyboard and assistive activation keep native summary behavior.
        if (event.detail === 0) return;
        const target = event.target;
        const summary = target?.closest?.('summary');
        if (!summary?.parentElement?.open || !summary.matches(summarySelector)) return;
        if (target.closest('input, button, select, textarea, a, [contenteditable=true]')) return;
        const title = summary.querySelector(titleSelector);
        if (!title) return;

        const doc = summary.ownerDocument;
        const win = doc.defaultView;
        const range = doc.createRange();
        range.selectNodeContents(title);
        const ink = range.getBoundingClientRect();
        const box = title.getBoundingClientRect();
        const style = win.getComputedStyle(title);
        const arrow = parseFloat(win.getComputedStyle(title, '::before').width) || 0;
        const left = Math.min(ink.left, box.left + (parseFloat(style.paddingLeft) || 0));
        const right = Math.max(ink.right, left + arrow);
        const selection = win.getSelection();
        if ((selection && !selection.isCollapsed && title.contains(selection.anchorNode)) ||
            event.clientX < left - 8 || event.clientX > right + 8 ||
            event.clientY < box.top - 8 || event.clientY > box.bottom + 8) event.preventDefault();
    };
}
