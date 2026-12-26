from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ui.browser_session import _AUTH_STORAGE_JS

import streamlit as st
import streamlit.components.v1 as components


_WORKFLOW_TRANSITION_JS = Path(__file__).with_name("workflow_transition.js").read_text(encoding="utf-8")
_WORKFLOW_TRANSITION_REVISION = hashlib.sha256(_WORKFLOW_TRANSITION_JS.encode()).hexdigest()[:16]
_CONFIRMATION_DIALOG_JS = Path(__file__).with_name("confirmation_dialog.js").read_text(encoding="utf-8")
_DISCLOSURE_JS = Path(__file__).with_name("disclosure.js").read_text(encoding="utf-8")


_MOVE_CARET_TO_END = """
            function moveCaretToEnd(input) {
                if (!input) return;
                if (input.matches("input")) {
                    input.setSelectionRange(input.value.length, input.value.length);
                    return;
                }
                const selection = parentWindow.getSelection();
                const range = parentDoc.createRange();
                range.selectNodeContents(input);
                range.collapse(false);
                selection.removeAllRanges();
                selection.addRange(range);
            }
"""


def install_workflow_header_alignment_guard(
    title_selector: str = "h1.workflow-title",
    *, even_labor_columns: bool = False,
) -> None:
    """Align the fixed workflow actions to the rendered workflow-title center."""
    title_selector_json = json.dumps(title_selector)
    components.html(
        """
        <script>
        (() => {
            const parentWindow = window.parent;
            const parentDoc = parentWindow.document;
            const CLEANUP_KEY = "__costerlyWorkflowHeaderAlignmentCleanup";
            const titleSelector = __TITLE_SELECTOR__;
            const evenLaborColumns = __EVEN_LABOR_COLUMNS__;

            if (parentWindow[CLEANUP_KEY]) parentWindow[CLEANUP_KEY]();

            let frameId = null;
            let titleObserver = null;
            let actionsObserver = null;
            let mutationObserver = null;
            let currentActions = null;
            let appliedOffset = 0;
            let appliedTransform = "";

            function activeElement(selector) {
                const candidates = Array.from(parentDoc.querySelectorAll(selector));
                return candidates.reverse().find((element) => {
                    if (!element.isConnected || element.closest('[data-stale="true"]')) return false;
                    const style = parentWindow.getComputedStyle(element);
                    const rect = element.getBoundingClientRect();
                    return style.display !== "none"
                        && style.visibility !== "hidden"
                        && Number.parseFloat(style.opacity || "1") > 0
                        && rect.width > 0
                        && rect.height > 0;
                }) || null;
            }

            function targets() {
                return {
                    title: activeElement(titleSelector),
                    actions: activeElement('[class*="st-key-costerly_header_controls"]'),
                };
            }

            function align() {
                frameId = null;
                if (evenLaborColumns) {
                    // Reuse this guard's existing coalesced render/resize
                    // callback. No additional observer, timer or app rerun.
                    for (const row of parentDoc.querySelectorAll('.object-detail-labor-table .object-detail-cost-summary')) {
                        const hours = row.querySelector('[data-labor-column="hours"]');
                        const total = row.querySelector('[data-labor-column="total"]');
                        if (!hours || !total || !row.getClientRects().length) continue;
                        const center = node => { const r = node.getBoundingClientRect(); return r.x + r.width / 2; };
                        const start = center(hours), step = (center(total) - start) / 3;
                        for (const [index, column] of ['pay', 'taxes'].entries()) {
                            const cell = row.querySelector(`[data-labor-column="${column}"]`);
                            if (!cell) continue;
                            const offset = `${(start + step * (index + 1) - center(cell)).toFixed(2)}px`;
                            if (cell.style.getPropertyValue('--labor-column-offset') !== offset) {
                                cell.style.setProperty('--labor-column-offset', offset);
                            }
                        }
                    }
                }
                const { title, actions } = targets();
                if (!title || !actions) return;

                const header = title.closest('.st-key-costerly_screen_header');
                const toolbar = header?.querySelector('.st-key-objects_header_toolbar');
                if (toolbar) {
                    const limit = Math.max(160, Math.floor(toolbar.getBoundingClientRect().right - 16)) + 'px';
                    if(header.style.getPropertyValue('--objects-metrics-max-width') !== limit)
                        header.style.setProperty('--objects-metrics-max-width', limit);
                    // Reuse the existing render/resize callback. The absolute
                    // Objects toolbar must reserve space in the title's flow.
                    if (parentWindow.getComputedStyle(toolbar).position === 'absolute') {
                        const label = title.querySelector('.project-title-label') || title.querySelector('.workflow-title-text');
                        const titleRect = title.getBoundingClientRect();
                        const minimum = Math.ceil(label.getBoundingClientRect().right - titleRect.left);
                        const set = (name, value) => {
                            if (header.style.getPropertyValue(name) !== value) header.style.setProperty(name, value);
                        };
                        set('--objects-title-min-width', `${minimum}px`);
                        const available = Math.max(minimum, Math.floor(toolbar.getBoundingClientRect().left - titleRect.left - 24));
                        set('--objects-title-available-width', `${available}px`);
                    } else {
                        header.style.removeProperty('--objects-title-min-width');
                        header.style.removeProperty('--objects-title-available-width');
                    }
                }

                if (parentWindow.getComputedStyle(actions).position !== "fixed") {
                    actions.style.removeProperty("transform");
                    delete actions.dataset.workflowHeaderAligned;
                    return;
                }

                if (actions !== currentActions || actions.style.transform !== appliedTransform) {
                    currentActions = actions;
                    appliedOffset = 0;
                }

                const titleRect = title.getBoundingClientRect();
                const actionsRect = actions.getBoundingClientRect();
                if (!titleRect.height || !actionsRect.height) return;

                const titleCenter = titleRect.top + titleRect.height / 2;
                const actionsBaseCenter = actionsRect.top + actionsRect.height / 2 - appliedOffset;
                const offset = titleCenter - actionsBaseCenter;
                appliedTransform = `translateY(${Math.round(offset * 100) / 100}px)`;
                actions.style.transform = appliedTransform;
                appliedOffset = offset;
                actions.dataset.workflowHeaderAligned = "true";
            }

            function scheduleLaborAlign(event) {
                if (event.target.matches?.('.object-detail-labor-table, .object-detail-work-row, .object-detail-cnc-work')) scheduleAlign();
            }

            function scheduleAlign() {
                if (frameId !== null) parentWindow.cancelAnimationFrame(frameId);
                frameId = parentWindow.requestAnimationFrame(align);
            }

            function observeTargets() {
                const { title, actions } = targets();
                if (!title || !actions) return false;
                actions.style.removeProperty("transform");
                delete actions.dataset.workflowHeaderAligned;
                currentActions = null;
                appliedOffset = 0;
                appliedTransform = "";
                titleObserver = new parentWindow.ResizeObserver(scheduleAlign);
                actionsObserver = new parentWindow.ResizeObserver(scheduleAlign);
                titleObserver.observe(title);
                actionsObserver.observe(actions);
                scheduleAlign();
                return true;
            }

            mutationObserver = new parentWindow.MutationObserver(() => {
                if (!titleObserver && observeTargets()) return;
                scheduleAlign();
            });
            mutationObserver.observe(parentDoc.body, {
                attributes: true,
                attributeFilter: ["data-stale"],
                childList: true,
                subtree: true,
            });

            observeTargets();
            parentWindow.addEventListener("resize", scheduleAlign, { passive: true });
            if (evenLaborColumns) parentDoc.addEventListener("toggle", scheduleLaborAlign, true);
            parentWindow.setTimeout(scheduleAlign, 100);
            parentWindow.setTimeout(scheduleAlign, 350);

            parentWindow[CLEANUP_KEY] = () => {
                if (frameId !== null) parentWindow.cancelAnimationFrame(frameId);
                titleObserver?.disconnect();
                actionsObserver?.disconnect();
                mutationObserver?.disconnect();
                parentWindow.removeEventListener("resize", scheduleAlign);
                parentDoc.removeEventListener("toggle", scheduleLaborAlign, true);
                parentWindow[CLEANUP_KEY] = null;
            };
        })();
        </script>
        """.replace("__TITLE_SELECTOR__", title_selector_json)
        .replace("__EVEN_LABOR_COLUMNS__", json.dumps(even_labor_columns)),
        height=0,
        width=0,
    )


def install_company_profile_save_feedback(company_id: str, *, numeric_field_suffixes=()) -> None:
    """Reuse existing write receipts, no Profile rerun or persistence request."""
    script = Path(__file__).with_name("profile_save_feedback.js").read_text()
    components.html("<script>" + script + "\nconst cleanup = installProfileSaveFeedback(window.parent, "
                    + json.dumps(str(company_id)) + ", " + json.dumps(list(numeric_field_suffixes))
                    + ");window.addEventListener('pagehide', cleanup, {once:true});</script>",
                    height=0, width=0)


def install_company_metrics_input_guard() -> None:
    """Bridge the shared Object Detail-style Metrics table to Save Metrics."""
    components.html(
        """
        <script>
        (() => {
            const parentWindow = window.parent;
            const parentDoc = parentWindow.document;
            const HANDLER_KEY = "__costerlyCompanyMetricsInputGuardCleanup";

            if (parentWindow[HANDLER_KEY]) parentWindow[HANDLER_KEY]();

            function cleanNumber(value) {
                return String(value || "")
                    .replace(/₪/g, "")
                    .replace(/[,\u202f]/g, "")
                    .replace(/[^0-9.]/g, "")
                    .trim();
            }

            function readNumber(value) {
                const parsed = Number(cleanNumber(value));
                return Number.isFinite(parsed) ? Math.max(0, parsed) : 0;
            }

            function formatMoney(value) {
                const rounded = Math.round(Number(value) || 0);
                return `₪${rounded.toLocaleString("en-US").replace(/,/g, "\u202f")}`;
            }

            function metricsInput(target) {
                if (!target || !target.closest) return null;
                return target.closest(".company-metrics-monthly-input");
            }

            function metricsTotalInput(target) {
                if (!target || !target.closest) return null;
                return target.closest(".company-metrics-total-input");
            }

            function pricingInput(target) {
                if (!target || !target.closest) return null;
                return target.closest(".company-pricing-input");
            }

            __MOVE_CARET_TO_END__

            function phoneInput(target) {
                return target && target.matches && target.matches(".st-key-profile_public_phone input")
                    ? target
                    : null;
            }

            function percentInput(target) {
                if (!target || !target.matches) return null;
                return target.matches([
                    ".st-key-profile_pricing_vat_percent input",
                    ".st-key-profile_pricing_warranty_reserve_percent input",
                    ".st-key-profile_pricing_management_buffer_percent input",
                    ".st-key-profile_pricing_consumables_percent input",
                    ".st-key-profile_pricing_packaging_percent input",
                    ".st-key-profile_pricing_paint_consumables_percent input",
                    ".st-key-profile_pricing_sale_price_markup_percent input",
                    ".st-key-profile_pricing_delivery_percent input",
                    ".st-key-profile_pricing_installation_percent input",
                ].join(",")) ? target : null;
            }

            function formatPercent(value, suffix = true) {
                const number = Math.min(100, readNumber(value));
                const text = Number.isInteger(number)
                    ? String(number)
                    : number.toFixed(2).replace(/0+$/, "").replace(/\\.$/, "");
                return suffix ? `${text}%` : text;
            }

            function formatIsraeliPhone(value) {
                let digits = String(value || "").replace(/\\D/g, "");
                if (digits === "0") return "0";
                if (digits.startsWith("972")) digits = digits.slice(3);
                else if (digits.startsWith("0")) digits = digits.slice(1);
                digits = digits.slice(0, 9);
                if (!digits) return "";
                const parts = [digits.slice(0, 2), digits.slice(2, 5), digits.slice(5, 9)]
                    .filter(Boolean);
                return `+972 ${parts.join(" ")}`;
            }

            function updatePhone(input) {
                const formatted = formatIsraeliPhone(input.value);
                if (formatted === input.value) return;
                const setter = Object.getOwnPropertyDescriptor(
                    parentWindow.HTMLInputElement.prototype,
                    "value",
                ).set;
                setter.call(input, formatted);
                input.setSelectionRange(formatted.length, formatted.length);
            }

            function updateGrandTotal(table) {
                if (!table) return;
                let total = 0;
                for (const row of table.querySelectorAll(".company-metrics-row")) {
                    const totalNode = row.querySelector("[data-company-metrics-total]");
                    total += readNumber(
                        row.dataset.companyMetricsGross
                        || (totalNode ? totalNode.textContent : "0")
                    );
                }
                const node = table.querySelector("[data-company-metrics-grand-total]");
                if (node) node.textContent = formatMoney(total);
            }

            function updateRow(input) {
                const row = input ? input.closest(".company-metrics-row") : null;
                const table = row ? row.closest("[data-company-metrics-table]") : null;
                if (!row || !table) return;
                const net = readNumber(input.textContent);
                const rate = readNumber(table.dataset.vatPercent);
                const exempt = row.dataset.vatExempt === "true";
                const vat = exempt ? 0 : Math.round(net * rate / 100);
                const vatNode = row.querySelector("[data-company-metrics-vat]");
                const totalNode = row.querySelector("[data-company-metrics-total]");
                if (vatNode) vatNode.textContent = exempt ? "—" : formatMoney(vat);
                const gross = net + vat;
                row.dataset.companyMetricsGross = String(gross);
                if (totalNode && totalNode !== parentDoc.activeElement) totalNode.textContent = formatMoney(gross);
                updateGrandTotal(table);
            }

            function updateRowFromTotal(input) {
                const row = input ? input.closest(".company-metrics-row") : null;
                const table = row ? row.closest("[data-company-metrics-table]") : null;
                if (!row || !table) return;
                const rate = readNumber(table.dataset.vatPercent);
                const gross = readNumber(input.textContent);
                const exempt = row.dataset.vatExempt === "true";
                const net = exempt ? Math.round(gross) : Math.round(gross / (1 + rate / 100));
                const monthlyInput = row.querySelector(".company-metrics-monthly-input");
                if (monthlyInput) monthlyInput.textContent = formatMoney(net);
                const vat = exempt ? 0 : Math.max(0, Math.round(gross - net));
                const vatNode = row.querySelector("[data-company-metrics-vat]");
                if (vatNode) vatNode.textContent = exempt ? "—" : formatMoney(vat);
                row.dataset.companyMetricsGross = String(gross);
                updateGrandTotal(table);
            }

            function updateAllRows(rate) {
                for (const table of parentDoc.querySelectorAll("[data-company-metrics-table]")) {
                    table.dataset.vatPercent = String(Math.min(100, readNumber(rate)));
                    for (const input of table.querySelectorAll(".company-metrics-monthly-input")) {
                        updateRow(input);
                    }
                }
            }

            function widgetValue(key) {
                const input = parentDoc.querySelector(`.st-key-${key} input`);
                return input ? readNumber(input.value) : 0;
            }

            function snapshot() {
                const monthly = {};
                for (const input of parentDoc.querySelectorAll(".company-metrics-monthly-input[data-field]")) {
                    monthly[input.dataset.field] = Math.round(readNumber(input.textContent));
                }
                return {
                    settings: {
                        vat_percent: widgetValue("profile_metric_vat_percent"),
                        warranty_reserve_percent: widgetValue("profile_metric_warranty_reserve_percent"),
                        management_buffer_percent: widgetValue("profile_metric_management_buffer_percent"),
                    },
                    monthly,
                };
            }

            function handleFocus(event) {
                const input = metricsInput(event.target);
                if (input) {
                    input.dataset.numericEditStart = input.textContent;
                    const cleaned = cleanNumber(input.textContent);
                    input.textContent = Number(cleaned) === 0 ? "" : cleaned;
                }
                const total = metricsTotalInput(event.target);
                if (total) {
                    total.dataset.numericEditStart = total.textContent;
                    const cleaned = cleanNumber(total.textContent);
                    total.textContent = Number(cleaned) === 0 ? "" : cleaned;
                }
                const percent = percentInput(event.target);
                if (percent) {
                    percent.dataset.numericEditStart = percent.value;
                    const cleaned = cleanNumber(percent.value);
                    percent.value = Number(cleaned) === 0 ? "" : formatPercent(cleaned, false);
                }
                const pricing = pricingInput(event.target);
                if (pricing) {
                    pricing.dataset.numericEditStart = pricing.textContent;
                    const cleaned = cleanNumber(pricing.textContent);
                    if (pricing.dataset.optionalPercent && cleaned && Number(cleaned) === 0) pricing.dataset.focusZero = cleaned;
                    pricing.textContent = Number(cleaned) === 0 ? "" : cleaned;
                }
                moveCaretToEnd(metricsInput(event.target) || metricsTotalInput(event.target) || pricing || percent);
            }

            function handlePointerDown(event) {
                const input = metricsInput(event.target) || metricsTotalInput(event.target) || pricingInput(event.target) || percentInput(event.target);
                if (!input) return;
                event.preventDefault();
                input.focus();
                moveCaretToEnd(input);
            }

            function handleInput(event) {
                const pricing = pricingInput(event.target);
                if (pricing) delete pricing.dataset.focusZero;
                const input = metricsInput(event.target);
                if (input) updateRow(input);
                const total = metricsTotalInput(event.target);
                if (total) updateRowFromTotal(total);
                const phone = phoneInput(event.target);
                if (phone) updatePhone(phone);
                const percent = percentInput(event.target);
                if (percent && event.target.matches(".st-key-profile_pricing_vat_percent input")) {
                    updateAllRows(percent.value);
                }
            }

            function handleBlur(event) {
                const numeric = metricsInput(event.target) || metricsTotalInput(event.target) || pricingInput(event.target) || percentInput(event.target);
                if (numeric && numeric.dataset.numericEditStart !== undefined &&
                    !cleanNumber("value" in numeric ? numeric.value : numeric.textContent)) {
                    if ("value" in numeric) numeric.value = numeric.dataset.numericEditStart;
                    else numeric.textContent = numeric.dataset.numericEditStart;
                }
                const input = metricsInput(event.target);
                if (input) {
                    input.textContent = formatMoney(readNumber(input.textContent));
                    updateRow(input);
                }
                const total = metricsTotalInput(event.target);
                if (total) {
                    updateRowFromTotal(total);
                    total.textContent = formatMoney(readNumber(total.textContent));
                }
                const phone = phoneInput(event.target);
                if (phone) updatePhone(phone);
                const percent = percentInput(event.target);
                if (percent) percent.value = formatPercent(percent.value);
                const pricing = pricingInput(event.target);
                if (pricing?.dataset.focusZero != null) {
                    if (!cleanNumber(pricing.textContent)) pricing.textContent = pricing.dataset.focusZero;
                    delete pricing.dataset.focusZero;
                }
                if (pricing?.dataset.pricingAmount) {
                    const amount = readNumber(pricing.textContent)
                        .toLocaleString("en-US", {maximumFractionDigits: 0}).replace(/,/g, "\u202f");
                    pricing.textContent = `₪${amount}`;
                } else if (pricing?.dataset.optionalPercent && !cleanNumber(pricing.textContent)) pricing.textContent = "";
                else if (pricing) pricing.textContent = formatPercent(pricing.textContent);
            }

            function handleKeydown(event) {
                const numeric = metricsInput(event.target) || metricsTotalInput(event.target) || pricingInput(event.target) || percentInput(event.target);
                if (numeric && event.key === "Enter") {
                    event.preventDefault();
                    numeric.blur();
                    return;
                }
                if (numeric && event.key === "Escape") {
                    event.preventDefault(); event.stopImmediatePropagation();
                    if ("value" in numeric) numeric.value = numeric.dataset.numericEditStart ?? numeric.value;
                    else numeric.textContent = numeric.dataset.numericEditStart ?? numeric.textContent;
                    numeric.blur(); return;
                }
                const percent = percentInput(event.target);
                if (percent && event.key === "Backspace" && percent.value.endsWith("%")) {
                    event.preventDefault();
                    const digits = cleanNumber(percent.value).slice(0, -1);
                    percent.value = formatPercent(digits);
                    percent.dispatchEvent(new Event("input", { bubbles: true }));
                    percent.setSelectionRange(
                        Math.max(0, percent.value.length - 1),
                        Math.max(0, percent.value.length - 1),
                    );
                    return;
                }
                const input = metricsInput(event.target) || metricsTotalInput(event.target) || pricingInput(event.target);
                if (!input) return;
                if (event.key === "Backspace" || event.key === "Delete") delete input.dataset.focusZero;
                if (input.dataset.optionalPercent && event.key === ".") {event.preventDefault();return;}
                const allowed = new Set([
                    "Backspace", "Delete", "ArrowLeft", "ArrowRight", "Home", "End",
                    "Tab", "Enter", "Escape", ".",
                ]);
                if (event.metaKey || event.ctrlKey || event.altKey || allowed.has(event.key)) return;
                if (!/^[0-9]$/.test(event.key)) event.preventDefault();
            }

            function handlePaste(event) {
                const input = metricsInput(event.target) || metricsTotalInput(event.target) || pricingInput(event.target);
                if (!input) return;
                event.preventDefault();
                const text = event.clipboardData ? event.clipboardData.getData("text") : "";
                if (input.dataset.optionalPercent && !/^\s*\d*%?\s*$/.test(text)) return;
                parentDoc.execCommand("insertText", false, cleanNumber(text));
            }

            parentDoc.addEventListener("focusin", handleFocus, true);
            parentDoc.addEventListener("pointerdown", handlePointerDown, true);
            parentDoc.addEventListener("input", handleInput, true);
            parentDoc.addEventListener("focusout", handleBlur, true);
            parentDoc.addEventListener("keydown", handleKeydown, true);
            parentDoc.addEventListener("paste", handlePaste, true);

            parentWindow[HANDLER_KEY] = () => {
                parentDoc.removeEventListener("focusin", handleFocus, true);
                parentDoc.removeEventListener("pointerdown", handlePointerDown, true);
                parentDoc.removeEventListener("input", handleInput, true);
                parentDoc.removeEventListener("focusout", handleBlur, true);
                parentDoc.removeEventListener("keydown", handleKeydown, true);
                parentDoc.removeEventListener("paste", handlePaste, true);
                parentWindow[HANDLER_KEY] = null;
            };
        })();
        </script>
        """.replace("__MOVE_CARET_TO_END__", _MOVE_CARET_TO_END),
        height=0,
        width=0,
    )


def install_company_contacts_input_guard(initial_invalid_fields: set[str] | None = None) -> None:
    """Validate and normalize Contacts locally without a Streamlit rerun per edit."""
    from use_cases.company_contact_links import MAP_HOSTS
    initial_invalid_fields_json = json.dumps(sorted(initial_invalid_fields or set()))
    map_hosts_json = json.dumps(MAP_HOSTS)
    script = """
        <script>
        (() => {
            const parentWindow = window.parent;
            const parentDoc = parentWindow.document;
            const CLEANUP_KEY = "__costerlyCompanyContactsInputGuardCleanup";
            const initialInvalidFields = new Set(__INITIAL_INVALID_FIELDS__);
            const mapHosts = __MAP_HOSTS__;
            const fields = {
                public_email: { selector: ".st-key-profile_public_email input", type: "email" },
                public_phone: { selector: ".st-key-profile_public_phone input", type: "phone" },
                website_url: { selector: ".st-key-profile_website_url input", type: "website" },
                address_postal_code: { selector: ".st-key-profile_address_postal_code input", type: "postal" },
                facebook_url: { selector: ".st-key-profile_facebook_url input", type: "facebook" },
                linkedin_url: { selector: ".st-key-profile_linkedin_url input", type: "linkedin" },
                instagram_url: { selector: ".st-key-profile_instagram_url input", type: "instagram" },
                google_maps_url: {selector:".st-key-profile_google_maps_url input",type:"google_maps_url"},
                waze_url: {selector:".st-key-profile_waze_url input",type:"waze_url"},
            };

            if (parentWindow[CLEANUP_KEY]) parentWindow[CLEANUP_KEY]();

            function fieldFor(input) {
                return Object.entries(fields).find(([, field]) => input.matches(field.selector));
            }

            function rootFor(input) {
                return input.closest("[data-testid='stTextInput']")?.querySelector(
                    "[data-testid='stTextInputRootElement'], div[data-baseweb='input'], div[data-baseweb='base-input']"
                );
            }

            function mark(input, invalid) {
                const root = rootFor(input);
                if (!root) return;
                root.dataset.costerlyContactInvalid = invalid ? "true" : "false";
                input.setAttribute("aria-invalid", invalid ? "true" : "false");
            }

            function withoutProtocol(value) {
                return String(value || "").trim().replace(/^(?:https?:\\/\\/)?(?:www\\.)?/i, "");
            }

            function validHost(value, hosts = null, requirePath = false) {
                const clean = withoutProtocol(value);
                if (!clean || /\\s/.test(clean)) return clean === "";
                let parsed;
                try { parsed = new URL(`https://${clean}`); } catch (_) { return false; }
                const host = parsed.hostname.toLowerCase().replace(/\\.$/, "");
                if (!host.includes(".") || !host.split(".").every((label) =>
                    /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/i.test(label)
                )) return false;
                if (hosts && !hosts.has(host)) return false;
                return !requirePath || parsed.pathname.replace(/^\\/+|\\/+$/g, "").length > 0;
            }

            function phoneNational(value) {
                let digits = String(value || "").replace(/\\D/g, "");
                if (digits.startsWith("972")) digits = digits.slice(3);
                else if (digits.startsWith("0")) digits = digits.slice(1);
                return digits.slice(0, 9);
            }

            function formatPhone(value) {
                const digits = phoneNational(value);
                if (!digits) return String(value || "").replace(/\\D/g, "") === "0" ? "+972 " : "";
                const parts = digits.startsWith("5")
                    ? [digits.slice(0, 2), digits.slice(2, 5), digits.slice(5, 9)]
                    : [digits.slice(0, 1), digits.slice(1, 4), digits.slice(4, 8)];
                return `+972 ${parts.filter(Boolean).join(" ")}`;
            }

            function valid(input, type) {
                const value = String(input.value || "").trim();
                if (!value) return true;
                if (type === "email") return /^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$/.test(value)
                    && !/[^\\x00-\\x7F]/.test(value) && !value.includes("..");
                if (type === "phone") {
                    const digits = phoneNational(value);
                    return (digits.length === 8 || digits.length === 9) && /^[2345789]/.test(digits);
                }
                if (type === "postal") return /^\\d{7}$/.test(value);
                if (type === "website") return validHost(value);
                if (mapHosts[type]) {
                    if(value.length>2048 || !validHost(value,new Set(mapHosts[type])))return false;
                    let parsed;try{parsed=new URL(`https://${withoutProtocol(value)}`);}catch(_){return false;}
                    if(parsed.username||parsed.password||parsed.port)return false;
                    const host=parsed.hostname, path=parsed.pathname.replace(/\/+$/,"");
                    if(type==='waze_url')return path==='/ul'||path.startsWith('/ul/')||path.startsWith('/live-map/');
                    return (['google.com','google.co.il'].includes(host)&&(path==='/maps'||path.startsWith('/maps/')))
                        ||(host==='maps.google.com'&&!!(path||parsed.search))||(host==='maps.app.goo.gl'&&!!path)
                        ||(host==='goo.gl'&&path.startsWith('/maps/'));
                }
                const hosts = {
                    facebook: new Set(["facebook.com", "www.facebook.com"]),
                    linkedin: new Set(["linkedin.com", "www.linkedin.com"]),
                    instagram: new Set(["instagram.com", "www.instagram.com"]),
                };
                return validHost(value, hosts[type], true);
            }

            function normalize(input, type) {
                if (type === "phone") {
                    const formatted = formatPhone(input.value);
                    setValue(input, formatted);
                } else if (["website", "facebook", "linkedin", "instagram", "google_maps_url", "waze_url"].includes(type)) {
                    const normalized = withoutProtocol(input.value);
                    setValue(input, normalized);
                }
            }

            function setValue(input, value) {
                if (input.value === value) return;
                const setter = Object.getOwnPropertyDescriptor(
                    parentWindow.HTMLInputElement.prototype, "value"
                ).set;
                setter.call(input, value);
                input.dispatchEvent(new Event("input", { bubbles: true }));
            }

            function sanitize(input, type) {
                let value = String(input.value || "");
                if (type === "postal") value = value.replace(/\\D/g, "").slice(0, 7);
                if (["email", "website", "facebook", "linkedin", "instagram"].includes(type)) {
                    value = value.replace(/[^\\x00-\\x7F]/g, "");
                }
                setValue(input, value);
            }

            function handleInput(event) {
                const found = fieldFor(event.target);
                if (!found) return;
                const [, field] = found;
                sanitize(event.target, field.type);
                if (field.type === "phone") normalize(event.target, field.type);
                mark(event.target, !valid(event.target, field.type));
            }

            function handleBlur(event) {
                const found = fieldFor(event.target);
                if (!found) return;
                const [, field] = found;
                normalize(event.target, field.type);
                mark(event.target, !valid(event.target, field.type));
            }

            function handlePaste(event) {
                const found = fieldFor(event.target);
                if (!found) return;
                const [, field] = found;
                if (!["website", "facebook", "linkedin", "instagram", "google_maps_url", "waze_url"].includes(field.type)) return;
                parentWindow.setTimeout(() => {
                    sanitize(event.target, field.type);
                    normalize(event.target, field.type);
                    mark(event.target, !valid(event.target, field.type));
                }, 0);
            }

            parentDoc.addEventListener("input", handleInput, true);
            parentDoc.addEventListener("focusout", handleBlur, true);
            parentDoc.addEventListener("paste", handlePaste, true);
            for (const [name, field] of Object.entries(fields)) {
                const input = parentDoc.querySelector(field.selector);
                if (input) mark(input, initialInvalidFields.has(name));
            }
            parentWindow[CLEANUP_KEY] = () => {
                parentDoc.removeEventListener("input", handleInput, true);
                parentDoc.removeEventListener("focusout", handleBlur, true);
                parentDoc.removeEventListener("paste", handlePaste, true);
                delete parentWindow[CLEANUP_KEY];
            };
        })();
        </script>
        """.replace("__INITIAL_INVALID_FIELDS__", initial_invalid_fields_json).replace("__MAP_HOSTS__", map_hosts_json)
    components.html(
        script,
        height=0,
        width=0,
    )


def install_company_bank_details_input_guard(initial_invalid_fields: set[str] | None = None) -> None:
    """Keep Bank Details canonical in the browser without per-edit reruns."""
    initial_invalid_fields_json = json.dumps(sorted(initial_invalid_fields or set()))
    script = """
        <script>
        (() => {
            const parentWindow = window.parent;
            const parentDoc = parentWindow.document;
            const CLEANUP_KEY = "__costerlyCompanyBankDetailsInputGuardCleanup";
            const initialInvalidFields = new Set(__INITIAL_INVALID_FIELDS__);
            const fields = {
                company_registration_number: { selector: ".st-key-profile_company_registration_number input", type: "registration" },
                bank_number: { selector: ".st-key-profile_bank_number input", type: "digits" },
                branch_number: { selector: ".st-key-profile_branch_number input", type: "digits" },
                account_number: { selector: ".st-key-profile_account_number input", type: "digits" },
                iban: { selector: ".st-key-profile_iban input", type: "iban" },
                swift: { selector: ".st-key-profile_swift input", type: "bic" },
            };

            if (parentWindow[CLEANUP_KEY]) parentWindow[CLEANUP_KEY]();

            function fieldFor(input) {
                return Object.entries(fields).find(([, field]) => input.matches(field.selector));
            }

            function rootFor(input) {
                return input.closest("[data-testid='stTextInput']")?.querySelector(
                    "[data-testid='stTextInputRootElement'], div[data-baseweb='input'], div[data-baseweb='base-input']"
                );
            }

            function mark(input, invalid) {
                const root = rootFor(input);
                if (!root) return;
                root.dataset.costerlyBankInvalid = invalid ? "true" : "false";
                input.setAttribute("aria-invalid", invalid ? "true" : "false");
            }

            function setValue(input, value) {
                if (input.value === value) return;
                const setter = Object.getOwnPropertyDescriptor(
                    parentWindow.HTMLInputElement.prototype, "value"
                ).set;
                setter.call(input, value);
                input.dispatchEvent(new Event("input", { bubbles: true }));
            }

            function canonical(input, type) {
                const value = String(input.value || "");
                if (type === "registration") return value.replace(/\\D/g, "").slice(0, 9);
                if (type === "digits") return value.replace(/\\D/g, "");
                return value.replace(/[^A-Za-z0-9]/g, "").toUpperCase();
            }

            function ibanIsValid(value) {
                if (!value) return true;
                if (!/^[A-Z]{2}\\d{2}[A-Z0-9]{11,30}$/.test(value)) return false;
                const rearranged = value.slice(4) + value.slice(0, 4);
                let remainder = 0;
                for (const character of rearranged) {
                    const digits = /\\d/.test(character)
                        ? character
                        : String(character.charCodeAt(0) - 55);
                    for (const digit of digits) remainder = (remainder * 10 + Number(digit)) % 97;
                }
                return remainder === 1;
            }

            function valid(value, type) {
                if (!value) return true;
                if (type === "registration") return /^\\d{9}$/.test(value);
                if (type === "digits") return /^\\d+$/.test(value);
                if (type === "bic") return /^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}(?:[A-Z0-9]{3})?$/.test(value);
                return ibanIsValid(value);
            }

            function sanitizeAndMark(input, type) {
                const value = canonical(input, type);
                setValue(input, value);
                mark(input, !valid(value, type));
            }

            function handleInput(event) {
                const found = fieldFor(event.target);
                if (found) sanitizeAndMark(event.target, found[1].type);
            }

            function handleBlur(event) {
                const found = fieldFor(event.target);
                if (found) sanitizeAndMark(event.target, found[1].type);
            }

            parentDoc.addEventListener("input", handleInput, true);
            parentDoc.addEventListener("focusout", handleBlur, true);
            for (const [name, field] of Object.entries(fields)) {
                const input = parentDoc.querySelector(field.selector);
                if (input) mark(input, initialInvalidFields.has(name));
            }
            parentWindow[CLEANUP_KEY] = () => {
                parentDoc.removeEventListener("input", handleInput, true);
                parentDoc.removeEventListener("focusout", handleBlur, true);
                delete parentWindow[CLEANUP_KEY];
            };
        })();
        </script>
        """.replace("__INITIAL_INVALID_FIELDS__", initial_invalid_fields_json)
    components.html(script, height=0, width=0)


def signal_app_ready_to_embed(
    screen: str,
    *,
    trace_id: str | None = None,
    run_id: str | None = None,
    metrics: dict[str, object] | None = None,
    route: dict[str, str] | None = None,
    reset_scroll: bool = False,
) -> None:
    """Tell the embedding Cloudflare wrapper that a real Streamlit screen rendered."""
    screen_json = json.dumps(screen)
    trace_id_json = json.dumps(trace_id or "")
    run_id_json = json.dumps(run_id or "")
    metrics_json = json.dumps(metrics or {})
    route_json = json.dumps(route or {})
    reset_scroll_json = json.dumps(bool(reset_scroll))
    pending = st.session_state.get("_browser_auth_latest_write")
    auth_write = ({"action":"store", "requestId":pending.get("request_id"),
                   "issuedAt":pending.get("issued_at", "0"), "session":pending.get("session"),
                   "resumeBlob":pending.get("resume_blob")} if isinstance(pending, dict) else None)
    auth_write_json = json.dumps(auth_write).replace("<", "\\u003c")

    components.html(
        """
        <script>
        (() => {
            __AUTH_STORAGE_JS__
            const authWrite = __AUTH_WRITE__;
            const authStorageReady = !authWrite || applyCosterlyAuthWrite(window.parent, authWrite).ok;
            function installWorkflow(message) {
                const coreWindow = window.parent;
                const traceId = message.traceId;
                if (!traceId || coreWindow === coreWindow.top) return null;
                if (coreWindow.__costerlyWorkflowTransition?.traceId === traceId &&
                    coreWindow.__costerlyWorkflowTransition.revision === __WORKFLOW_REVISION__) {
                    return coreWindow.__costerlyWorkflowTransition;
                }
                // Timers and DOM observers must survive replacement of this
                // Streamlit component iframe during the next rerun.
                const script = coreWindow.document.createElement("script");
                script.textContent = __WORKFLOW_TRANSITION__
                    + ";workflowTransitionController(window, " + JSON.stringify(traceId) + ", "
                    + JSON.stringify(__WORKFLOW_REVISION__) + ", " + JSON.stringify(message) + ");";
                coreWindow.document.head.append(script);
                script.remove();
                return coreWindow.__costerlyWorkflowTransition;
            }

            const transitionHandlerKey = "__costerlyRuntimeTransitionHandlerV1";
            const message = {
                type: "costerly:app-ready",
                screen: __SCREEN__,
                traceId: __TRACE_ID__,
                runId: __RUN_ID__,
                metrics: __METRICS__,
                route: __ROUTE__,
                workflowNavigationProtocol: 1,
                authStorageReady,

                versionRefreshSafe: ["upload", "login"].includes(__SCREEN__),
                sentAt: Date.now()
            };
            // Navigation timing retains the iframe's original URL after
            // Streamlit clears query parameters and a server session restarts.
            try {
                const navigation = window.parent.performance.getEntriesByType("navigation")[0];
                let hostTrace = new URL(navigation?.name || window.parent.location.href)
                    .searchParams.get("obs_trace");
                if (!hostTrace && window.parent.document.referrer) {
                    const previous = new URL(window.parent.document.referrer);
                    if (previous.origin === window.parent.location.origin) hostTrace = previous.searchParams.get("obs_trace");
                }
                if (!hostTrace) {
                    hostTrace = JSON.parse(window.parent.sessionStorage.getItem("costerly.workflow.host-context.v1") || "null")?.traceId;
                }
                if (/^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(hostTrace || "")) {
                    message.metrics.server_trace_id = message.traceId;
                    message.traceId = hostTrace;
                }
            } catch (_) {}
            const workflow = installWorkflow(message);
            const currentWorkflow = () => window.parent.__costerlyWorkflowTransition || workflow;
            const resetScrollOnReady = __RESET_SCROLL__;

            function currentScreen() {
                const marker = window.parent.document.querySelector("[data-costerly-screen]");
                return marker ? String(marker.dataset.costerlyScreen || "") : "";
            }

            function transitionName(control) {
                if (control.matches('button[kind="primaryFormSubmit"]')) {
                    const form = control.closest('[data-testid="stForm"]');
                    const format = form?.querySelector('[data-signup-code-length]');
                    if (format) {
                        const code = form.querySelector('input[autocomplete="one-time-code"]')?.value || "";
                        return code.length === Number(format.dataset.signupCodeLength) && /^[0-9]+$/.test(code)
                            ? "signup_confirmation" : null;
                    }
                }
                if (currentScreen() === "account" &&
                    control.matches('[role="tab"][aria-selected="false"]') &&
                    control.closest(".st-key-company_profile_tab")) {
                    return "profile_tab_change";
                }
                const hasControlKey = (key) => Boolean(
                    control.closest(`.st-key-${key}`) ||
                    control.closest(`[class*="st-key-${key}_recovery"]`)
                );
                if (control.closest(".projects-open-project")) return "projects_to_objects";
                if (control.matches(".projects-combine")) return "combine_estimates";
                if (control.closest("button[data-project-item]")) return null;
                if (control.closest(".objects-pricing-review-button")) {
                    return "objects_to_object_detail";
                }
                if (control.closest(".object-detail-footer-button--secondary") &&
                    control.dataset.streamlitBridgeKey === "object_detail_back_bridge") {
                    return "object_detail_to_objects";
                }
                if (control.closest(".object-detail-footer-button--primary")) {
                    return "object_detail_approve_to_objects";
                }
                if (control.closest(".st-key-final_approval")) {
                    return "objects_to_projects";
                }
                if (control.closest(".st-key-header_new_estimate") || hasControlKey("header_new_estimate")) {
                    if (currentScreen() === "account") return "profile_to_upload";
                    if (currentScreen() === "admin") return "admin_to_upload";
                    if (currentScreen() === "projects") return "projects_to_upload";
                    return "new_estimate";
                }
                if (hasControlKey("header_last_estimate")) {
                    return "last_estimate";
                }
                if (control.closest(".st-key-open_company_account") || hasControlKey("open_company_account")) {
                    if (currentScreen() === "upload") return "upload_to_profile";
                    if (currentScreen() === "admin") return "admin_to_profile";
                    if (currentScreen() === "projects") return "projects_to_profile";
                    return "open_profile";
                }
                if (control.closest(".st-key-open_platform_admin") || hasControlKey("open_platform_admin")) {
                    if (currentScreen() === "upload") return "upload_to_admin";
                    if (currentScreen() === "account") return "profile_to_admin";
                    if (currentScreen() === "projects") return "projects_to_admin";
                    return "open_admin";
                }
                if (control.closest(".st-key-open_projects") || hasControlKey("open_projects")) {
                    if (currentScreen() === "account") return "profile_to_projects";
                    if (currentScreen() === "admin") return "admin_to_projects";
                    return "upload_to_projects";
                }
                if (control.closest(".st-key-company_sign_out") || hasControlKey("company_sign_out")) {
                    if (currentScreen() === "account") return "profile_to_sign_out";
                    if (currentScreen() === "upload") return "upload_to_sign_out";
                    if (currentScreen() === "projects") return "projects_to_sign_out";
                    return "sign_out";
                }
                if (control.closest(".st-key-profile_to_upload")) {
                    return "profile_to_upload";
                }
                if (control.closest(".st-key-profile_to_admin")) {
                    return "profile_to_admin";
                }
                if (control.closest(".st-key-admin_to_profile")) {
                    return "admin_to_profile";
                }
                if (control.closest(".st-key-admin_to_upload")) {
                    return "admin_to_upload";
                }
                const label = String(control.innerText || control.textContent || "")
                    .trim()
                    .toLowerCase();
                if (label === "sign in") return "sign_in";
                if (label === "back to upload") return "back_to_upload";
                if (label === "continue to project") return "file_review_to_objects";
                if (label === "back to file review") return "objects_to_file_review";
                if (label === "admin") {
                    return window.parent.document.querySelector(".company-profile-active")
                        ? "profile_to_admin"
                        : "upload_to_admin";
                }
                if (label === "profile") {
                    return window.parent.document.querySelector(".platform-admin-active")
                        ? "admin_to_profile"
                        : "upload_to_profile";
                }
                if (label === "continue to upload" || label === "upload") {
                    return "profile_to_upload";
                }
                if (label === "sign out") {
                    try {
                        return window.parent.document.querySelector(".company-profile-active")
                            ? "profile_to_sign_out"
                            : "upload_to_sign_out";
                    } catch (_) {
                        return "sign_out";
                    }
                }
                if (label === "create account") return "registration_submit";
                if (label === "continue") return "company_setup_submit";
                return null;
            }

            function targetScreenFor(transition) {
                return {
                    signup_confirmation: "account",
                    new_estimate: "upload",
                    last_estimate: "file_review",
                    projects_to_file_review: "file_review",
                    projects_to_objects: "objects",
                    combine_estimates: "objects",
                    open_profile: "account",
                    open_admin: "admin",
                    sign_out: "login",
                    back_to_upload: "upload",
                    file_review_to_objects: "objects",
                    objects_to_file_review: "file_review",
                    objects_to_object_detail: "object_detail",
                    object_detail_to_objects: "objects",
                    object_detail_approve_to_objects: "objects",
                    upload_to_profile: "account",
                    profile_tab_change: "account",
                    profile_to_upload: "upload",
                    upload_to_admin: "admin",
                    profile_to_admin: "admin",
                    admin_to_profile: "account",
                    admin_to_upload: "upload",
                    upload_to_projects: "projects",
                    profile_to_projects: "projects",
                    admin_to_projects: "projects",
                    projects_to_upload: "upload",
                    projects_to_profile: "account",
                    projects_to_admin: "admin",
                    projects_to_sign_out: "login",
                    objects_to_projects: "projects",
                    profile_to_sign_out: "login",
                    upload_to_sign_out: "login",
                }[transition] || "";
            }

            function targetSelector(transition) {
                if (transition === "sign_in") {
                    return ".upload-screen-active, .company-profile-active, .company-setup-active";
                }
                if (transition === "new_estimate" || transition === "back_to_upload") {
                    return ".upload-screen-active";
                }
                if (
                    transition === "last_estimate" ||
                    transition === "processing_to_file_review" ||
                    transition === "objects_to_file_review"
                ) {
                    return ".file-review-summary-card-marker";
                }
                if (["file_review_to_objects", "projects_to_objects", "combine_estimates"].includes(transition)) {
                    return ".objects-estimation-header";
                }
                if (
                    transition === "object_detail_to_objects" ||
                    transition === "object_detail_approve_to_objects"
                ) {
                    return ".objects-estimation-header";
                }
                if (transition === "objects_to_object_detail") {
                    return ".object-detail-shell";
                }
                if (transition === "upload_to_profile") return ".company-profile-active";
                if (transition === "profile_to_upload") return ".upload-screen-active";
                if (transition === "upload_to_admin" || transition === "profile_to_admin") {
                    return ".platform-admin-active";
                }
                if (transition === "admin_to_profile") return ".company-profile-active";
                if (transition === "admin_to_upload") return ".upload-screen-active";
                if (
                    transition === "upload_to_projects" ||
                    transition === "profile_to_projects" ||
                    transition === "admin_to_projects" ||
                    transition === "objects_to_projects"
                ) return ".projects-screen-active";
                if (transition === "projects_to_upload") return ".upload-screen-active";
                if (transition === "projects_to_profile") return ".company-profile-active";
                if (transition === "projects_to_admin") return ".platform-admin-active";
                if (transition === "profile_to_sign_out" || transition === "upload_to_sign_out") {
                    return ".auth-screen-active";
                }
                if (transition === "projects_to_sign_out") return ".auth-screen-active";
                return null;
            }

            function observeTargetScreen(transition, transitionId) {
                const selector = targetSelector(transition);
                if (!selector) return;
                const parentDocument = window.parent.document;
                let observer = null;
                let visibleReported = false;
                let styledReported = false;
                let frameRequest = null;
                const existingExceptions = new Set(
                    parentDocument.querySelectorAll('[data-testid="stException"]')
                );
                const targetRenderFailed = () => Array.from(
                    parentDocument.querySelectorAll('[data-testid="stException"]')
                ).some((element) => !existingExceptions.has(element));
                const reportTargetFailure = () => {
                    window.top.postMessage({
                        type: "costerly:transition-failed",
                        transition,
                        transitionId,
                        reason: "target_render_exception",
                    }, "*");
                    if (observer) observer.disconnect();
                    if (frameRequest !== null) {
                        window.parent.cancelAnimationFrame(frameRequest);
                        frameRequest = null;
                    }
                    return true;
                };
                const requiresStyledTarget =
                    transition === "upload_to_profile" ||
                    transition === "profile_to_upload" ||
                    transition === "upload_to_admin" ||
                    transition === "profile_to_admin" ||
                    transition === "admin_to_profile" ||
                    transition === "admin_to_upload" ||
                    transition === "upload_to_projects" ||
                    transition === "profile_to_projects" ||
                    transition === "admin_to_projects" ||
                    transition === "objects_to_projects" ||
                    transition === "projects_to_upload" ||
                    transition === "projects_to_profile" ||
                    transition === "projects_to_admin" ||
                    transition === "projects_to_sign_out" ||
                    transition === "profile_to_sign_out" ||
                    transition === "upload_to_sign_out" ||
                    transition === "new_estimate" ||
                    transition === "back_to_upload" ||
                    transition === "last_estimate" ||
                    transition === "processing_to_file_review" ||
                    transition === "file_review_to_objects" ||
                    transition === "projects_to_objects" ||
                    transition === "combine_estimates" ||
                    transition === "objects_to_file_review" ||
                    transition === "objects_to_object_detail" ||
                    transition === "object_detail_to_objects" ||
                    transition === "object_detail_approve_to_objects";
                const styledTargetReady = () => {
                    const headerControls = parentDocument.querySelector(
                        '[class*="st-key-costerly_header_controls"]'
                    );
                    const controlsReady = () => Boolean(
                        headerControls && headerControls.querySelectorAll("button").length >= 2
                    );
                    if (
                        transition === "new_estimate" ||
                        transition === "back_to_upload"
                    ) {
                        const hero = parentDocument.querySelector(".upload-screen__hero");
                        const dropzone = parentDocument.querySelector(
                            'section[data-testid="stFileUploaderDropzone"]'
                        );
                        return Boolean(hero && dropzone && controlsReady());
                    }
                    if (
                        transition === "last_estimate" ||
                        transition === "processing_to_file_review" ||
                        transition === "objects_to_file_review"
                    ) {
                        const marker = parentDocument.querySelector(
                            ".file-review-summary-card-marker"
                        );
                        const card = marker && marker.closest(
                            '[data-testid="stVerticalBlockBorderWrapper"]'
                        );
                        const title = parentDocument.querySelector(".file-review-detected-title");
                        if (!card || !title || !controlsReady()) return false;
                        const cardStyle = window.parent.getComputedStyle(card);
                        return cardStyle.borderTopLeftRadius === "16px";
                    }
                    if (["file_review_to_objects", "projects_to_objects", "combine_estimates"].includes(transition)) {
                        const header = parentDocument.querySelector(".objects-estimation-header");
                        const table = parentDocument.querySelector(".objects-pricing-table");
                        return Boolean(header && table && controlsReady());
                    }
                    if (
                        transition === "object_detail_to_objects" ||
                        transition === "object_detail_approve_to_objects"
                    ) {
                        const header = parentDocument.querySelector(".objects-estimation-header");
                        const table = parentDocument.querySelector(".objects-pricing-table");
                        return Boolean(header && table && controlsReady());
                    }
                    if (transition === "objects_to_object_detail") {
                        const shell = parentDocument.querySelector(".object-detail-shell");
                        const title = parentDocument.querySelector(".object-detail-title");
                        return Boolean(shell && title && controlsReady());
                    }
                    if (
                        transition === "upload_to_profile" ||
                        transition === "admin_to_profile" ||
                        transition === "projects_to_profile"
                    ) {
                        const heading = parentDocument.querySelector(".company-profile-heading");
                        const tabs = parentDocument.querySelector(
                            '.st-key-company_profile_tab [role="tablist"]'
                        );
                        if (!heading || !tabs) return false;
                        const headingStyle = window.parent.getComputedStyle(heading);
                        const tabsStyle = window.parent.getComputedStyle(tabs);
                        return headingStyle.display === "flex"
                            && headingStyle.minHeight === "56px"
                            && tabsStyle.borderTopLeftRadius === "14px"
                            && tabsStyle.paddingTop === "6px";
                    }
                    if (
                        transition === "profile_to_upload" ||
                        transition === "admin_to_upload" ||
                        transition === "projects_to_upload"
                    ) {
                        const hero = parentDocument.querySelector(".upload-screen__hero");
                        const dropzone = parentDocument.querySelector(
                            'section[data-testid="stFileUploaderDropzone"]'
                        );
                        if (!hero || !dropzone) return false;
                        const heroStyle = window.parent.getComputedStyle(hero);
                        const dropzoneStyle = window.parent.getComputedStyle(dropzone);
                        return Number.parseFloat(heroStyle.fontSize) >= 20
                            && dropzoneStyle.borderTopLeftRadius === "20px"
                            && dropzoneStyle.display === "flex"
                            && Number.parseFloat(dropzoneStyle.height) >= 180;
                    }
                    if (
                        transition === "upload_to_admin" ||
                        transition === "profile_to_admin" ||
                        transition === "projects_to_admin"
                    ) {
                        const heading = parentDocument.querySelector(".platform-admin-heading");
                        const table = parentDocument.querySelector(".platform-admin-table-card");
                        if (!heading || !table) return false;
                        const headingStyle = window.parent.getComputedStyle(heading);
                        const tableStyle = window.parent.getComputedStyle(table);
                        return headingStyle.display === "flex"
                            && headingStyle.minHeight === "56px"
                            && tableStyle.borderTopLeftRadius === "12px";
                    }
                    if (
                        transition === "upload_to_projects" ||
                        transition === "profile_to_projects" ||
                        transition === "admin_to_projects" ||
                        transition === "objects_to_projects"
                    ) {
                        const title = parentDocument.querySelector(".projects-title");
                        const content = parentDocument.querySelector(".projects-empty, .projects-table-card");
                        if (!title || !content || !controlsReady()) return false;
                        const titleStyle = window.parent.getComputedStyle(title);
                        const contentStyle = window.parent.getComputedStyle(content);
                        return Number.parseFloat(titleStyle.fontSize) >= 32
                            && Number.parseFloat(contentStyle.borderTopLeftRadius) >= 14;
                    }
                    const form = parentDocument.querySelector('div[data-testid="stForm"]');
                    const brand = parentDocument.querySelector(".auth-brand");
                    if (!form || !brand) return false;
                    const style = window.parent.getComputedStyle(form);
                    return style.borderTopLeftRadius === "20px"
                        && style.paddingTop === "30px"
                        && style.paddingRight === "30px";
                };
                const reportIfVisible = () => {
                    if (styledReported) return true;
                    // A terminal Streamlit exception is the destination, not
                    // a slow target. Release the transition so the user can
                    // see the actionable server error instead of a mask.
                    if (targetRenderFailed()) return reportTargetFailure();
                    if (!parentDocument.querySelector(selector)) return false;
                    if (!visibleReported) {
                        visibleReported = true;
                        window.top.postMessage({
                            type: "costerly:transition-visible",
                            transition,
                            transitionId,
                        }, "*");
                    }
                    if (!requiresStyledTarget) {
                        if (observer) observer.disconnect();
                        return true;
                    }
                    if (!styledTargetReady()) {
                        if (frameRequest === null) {
                            frameRequest = window.parent.requestAnimationFrame(() => {
                                frameRequest = null;
                                reportIfVisible();
                            });
                        }
                        return false;
                    }
                    styledReported = true;
                    if (frameRequest !== null) {
                        window.parent.cancelAnimationFrame(frameRequest);
                        frameRequest = null;
                    }
                    window.top.postMessage({
                        type: "costerly:transition-styled",
                        transition,
                        transitionId,
                    }, "*");
                    if (observer) observer.disconnect();
                    return true;
                };
                if (reportIfVisible()) return;
                observer = new MutationObserver(reportIfVisible);
                observer.observe(parentDocument.documentElement, {
                    childList: true,
                    subtree: true,
                });
                window.setTimeout(() => {
                    observer.disconnect();
                    if (frameRequest !== null) {
                        window.parent.cancelAnimationFrame(frameRequest);
                    }
                }, 15000);
            }

            function installTransitionObserver() {
                try {
                    const parentWindow = window.parent;
                    const parentDocument = parentWindow.document;
                    const previous = parentWindow[transitionHandlerKey];
                    if (previous) parentDocument.removeEventListener("click", previous, false);
                    const handler = (event, selectedControl = null) => {
                        const control = selectedControl || (
                            event.target && event.target.closest
                                ? event.target.closest("button, a")
                                : null
                        );
                        if (!control || control.disabled || event.defaultPrevented ||
                            event.button > 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
                        if (control.getAttribute('aria-disabled') === 'true') {
                            event.preventDefault();
                            event.stopImmediatePropagation();
                            return;
                        }
                        const transition = transitionName(control);
                        if (!transition) return;
                        const workflow = currentWorkflow();
                        if (workflow?.supports?.(transition) && !workflow.enabled()) {
                            if (transition === "signup_confirmation") return;
                            event.preventDefault();
                            event.stopImmediatePropagation();
                            workflow.requestUpdate(transition, crypto.randomUUID());
                            return;
                        }
                        const bridgeKey = String(control.dataset.streamlitBridgeKey || "");
                        const objectId = String(control.dataset.objectId || "");
                        let bridgeButton = bridgeKey
                            ? parentDocument.querySelector(`.st-key-${CSS.escape(bridgeKey)} button`)
                            : null;
                        if (!bridgeButton && objectId) {
                            bridgeButton = Array.from(parentDocument.querySelectorAll(
                                ".st-key-object_detail_navigation_bridges button"
                            )).find((button) => String(button.textContent || "").trim()
                                === `Open Object Detail ${objectId}`) || null;
                        }
                        if (!bridgeButton && transition === "object_detail_to_objects") {
                            bridgeButton = Array.from(parentDocument.querySelectorAll(
                                ".st-key-object_detail_navigation_bridges button"
                            )).find((button) => String(button.textContent || "").trim()
                                === "Back to Project") || null;
                        }
                        if (currentWorkflow()?.busy()) {
                            event.preventDefault();
                            return;
                        }
                        const transitionId = crypto.randomUUID();
                        const covered = currentWorkflow()?.begin(transition, transitionId);
                        if (bridgeButton || (covered && bridgeKey)) event.preventDefault();
                        if (!covered) {
                            parentWindow.scrollTo({ top: 0, left: 0, behavior: "auto" });
                            parentDocument.documentElement.scrollTop = 0;
                            parentDocument.body.scrollTop = 0;
                        }
                        window.top.postMessage({
                            type: "costerly:transition-click",
                            transition,
                            transitionId,
                            sourceScreen: currentScreen(),
                            targetScreen: targetScreenFor(transition),
                            traceId: message.traceId,
                            workflowNavigation: Boolean(covered),
                        }, "*");
                        if (!covered) observeTargetScreen(transition, transitionId);
                        if (transition === "combine_estimates") {
                            const unhandled = control.dispatchEvent(new parentWindow.CustomEvent("costerly:combine-estimates", {
                                bubbles: true, cancelable: true,
                            }));
                            if (covered && unhandled) workflow.fail();
                            return;
                        }
                        if (bridgeButton) bridgeButton.click();
                        else if (covered && bridgeKey) currentWorkflow()?.fail();
                    };
                    parentWindow[transitionHandlerKey] = handler;
                    parentDocument.addEventListener("click", handler, {
                        capture: false,
                        passive: false,
                    });
                    // The recovery barrier must run before React's delegated
                    // click callback. Compatible navigation keeps its accepted
                    // bubble handler and all input/discard handlers unchanged.
                    const barrierKey = transitionHandlerKey + "Compatibility";
                    if (parentWindow[barrierKey]) parentDocument.removeEventListener("click", parentWindow[barrierKey], true);
                    const barrier = event => {
                        const control = event.target.closest?.("button, a");
                        const transition = control && transitionName(control);
                        const workflow = currentWorkflow();
                        if (transition && workflow?.supports?.(transition) && !workflow.enabled()) handler(event, control);
                    };
                    parentWindow[barrierKey] = barrier;
                    parentDocument.addEventListener("click", barrier, {capture: true, passive: false});
                    // Streamlit tabs select on pointerdown and stop the click
                    // event. Their configured on_change performs a full rerun.
                    const tabHandlerKey = transitionHandlerKey + "ProfileTabs";
                    const previousTabHandler = parentWindow[tabHandlerKey];
                    if (previousTabHandler) {
                        parentDocument.removeEventListener("pointerdown", previousTabHandler, true);
                        parentDocument.removeEventListener("keydown", previousTabHandler, true);
                    }
                    const tabHandler = (event) => {
                        const tab = event.target.closest?.('.st-key-company_profile_tab [role="tab"]');
                        if (!tab || currentScreen() !== "account") return;
                        let selected = tab;
                        if (event.type === "keydown") {
                            const group = tab.closest(".st-key-company_profile_tab");
                            const tabs = Array.from(group.querySelectorAll('[role="tab"]'));
                            const index = tabs.indexOf(tab);
                            const offsets = {ArrowLeft: -1, ArrowRight: 1};
                            if (event.key in offsets) {
                                selected = tabs[(index + offsets[event.key] + tabs.length) % tabs.length];
                            } else if (event.key === "Home") {
                                selected = tabs[0];
                            } else if (event.key === "End") {
                                selected = tabs[tabs.length - 1];
                            } else if (event.key !== "Enter" && event.key !== " ") {
                                return;
                            }
                        }
                        if (selected?.getAttribute("aria-selected") === "false" &&
                            selected.getAttribute("aria-disabled") !== "true") {
                            handler(event, selected);
                        }
                    };
                    parentWindow[tabHandlerKey] = tabHandler;
                    parentDocument.addEventListener("pointerdown", tabHandler, {capture: true, passive: false});
                    parentDocument.addEventListener("keydown", tabHandler, {capture: true, passive: false});
                } catch (_) {}
            }

            function releaseAuthShellWhenStable() {
                try {
                    const parentWindow = window.parent;
                    const parentDocument = parentWindow.document;
                    const shell = parentDocument
                        .getElementById("costerly-auth-sign-in-shell");
                    if (!shell || shell.dataset.costerlyStableRelease === "1") return;
                    shell.dataset.costerlyStableRelease = "1";
                    const targetApp = parentDocument.querySelector(
                        ".stApp:not(#costerly-auth-sign-in-shell)"
                    );
                    const stableForMs = 120;
                    const failOpenMs = 450;
                    let lastMutationAt = parentWindow.performance.now();
                    let renderedFrames = 0;
                    let removed = false;
                    let observer = null;
                    const removeOnce = () => {
                        if (removed) return;
                        removed = true;
                        if (observer) observer.disconnect();
                        shell.remove();
                    };
                    const releaseIfStable = () => {
                        if (removed) return;
                        renderedFrames += 1;
                        const quietForMs = parentWindow.performance.now() - lastMutationAt;
                        if (renderedFrames >= 2 && quietForMs >= stableForMs) {
                            removeOnce();
                            return;
                        }
                        parentWindow.requestAnimationFrame(releaseIfStable);
                    };
                    if (targetApp) {
                        observer = new MutationObserver(() => {
                            lastMutationAt = parentWindow.performance.now();
                        });
                        observer.observe(targetApp, {
                            attributes: true,
                            characterData: true,
                            childList: true,
                            subtree: true,
                        });
                    }
                    parentWindow.requestAnimationFrame(releaseIfStable);
                    parentWindow.setTimeout(removeOnce, failOpenMs);
                } catch (error) {}
            }

            function installRuntimeFailureListeners() {
                if (!message.traceId || window.parent === window.top) return;
                const host = window.parent;
                const key = "__costerlyRuntimeFailureContext";
                const installed = Boolean(host[key]);
                host[key] = message;
                if (installed) return;
                const report = (kind, error, line) => {
                    const context = host[key];
                    const errorType = error?.name === "NotFoundError" && /removeChild/.test(error.message || "")
                        ? "dom_remove_child" : error?.name;
                    host.top.postMessage({
                        type: "costerly:runtime-failure", kind, errorType, line,
                        screen: context.screen, traceId: context.traceId, runId: context.runId,
                    }, "*");
                };
                host.addEventListener("error", (event) => report("app_error", event.error, event.lineno));
                host.addEventListener("unhandledrejection", (event) => report("app_rejection", event.reason));
            }

            function postReady() {
                try { installRuntimeFailureListeners(); } catch (_) {}
                if (currentWorkflow()?.ready(message)) return;

                if (resetScrollOnReady) {
                    const parentWindow = window.parent;
                    const parentDocument = parentWindow.document;
                    const reset = () => {
                        parentWindow.scrollTo({ top: 0, left: 0, behavior: "auto" });
                        parentDocument.documentElement.scrollTop = 0;
                        parentDocument.body.scrollTop = 0;
                        parentDocument.querySelectorAll(
                            'section, main, div, [data-testid="stAppViewContainer"]'
                        ).forEach((node) => {
                            if (node.scrollTop) node.scrollTop = 0;
                        });
                    };
                    reset();
                    parentWindow.requestAnimationFrame(reset);
                    parentWindow.setTimeout(reset, 50);
                    parentWindow.setTimeout(reset, 250);
                }

                sendReady(message);
            }

            function sendReady(payload) {
                window.top.postMessage(payload, "*");
                currentWorkflow()?.announceBuild(payload);
            }

            function authStylesReady() {
                if (message.screen !== "login") return true;
                try {
                    const parentWindow = window.parent;
                    const parentDocument = parentWindow.document;
                    const marker = parentDocument.querySelector(".auth-screen-active");
                    const brand = parentDocument.querySelector(".auth-brand");
                    const form = parentDocument.querySelector('div[data-testid="stForm"]');
                    if (!marker || !brand || !form) return false;
                    const style = parentWindow.getComputedStyle(form);
                    const codeFormat = form.querySelector('[data-signup-code-length]');
                    if (codeFormat) {
                        return style.borderTopLeftRadius === "20px" && style.paddingTop === "24px" &&
                            form.querySelectorAll('.auth-signup-code-cells > span').length === Number(codeFormat.dataset.signupCodeLength);
                    }
                    return style.borderTopLeftRadius === "20px"
                        && style.paddingTop === "30px"
                        && style.paddingRight === "30px";
                } catch (error) {
                    return false;
                }
            }

            function announceWhenStyled() {
                const parentWindow = window.parent;
                const startedAt = parentWindow.performance.now();
                const failOpenMs = 1500;
                const check = () => {
                    const ready = authStylesReady();
                    const elapsedMs = parentWindow.performance.now() - startedAt;
                    if (!ready && elapsedMs < failOpenMs) {
                        parentWindow.requestAnimationFrame(check);
                        return;
                    }
                    message.metrics.auth_css_ready = ready;
                    message.metrics.auth_css_wait_ms = Math.round(elapsedMs * 10) / 10;
                    parentWindow.requestAnimationFrame(() => {
                        parentWindow.requestAnimationFrame(() => {
                            postReady();
                            parentWindow.setTimeout(postReady, 120);
                        });
                    });
                };
                check();
            }

            if (!authStorageReady) {
                const doc = window.parent.document;
                doc.getElementById("costerly-auth-save-error")?.remove();
                const notice = doc.createElement("div");
                notice.id = "costerly-auth-save-error";
                notice.setAttribute("role", "alert");
                notice.style.cssText = "position:fixed;bottom:48px;left:16px;z-index:2147483100;background:#fff;padding:12px;border:1px solid #aa5353;border-radius:8px;font:14px system-ui";
                notice.textContent = "Your sign-in could not be saved. The page update is postponed. ";
                const retry = doc.createElement("button"); retry.textContent = "Retry";
                retry.onclick = () => {
                    if (!applyCosterlyAuthWrite(window.parent, authWrite).ok) return;
                    notice.remove(); message.authStorageReady = true;
                    currentWorkflow()?.resumeAuthWrite(message);
                };
                notice.append(retry); doc.body.append(notice);
            } else window.parent.document.getElementById("costerly-auth-save-error")?.remove();
            installTransitionObserver();
            releaseAuthShellWhenStable();
            announceWhenStyled();
        })();
        </script>
        """.replace("__SCREEN__", screen_json)
        .replace("__TRACE_ID__", trace_id_json)
        .replace("__RUN_ID__", run_id_json)
        .replace("__METRICS__", metrics_json)
        .replace("__ROUTE__", route_json)
        .replace("__RESET_SCROLL__", reset_scroll_json)
        .replace("__WORKFLOW_REVISION__", json.dumps(_WORKFLOW_TRANSITION_REVISION))
        .replace("__WORKFLOW_TRANSITION__", json.dumps(_WORKFLOW_TRANSITION_JS))
        .replace("__AUTH_STORAGE_JS__", _AUTH_STORAGE_JS)
        .replace("__AUTH_WRITE__", auth_write_json),
        height=0,
        width=0,
    )


def retire_legacy_post_upload_transition_guard() -> None:
    """Remove the retired V1.10.9 DOM snapshot transition runtime.

    V5.7 has a single navigation owner: the live Streamlit session.  A browser
    tab that remained open across the V5.6 deployment can still retain this
    old capture-phase listener and its snapshot shell.  It then paints a
    synthetic target header over a stale source screen.  Remove that runtime
    before every product render, rather than attempting to reconcile its DOM.
    """
    # Keep the invisible component out of the page's vertical flow.  It only
    # removes obsolete browser state and never creates a loading surface.
    with st.sidebar:
        components.html(
            """
            <script>
            (() => {
                const parentWindow = window.parent;
                const parentDoc = parentWindow.document;
                const handlerKey = "__costerlyPostUploadTransitionClickHandler";
                const handler = parentWindow[handlerKey];
                if (handler) {
                    parentDoc.removeEventListener("click", handler, true);
                }
                parentWindow[handlerKey] = null;
                parentWindow.__costerlyPostUploadTransitionConfig = [];
                parentWindow.__costerlyPostUploadTransitionGuardInstalled = false;

                parentDoc.getElementById("costerly-post-upload-transition-shell")?.remove();
                parentDoc.getElementById("costerly-post-upload-transition-style")?.remove();
                parentDoc.getElementById("COSTERLY_POST_UPLOAD_TRANSITION_GUARD_V1_10_9")?.remove();
                parentDoc.documentElement.classList.remove("costerly-post-upload-transition-active");
                parentDoc.body.classList.remove("costerly-post-upload-transition-active");
            })();
            </script>
            """,
            height=0,
            width=0,
        )


def clear_upload_processing_shell() -> None:
    """Remove the instant upload processing shell after Streamlit reaches a real screen."""
    components.html(
        """
        <script>
        (() => {
            const parentWindow = window.parent;
            const parentDoc = parentWindow.document;
            const shell = parentDoc.getElementById('costerly-upload-processing-shell');
            if (shell) shell.remove();

            parentDoc.documentElement.classList.remove('costerly-upload-processing-shell-active');
            parentDoc.body.classList.remove('costerly-upload-processing-shell-active');
            parentWindow.__costerlyUploadInteractionRuntime?.stopClock?.();
            parentWindow.clearInterval(parentWindow.__costerlyProcessingElapsedTimerV5);
            parentWindow.__costerlyProcessingElapsedTimerV5 = null;
            parentWindow.__costerlyProcessingElapsedStartedAtV5 = null;
        })();
        </script>
        """,
        height=0,
        width=0,
    )


def scroll_parent_to_top() -> None:
    """Reset browser scroll after a screen-level Streamlit navigation."""
    # Keep the zero-height utility component out of the main vertical block.
    # Its Streamlit element container otherwise consumes one root gap on the
    # first render after screen navigation and disappears on the next rerun.
    with st.sidebar:
        components.html(
            """
            <script>
            (() => {
                const parentWindow = window.parent;
                const parentDoc = parentWindow.document;

                if (parentWindow.__costerlyWorkflowTransition?.busy()) return;
                function scrollTopNow() {
                    parentWindow.scrollTo({ top: 0, left: 0, behavior: "auto" });
                    parentDoc.documentElement.scrollTop = 0;
                    parentDoc.body.scrollTop = 0;

                    parentDoc
                        .querySelectorAll('section, main, div, [data-testid="stAppViewContainer"]')
                        .forEach((node) => {
                            if (node.scrollTop) {
                                node.scrollTop = 0;
                            }
                        });
                }

                scrollTopNow();
                parentWindow.requestAnimationFrame(scrollTopNow);
                parentWindow.setTimeout(scrollTopNow, 50);
                parentWindow.setTimeout(scrollTopNow, 250);
            })();
            </script>
            """,
            height=0,
            width=0,
        )


def install_objects_price_input_guard(
    *,
    estimate_id: str,
    supabase_url: str | None = None,
    supabase_anon_key: str | None = None,
    supabase_access_token: str | None = None,
) -> None:
    """Install always-on editing behavior for Objects sale price controls."""
    estimate_id_json = json.dumps(estimate_id)
    supabase_url_json = json.dumps(supabase_url.rstrip("/")) if supabase_url else "null"
    supabase_anon_key_json = json.dumps(supabase_anon_key) if supabase_anon_key else "null"
    supabase_access_token_json = json.dumps(supabase_access_token) if supabase_access_token else "null"
    script = (
        """
        (() => {
            const parentWindow = window;
            const parentDoc = parentWindow.document;
            const ESTIMATE_ID = __ESTIMATE_ID__;
            const SUPABASE_URL = __SUPABASE_URL__;
            const SUPABASE_ANON_KEY = __SUPABASE_ANON_KEY__;
            const SUPABASE_ACCESS_TOKEN = __SUPABASE_ACCESS_TOKEN__;
            const HANDLER_KEY = "__costerlyObjectsPriceInputGuardCleanup";
            const MANUAL_PRICES_KEY = "__costerlyObjectsManualSalePrices";
            const PRICE_WRITES_KEY = "__costerlyObjectsPriceWrites";
            const priceWrites = parentWindow[PRICE_WRITES_KEY] ||= new Map();
            const quantityWrites = parentWindow.__costerlyObjectsQuantityWrites ||= new Map();
            let pointerStartedInPriceInput = false;

            __MOVE_CARET_TO_END__

            if (parentWindow[HANDLER_KEY]) parentWindow[HANDLER_KEY]();

            function readNumber(value, fallback) {
                const parsed = Number(value);
                return Number.isFinite(parsed) ? parsed : fallback;
            }

            function readMoneyNumber(value) {
                const cleaned = String(value || "").replace(/[^0-9.-]/g, "");
                return readNumber(cleaned, 0);
            }

            function inputDigits(value) {
                return String(value || "").replace(/[^0-9]/g, "");
            }

            function formatMoney(value) {
                const exact = readNumber(value, 0), floor = Math.floor(exact);
                const rounded = exact - floor === .5 ? floor + (floor % 2 === 0 ? 0 : 1) : Math.round(exact);
                return `₪${rounded.toLocaleString("en-US").replace(/,/g, "\u202f")}`;
            }

            function context(event) {
                const target = event.target;
                if (!target || !target.closest) return null;
                const input = target.closest(".objects-pricing-price-input");
                if (!input || input.closest('.objects-manual-item')) return null;
                const row = input.closest(".objects-pricing-row, .objects-pricing-commercial-term");
                if (!row || row.dataset.estimateId !== String(ESTIMATE_ID || "")) return null;
                return { input, row };
            }

            function quantityContext(event) {
                const target = event.target;
                if (!target || !target.closest) return null;
                const input = target.closest(".objects-pricing-quantity-input[data-object-quantity-input]");
                if (!input) return null;
                const row = input.closest(".objects-pricing-row");
                if (!row || row.dataset.estimateId !== String(ESTIMATE_ID || "")) return null;
                return { input, row };
            }

            function quantityValue(input) {
                if (input?.closest(".objects-manual-item")) {
                    const text = input.textContent.trim();
                    return /^[0-9]{1,5}$/.test(text) && +text > 0 ? Number(text) : null;
                }
                const parsed = Number(String(input ? input.textContent : "").replace(/[^0-9.]/g, ""));
                return Number.isFinite(parsed) && parsed > 0 ? parsed : null;
            }

            function savingOverlay() {
                let overlay = parentDoc.querySelector(".objects-quantity-saving-overlay");
                if (!overlay) {
                    overlay = parentDoc.createElement("div");
                    overlay.className = "objects-quantity-saving-overlay";
                    overlay.setAttribute("aria-hidden", "true");
                    parentDoc.body.appendChild(overlay);
                }
                return overlay;
            }

            function persistQuantity(ctx, quantity) {
                quantity = Math.round(quantity * 1000) / 1000;
                const objectKey = ctx.row.dataset.objectKey || "";
                const key = JSON.stringify([ESTIMATE_ID, objectKey]);
                const previous = quantityWrites.get(key);
                const write = {value: quantity, done: false, failed: false};
                quantityWrites.set(key, write);
                savingOverlay().classList.add("is-visible");
                write.promise = Promise.resolve(previous?.promise).then(async () => {
                  try {
                    if (!SUPABASE_URL || !SUPABASE_ANON_KEY || !SUPABASE_ACCESS_TOKEN) {
                        throw new Error("Authenticated quantity persistence is unavailable");
                    }
                    const rpc = ctx.row.classList.contains("objects-manual-item")
                        ? "save_rfq_manual_quantity" : "save_rfq_object_quantity";
                    const response = await fetch(`${SUPABASE_URL}/rest/v1/rpc/${rpc}`, {
                        method: "POST", keepalive: true,
                        headers: {
                            apikey: SUPABASE_ANON_KEY,
                            Authorization: `Bearer ${SUPABASE_ACCESS_TOKEN}`,
                            "Content-Type": "application/json",
                        },
                        body: JSON.stringify({
                            p_estimate_id: ESTIMATE_ID,
                            p_run_id: ctx.row.dataset.runId || "",
                            p_object_id: objectKey,
                            p_quantity: quantity,
                        }),
                    });
                    if (!response.ok) throw new Error(`Quantity save failed (${response.status})`);
                    write.done = true;
                    if (quantityWrites.get(key) === write) {
                        const row = rowForObject(objectKey), input = row?.querySelector("[data-object-quantity-input]");
                        if (input) {
                            input.dataset.savedQuantity = String(quantity);
                            input.removeAttribute("aria-invalid");input.removeAttribute("title");
                        }
                        if (row) {updateLineTotal(row);updateProjectPricing();}
                    }
                    return true;
                  } catch (error) {
                    write.failed = true;
                    if (quantityWrites.get(key) === write) {
                        const input = rowForObject(objectKey)?.querySelector("[data-object-quantity-input]");
                        input?.setAttribute("aria-invalid", "true");
                        if (input) input.title = "Could not save. Leave the field to retry.";
                    }
                    parentWindow.console?.error("Could not persist object quantity", error);
                    return false;
                  } finally {
                    if (![...quantityWrites.values()].some(entry => !entry.done && !entry.failed)) {
                        savingOverlay().classList.remove("is-visible");
                    }
                  }
                });
                return write.promise;
            }

            function seedQuantitiesFromDom() {
                for (const [key, write] of quantityWrites) {
                    const [estimate, objectKey] = JSON.parse(key);
                    if (estimate !== ESTIMATE_ID) continue;
                    const input = rowForObject(objectKey)?.querySelector("[data-object-quantity-input]");
                    if (!input) continue;
                    if (input === parentDoc.activeElement) continue;
                    // A locally restored input is not a server render receipt.
                    // Retain an accepted edit across pending-progress rerenders
                    // until the server projection itself contains that quantity.
                    if (write.done && Number(input.dataset.renderedQuantity) === write.value) {quantityWrites.delete(key);continue;}
                    input.textContent = String(write.value);
                    if (write.failed) {
                        input.setAttribute("aria-invalid", "true");
                        input.title = "Could not save. Leave the field to retry.";
                    }
                }
            }

            function isDisabled(input) {
                return input.getAttribute("aria-disabled") === "true" || input.disabled === true;
            }

            function saleInputValue(input) {
                if (!input) return "";
                return "value" in input ? input.value : input.textContent;
            }

            function setSaleInputValue(input, value) {
                if (!input) return;
                if ("value" in input) {
                    input.value = value;
                } else {
                    input.textContent = value;
                }
            }

            function rowQuantity(row) {
                const node = row.querySelector(".objects-pricing-number");
                return readNumber(node ? node.textContent : "", 1);
            }

            function roundPriceCents(value) {
                const scaled = value * 100, floor = Math.floor(scaled);
                // Exact binary half-cent ties use Python's even rule; toFixed
                // handles the other binary values without pre-rounding x100.
                if (Number.isInteger(value * 8) && scaled - floor === .5) {
                    return (floor + (floor % 2 === 0 ? 0 : 1)) / 100;
                }
                return Number(value.toFixed(2));
            }

            function rowSaleUnit(row) {
                const input = row.querySelector(".objects-pricing-price-input");
                const manual = manualPrices()[row.dataset.objectKey];
                return Number.isFinite(manual) ? manual : readNumber(input?.dataset.priceValue,
                    readMoneyNumber(saleInputValue(input)));
            }

            function isProjectCostRow(row) {
                const key = String(row.dataset.objectKey || "").toLowerCase();
                return key === "delivery" || key === "installation" || !!row.dataset.commercialTerm;
            }

            function formatCommercialInput(row, value) {
                if (row.dataset.commercialTerm === "architectural_percent") return `${value}%`;
                if (row.dataset.commercialTerm === "production_time_working_days") return `${value} w.days`;
                return row.dataset.commercialTerm ? String(value) : formatMoney(value);
            }

            function hideProjectCostSuggestion(row) {
                if (!isProjectCostRow(row) || row.dataset.commercialTerm) return;
                const suggestion = row.querySelector(".objects-pricing-suggestion");
                if (suggestion) suggestion.textContent = "";
            }

            function manualPrices() {
                if (!parentWindow[MANUAL_PRICES_KEY]) parentWindow[MANUAL_PRICES_KEY] = {};
                if (!parentWindow[MANUAL_PRICES_KEY][ESTIMATE_ID]) parentWindow[MANUAL_PRICES_KEY][ESTIMATE_ID] = {};
                return parentWindow[MANUAL_PRICES_KEY][ESTIMATE_ID];
            }

            function seedManualPricesFromDom() {
                const prices = manualPrices();
                for (const row of rowsForEstimate()) {
                    const input = row.querySelector('.objects-pricing-price-input[data-pricing-overridden="true"]');
                    const objectKey = row.dataset.objectKey || "";
                    const anyInput = row.querySelector('.objects-pricing-price-input');
                    const key = priceWriteKey(row);
                    const write = priceWrites.get(key);
                    if (write && anyInput) {
                        if (anyInput === parentDoc.activeElement) continue;
                        const confirmed = write.done && input && readNumber(input.dataset.priceValue,
                            readMoneyNumber(saleInputValue(input))) === write.value;
                        if (!row.dataset.commercialTerm) prices[objectKey] = write.value;
                        setSaleInputValue(anyInput, formatCommercialInput(row, write.value));
                        anyInput.dataset.userEdited = "true";
                        if (write.failed) {
                            anyInput.setAttribute("aria-invalid", "true");
                            anyInput.title = "Could not save. Leave the field to retry.";
                        }
                        if (confirmed) {
                            priceWrites.delete(key);
                        }
                        hideProjectCostSuggestion(row);
                        continue;
                    }
                    if (!input || !objectKey || row.dataset.commercialTerm) continue;
                    prices[objectKey] = Math.max(0, readNumber(input.dataset.priceValue, readMoneyNumber(saleInputValue(input))));
                    input.dataset.userEdited = "true";
                    hideProjectCostSuggestion(row);
                }
            }

            function setManualSaleUnit(row, value) {
                const key = row.dataset.objectKey || "";
                if (!key) return;
                if (!row.dataset.commercialTerm) manualPrices()[key] = Math.max(0, Math.round(readNumber(value, 0)));
                const input = row.querySelector(".objects-pricing-price-input");
                if (input) input.dataset.userEdited = "true";
                hideProjectCostSuggestion(row);
            }

            function priceWriteKey(row) {
                return JSON.stringify([ESTIMATE_ID, row.dataset.objectKey || "", row.dataset.commercialTerm || "sale_price_unit"]);
            }

            function persistManualSaleUnit(row, value) {
                const objectKey = row ? row.dataset.objectKey || "" : "";
                if (!objectKey) return;
                const payload = {
                    estimate_id: ESTIMATE_ID,
                    object_key: objectKey,
                    field: row.dataset.commercialTerm || "sale_price_unit",
                    value: Math.max(0, Math.round(readNumber(value, 0))),
                    updated_at: new Date().toISOString(),
                };
                const key = priceWriteKey(row);
                const previous = priceWrites.get(key);
                const write = {value: payload.value, done: false, failed: false};
                priceWrites.set(key, write);
                write.promise = Promise.resolve(previous?.promise).then(async () => {
                  try {
                    if (payload.field === "production_time_working_days" && payload.value < 1) {
                        throw new Error("Enter a positive whole number of working days");
                    }
                    if (payload.field === "architectural_percent" && payload.value > 100) {
                        throw new Error("Enter a percentage between 0 and 100");
                    }
                    if (!SUPABASE_URL || !SUPABASE_ANON_KEY || !SUPABASE_ACCESS_TOKEN) {
                        throw new Error("Authenticated price persistence is unavailable");
                    }
                    const response = await fetch(`${SUPABASE_URL}/rest/v1/rfq_estimate_pricing_overrides?on_conflict=estimate_id,object_key,field`, {
                        method: "POST",
                        keepalive: true,
                        headers: {
                            "apikey": SUPABASE_ANON_KEY,
                            "Authorization": `Bearer ${SUPABASE_ACCESS_TOKEN || SUPABASE_ANON_KEY}`,
                            "Content-Type": "application/json",
                            "Prefer": "resolution=merge-duplicates,return=minimal",
                        },
                        body: JSON.stringify(payload),
                    });
                    if (!response.ok) throw new Error(`Price save failed (${response.status})`);
                    write.done = true;
                    if (priceWrites.get(key) === write) {
                        const input = rowForObject(objectKey, row.dataset.commercialTerm)?.querySelector(".objects-pricing-price-input");
                        if (input) input.dataset.priceValue = String(payload.value);
                        input?.removeAttribute("aria-invalid");
                        input?.removeAttribute("title");
                    }
                    return true;
                  } catch (error) {
                    write.failed = true;
                    if (priceWrites.get(key) === write) {
                        const input = rowForObject(objectKey, row.dataset.commercialTerm)?.querySelector(".objects-pricing-price-input");
                        input?.setAttribute("aria-invalid", "true");
                        if (input) input.title = payload.field === "production_time_working_days" && payload.value < 1
                            || payload.field === "architectural_percent" && payload.value > 100
                            ? error.message : "Could not save. Leave the field to retry";
                    }
                    if (parentWindow.console && parentWindow.console.warn) {
                        parentWindow.console.warn("Could not persist pricing override", error);
                    }
                    return false;
                  }
                });
                return write.promise;
            }

            function confirmAfterPendingWrites(event) {
                const button = event.target.closest?.('.st-key-objects_set_prices button, [class*="st-key-objects_generate_proposal_"] button, a.objects-pricing-review-button, button[data-project-item], .st-key-project_recalculate button');
                if (!button || button.disabled) return;
                if (button.matches("a.objects-pricing-review-button") &&
                    (event.button > 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)) return;
                if (button.getAttribute("aria-busy") === "true") {
                    event.preventDefault();
                    event.stopImmediatePropagation();
                    return;
                }
                const review = button.matches("a.objects-pricing-review-button");
                const targetObject = button.dataset.objectId;
                const pending = (review ? [...quantityWrites] : [...priceWrites, ...quantityWrites])
                    .filter(([key, write]) => JSON.parse(key)[0] === ESTIMATE_ID && !write.done &&
                        (!review || JSON.parse(key)[1] === targetObject)).map(([, write]) => write.promise);
                if (!pending.length) return;
                event.preventDefault();
                event.stopImmediatePropagation();
                button.setAttribute("aria-busy", "true");
                Promise.all(pending).then(results => {
                    button.removeAttribute("aria-busy");
                    if (results.every(Boolean) && button.isConnected) button.click();
                    else parentDoc.querySelector('.objects-pricing-price-input[aria-invalid="true"], .objects-pricing-quantity-input[aria-invalid="true"]')?.focus();
                });
            }

            function rowsForEstimate() {
                const estimate = CSS.escape(String(ESTIMATE_ID || ""));
                return Array.from(parentDoc.querySelectorAll(
                    `:is(.objects-pricing-row, .objects-pricing-commercial-term)[data-estimate-id="${estimate}"]`
                ));
            }

            function objectRows() {
                return rowsForEstimate().filter((row) => {
                    const key = String(row.dataset.objectKey || "").toLowerCase();
                    return key && !isProjectCostRow(row);
                });
            }

            function rowForObject(objectKey, term) {
                if (term) return rowsForEstimate().find(row => row.dataset.objectKey === objectKey && row.dataset.commercialTerm === term);
                return parentDoc.querySelector(
                    `.objects-pricing-row[data-estimate-id="${CSS.escape(String(ESTIMATE_ID || ""))}"][data-object-key="${CSS.escape(String(objectKey || ""))}"]`
                );
            }

            function setSummaryValue(field, value) {
                const node = parentDoc.querySelector(`[data-summary-field="${field}"]`);
                if (node) node.textContent = value == null ? "—" : formatMoney(value);
            }

            function updateLineTotal(row) {
                if (isProjectCostRow(row)) return;
                const totalCell = row.querySelector(".objects-pricing-sale-total-cell");
                if (!totalCell) return;
                totalCell.textContent = formatMoney(roundPriceCents(rowSaleUnit(row) * rowQuantity(row)));
            }

            function updateProjectPricing() {
                let subtotal = 0;
                const objects = objectRows();
                if (!objects.length || objects.some(row => isDisabled(row.querySelector(".objects-pricing-price-input")))) return;
                for (const row of objects) {
                    subtotal += roundPriceCents(rowSaleUnit(row) * rowQuantity(row));
                }

                const deliveryRow = rowForObject("delivery");
                const installationRow = rowForObject("installation");
                const prices = manualPrices();
                const deliveryPercent = readMoneyNumber(deliveryRow ? deliveryRow.dataset.percent : "3");
                const installationPercent = readMoneyNumber(installationRow ? installationRow.dataset.percent : "10");
                const deliveryMinimum = readMoneyNumber(deliveryRow?.dataset.minimum);
                const installationMinimum = readMoneyNumber(installationRow?.dataset.minimum);
                const deliveryDefault = Math.max(roundPriceCents(subtotal * deliveryPercent / 100), deliveryMinimum);
                const installationDefault = Math.max(roundPriceCents(subtotal * installationPercent / 100), installationMinimum);
                const delivery = Number.isFinite(prices.delivery) ? prices.delivery : deliveryDefault;
                const installation = Number.isFinite(prices.installation) ? prices.installation : installationDefault;
                if (deliveryRow && Number.isFinite(prices.delivery)) hideProjectCostSuggestion(deliveryRow);
                if (installationRow && Number.isFinite(prices.installation)) hideProjectCostSuggestion(installationRow);

                if (deliveryRow && !Number.isFinite(prices.delivery)) {
                    const input = deliveryRow.querySelector(".objects-pricing-price-input");
                    if (input && parentDoc.activeElement !== input && input.getAttribute("aria-disabled") !== "true") {
                        input.dataset.priceValue = String(deliveryDefault);
                        setSaleInputValue(input, formatMoney(deliveryDefault));
                        const suggestion = deliveryRow.querySelector(".objects-pricing-suggestion");
                        if (suggestion) suggestion.textContent = deliveryMinimum && deliveryDefault === deliveryMinimum
                            ? `min ${formatMoney(deliveryMinimum).replace('₪', '')}` : `suggested: ${deliveryPercent}% of object prices`;
                    }
                }
                if (installationRow && !Number.isFinite(prices.installation)) {
                    const input = installationRow.querySelector(".objects-pricing-price-input");
                    if (input && parentDoc.activeElement !== input && input.getAttribute("aria-disabled") !== "true") {
                        input.dataset.priceValue = String(installationDefault);
                        setSaleInputValue(input, formatMoney(installationDefault));
                        const suggestion = installationRow.querySelector(".objects-pricing-suggestion");
                        if (suggestion) suggestion.textContent = installationMinimum && installationDefault === installationMinimum
                            ? `min ${formatMoney(installationMinimum).replace('₪', '')}` : `suggested: ${installationPercent}% of object prices`;
                    }
                }

                let projectPrice = roundPriceCents(subtotal + delivery + installation);
                const card = parentDoc.querySelector(".objects-pricing-card");
                const vatPercent = readMoneyNumber(card ? card.dataset.vatPercent : "18");
                let vat = roundPriceCents(projectPrice * vatPercent / 100);
                const archInput = rowForObject("__project__", "architectural_percent")?.querySelector(".objects-pricing-price-input");
                const entered = readMoneyNumber(saleInputValue(archInput));
                const arch = !archInput || isDisabled(archInput) ? 0
                    : entered <= 100 ? entered : readMoneyNumber(archInput.dataset.priceValue);
                let itemSurchargeCents = 0, installationSurchargeCents = 0;
                if (arch > 0) {
                    const factor = 1 + vatPercent / 100;
                    const baseCents = Math.round(projectPrice * 100);
                    const grossCents = Math.round(baseCents * factor);
                    const surcharge = Math.round(grossCents * arch / 100);
                    const netCents = Math.round((grossCents + surcharge) / factor);
                    itemSurchargeCents = Math.round((netCents - baseCents) * .8);
                    installationSurchargeCents = netCents - baseCents - itemSurchargeCents;
                    projectPrice = netCents / 100;
                    vat = Math.round(netCents * vatPercent / 100) / 100;
                }
                const weightTotal = subtotal || objects.reduce((total, row) => total + rowQuantity(row), 0);
                let weight = 0, allocated = 0;
                for (const row of objects) {
                    const base = roundPriceCents(rowSaleUnit(row) * rowQuantity(row));
                    weight += subtotal ? base : rowQuantity(row);
                    const through = weightTotal ? Math.round(itemSurchargeCents * weight / weightTotal) : 0;
                    const totalCell = row.querySelector(".objects-pricing-sale-total-cell");
                    if (totalCell) totalCell.textContent = formatMoney(base + (through - allocated) / 100);
                    allocated = through;
                }
                const installationInput = installationRow?.querySelector(".objects-pricing-price-input");
                if (installationInput && !isDisabled(installationInput) && parentDoc.activeElement !== installationInput) {
                    installationInput.dataset.priceValue = String(installation);
                    setSaleInputValue(installationInput, formatMoney(installation + installationSurchargeCents / 100));
                }
                setSummaryValue("project_price", projectPrice);
                setSummaryValue("vat", vat);
                setSummaryValue("total", roundPriceCents(projectPrice + vat));
            }

            function sanitizeActive(input) {
                const digits = inputDigits(saleInputValue(input));
                if (saleInputValue(input) !== digits) setSaleInputValue(input, digits);
                return digits;
            }

            function handleFocus(event) {
                const quantity = quantityContext(event);
                if (quantity) {
                    quantity.input.dataset.savedQuantity = String(quantityValue(quantity.input) || 1);
                    moveCaretToEnd(quantity.input);
                    return;
                }
                const ctx = context(event);
                if (!ctx || isDisabled(ctx.input)) return;
                const digits = inputDigits(ctx.row.dataset.objectKey === "installation"
                    ? formatMoney(rowSaleUnit(ctx.row)) : saleInputValue(ctx.input));
                ctx.input.dataset.editStartDigits = digits;
                ctx.input.dataset.editStartManual = JSON.stringify(Object.hasOwn(manualPrices(), ctx.row.dataset.objectKey)
                    ? {value: manualPrices()[ctx.row.dataset.objectKey]} : {});
                ctx.input.dataset.editStartInvalid = ctx.input.getAttribute('aria-invalid') || '';
                ctx.input.dataset.editDirty = "false";
                setSaleInputValue(ctx.input, digits && Number(digits) === 0 ? "" : digits);
                moveCaretToEnd(ctx.input);
            }

            function handlePointerDown(event) {
                const target = event.target;
                pointerStartedInPriceInput = Boolean(
                    target && target.closest && target.closest(".objects-pricing-price-input")
                );
                if (event.button !== 0) return;
                const input = quantityContext(event)?.input || context(event)?.input;
                if (!input || isDisabled(input)) return;
                event.preventDefault();
                input.focus();
                moveCaretToEnd(input);
            }

            function handleKeydown(event) {
                const quantity = quantityContext(event);
                if (quantity) {
                    if (event.key === "Escape") {
                        event.preventDefault(); event.stopImmediatePropagation();
                        quantity.input.textContent = quantity.input.dataset.savedQuantity || "1";
                        quantity.input.blur(); return;
                    }
                    if (event.key === "Enter") {
                        event.preventDefault();
                        quantity.input.blur();
                        return;
                    }
                    const allowed = new Set(["Backspace", "Delete", "ArrowLeft", "ArrowRight", "Home", "End", "Tab", "."]);
                    if (event.metaKey || event.ctrlKey || event.altKey || allowed.has(event.key)) return;
                    if (!/^[0-9]$/.test(event.key)) event.preventDefault();
                    return;
                }
                const ctx = context(event);
                if (!ctx) return;
                if (event.key === "Escape" && !isDisabled(ctx.input)) {
                    event.preventDefault(); event.stopImmediatePropagation();
                    restorePriceEdit(ctx); ctx.input.blur(); return;
                }
                if (isDisabled(ctx.input)) {
                    event.preventDefault();
                    return;
                }
                if (event.key === "Enter") {
                    event.preventDefault();
                    ctx.input.blur();
                    return;
                }
                const allowedKeys = new Set([
                    "Backspace", "Delete", "ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown",
                    "Home", "End", "Tab", "Enter", "Escape",
                ]);
                if (event.metaKey || event.ctrlKey || event.altKey || allowedKeys.has(event.key)) return;
                if (!/^[0-9]$/.test(event.key)) event.preventDefault();
            }

            function handleBeforeInput(event) {
                const quantity = quantityContext(event);
                if (quantity) {
                    if (event.data && (quantity.row.classList.contains("objects-manual-item")
                        ? /[^0-9]/ : /[^0-9.]/).test(event.data)) event.preventDefault();
                    return;
                }
                const ctx = context(event);
                if (!ctx) return;
                if (isDisabled(ctx.input) || (event.data && /[^0-9]/.test(event.data))) event.preventDefault();
            }

            function handlePaste(event) {
                const quantity = quantityContext(event);
                if (quantity) {
                    event.preventDefault();
                    const text = event.clipboardData ? event.clipboardData.getData("text") : "";
                    if (quantity.row.classList.contains("objects-manual-item") && !/^[0-9]{1,5}$/.test(text)) return;
                    parentDoc.execCommand("insertText", false, String(text).replace(/[^0-9.]/g, ""));
                    return;
                }
                const ctx = context(event);
                if (!ctx || isDisabled(ctx.input)) return;
                event.preventDefault();
                const text = event.clipboardData ? event.clipboardData.getData("text") : "";
                if (ctx.row.dataset.commercialTerm && !/^\s*\d+\s*$/.test(text)) return;
                parentDoc.execCommand("insertText", false, inputDigits(text));
            }

            function handleInput(event) {
                const ctx = context(event);
                if (!ctx || isDisabled(ctx.input)) return;
                ctx.input.dataset.editDirty = "true";
                if (ctx.row.dataset.commercialTerm === "production_time_working_days") return;
                const digits = sanitizeActive(ctx.input);
                setManualSaleUnit(ctx.row, digits ? Number(digits) : 0);
                updateLineTotal(ctx.row);
                updateProjectPricing();
            }

            function restorePriceEdit(ctx) {
                setSaleInputValue(ctx.input, ctx.input.dataset.editStartDigits || "");
                const manual = JSON.parse(ctx.input.dataset.editStartManual || '{}');
                if (Object.hasOwn(manual, 'value')) manualPrices()[ctx.row.dataset.objectKey] = manual.value;
                else delete manualPrices()[ctx.row.dataset.objectKey];
                ctx.input.dataset.editDirty = 'false';
                if (!ctx.input.dataset.editStartInvalid) ctx.input.removeAttribute('aria-invalid');
            }

            function handleBlur(event) {
                const quantity = quantityContext(event);
                if (quantity) {
                    const rejected = quantityWrites.get(JSON.stringify([ESTIMATE_ID, quantity.row.dataset.objectKey || ""]));
                    const value = quantityValue(quantity.input) ?? (rejected?.failed ? rejected.value : null);
                    if (value == null) {
                        quantity.input.textContent = quantity.input.dataset.savedQuantity || "1";
                        return;
                    }
                    quantity.input.textContent = String(Math.round(value * 1000) / 1000);
                    if (quantity.input.getAttribute("aria-invalid") === "true" || String(value) !== String(quantity.input.dataset.savedQuantity || "")) {
                        persistQuantity(quantity, value);
                    }
                    return;
                }
                const ctx = context(event);
                if (!ctx || isDisabled(ctx.input)) return;
                const typedValue = saleInputValue(ctx.input);
                if (ctx.row.dataset.commercialTerm === "production_time_working_days" &&
                    typedValue && (!/^[0-9]+$/.test(typedValue) || !Number.isSafeInteger(Number(typedValue)) || Number(typedValue) < 1)) {
                    restorePriceEdit(ctx);
                }
                if (!inputDigits(saleInputValue(ctx.input))) restorePriceEdit(ctx);
                if (ctx.input.dataset.editDirty !== "true" && ctx.input.dataset.editStartDigits === "0"
                    && !saleInputValue(ctx.input)) setSaleInputValue(ctx.input, "0");
                const digits = sanitizeActive(ctx.input);
                const changed = ctx.input.getAttribute("aria-invalid") === "true" ||
                    ctx.input.dataset.editDirty === "true" || digits !== (ctx.input.dataset.editStartDigits || "");
                if (ctx.row.dataset.commercialTerm && !digits && !changed) {
                    setSaleInputValue(ctx.input, "");
                    return;
                }
                if (changed) {
                    const value = digits ? Number(digits) : 0;
                    setManualSaleUnit(ctx.row, value);
                    persistManualSaleUnit(ctx.row, value);
                }
                setSaleInputValue(ctx.input, formatCommercialInput(ctx.row, changed ? (digits ? Number(digits) : 0)
                    : ctx.row.dataset.commercialTerm ? readMoneyNumber(saleInputValue(ctx.input)) : rowSaleUnit(ctx.row)));
                updateLineTotal(ctx.row);
                updateProjectPricing();
                if (!pointerStartedInPriceInput) {
                    parentWindow.setTimeout(() => {
                        const active = parentDoc.activeElement;
                        // A previous field's deferred cleanup must not alter
                        // focus or selection after any new edit, including
                        // reentry into this same field before cleanup runs.
                        if (active?.closest?.("input, textarea, [contenteditable='true']")) return;
                        const selection = parentWindow.getSelection ? parentWindow.getSelection() : null;
                        if (selection && ctx.input.contains(selection.anchorNode)) selection.removeAllRanges();
                    }, 0);
                }
            }

            parentDoc.addEventListener("pointerdown", handlePointerDown, true);
            parentDoc.addEventListener("click", confirmAfterPendingWrites, true);
            parentDoc.addEventListener("focusin", handleFocus, true);
            parentDoc.addEventListener("keydown", handleKeydown, true);
            parentDoc.addEventListener("beforeinput", handleBeforeInput, true);
            parentDoc.addEventListener("paste", handlePaste, true);
            parentDoc.addEventListener("input", handleInput, true);
            parentDoc.addEventListener("focusout", handleBlur, true);

            parentWindow[HANDLER_KEY] = () => {
                parentDoc.removeEventListener("pointerdown", handlePointerDown, true);
                parentDoc.removeEventListener("click", confirmAfterPendingWrites, true);
                parentDoc.removeEventListener("focusin", handleFocus, true);
                parentDoc.removeEventListener("keydown", handleKeydown, true);
                parentDoc.removeEventListener("beforeinput", handleBeforeInput, true);
                parentDoc.removeEventListener("paste", handlePaste, true);
                parentDoc.removeEventListener("input", handleInput, true);
                parentDoc.removeEventListener("focusout", handleBlur, true);
                tabObserver?.disconnect();
                const overlay = parentDoc.querySelector(".objects-quantity-saving-overlay");
                if (overlay) overlay.remove();
                parentWindow[HANDLER_KEY] = null;
            };
            const livePricing = parentDoc.querySelector('.st-key-objects_live_pricing');
            let previousTabValue;
            function publishCalculationProgress() {
                const card = livePricing?.querySelector('[data-calculation-progress]');
                if (!card || card.dataset.estimateId !== ESTIMATE_ID) return;
                const value = card.dataset.calculationProgress;
                if (value === previousTabValue) return;
                previousTabValue = value;
                parentWindow.top.postMessage({type: "costerly:calculation-progress", estimateId: ESTIMATE_ID, value}, "*");
            }
            const tabObserver = livePricing && new MutationObserver(publishCalculationProgress);
            tabObserver?.observe(livePricing, {childList: true, subtree: true, attributes: true,
                                               attributeFilter: ["data-calculation-progress"]});
            publishCalculationProgress();
            seedManualPricesFromDom();
            seedQuantitiesFromDom();
            updateProjectPricing();
        })();
        """
        .replace("__ESTIMATE_ID__", estimate_id_json)
        .replace("__SUPABASE_URL__", supabase_url_json)
        .replace("__SUPABASE_ANON_KEY__", supabase_anon_key_json)
        .replace("__SUPABASE_ACCESS_TOKEN__", supabase_access_token_json)
        .replace("__MOVE_CARET_TO_END__", _MOVE_CARET_TO_END)
    )
    # Keep event handlers and in-flight promises in the persistent Core document,
    # rather than the disposable Streamlit component iframe that installs them.
    components.html(
        "<script>(()=>{const host=window.parent.document;const script=host.createElement('script');"
        "script.textContent=" + json.dumps(script) + ";host.body.append(script);script.remove();})();</script>",
        height=0,
    )


def install_object_detail_input_guard(
    *,
    run_id: str,
    estimate_id: str,
    object_id: str,
    supabase_url: str | None = None,
    supabase_anon_key: str | None = None,
    supabase_access_token: str | None = None,
) -> None:
    """Install staged Object Detail editing and approve/discard behavior."""
    run_id_json = json.dumps(run_id)
    estimate_id_json = json.dumps(estimate_id)
    object_id_json = json.dumps(object_id)
    supabase_url_json = json.dumps(supabase_url.rstrip("/")) if supabase_url else "null"
    supabase_anon_key_json = json.dumps(supabase_anon_key) if supabase_anon_key else "null"
    supabase_access_token_json = json.dumps(supabase_access_token) if supabase_access_token else "null"
    components.html(
        """
        <script>
        (() => {
            const parentWindow = window.parent;
            const parentDoc = parentWindow.document;
            const RUN_ID = __RUN_ID__;
            const ESTIMATE_ID = __ESTIMATE_ID__;
            const OBJECT_ID = __OBJECT_ID__;
            const SUPABASE_URL = __SUPABASE_URL__;
            const SUPABASE_ANON_KEY = __SUPABASE_ANON_KEY__;
            const SUPABASE_ACCESS_TOKEN = __SUPABASE_ACCESS_TOKEN__;
            const HANDLER_KEY = "__costerlyObjectDetailInputGuardCleanup";
            const SUBMITTING_KEY = "__costerlyObjectDetailSubmittingSnapshot";

            if (parentWindow[HANDLER_KEY]) parentWindow[HANDLER_KEY]();
            parentWindow[SUBMITTING_KEY] = false;
            const scope = [ESTIMATE_ID, OBJECT_ID];
            const materialRows = () => [...parentDoc.querySelectorAll("[data-material-preview]")];
            const saveButton = () => parentDoc.querySelector(".object-detail-material-save");
            const setStatus = (message, saved = false) => {
                const node = parentDoc.querySelector(".object-detail-material-edit-status");
                if (!node) return;
                node.toggleAttribute("data-confirmation", saved);
                node.textContent = message;
            };
            const draft = new Map();
            let activeSave = null;
            const materialField = field => ["required_material", "purchase_quantity", "labor_hours", "subcontractor_total", "subcontractor_unit_price", "unit_price"].includes(field);
            const supplierMoney = value => `₪${Number(value).toLocaleString("en-US", {
                minimumFractionDigits: 0, maximumFractionDigits: 0
            }).replace(/,/g, "\u202f")}`;
            const editKey = ctx => JSON.stringify([ctx.field, ctx.lineId]);
            const materialValue = input => {
                if (["subcontractor_total", "subcontractor_unit_price", "unit_price"].includes(input.dataset.field)) return cleanMoney(editableValue(input)).replace('—', '');
                const value = String(editableValue(input) || "").trim().replace(",", ".");
                return input.dataset.field === 'labor_hours' && value === '—' ? '' : value;
            };
            const validAmount = raw => /^(?:\\d+(?:\\.\\d?)?|\\.\\d)$/.test(raw)
                && Number(raw) > 0 && Number(raw) < 1e10;
            const rowPreview = row => JSON.parse(row.dataset.materialPreview);
            const unitPriceFor = base => Number(draft.get(editKey({field:"unit_price",lineId:base.unit_price_line_id}))?.value ?? base.purchase_unit_cost);
            const quantityText = (value, input) => {
                if (["unit_price","subcontractor_unit_price","subcontractor_total"].includes(input?.dataset.field)) return supplierMoney(value);
                if (Number(value) === 0 && input?.dataset.sharedZero === "true" && parentDoc.activeElement !== input) return "shared";
                const decimals = Number(input?.parentElement?.dataset.quantityDecimals || 0);
                const scale = 10 ** decimals;
                return (Math.round(Number(value) * scale) / scale).toFixed(decimals);
            };
            const contextFor = input => ({input, field: input.dataset.field, lineId: input.dataset.lineId});
            const objectQuantityContext = input => ({input, field: "object_quantity", lineId: "__object__"});
            const invalidMaterial = () => objectQuantityInput()?.getAttribute("aria-invalid") === "true" ||
                materialRows().some(row => row.querySelector('[aria-invalid="true"]')) ||
                !!parentDoc.querySelector(':is([data-field="labor_hours"],[data-field="subcontractor_total"],[data-field="subcontractor_unit_price"])[aria-invalid="true"]');
            function lockSaveNavigation(locked) {
                const footer = parentDoc.querySelector('.object-detail-footer-actions');
                if (locked) footer?.setAttribute('aria-busy', 'true');
                else footer?.removeAttribute('aria-busy');
                for (const link of footer?.querySelectorAll('a') || []) {
                    if (locked && !link.hasAttribute('data-save-locked')) {
                        link.dataset.saveTabIndex = link.getAttribute('tabindex') ?? '';
                        link.setAttribute('data-save-locked', '');
                        link.setAttribute('aria-disabled', 'true');
                        link.setAttribute('tabindex', '-1');
                    } else if (!locked && link.hasAttribute('data-save-locked')) {
                        if (link.dataset.saveTabIndex) link.setAttribute('tabindex', link.dataset.saveTabIndex);
                        else link.removeAttribute('tabindex');
                        link.removeAttribute('aria-disabled');
                        link.removeAttribute('data-save-locked');
                        delete link.dataset.saveTabIndex;
                    }
                }
            }
            function blockSaveNavigation(event) {
                if (activeSave && !activeSave.preview && event.target?.closest?.('.object-detail-footer-actions a')) {
                    event.preventDefault();event.stopImmediatePropagation();
                }
            }
            const updateApprovalControl = () => {
                const button = parentDoc.querySelector('[data-object-detail-approve]');
                if (!button || parentWindow[SUBMITTING_KEY]) return;
                const approved = button.dataset.approved === 'true' && !draft.size && !snapshotEdits().length && !invalidMaterial();
                button.classList.toggle('object-detail-approved', approved);
                if (approved) button.setAttribute('aria-disabled', 'true');
                else if (!button.hasAttribute('data-save-locked')) button.removeAttribute('aria-disabled');
                button.textContent = approved ? 'APPROVED' : 'APPROVE';
                return approved;
            };
            let failedSheetRoute = null;
            const updateSaveControls = (message, failedPreview=false) => {
                for (const group of parentDoc.querySelectorAll('[data-work-route]')) {
                    if (group.dataset.routeInitialized !== group.dataset.routeSaved) {
                        for (const radio of group.querySelectorAll('input')) radio.checked = radio.value === group.dataset.routeSaved;
                        group.dataset.routeInitialized = group.dataset.routeSaved;
                    }
                    for (const radio of group.querySelectorAll('input')) radio.disabled = !!activeSave || radio.dataset.routeUnavailable === 'true';
                    for (const button of group.querySelectorAll('button')) button.disabled = !!activeSave;
                }

                lockSaveNavigation(Boolean(activeSave && !activeSave.preview));
                let changing = parentDoc.querySelector(".object-detail-material-changing");
                if (activeSave?.approveAfterSave || activeSave?.preview || activeSave?.frontMaterialPending || ['adding_work', 'adding_material', 'sheet-route'].includes(activeSave?.operation)) {
                    if (!changing) {
                        changing = parentDoc.createElement("div");
                        changing.className = "object-detail-material-changing";
                        changing.setAttribute("role", "status");
                        changing.setAttribute("aria-live", "polite");
                        const label = parentDoc.createElement("span");
                        label.className = "costerly-workflow-status";
                        label.textContent = "Changing material…";
                        changing.appendChild(label);
                        parentDoc.body.appendChild(changing);
                    }
                    const objectName=parentDoc.querySelector('.object-detail-title .object-detail-object-name')?.textContent?.trim()||'';
                    const displayName=objectName.replace(/\b[a-z]/g,c=>c.toUpperCase());
                    changing.querySelector('.costerly-workflow-status').textContent = activeSave?.approveAfterSave ? `Approving: ${displayName}` : activeSave?.operation === 'adding_material' ? 'Adding Material…' : activeSave?.operation === 'adding_work' ? 'Adding Work…' : activeSave?.operation === 'sheet-route' ? (activeSave.edits.some(edit => edit.value === 'subcontractor') ? 'Switching to Subcontractor…' : 'Switching to In-house…') : 'Changing material…';
                    const waitingLabel = changing.querySelector('.costerly-workflow-status');
                    if (!activeSave?.approveAfterSave && waitingLabel.textContent.endsWith('…')) {
                        waitingLabel.textContent = waitingLabel.textContent.slice(0, -1);
                        const dots = parentDoc.createElement('span'); dots.className = 'costerly-waiting-dots';
                        dots.textContent = '…'; waitingLabel.append(dots);
                    }
                } else changing?.remove();
                const approved = updateApprovalControl();
                const button = saveButton();
                if (!button) return;
                if (approved) button.removeAttribute("data-saved");
                const invalid = invalidMaterial();
                const saved = button.hasAttribute("data-saved") && !draft.size && !activeSave && !invalid;
                button.disabled = (!draft.size && !failedSheetRoute) || !!activeSave || invalid;
                button.classList.toggle("object-detail-material-save--saved", saved);
                button.toggleAttribute("data-saving", Boolean(activeSave));
                button.setAttribute("aria-busy", String(Boolean(activeSave)));
                button.toggleAttribute("data-save-error", Boolean(message && !failedPreview));
                button.title = message || "";
                button.textContent = activeSave ? "Saving…" : message && !failedPreview ? "Retry Save" : saved ? "Saved" : "Save Changes";
                setStatus(message || (saved ? "Changes saved" : ""), saved && !message);
            };
            __MOVE_CARET_TO_END__

            function stockPurchaseQuantity(base, ratio, replaceLocal, projectRequired) {
                const stock = base.stock_coverage * 1000;
                const kerf = base.stock_kerf_mm || 0;
                const cuts = new Map();
                let loose = projectRequired * 1000;
                for (const cut of base.stock_cuts || []) {
                    if (replaceLocal && cut.local) continue;
                    const scaled = cut.quantity * (cut.local ? ratio : 1);
                    const quantity = Math.ceil(scaled - 1e-10);
                    const length = cut.length_mm + kerf;
                    loose += (quantity - scaled) * cut.length_mm;
                    loose -= quantity * cut.length_mm;
                    cuts.set(length, (cuts.get(length) || 0) + quantity);
                }
                let bins = [];
                for (const [length, quantity] of [...cuts].sort(([a], [b]) => b - a)) {
                    let outstanding = quantity;
                    const updated = [];
                    // A run stores consecutive stock pieces with the same space remaining.
                    const add = (free, count) => { if (count > 0) updated.push({free, count}); };
                    for (const {free, count} of bins) {
                        const capacity = Math.floor((free + 1e-8) / length);
                        if (capacity < 1 || outstanding === 0) {
                            add(free, count);
                            continue;
                        }
                        const full = Math.min(count, Math.floor(outstanding / capacity));
                        add(free - capacity * length, full);
                        outstanding -= full * capacity;
                        const partial = full < count ? Math.min(outstanding, capacity) : 0;
                        if (partial) add(free - partial * length, 1);
                        outstanding -= partial;
                        add(free, count - full - Number(partial > 0));
                    }
                    const capacity = Math.floor((stock + 1e-8) / length);
                    if (outstanding && capacity < 1) return base.purchase_quantity_value;
                    if (outstanding) {
                        add(stock - capacity * length, Math.floor(outstanding / capacity));
                        if (outstanding % capacity) add(stock - (outstanding % capacity) * length, 1);
                    }
                    bins = updated;
                }
                const free = bins.reduce((sum, bin) => sum + bin.free * bin.count, 0);
                return bins.reduce((sum, bin) => sum + bin.count, 0)
                    + Math.max(0, Math.ceil((loose - free - 1e-8) / stock));
            }

            function previewMaterials() {
                const quantityInput = objectQuantityInput();
                const count = Number(quantityInput?.dataset.originalValue) || 1;
                const quantityEdit = quantityInput && draft.get(editKey(objectQuantityContext(quantityInput)));
                const nextCount = quantityEdit ? Number(quantityEdit.value) : count;
                const sheetRows = sheetEditor.previewRows(nextCount, count, quantityEdit);
                const projected = materialRows().map(row => {
                    if (sheetRows.has(row)) return sheetRows.get(row);
                    const base = rowPreview(row);
                    if (base.sheet_processing_service) return {row, base, cost: base.total == null ? null : Number(base.total)};
                    if (base.coating_recipe) {
                        return {row, base, cost: Number(base.total || 0) * (quantityEdit ? nextCount / count : 1)};
                    }
                    if (base.unit_price_display === "Variable") {
                        const sets = quantityEdit ? Math.ceil(nextCount) : base.purchase_quantity_value;
                        const setLabel = row.querySelector('[data-finished-quantity="sets"]');
                        const pieceLabel = row.querySelector('[data-finished-quantity="pieces"]');
                        if (setLabel) setLabel.textContent = String(sets);
                        if (pieceLabel && base.pieces_per_set != null) {
                            const pieces = sets * base.pieces_per_set;
                            pieceLabel.textContent = `${pieces}\u00a0${pieces === 1 ? "piece" : "pieces"}`;
                        }
                        return {row, base, cost: sets * (unitPriceFor(base) ?? 0)};
                    }
                    const required = rowField(row, "required_material");
                    const purchase = rowField(row, "purchase_quantity");
                    const req = required && draft.get(editKey(contextFor(required)));
                    const buy = purchase && draft.get(editKey(contextFor(purchase)));
                    const canUpdateRequired = required && parentDoc.activeElement !== required &&
                        required.getAttribute("aria-invalid") !== "true";
                    const canUpdatePurchase = purchase && parentDoc.activeElement !== purchase &&
                        purchase.getAttribute("aria-invalid") !== "true";
                    const priceChanged = draft.has(editKey({field:"unit_price",lineId:base.unit_price_line_id}));
                    if (!priceChanged && !req && !buy && (!quantityEdit || base.locked || !(base.required_material_value > 0))) {
                        if (canUpdateRequired && required.dataset.materialPreviewValue) {
                            setEditableValue(required, quantityText(base.required_material_value, required));
                            delete required.dataset.materialPreviewValue;
                        }
                        if (canUpdatePurchase && purchase.dataset.materialPreviewValue &&
                            base.purchase_quantity_value != null) {
                            setEditableValue(purchase, quantityText(base.purchase_quantity_value, purchase));
                            delete purchase.dataset.materialPreviewValue;
                        }
                        return {row, base, cost: Number(base.total) || 0};
                    }
                    const localRequired = req ? Number(req.value) : base.required_material_value * nextCount / count;
                    if (!req && canUpdateRequired && (quantityEdit || required.dataset.materialPreviewValue)) {
                        setEditableValue(required, quantityText(localRequired, required));
                        if (quantityEdit) required.dataset.materialPreviewValue = String(localRequired);
                        else delete required.dataset.materialPreviewValue;
                    }
                    const combinedRequired = (base.prior_required || 0) + localRequired;
                    let purchaseQuantity = buy ? Number(buy.value) : base.purchase_quantity_value;
                    if ((req || (quantityEdit && !base.purchase_is_manual)) && !buy && base.stock_coverage > 0) {
                        const consumption = combinedRequired / base.stock_coverage;
                        const totalStock = base.purchase_kind === "linear_stock" && base.stock_cuts?.length
                            ? stockPurchaseQuantity(base, nextCount / count, !!req, combinedRequired)
                            : ["sheet", "piece", "linear_stock"].includes(base.purchase_kind)
                                ? Math.ceil(consumption - 1e-10) : consumption;
                        purchaseQuantity = Math.max(0, totalStock - (base.prior_purchase_quantity || 0));
                    }
                    if (!buy && canUpdatePurchase && Number.isFinite(purchaseQuantity)) {
                        const text = quantityText(purchaseQuantity, purchase);
                        if (editableValue(purchase) !== text) setEditableValue(purchase, text);
                        purchase.dataset.materialPreviewValue = String(purchaseQuantity);
                    }
                    const pool = base.sheet_cost_pool;
                    const totalArea = localRequired + Number(pool?.other_required || 0);
                    const cost = pool && totalArea > 0
                        ? (purchaseQuantity + Number(pool.other_quantity || 0)) * unitPriceFor(base) * localRequired / totalArea
                        : purchaseQuantity != null && unitPriceFor(base) != null
                            ? purchaseQuantity * unitPriceFor(base) : Number(base.total) || 0;
                    return {row, base, cost};
                });
                let materialDelta = 0;
                let coatingDelta = 0;
                for (const {row, base, cost} of projected) {
                    if (base.locked || base.total == null) continue;
                    if (row.dataset.purchaseExcluded !== "true") setRowCost(row, cost);
                    materialDelta += cost - base.total;
                    if (base.is_coating) coatingDelta += cost - base.total;
                }
                let formulaDelta = 0;
                const activePrimary=projected.filter(p=>!p.base.locked&&!p.base.sheet_processing_service).reduce((sum,p)=>sum+p.cost,0);
                const activeCoatings=projected.filter(p=>!p.base.locked&&p.base.is_coating&&!p.base.coating_recipe).reduce((sum,p)=>sum+p.cost,0);
                for (const item of projected) {
                    const {row,base}=item;if(!base.locked)continue;
                    const excluded=row.dataset.purchaseExcluded==='true';
                    const changed=materialDelta!==0||coatingDelta!==0||quantityEdit||excluded!==!!base.purchase_excluded;
                    let next=Number(base.total||0);
                    if(excluded)next=0;
                    else if(changed){
                        next=base.policy_basis==='coating_area'
                            ? Number(base.required_material_value||0)*(quantityEdit?nextCount/count:1)*Number(base.policy_rate||0)
                            : (base.policy_basis==='coatings'?activeCoatings:activePrimary)*Number(base.policy_percent||0)/100;
                    }
                    item.cost=next;
                    if(!excluded)setRowCost(row,next);
                    formulaDelta+=next-Number(base.total||0);
                }
                const materialHeader = parentDoc.querySelector("[data-material-section-total]");
                if (materialHeader) {
                    const costs=projected.map(({row,base,cost})=>({row,cost:base.total==null&&row.dataset.purchaseExcluded!=='true'?null:cost}));
                    const known = costs.filter(item => item.cost != null);
                    const sum = known.reduce((total, item) => total + item.cost, 0);
                    for (const group of parentDoc.querySelectorAll('.object-detail-material-group')) {
                        const key = group.dataset.materialGroupKey;
                        const members = costs.filter(item => item.row.dataset.materialGroup === key);
                        const priced = members.filter(item => item.cost != null && Number.isFinite(item.cost));
                        group.hidden = !members.length && !group.querySelector('[data-front-panels]');
                        const cell = group.querySelector('[data-material-group-total]');
                        if (cell) {
                            const amount = priced.reduce((total, item) => total + item.cost, 0);
                            cell.textContent = priced.length ? formatMoney(amount) : '—';
                            cell.dataset.materialGroupCost = priced.length ? String(amount) : '';
                        }
                    }
                    materialHeader.textContent = known.length || !projected.length ? formatMoney(sum) : "—";
                    materialHeader.dataset.overheadMaterialCost = String(sum);
                    const label = materialHeader.parentElement.querySelector(".object-detail-cost-label");
                    if (label) label.textContent = known.length === projected.length ? "Total" : "Subtotal";
                }
                const final = parentDoc.querySelector(".object-detail-final");
                if (!final || !Number.isFinite(Number(final.dataset.baseCost))) return;
                const baseBatch = Number(final.dataset.baseBatchCost);
                const cost = (Number.isFinite(baseBatch) ? baseBatch : Number(final.dataset.baseCost) * count)
                    + materialDelta + formulaDelta;
                setBatchFinal(cost);
            }

            function stageMaterialEdit(ctx, reportInvalid = false) {
                const input = ctx.input;
                const raw = materialValue(input);
                const key = editKey(ctx);
                const prior = draft.get(key);
                if (['subcontractor_total','subcontractor_unit_price','unit_price'].includes(ctx.field)) {
                    const unitPrice = ctx.field === 'unit_price';
                    const valid = /^\\d+$/.test(raw) && Number(raw) <= 1_000_000_000;
                    if ((!raw && input.dataset.originalValue == null) || (valid && input.dataset.originalValue != null
                            && (Number(raw) === Number(input.dataset.originalValue) || (!prior && Number(raw) === Number(cleanMoney(supplierMoney(input.dataset.originalValue))))))) {
                        draft.delete(key);
                    } else if (valid) {
                        draft.set(key, {field:ctx.field, lineId:ctx.lineId, value:raw});
                    } else {
                        if (reportInvalid) {
                            input.setAttribute('aria-invalid', 'true');
                            updateSaveControls('Enter a nonnegative whole amount without VAT.');
                        }
                        return;
                    }
                    input.removeAttribute('aria-invalid');
                    if (reportInvalid) setEditableValue(input, raw ? supplierMoney(raw) : '—');
                    if (unitPrice) {
                        for (const other of parentDoc.querySelectorAll('[data-field="unit_price"]')) {
                            if (other.dataset.lineId !== ctx.lineId) continue;
                            if (other !== input) setEditableValue(other, supplierMoney(draft.get(key)?.value ?? other.dataset.originalValue));
                            const base = rowPreview(other.closest('[data-material-preview]'));
                            other.parentElement.toggleAttribute('data-unit-price-edited', !!base.unit_price_is_manual || draft.has(key));
                        }
                        previewMaterials();
                        previewMaterialOverhead();
                    } else previewLabor();
                    updateSaveControls();
                    return;
                }
                const previous = prior?.value ?? input.dataset.materialPreviewValue ?? input.dataset.originalValue;
                const unchanged = raw !== "" && (raw === input.dataset.editStartValue || Number(raw) === Number(previous));
                const baseline = input.dataset.originalValue;
                if (ctx.field === 'labor_hours' && baseline == null && raw === '') {
                    draft.delete(key); input.removeAttribute('aria-invalid');
                    if (input !== parentDoc.activeElement) setEditableValue(input, '—');
                    previewLabor(); updateSaveControls(); return;
                }
                const displayedBaseline = materialField(ctx.field) ? quantityText(baseline, input) : null;
                const restored = raw !== "" && baseline != null && (
                    Number(raw) === Number(baseline) ||
                    (displayedBaseline != null && Number(raw) === Number(displayedBaseline))
                );
                if ((prior && Number(raw) === Number(prior.value) && !restored) || (!prior && unchanged)) {
                    input.removeAttribute("aria-invalid");
                    if (reportInvalid && materialField(ctx.field)) setEditableValue(input, quantityText(previous ?? raw, input));
                    updateSaveControls();
                    return;
                }
                const objectQuantity = ctx.field === "object_quantity";
                const amount = Number(raw);
                const row = input.closest("[data-material-preview]");
                const purchase = ctx.field === "purchase_quantity";
                const wholeStock = purchase && row && ["sheet", "linear_stock", "piece"].includes(rowPreview(row).purchase_kind);
                const laborHours = ctx.field === "labor_hours";
                const valid = laborHours
                    ? /^(?:\\d+(?:\\.\\d?)?|\\.\\d)$/.test(raw) && amount >= 0 && amount <= 1_000_000
                    : (validAmount(raw) || (purchase && restored && amount === 0)) && (!wholeStock || Number.isInteger(amount)) && (!objectQuantity ||
                        (amount === Math.round(amount * 1000) / 1000 && amount <= 1_000_000));
                if (!valid) {
                    if (reportInvalid) {
                        input.setAttribute("aria-invalid", "true");
                        updateSaveControls(laborHours ? "Enter hours from 0 to 1,000,000 with one decimal place." : objectQuantity
                            ? "Enter a positive object quantity with up to three decimal places."
                            : wholeStock ? "Enter a whole number of purchase units."
                            : "Enter a positive quantity with up to four decimal places.");
                    }
                    return;
                }
                input.removeAttribute("aria-invalid");
                const required = rowField(row, "required_material");
                const overridesPreview = ctx.field === "purchase_quantity" && required && draft.has(editKey(contextFor(required)));
                const pending = activeSave?.edits.find(edit => editKey(edit) === key);
                delete input.dataset.materialPreviewValue;
                if (!pending && !overridesPreview && restored) draft.delete(key);
                else draft.set(key, {field: ctx.field, lineId: ctx.lineId, value: restored && !overridesPreview ? baseline : raw});
                if (ctx.field === "required_material" && draft.has(key)) {
                    const purchase = rowField(row, "purchase_quantity");
                    if (purchase) {
                        draft.delete(editKey(contextFor(purchase)));
                        purchase.removeAttribute("aria-invalid");
                    }
                }
                if (reportInvalid) setEditableValue(input, objectQuantity ? raw : quantityText(raw, input));
                previewMaterials();
                previewLabor();
                updateSaveControls();
            }

            function laborHoursText(hours) {
                return (Math.round((hours + Number.EPSILON) * 10) / 10).toFixed(1);
            }

            function previewLabor() {
                const labor = parentDoc.querySelector('[data-cost-band="labor"]');
                if (!labor) return;
                const quantity = objectQuantityInput();
                const count = Number(quantity?.dataset.originalValue || 1);
                const nextCount = Number(draft.get(editKey({field: "object_quantity", lineId: "__object__"}))?.value ?? count);
                const explicit = new Set(JSON.parse(labor.dataset.laborExplicitKeys || '[]'));
                const feeInputs = [...labor.querySelectorAll(':is([data-field="subcontractor_total"],[data-field="subcontractor_unit_price"])')];
                const fee = key => {
                    const input = feeInputs.find(node => node.dataset.lineId === key);
                    const value = Number(input && (draft.get(editKey(contextFor(input)))?.value ?? input.dataset.originalValue) || 0);
                    return input?.dataset.field === 'subcontractor_unit_price' ? value * Number(input.parentElement.dataset.coatingArea || 0) : value;
                };
                const external = fee('sheet-processing') + fee('part-coating');
                const externalUnknown = feeInputs.some(input => !input.hasAttribute('data-original-value')
                    && !draft.has(editKey(contextFor(input))));
                const feeForRow = row => fee(row.dataset.costBand === 'part-production' ? 'sheet-processing' : row.dataset.costBand);
                const round = value => Math.round(value * 100) / 100;
                const companyHourlyRate = Number(labor.dataset.laborHourlyRate || 50);
                const paid = (hours, rate=companyHourlyRate) => { const pay = round(hours * rate), taxes = round(pay * 0.25); return {hours, pay, taxes, total: pay + taxes}; };
                const add = rows => rows.reduce((sum, row) => {
                    for (const key of ['hours','pay','taxes','total']) sum[key] += row[key];
                    sum.qualified ||= row.qualified;
                    return sum;
                }, {hours:0,pay:0,taxes:0,total:0,qualified:false});
                const children = host => [...host.querySelectorAll('.object-detail-work-row')]
                    .filter(row => row.parentElement.closest('.object-detail-work-row') === (host === labor ? null : host));
                const update = (row, value) => {
                    const summary = row.querySelector(':scope > .object-detail-cost-summary');
                    const input = summary.querySelector('[data-field="labor_hours"]');
                    if (input && input !== parentDoc.activeElement && input.getAttribute('aria-invalid') !== 'true')
                        setEditableValue(input, laborHoursText(value.hours));
                    for (const [column, amount] of Object.entries(value)) {
                        if (column === 'qualified') continue;
                        const cell = summary.querySelector(`[data-labor-column="${column}"] .object-detail-cost-value`);
                        if (!cell) continue;
                        if (column === 'total') cell.textContent = formatMoney(amount + feeForRow(row));
                        else if (feeForRow(row) && !value.hours) cell.textContent = '—';
                        else cell.textContent = column === 'hours' ? laborHoursText(amount) : formatMoney(amount);
                    }
                };
                const clearUnknown = row => {
                    if (row.dataset.costUnknown !== 'true') return;
                    for (const cell of row.querySelectorAll(':scope > .object-detail-cost-summary .object-detail-cost-value')) cell.textContent = '—';
                };
                const valueFor = row => {
                    if (row.dataset.costBand === 'solid-wood' && row.hidden) return null;
                    let value;
                    if (row.dataset.costBand === 'sheet-processing' && row.hasAttribute('data-sheet-external-hours')) {
                        value = paid(Number(row.dataset.sheetExternalHours) * nextCount / count);
                        update(row, value);
                        return value;
                    }
                    if (row.dataset.laborAggregate === 'true') {
                        const known = children(row).map(valueFor).filter(Boolean);
                        if (!known.length) { clearUnknown(row); return null; }
                        value = add(known);
                        if (row.dataset.costBand === 'assembly-stage') {
                            const structural = children(row).find(n => n.dataset.costBand === 'assembly');
                            const hardware = children(row).find(n => n.dataset.costBand === 'hardware-fitting');
                            const a = structural && valueFor(structural), b = hardware && valueFor(hardware);
                            if (a && b) {
                                const combined = paid(a.hours + b.hours);
                                const balanced = {...b, ...Object.fromEntries(['pay','taxes','total'].map(key => [key, combined[key] - a[key]]))};
                                update(hardware, balanced);
                                value = add([a, balanced, ...children(row).filter(n => n !== structural && n !== hardware).map(valueFor).filter(Boolean)]);
                            }
                        }
                        if (!value.qualified && row.dataset.costUnknown === 'true') { clearUnknown(row); return null; }
                        if (['sheet-processing', 'cnc'].includes(row.dataset.costBand)) value = {...paid(value.hours),qualified:value.qualified};
                    } else {
                        const input = row.querySelector(':scope > .object-detail-cost-summary [data-field="labor_hours"]');
                        if (!input) {
                            if (row.dataset.costBand === 'part-coating' && feeInputs.some(node => node.dataset.lineId === 'part-coating'))
                                update(row, paid(0));
                            return null;
                        }
                        const pending = draft.get(editKey(contextFor(input)));
                        if (!pending && !input.hasAttribute('data-original-value')) {
                            if (input !== parentDoc.activeElement) setEditableValue(input, '—');
                            clearUnknown(row); return null;
                        }
                        let hours = pending ? Number(pending.value) : Number(input.dataset.originalValue) * nextCount / count;
                        if (row.dataset.costBand === 'part-coating' && !pending && !explicit.has('part-coating')
                            && row.dataset.coatingBatches) {
                            const batches = JSON.parse(row.dataset.coatingBatches);
                            if (batches.some(batch => batch.route === 'unknown')) { clearUnknown(row); return null; }
                            hours = batches.reduce((sum, batch) => {
                                if (batch.hours == null) return sum;
                                const area = batch.area_m2 * nextCount / count, perM2 = batch.minutes_per_m2 / 60;
                                if (!batch.batch_m2) return sum + area * perM2;
                                const full = Math.floor((area + 1e-10) / batch.batch_m2);
                                const residual = Math.max(0, area - full * batch.batch_m2);
                                return sum + full * batch.batch_m2 * perM2 + (residual > 1e-10
                                    ? batch.setup_hours + residual * (perM2 - batch.setup_hours / batch.batch_m2) : 0);
                            }, 0);
                        }
                        if (row.dataset.costBand === 'solid-wood' && !pending && !explicit.has('solid-wood') && row.dataset.solidBatches) {
                            const ratio = nextCount / count;
                            hours = JSON.parse(row.dataset.solidBatches).reduce((sum, batch) => {
                                const own = Number(batch.own_count) * ratio, other = Number(batch.other_count);
                                return sum + (Number(batch.variable_minutes) * ratio
                                    + Number(batch.setup_minutes) * own / (own + other)) / 60;
                            }, 0);
                        }
                        if (!Number.isFinite(hours)) return null;
                        value = {...paid(hours, Number(row.dataset.laborHourlyRate || companyHourlyRate)),qualified: !['part-coating','additional-assembly','hardware-fitting'].includes(row.dataset.costBand)
                            || hours > 0 || !!pending || explicit.has(row.dataset.costBand)};
                    }
                    update(row, value);
                    return value;
                };
                const total = add(children(labor).map(valueFor).filter(Boolean));
                const cell = labor.querySelector(':scope > .object-detail-cost-summary [data-labor-column="total"] .object-detail-cost-value');
                const hours = labor.querySelector(':scope > .object-detail-cost-summary .object-detail-labor-hours-value');
                const split = labor.querySelector('[data-work-cost-split]');
                if (split) {
                    split.hidden = !feeInputs.length;
                    split.querySelector('[data-own-work-cost]').textContent = formatMoney(total.qualified ? total.total : Number(labor.dataset.laborBaseTotal || 0));
                    split.querySelector('[data-external-work-cost]').textContent = externalUnknown ? '—' : supplierMoney(external);
                }
                if (!total.qualified) {
                    labor.dataset.laborTotalHours = labor.dataset.laborBaseHours || '';
                    if (cell) cell.textContent = labor.dataset.laborBaseTotal === '' && !external ? '—' : formatMoney(Number(labor.dataset.laborBaseTotal) + external);
                    if (hours) hours.textContent = labor.dataset.laborBaseHours === '' ? '—' : `${laborHoursText(Number(labor.dataset.laborBaseHours))} h`;
                    if (feeInputs.length && labor.dataset.laborBaseHours !== '') previewOverhead(Number(labor.dataset.laborBaseHours), Number(labor.dataset.laborBaseTotal), external);
                    return;
                }
                labor.dataset.laborTotalHours = String(total.hours);
                if (cell) cell.textContent = formatMoney(total.total + external);
                if (hours) hours.textContent = `${laborHoursText(total.hours)} h`;
                previewOverhead(total.hours, total.total, external);
            }

            function overheadHost(ready = true) {
                const host = parentDoc.querySelector('[data-overhead-summary]');
                return host?.dataset.overheadObjectId === String(OBJECT_ID) &&
                    host.dataset.overheadEstimateId === String(ESTIMATE_ID) &&
                    host.dataset.overheadRunId === String(RUN_ID) &&
                    (!ready || host.dataset.overheadReady === "true") ? host : null;
            }

            function previewOverhead(hours, laborCost, subcontract = 0) {
                const host = overheadHost();
                if (!host || !Number.isFinite(hours)) return;
                const capacity = Number(host.dataset.overheadCapacity);
                if (!(capacity > 0)) return;
                const hoursChanged = Number(host.dataset.overheadLaborHours) !== hours;
                host.dataset.overheadLaborHours = String(hours);
                host.dataset.overheadLaborCost = String(laborCost);
                host.dataset.overheadSubcontract = String(subcontract);
                const round = value => Math.round(value * 100) / 100;
                const rows = [...host.querySelectorAll('.object-detail-table-row[data-line-id]')];
                const setCost = (row, cost) => {
                    row.dataset.overheadCost = String(cost);
                    row.querySelector('.object-detail-row-cost').textContent = formatMoney(cost);
                };
                let monthly = 0;
                for (const row of rows.filter(row => row.dataset.overheadMonthly !== "" && Number.isFinite(Number(row.dataset.overheadMonthly)))) {
                    const amount = hoursChanged ? round(Number(row.dataset.overheadMonthly) * hours / capacity) : Number(row.dataset.overheadCost);
                    if (hoursChanged) {
                        setCost(row, amount);
                        row.children[2].textContent = `${laborHoursText(hours).replace(/[.]0$/, "")}h / ${capacity}h`;
                    }
                    monthly += amount;
                }
                const materials = parentDoc.querySelector('[data-material-section-total]');
                const materialCost = Number(materials?.dataset.overheadMaterialCost ?? host.dataset.overheadMaterialCost);
                const reserveBase = hours > 0 ? materialCost + laborCost + subcontract + monthly : 0;
                let cost = monthly;
                for (const row of rows.filter(row => row.dataset.overheadPercent !== "" && Number.isFinite(Number(row.dataset.overheadPercent)))) {
                    const amount = round(reserveBase * Number(row.dataset.overheadPercent) / 100);
                    setCost(row, amount);
                    cost += amount;
                }
                cost = round(cost);
                const vat = round(cost * Number(host.dataset.overheadVat) / 100);
                for (const [field, amount] of Object.entries({cost, subtotal: cost, vat, total: round(cost + vat)})) {
                    const cell = host.querySelector(`[data-metric="${field}"] .object-detail-section-value`);
                    if (cell) cell.textContent = formatMoney(amount);
                }
                const final = parentDoc.querySelector('.object-detail-final[data-full-cost="true"]');
                if (final) {
                    const quantity = objectQuantityInput();
                    const edit = quantity && draft.get(editKey(objectQuantityContext(quantity)));
                    const count = Number(edit?.value ?? quantity?.dataset.originalValue ?? 1);
                    setBatchFinal(round(materialCost + laborCost + subcontract + cost));
                }
                for (const group of host.querySelectorAll('.object-detail-group')) {
                    const cell = group.querySelector('.object-detail-group-summary .object-detail-group-total:last-child');
                    const sum = [...group.querySelectorAll('[data-overhead-cost]')]
                        .reduce((sum, row) => sum + Number(row.dataset.overheadCost), 0);
                    if (cell) cell.textContent = formatMoney(sum);
                    const allocation = group.querySelector('.object-detail-group-summary [data-overhead-group-column="allocation"]');
                    if (allocation) {
                        const lines = [...group.querySelectorAll('.object-detail-table-row[data-line-id]')];
                        const reserves = lines.length && lines.every(row => row.dataset.overheadPercent !== "");
                        const values = [...new Set(lines.map(row => row.children[2].textContent))];
                        allocation.textContent = reserves ? 'Formula' : values.length === 1 ? values[0] : '—';
                    }
                }
            }

            function previewMaterialOverhead() {
                const host = overheadHost(), labor = parentDoc.querySelector('[data-cost-band="labor"]');
                if (!host || !labor || labor.dataset.laborBaseHours === '') return;
                previewOverhead(Number(host.dataset.overheadLaborHours),
                    Number(host.dataset.overheadLaborCost ?? labor.dataset.laborBaseTotal),
                    Number(host.dataset.overheadSubcontract ?? 0));
            }

            function submitDraft(approveAfterSave = false, preview = false, operation = null, isolatedEdits = null) {
                if (activeSave || (!preview && !draft.size && !isolatedEdits) || (!isolatedEdits && invalidMaterial())) return;
                const submit = parentWindow.__costerlySubmitMaterialEdit;
                if (typeof submit !== "function") {
                    updateSaveControls("The material editor is connecting. Try again.");
                    return;
                }
                const edits = isolatedEdits || (preview ? [...[...parentDoc.querySelectorAll('[data-front-panels]')].map(input => ({
                    field: "front_material", lineId: input.dataset.lineId, value: input.value,
                })), ...sheetEditor.pending(), ...additions.pending()] : [...draft.values()]);
                const request = {id: crypto.randomUUID(), scope, edits, approveAfterSave, preview, isolated: !!isolatedEdits, operation: operation || edits.find(e=>e.operation)?.operation};
                request.started = parentWindow.performance.now();
                activeSave = request;
                request.timeout = parentWindow.setTimeout(() => {
                    if (activeSave !== request) return;
                    activeSave = null;
                    updateSaveControls("No response yet. Your changes are still here.", request.preview);
                }, 90000);
                updateSaveControls();
                submit({id: request.id, scope, edits: request.edits, preview, isolated: request.isolated});
            }

            function saveMaterialDraft(event) {
                if (event.target.closest?.('.object-detail-material-save') && failedSheetRoute && !activeSave) {
                    event.preventDefault();
                    submitDraft(false, false, 'sheet-route', failedSheetRoute);
                    return;
                }
                if (event.target?.closest?.('[data-field="labor_hours"]')) event.preventDefault();
                if (event.target?.closest?.(".object-detail-material-save")) {
                    event.preventDefault();event.stopImmediatePropagation();
                    if (activeSave) activeSave.approveAfterSave = false;
                    else submitDraft(false);
                }
            }

            function changeSheetProcessingRoute(event) {
                const input = event.target.closest?.('[data-sheet-processing-route]');
                if (!input) return;
                const group = input.closest('[data-work-route]');
                group.querySelector('[data-work-route-actions]').hidden = input.value === group.dataset.routeSaved;
            }

            function confirmWorkRoute(event) {
                const button = event.target.closest?.('[data-work-route-done],[data-work-route-cancel]');
                if (!button || activeSave) return;
                const group = button.closest('[data-work-route]');
                event.preventDefault();
                if (button.hasAttribute('data-work-route-cancel')) {
                    for (const radio of group.querySelectorAll('input')) radio.checked = radio.value === group.dataset.routeSaved;
                    group.querySelector('input:checked')?.focus({preventScroll:true});
                    group.querySelector('[data-work-route-actions]').hidden = true;
                    return;
                }
                const input = group.querySelector('input:checked');
                if (!input || input.value === group.dataset.routeSaved) return;
                const sheet = group.dataset.workRoute === 'sheet-processing';
                submitDraft(false, false, 'sheet-route', [{
                    field: sheet ? 'sheet_processing_route' : 'part_coating_route',
                    lineId: sheet ? '__sheet_processing_route__' : 'part-coating-route',
                    value: input.value,
                }]);
            }

            function changeFrontMaterial(event) {
                const input = event.target?.closest?.('[data-front-panels]');
                if (!input) return;
                const edit = {field: "front_material", lineId: input.dataset.lineId, value: input.value};
                if (input.value === input.dataset.originalValue) draft.delete(editKey(edit));
                else draft.set(editKey(edit), edit);
                if (activeSave) activeSave.frontMaterialPending = true;
                updateSaveControls();
                submitDraft(false, true);
            }

            function reconcileTableRows(body, rows, markup, key, update = () => {}, rowHost = () => body) {
                const old = new Map(rows.map(row => [key(row), row]));
                const template = parentDoc.createElement('template');
                template.innerHTML = markup;
                const retained = new Set();
                for (const fresh of [...template.content.children]) {
                    const node = old.get(key(fresh)) || fresh;
                    if (node !== fresh) update(node, fresh);
                    retained.add(node);
                    rowHost(fresh, node).appendChild(node);
                }
                for (const row of old.values()) if (!retained.has(row)) row.remove();
            }

            function reconcileFrontMaterialRows(result) {
                // A supplier package may remove every remaining material row.
                if (typeof result.material_rows_html !== "string") return;
                const body = parentDoc.querySelector('.object-detail-materials-band > .object-detail-cost-body');
                if (!body) return;
                const key = row => {
                    const data = rowPreview(row);
                    return data.purchase_quantity_line_id || data.item;
                };
                reconcileTableRows(body, materialRows(), result.material_rows_html, key, (node, fresh) => {
                    node.dataset.materialPreview = fresh.dataset.materialPreview;
                    node.dataset.purchaseExcluded = fresh.dataset.purchaseExcluded;
                    if (fresh.children[0]) node.children[0].innerHTML = fresh.children[0].innerHTML;
                    if (fresh.children[2]) node.children[2].innerHTML = fresh.children[2].innerHTML;
                }, (fresh, node) => {
                    const group = fresh.dataset.materialGroup || 'other';
                    node.dataset.materialGroup = group;
                    return body.querySelector(`[data-material-group-body="${CSS.escape(group)}"]`) || body;
                });
                for (const group of result.front_panels || []) {
                    const input = parentDoc.querySelector(`[data-front-panels][data-line-id="${CSS.escape('__front_panels__:' + group.id)}"]`);
                    if (!input) continue;
                    if (!result.preview) input.dataset.originalValue = group.choice;
                    const edit = draft.get(editKey(contextFor(input)));
                    input.value = edit?.value || group.choice;
                }
            }

            function reconcileReferenceLists(lists) {
                for (const receipt of lists || []) {
                    const table = parentDoc.querySelector(`[data-reference-list="${CSS.escape(receipt.key)}"]`);
                    if (!table) continue;
                    reconcileTableRows(table, [...table.querySelectorAll(':scope > [data-row-key]')],
                        receipt.rows_html, row => row.dataset.rowKey, (node, fresh) => {
                            if (node.textContent !== fresh.textContent) node.textContent = fresh.textContent;
                        });
                    const work = table.closest('.object-detail-work-row');
                    const expandable = table.children.length > 0;
                    if (work && (work.tagName === 'DETAILS') !== expandable) {
                        const active = parentDoc.activeElement;
                        const restoreFocus = work.contains(active);
                        const selection = parentWindow.getSelection();
                        const range = restoreFocus && selection?.rangeCount ? selection.getRangeAt(0).cloneRange() : null;
                        const next = parentDoc.createElement(expandable ? 'details' : 'div');
                        for (const attr of work.attributes) if (attr.name !== 'open') next.setAttribute(attr.name, attr.value);
                        const previousHeading = work.querySelector(':scope > .object-detail-cost-summary');
                        const heading = parentDoc.createElement(expandable ? 'summary' : 'div');
                        heading.className = previousHeading.className;
                        heading.classList.toggle('object-detail-leaf-summary', !expandable);
                        heading.append(...previousHeading.childNodes);
                        previousHeading.remove();
                        next.append(heading, ...work.childNodes);
                        work.replaceWith(next);
                        if (restoreFocus && active?.isConnected) {
                            active.focus({preventScroll:true});
                            if (range) {selection.removeAllRanges();selection.addRange(range);}
                        }
                    }
                }
            }

            function receiveMaterialSave(result) {
                if (JSON.stringify(result.scope) === JSON.stringify(scope) && (sheetEditor.receive(result)||additions.receive(result))) return;
                if (JSON.stringify(result.scope) !== JSON.stringify(scope) || result.id !== activeSave?.id) return;
                const submitted = activeSave.edits;
                const started = activeSave.started;
                const approveAfterSave = activeSave.approveAfterSave;
                parentWindow.clearTimeout(activeSave.timeout);
                activeSave = null;
                if (result.preview && submitted.some(edit => {
                    if (sheetEditor.stale(edit)) return true;
                    const input = parentDoc.querySelector(`[data-front-panels][data-line-id="${CSS.escape(edit.lineId)}"]`);
                    return input && input.value !== edit.value;
                })) {
                    submitDraft(approveAfterSave, true);
                    return;
                }
                if (result.error) {
                    if (submitted.some(edit => ['sheet_processing_route','part_coating_route'].includes(edit.field))) failedSheetRoute = submitted;
                    for (const group of parentDoc.querySelectorAll('[data-work-route]')) {
                        for (const radio of group.querySelectorAll('input')) radio.checked = radio.value === group.dataset.routeSaved;
                        group.querySelector('[data-work-route-actions]').hidden = true;
                    }
                    for (const row of materialRows()) {
                        for (const input of row.querySelectorAll("[data-field][data-line-id]")) {
                            const key = editKey(contextFor(input));
                            if (Number(draft.get(key)?.value) === Number(input.dataset.originalValue)) draft.delete(key);
                        }
                    }
                    updateSaveControls(result.error, result.preview);
                    return;
                }
                if (submitted.some(edit => ['sheet_processing_route','part_coating_route'].includes(edit.field))) failedSheetRoute = null;
                const sheetRoute = parentDoc.querySelector('[data-cost-band="sheet-processing"]');
                if (sheetRoute && result.sheet_processing_route) {
                    if (result.sheet_processing_route === 'subcontractor') sheetRoute.dataset.sheetExternalHours = String(result.labor_block_hours?.['sheet-processing'] ?? 0);
                    else delete sheetRoute.dataset.sheetExternalHours;
                }
                const focused = parentDoc.activeElement;
                const current = focused?.dataset?.lineId && materialField(focused.dataset.field)
                    ? {...contextFor(focused), value: materialValue(focused)} : null;
                for (const edit of result.preview ? [] : submitted) {
                    const key = editKey(edit);
                    if (draft.get(key)?.value === edit.value || Number(draft.get(key)?.value) === Number(edit.value)) draft.delete(key);
                }
                if (result.sheet_processing_html) {
                    const host = parentDoc.querySelector('[data-sheet-processing-content]');
                    const restoreRouteFocus = !focused || focused === parentDoc.body || host?.contains(focused);
                    if (host) host.outerHTML = result.sheet_processing_html;
                    if (restoreRouteFocus) parentDoc.querySelector(`[data-work-route="sheet-processing"] input[value="${CSS.escape(result.sheet_processing_route || '')}"]`)?.focus({preventScroll:true});
                }
                if (typeof result.panel_saw_html === 'string' && sheetRoute) {
                    const prior = parentDoc.querySelector('[data-cost-band="panel-saw"]');
                    if (!result.panel_saw_html) prior?.remove();
                    else if (!prior) sheetRoute.insertAdjacentHTML('afterend', result.panel_saw_html);
                }
                if (result.coating_route_html) {
                    const currentCoating = parentDoc.querySelector('[data-cost-band="part-coating"]');
                    const hadFee = !!currentCoating?.querySelector(':is([data-field="subcontractor_total"],[data-field="subcontractor_unit_price"])');
                    const hasFee = !!result.subcontracted_work?.['part-coating'];
                    const template = parentDoc.createElement('template');
                    template.innerHTML = result.coating_route_html;
                    const replacement = template.content.firstElementChild;
                    if (currentCoating && (hadFee !== hasFee || currentCoating.tagName !== replacement.tagName || submitted.some(edit => edit.field === 'part_coating_route'))) {
                        if (currentCoating.open) replacement.open = true;
                        const restoreRouteFocus = currentCoating.contains(parentDoc.activeElement);
                        currentCoating.replaceWith(replacement);
                        const saved = replacement.querySelector('[data-work-route]')?.dataset.routeSaved;
                        if (restoreRouteFocus && saved) replacement.querySelector(`input[value="${CSS.escape(saved)}"]`)?.focus({preventScroll:true});
                    } else if (currentCoating) {
                        const controls = currentCoating.querySelector('[data-coating-controls]');
                        const hasRoute = Boolean(controls?.querySelector('[data-work-route]'));
                        if (controls && hasRoute !== Boolean(result.coating_controls_html))
                            controls.innerHTML = result.coating_controls_html;
                    }
                }
                for (const input of parentDoc.querySelectorAll(':is([data-field="subcontractor_total"],[data-field="subcontractor_unit_price"])')) {
                    let amount = result.subcontracted_work?.[input.dataset.lineId]?.amount;
                    if (input.dataset.field === 'subcontractor_unit_price') {
                        const area = Number(result.part_coating?.area_m2 || input.parentElement.dataset.coatingArea || 0);
                        input.parentElement.dataset.coatingArea = String(area);
                        const quantity = input.closest('[data-cost-band="part-coating"]')?.querySelector('[data-unit="m²"] .object-detail-cell-input');
                        if (quantity) setEditableValue(quantity, quantityText(area, quantity));
                        if (amount != null && area > 0) amount /= area;
                    }
                    if (amount == null) delete input.dataset.originalValue;
                    else input.dataset.originalValue = String(amount);
                    const display = draft.get(editKey(contextFor(input)))?.value ?? amount;
                    if (input !== focused) setEditableValue(input, display == null ? '—' : supplierMoney(display));
                }
                reconcileFrontMaterialRows(result);
                reconcileReferenceLists(result.reference_lists);
                // A first explicit unknown-hours override can complete Overhead.
                // Reuse server rendering only for a previously pending host;
                // ready groups and all hour input nodes stay mounted.
                const pendingOverhead = overheadHost(false);
                if (pendingOverhead && pendingOverhead.dataset.overheadReady !== 'true' && result.overhead_html) {
                    const template = parentDoc.createElement('template'); template.innerHTML = result.overhead_html;
                    const next = template.content.firstElementChild;
                    if (next?.dataset.overheadObjectId === String(OBJECT_ID) && next.dataset.overheadEstimateId === String(ESTIMATE_ID)
                        && next.dataset.overheadRunId === String(RUN_ID)) {
                        const open = pendingOverhead.querySelector('.object-detail-overhead-band')?.open;
                        const restoreFocus = pendingOverhead.contains(parentDoc.activeElement);
                        next.querySelector('.object-detail-overhead-band').open = !!open;
                        pendingOverhead.replaceWith(next);
                        if (restoreFocus) next.querySelector('summary')?.focus();
                    }
                }
                const previousQuantity = Number(objectQuantityInput()?.dataset.originalValue || 1);
                const laborRoot = parentDoc.querySelector('[data-cost-band="labor"]');
                // Original hour values belong to the priced configuration, not commercial copies.
                const previousCostQuantity = Number(laborRoot?.dataset.laborCostQuantity || previousQuantity);
                const nextCostQuantity = Number(result.cost_quantity ?? result.quantity);
                const coatingRow = parentDoc.querySelector('[data-cost-band="part-coating"]');
                if (coatingRow && result.part_coating) {
                    const audit = result.part_coating;
                    coatingRow.hidden = !(audit.parts?.length || audit.batches?.length || audit.partial || audit.issues?.length
                        || Number(audit.hours) > 0 || Number(result.labor_hours_overrides?.['part-coating']) > 0);
                    coatingRow.dataset.coatingBatches = JSON.stringify(result.part_coating.batches || []);
                    coatingRow.dataset.costUnknown = String(result.part_coating.hours == null && result.labor_hours_overrides?.['part-coating'] == null);
                }
                const solidRow = parentDoc.querySelector('[data-cost-band="solid-wood"]');
                if (solidRow) {
                    solidRow.hidden = !(result.solid_wood?.parts?.length || result.solid_wood?.operations?.length
                        || result.labor_hours_overrides?.['solid-wood'] != null);
                    solidRow.dataset.solidBatches = JSON.stringify(result.solid_wood?.quantity_batches || []);
                }
                for (const input of parentDoc.querySelectorAll('[data-field="labor_hours"]')) {
                    const perItem = result.labor_hours_overrides?.[input.dataset.lineId];
                    const computed = result.labor_block_hours?.[input.dataset.lineId];
                    if (((input.dataset.lineId === 'part-coating' && result.part_coating) || input.dataset.lineId === 'solid-wood') && computed == null && perItem == null) {
                        delete input.dataset.originalValue;
                        setEditableValue(input, '—');
                        continue;
                    }
                    if (computed == null && perItem == null && !input.hasAttribute('data-original-value')) continue;
                    input.dataset.originalValue = String(computed != null ? computed : perItem != null
                        ? Number(perItem) * Number(result.cost_quantity ?? result.quantity)
                        : Number(input.dataset.originalValue) * nextCostQuantity / previousCostQuantity);
                }
                if (laborRoot) {
                    laborRoot.dataset.laborCostQuantity = String(nextCostQuantity);
                    laborRoot.dataset.laborExplicitKeys = JSON.stringify(Object.keys(result.labor_hours_overrides || {}));
                }
                if (laborRoot && result.labor) {
                    laborRoot.dataset.laborBaseHours = String(result.labor.hours);
                    laborRoot.dataset.laborBaseTotal = String(result.labor.total);
                    laborRoot.dataset.costUnknown = 'false';
                    laborRoot.dataset.costPartial = String(!!result.labor.partial);
                }
                const quantity = objectQuantityInput();
                if (quantity && result.quantity != null) {
                    quantity.dataset.originalValue = String(result.quantity);
                    if (quantity !== focused && !draft.has(editKey(objectQuantityContext(quantity)))) {
                        setEditableValue(quantity, String(result.quantity));
                    }
                }
                // Keep the input nodes in place, even when a save completes during another edit.
                const rows = new Map();
                for (const row of materialRows()) {
                    const base = rowPreview(row);
                    rows.set(base.purchase_quantity_line_id || base.item, row);
                }
                for (const base of result.rows) {
                    const row = rows.get(base.purchase_quantity_line_id || base.item);
                    if (!row) continue;
                    row.dataset.materialPreview = JSON.stringify(base);
                    const unitPrice = row.querySelector(".object-detail-unit-price");
                    if (unitPrice) unitPrice.textContent = base.unit_price_display ||
                        (base.purchase_unit_cost == null ? "—" : formatMoney(base.purchase_unit_cost));
                    const priceInput = rowField(row, "unit_price");
                    if (priceInput && base.unit_price_line_id) {
                        priceInput.dataset.lineId = base.unit_price_line_id;
                        priceInput.dataset.originalValue = String(base.purchase_unit_cost);
                        const pendingPrice = draft.get(editKey(contextFor(priceInput)));
                        if (priceInput !== focused) setEditableValue(priceInput, supplierMoney(pendingPrice?.value ?? base.purchase_unit_cost));
                        priceInput.parentElement.toggleAttribute('data-unit-price-edited', !!base.unit_price_is_manual || !!pendingPrice);
                    }
                    for (const field of ["required_material", "purchase_quantity"]) {
                        const input = rowField(row, field);
                        if (!input || base[field + "_value"] == null) continue;
                        delete input.dataset.materialPreviewValue;
                        input.dataset.originalValue = String(base[field + "_value"]);
                        if (field === "purchase_quantity") input.dataset.sharedZero = String(base.purchase_kind === "sheet" &&
                            !base.purchase_is_manual && !base.purchase_excluded && base.required_material_value > 0);
                        if (input === current?.input) continue;
                        const pending = draft.get(editKey(contextFor(input)));
                        setEditableValue(input, quantityText(pending?.value ?? input.dataset.originalValue, input));
                    }
                }
                const final = parentDoc.querySelector(".object-detail-final");
                if (final) {
                    final.dataset.baseCost = result.self_cost.excl_vat ?? "";
                    final.dataset.baseBatchCost = result.self_cost.batch_excl_vat ?? Number(result.self_cost.excl_vat) * Number(result.quantity || 1);
                    if (result.self_cost.vat_percent != null) final.dataset.vatPercent = String(result.self_cost.vat_percent);
                    final.dataset.fullCost = String(result.cost_policy === "object_costs_v3_1");
                    const subtotal = final.querySelector('[data-full-cost-subtotal]');
                    if (subtotal) subtotal.hidden = !result.self_cost.partial;
                }
                setBatchFinal(result.self_cost.batch_excl_vat ?? (result.self_cost.excl_vat == null
                    ? null : Number(result.self_cost.excl_vat) * Number(result.quantity || 1)));
                if (current && validAmount(current.value) && current.value !== current.input.dataset.editStartValue &&
                    !draft.has(editKey(current)) && !submitted.some(edit => editKey(edit) === editKey(current))) {
                    if (Number(current.value) === Number(current.input.dataset.originalValue)) draft.delete(editKey(current));
                    else draft.set(editKey(current), {field: current.field, lineId: current.lineId, value: current.value});
                }
                if (!result.preview) {
                    saveButton()?.setAttribute("data-saved", "");
                    const approve = parentDoc.querySelector('[data-object-detail-approve]');
                    if (approve && result.approved === false) approve.dataset.approved = 'false';
                }
                sheetEditor.afterReceipt(result);
                additions.afterReceipt(result);
                previewMaterials();
                previewLabor();
                updateSaveControls();
                const performance = parentWindow.performance;
                performance.clearMeasures("object-detail-save");
                performance.measure("object-detail-save",
                    {start: started, end: performance.now(), detail: result.timing});
                if (result.preview && approveAfterSave) submitDraft(true);
                else if (approveAfterSave && !draft.size && !invalidMaterial()) {
                    parentDoc.querySelector("[data-object-detail-approve]")?.click();
                }
                else if (!result.preview && [...draft.values()].some(edit => ["front_material", "sheet_material", "material_excluded"].includes(edit.field))) {
                    submitDraft(approveAfterSave, true);
                }
            }

            function inputContext(event) {
                const target = event.target;
                if (!target || !target.closest) return null;
                const input = target.closest(".object-detail-cell-input");
                if (!input) return null;
                const row = input.closest(".object-detail-table-row");
                const lineId = input.dataset.lineId || (row ? row.dataset.lineId || "" : "");
                const field = input.dataset.field || "";
                if (!lineId || !field) return null;
                return { input, lineId, field };
            }

            function objectQuantityInput(target) {
                if (target !== undefined && target !== null) {
                    if (!target.closest) return null;
                    const direct = target.closest(".object-detail-quantity-input[data-object-quantity-input]");
                    return direct || null;
                }
                return parentDoc.querySelector(".object-detail-quantity-input[data-object-quantity-input]");
            }

            function cleanMoney(value) {
                return String(value || "").replace(/₪/g, "").replace(/[,\u202f]/g, "").trim();
            }

            function cleanNumber(value) {
                return cleanMoney(value).replace(/[^0-9.]/g, "");
            }

            function readNumber(value) {
                const parsed = Number(cleanNumber(value));
                return Number.isFinite(parsed) ? parsed : 0;
            }

            function formatNumber(value) {
                const rounded = Math.round((Number(value) || 0) * 100) / 100;
                if (rounded === Math.trunc(rounded)) return String(Math.trunc(rounded));
                return String(rounded).replace(/0+$/, "").replace(/\\.$/, "");
            }

            function formatMoney(value) {
                const rounded = Math.round(Number(value) || 0);
                return `₪${rounded.toLocaleString("en-US").replace(/,/g, "\u202f")}`;
            }

            function editableValue(input) {
                if (!input) return "";
                return "value" in input ? input.value : input.textContent;
            }

            function setEditableValue(input, value) {
                if (!input) return;
                if ("value" in input) {
                    input.value = value;
                } else {
                    input.textContent = value;
                }
            }

            function sectionNode(section) {
                return parentDoc.querySelector(`.object-detail-section[data-section="${CSS.escape(String(section || ""))}"]`);
            }

            function sectionRows(section) {
                return Array.from(parentDoc.querySelectorAll(
                    `.object-detail-table-row[data-section="${CSS.escape(String(section || ""))}"]`
                ));
            }

            function rowField(row, field) {
                return row ? row.querySelector(`.object-detail-cell-input[data-field="${CSS.escape(field)}"]`) : null;
            }

            function fieldNumber(row, field) {
                return readNumber(editableValue(rowField(row, field)));
            }

            function rowCost(row) {
                const cost = row ? row.querySelector(".object-detail-row-cost") : null;
                return readNumber(cost ? cost.textContent : "");
            }

            function setRowCost(row, value) {
                const cost = row ? row.querySelector(".object-detail-row-cost") : null;
                const text = formatMoney(value);
                if (cost && cost.textContent !== text) cost.textContent = text;
            }

            function metricValue(section, metric) {
                const node = sectionNode(section);
                if (!node) return null;
                return node.querySelector(`.object-detail-section-metric[data-metric="${CSS.escape(metric)}"] .object-detail-section-value`);
            }

            function metricLabel(section, metric) {
                const node = sectionNode(section);
                if (!node) return "";
                const label = node.querySelector(`.object-detail-section-metric[data-metric="${CSS.escape(metric)}"] .object-detail-section-label`);
                return label ? label.textContent || "" : "";
            }

            function percentFromLabel(text, fallback) {
                const match = String(text || "").match(/([0-9]+(?:\\.[0-9]+)?)%/);
                return match ? Number(match[1]) : fallback;
            }

            function setMetric(section, metric, value, formatter) {
                const node = metricValue(section, metric);
                if (node) node.textContent = formatter(value);
            }

            function setFinal(field, value) {
                const node = parentDoc.querySelector(`.object-detail-final-value[data-final="${CSS.escape(field)}"]`);
                if (node) node.textContent = formatMoney(value);
            }

            function setBatchFinal(net) {
                const host = parentDoc.querySelector(".object-detail-final");
                if (net == null || !Number.isFinite(Number(net))) {
                    for (const field of ["excl_vat", "vat", "total"]) {
                        const node = host?.querySelector(`[data-final="${field}"]`);
                        if (node) node.textContent = "—";
                    }
                    return;
                }
                const amount = Math.round(Number(net) * 100) / 100;
                const tax = Math.round(amount * Number(host?.dataset.vatPercent || 0)) / 100;
                setFinal("excl_vat", amount);setFinal("vat", tax);setFinal("total", amount + tax);
            }

            function updateRowCost(row) {
                if (!row) return;
                const section = String(row.dataset.section || "");
                if (section === "material") {
                    setRowCost(row, fieldNumber(row, "unit_cost") * fieldNumber(row, "quantity"));
                } else if (section === "labor") {
                    setRowCost(row, fieldNumber(row, "hours") * fieldNumber(row, "rate"));
                } else if (section === "overhead") {
                    const monthly = fieldNumber(row, "monthly_cost");
                    const initialMonthly = readNumber(row.dataset.initialMonthlyCost || monthly);
                    const initialCost = readNumber(row.dataset.initialCost || rowCost(row));
                    const ratio = initialMonthly ? initialCost / initialMonthly : 0;
                    setRowCost(row, monthly * ratio);
                }
            }

            function seedRowBaselines() {
                for (const row of sectionRows("overhead")) {
                    if (!row.dataset.initialCost) row.dataset.initialCost = String(rowCost(row));
                    if (!row.dataset.initialMonthlyCost) {
                        row.dataset.initialMonthlyCost = String(fieldNumber(row, "monthly_cost"));
                    }
                }
            }

            function sumRows(section, selector) {
                return sectionRows(section).reduce((total, row) => total + selector(row), 0);
            }

            function updateSummaries() {
                const materialRows = sectionRows("material");
                const primaryMaterialCost = materialRows.reduce((total, row) => {
                    return row.dataset.policyPercent ? total : total + rowCost(row);
                }, 0);
                for (const row of materialRows) {
                    if (!row.dataset.policyPercent) continue;
                    setRowCost(row, primaryMaterialCost * readNumber(row.dataset.policyPercent) / 100);
                }
                const materialCost = sumRows("material", rowCost);
                const materialVatPct = percentFromLabel(metricLabel("material", "vat_18"), 18);
                setMetric("material", "cost", materialCost, formatMoney);
                setMetric("material", "vat_18", materialCost * materialVatPct / 100, formatMoney);
                setMetric("material", "total", materialCost * (1 + materialVatPct / 100), formatMoney);

                const laborHours = sumRows("labor", (row) => fieldNumber(row, "hours"));
                const laborCost = sumRows("labor", rowCost);
                const employerPct = percentFromLabel(metricLabel("labor", "employer_25"), 25);
                const employerLoad = laborCost * employerPct / 100;
                setMetric("labor", "total_hours", `${formatNumber(laborHours)} h`, (value) => value);
                setMetric("labor", "cost", laborCost, formatMoney);
                setMetric("labor", "employer_25", employerLoad, formatMoney);
                setMetric("labor", "total", laborCost + employerLoad, formatMoney);

                const overheadCost = sumRows("overhead", rowCost);
                const overheadVatPct = percentFromLabel(metricLabel("overhead", "vat"), 18);
                setMetric("overhead", "cost", overheadCost, formatMoney);
                setMetric("overhead", "vat", overheadCost * overheadVatPct / 100, formatMoney);
                setMetric("overhead", "total", overheadCost * (1 + overheadVatPct / 100), formatMoney);

                const exclVat = materialCost + laborCost + employerLoad + overheadCost;
                setBatchFinal(exclVat);
            }

            function updateCalculations(row) {
                updateRowCost(row);
                updateSummaries();
            }

            function normalizeInputValue(input) {
                if (input.classList.contains("object-detail-cell-input--text")) {
                    return String(editableValue(input) || "").trim();
                }
                return cleanNumber(editableValue(input));
            }

            function seedInputBaselines() {
                for (const input of parentDoc.querySelectorAll(".object-detail-cell-input[data-field]")) {
                    if (input.dataset.originalValue === undefined) {
                        const value = normalizeInputValue(input);
                        if (['labor_hours','subcontractor_total'].includes(input.dataset.field) && value === '') continue;
                        input.dataset.originalValue = value;
                    }
                }
                const quantity = objectQuantityInput();
                if (quantity) quantity.dataset.originalValue = cleanNumber(quantity.textContent) || "1";
            }

            function handleFocus(event) {
                const addition = event.target.closest?.('[data-addition-quantity]');
                if (addition) { moveCaretToEnd(addition); return; }
                const quantity = objectQuantityInput(event.target);
                if (quantity) {
                    quantity.dataset.editStartValue = cleanNumber(quantity.textContent) || quantity.dataset.originalValue || "1";
                    moveCaretToEnd(quantity);
                    return;
                }
                const ctx = inputContext(event);
                if (!ctx) return;
                ctx.input.dataset.editStartSaved = String(Boolean(saveButton()?.hasAttribute('data-saved')));
                if (materialField(ctx.field)) {
                    const pending = draft.get(editKey(ctx));
                    const exact = pending?.value ?? ctx.input.dataset.materialPreviewValue ?? ctx.input.dataset.originalValue;
                    if (exact != null && ctx.input.getAttribute("aria-invalid") !== "true") {
                        const editable = ["unit_price","subcontractor_unit_price","subcontractor_total"].includes(ctx.field) ? cleanMoney(supplierMoney(exact)) : quantityText(exact, ctx.input);
                        if (editable !== editableValue(ctx.input)) setEditableValue(ctx.input, editable);
                    }
                    if (['labor_hours','subcontractor_total'].includes(ctx.field) && exact == null && editableValue(ctx.input) === '—') setEditableValue(ctx.input, '');
                    ctx.input.dataset.editStartValue = materialValue(ctx.input);
                    if (ctx.input.dataset.editStartValue && Number(ctx.input.dataset.editStartValue) === 0) {
                        ctx.input.dataset.focusZero = ctx.input.dataset.editStartValue;
                        setEditableValue(ctx.input, '');
                    }
                    moveCaretToEnd(ctx.input);
                    return;
                }
                ctx.input.dataset.editStartValue = normalizeInputValue(ctx.input);
                if (!ctx.input.classList.contains("object-detail-cell-input--text")) {
                    const value = ctx.input.dataset.editStartValue;
                    if (value && Number(value) === 0) ctx.input.dataset.focusZero = value;
                    setEditableValue(ctx.input, value && Number(value) === 0 ? '' : value);
                    moveCaretToEnd(ctx.input);
                }
            }

            __DISCLOSURE_JS__
            const protectOpenDisclosure = createOpenDisclosureGuard(
                ".object-detail-cost-summary, .object-detail-disclosure-summary, .object-detail-group-summary",
                ".object-detail-cost-title, .object-detail-disclosure-title, .object-detail-group-title"
            );

            function handleNumericPointerDown(event) {
                if (event.button !== 0) return;
                const target = event.target;
                const input = objectQuantityInput(target) || inputContext(event)?.input ||
                    target.closest?.(".object-detail-material-input")?.querySelector("[contenteditable]");
                if (!input || input.classList.contains("object-detail-cell-input--text")) return;
                event.preventDefault();
                input.focus();
                moveCaretToEnd(input);
            }

            function handleKeydown(event) {
                const quantity = objectQuantityInput(event.target);
                if (quantity) {
                    if (event.key === "Escape") {
                        event.preventDefault(); event.stopImmediatePropagation();
                        quantity.textContent = quantity.dataset.editStartValue || quantity.dataset.originalValue || "1";
                        quantity.blur(); return;
                    }
                    if (event.key === "Enter") {
                        event.preventDefault();
                        quantity.blur();
                        return;
                    }
                    const allowed = new Set([
                        "Backspace", "Delete", "ArrowLeft", "ArrowRight", "Home", "End", "Tab", "Escape", ".",
                    ]);
                    if (event.metaKey || event.ctrlKey || event.altKey || allowed.has(event.key)) return;
                    if (!/^[0-9]$/.test(event.key)) event.preventDefault();
                    return;
                }
                const ctx = inputContext(event);
                if (!ctx || ctx.input.classList.contains("object-detail-cell-input--text")) return;
                if (event.key === "Escape") {
                    event.preventDefault(); event.stopImmediatePropagation();
                    setEditableValue(ctx.input, ctx.input.dataset.editStartValue || ctx.input.dataset.originalValue || '');
                    delete ctx.input.dataset.focusZero;
                    ctx.input.blur(); return;
                }
                if ((event.key === "Backspace" || event.key === "Delete") && ctx.input.dataset.focusZero != null) {
                    delete ctx.input.dataset.focusZero;
                    if (materialField(ctx.field)) stageMaterialEdit(ctx);
                }
                if (event.key === "Enter") {
                    event.preventDefault();
                    ctx.input.blur();
                    return;
                }
                const allowedKeys = new Set([
                    "Backspace", "Delete", "ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown",
                    "Home", "End", "Tab", "Escape", ".", ",",
                ]);
                if (ctx.input.classList.contains('object-detail-cell-input--money')) {
                    allowedKeys.delete('.'); allowedKeys.delete(',');
                }
                if (event.metaKey || event.ctrlKey || event.altKey || allowedKeys.has(event.key)) return;
                if (!/^[0-9]$/.test(event.key)) event.preventDefault();
            }

            function handleBeforeInput(event) {
                const quantity = objectQuantityInput(event.target);
                if (quantity) {
                    if (event.data && /[^0-9.]/.test(event.data)) event.preventDefault();
                    return;
                }
                const ctx = inputContext(event);
                if (!ctx || ctx.input.classList.contains("object-detail-cell-input--text")) return;
                if (event.data && (ctx.input.classList.contains('object-detail-cell-input--money') ? /[^0-9]/ : /[^0-9.,]/).test(event.data)) event.preventDefault();
            }

            function handleInput(event) {
                const quantity = objectQuantityInput(event.target);
                if (quantity) {
                    stageMaterialEdit(objectQuantityContext(quantity));
                    return;
                }
                const ctx = inputContext(event);
                if (!ctx) return;
                if (ctx.input.classList.contains("object-detail-cell-input--text")) { updateApprovalControl(); return; }
                delete ctx.input.dataset.focusZero;
                if (materialField(ctx.field)) stageMaterialEdit(ctx);
                else updateRowCost(ctx.input.closest(".object-detail-table-row"));
                updateApprovalControl();
            }

            function handlePaste(event) {
                const ctx = inputContext(event);
                if (!ctx) return;
                if (ctx.input.classList.contains("object-detail-cell-input--text")) return;
                event.preventDefault();
                const text = event.clipboardData ? event.clipboardData.getData("text") : "";
                parentDoc.execCommand("insertText", false, cleanNumber(text.replace(",", ".")));
            }

            function handleBlur(event) {
                const quantity = objectQuantityInput(event.target);
                if (quantity) {
                    if (!cleanNumber(quantity.textContent)) quantity.textContent = quantity.dataset.editStartValue || quantity.dataset.originalValue || "1";
                    stageMaterialEdit(objectQuantityContext(quantity), true);
                    return;
                }
                const ctx = inputContext(event);
                if (!ctx) return;
                if (!ctx.input.classList.contains("object-detail-cell-input--text") &&
                    !cleanNumber(editableValue(ctx.input))) {
                    setEditableValue(ctx.input, ctx.input.dataset.editStartValue || ctx.input.dataset.originalValue || '');
                }
                if (ctx.input.dataset.focusZero != null) {
                    if (!editableValue(ctx.input)) setEditableValue(ctx.input, ctx.input.dataset.focusZero);
                    delete ctx.input.dataset.focusZero;
                }
                if (materialField(ctx.field)) {
                    stageMaterialEdit(ctx, true);
                    if (ctx.input.dataset.editStartSaved === 'true' && !draft.size && !invalidMaterial()) {
                        saveButton()?.setAttribute('data-saved', ''); updateSaveControls();
                    }
                    return;
                }
                const nextValue = normalizeInputValue(ctx.input);
                if (!ctx.input.classList.contains("object-detail-cell-input--text")) {
                    if (ctx.input.classList.contains("object-detail-cell-input--percent")) {
                        setEditableValue(ctx.input, `${formatNumber(readNumber(nextValue))}%`);
                    } else if (ctx.field === "quantity" || ctx.field === "hours" || ctx.field === "required_material" || ctx.field === "purchase_quantity") {
                        setEditableValue(ctx.input, formatNumber(readNumber(nextValue)));
                    } else {
                        setEditableValue(ctx.input, formatMoney(nextValue));
                    }
                }
                updateCalculations(ctx.input.closest(".object-detail-table-row"));
                updateApprovalControl();
            }

            function findApproveButton(target) {
                const button = target && target.closest ? target.closest("[data-object-detail-approve]") : null;
                if (!button) return null;
                return button;
            }

            function snapshotEdits() {
                const edits = Array.from(parentDoc.querySelectorAll(".object-detail-table-row")).flatMap((row) => {
                    return Array.from(row.querySelectorAll(".object-detail-cell-input[data-field]")).map((input) => ({
                        line_id: input.dataset.lineId || row.dataset.lineId || "",
                        field: input.dataset.field || "",
                        value: normalizeInputValue(input),
                        originalValue: input.dataset.originalValue ?? normalizeInputValue(input),
                    })).filter((edit) => edit.line_id && edit.field && edit.value !== edit.originalValue &&
                        !materialField(edit.field));
                });
                return edits;
            }

            __CONFIRMATION_DIALOG__
            let discardModal;

            function confirmDiscard(event) {
                if (event.button > 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
                const back = event.target && event.target.closest
                    ? event.target.closest('[data-streamlit-bridge-key="object_detail_back_bridge"]')
                    : null;
                if (back && activeSave) {
                    event.preventDefault();
                    event.stopImmediatePropagation();
                    return;
                }
                if (!back || (!draft.size && !invalidMaterial() && !snapshotEdits().length)) return;
                if (back.dataset.discardConfirmed === "true") {
                    delete back.dataset.discardConfirmed;
                    return;
                }
                event.preventDefault();
                event.stopPropagation();
                event.stopImmediatePropagation();
                discardModal = showConfirmationDialog(parentDoc, {
                    title: "Unsaved changes",
                    description: "Are you sure you want to leave without saving?",
                    cancelLabel: "Stay", confirmLabel: "Leave Without Saving", opener: back,
                    onConfirm: () => {
                        back.dataset.discardConfirmed = "true";
                        back.click();
                    },
                });
            }

            function markCurrentValuesSaved() {
                for (const input of parentDoc.querySelectorAll(".object-detail-cell-input[data-field]")) {
                    const value = normalizeInputValue(input);
                    if (input.dataset.field === 'labor_hours' && value === '') continue;
                    input.dataset.originalValue = value;
                }
                const quantity = objectQuantityInput();
                if (quantity) quantity.dataset.originalValue = cleanNumber(quantity.textContent) || "1";
            }

            async function prepareApproveSnapshot(event) {
                if (event.button > 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
                const button = findApproveButton(event.target);
                if (button && (parentWindow[SUBMITTING_KEY] || button.classList.contains('object-detail-approved'))) {
                    event.preventDefault();event.stopImmediatePropagation();return;
                }
                if (button && (activeSave || draft.size || invalidMaterial())) {
                    event.preventDefault();
                    event.stopImmediatePropagation();
                    if (invalidMaterial()) updateSaveControls("Correct the highlighted quantity before approving.");
                    else if (activeSave?.preview) {activeSave.approveAfterSave = true;updateSaveControls();}
                    else submitDraft(true);
                    return;
                }
                if (!button || parentWindow[SUBMITTING_KEY]) return;
                const edits = snapshotEdits();
                button.textContent = "APPROVING";
                if (!edits.length) return;
                event.preventDefault();
                event.stopPropagation();
                event.stopImmediatePropagation();
                parentWindow[SUBMITTING_KEY] = true;
                button.setAttribute("aria-disabled", "true");
                button.textContent = "APPROVING";
                window.top.postMessage({
                    type: "costerly:transition-click",
                    transition: "object_detail_approve_to_objects",
                    transitionId: crypto.randomUUID(),
                    sourceScreen: "object_detail",
                    targetScreen: "objects",
                }, "*");
                try {
                    if (!SUPABASE_URL || !SUPABASE_ANON_KEY || !SUPABASE_ACCESS_TOKEN) {
                        throw new Error("Authenticated draft persistence is unavailable");
                    }
                    const response = await fetch(`${SUPABASE_URL}/rest/v1/rpc/save_rfq_object_detail_draft`, {
                        method: "POST",
                        headers: {
                            apikey: SUPABASE_ANON_KEY,
                            Authorization: `Bearer ${SUPABASE_ACCESS_TOKEN}`,
                            "Content-Type": "application/json",
                        },
                        body: JSON.stringify({
                            p_estimate_id: ESTIMATE_ID,
                            p_run_id: RUN_ID,
                            p_object_id: OBJECT_ID,
                            p_edits: edits,
                        }),
                    });
                    if (!response.ok) throw new Error(`Draft save failed (${response.status})`);
                    markCurrentValuesSaved();
                    parentWindow[SUBMITTING_KEY] = false;
                    button.removeAttribute("aria-disabled");
                    button.textContent = "APPROVE";
                    button.setAttribute("data-streamlit-bridge-key", "object_detail_approve_bridge");
                    button.click();
                } catch (error) {
                    parentWindow[SUBMITTING_KEY] = false;
                    button.removeAttribute("aria-disabled");
                    button.textContent = "APPROVE";
                    if (parentWindow.console && parentWindow.console.error) {
                        parentWindow.console.error("Could not save Object Detail draft", error);
                    }
                }
            }

            __ADDITIONS_EDITOR__
            __SHEET_EDITOR__

            parentDoc.addEventListener("focusin", handleFocus, true);
            parentDoc.addEventListener("pointerdown", handleNumericPointerDown, true);
            parentDoc.addEventListener("keydown", handleKeydown, true);
            parentDoc.addEventListener("beforeinput", handleBeforeInput, true);
            parentDoc.addEventListener("paste", handlePaste, true);
            parentDoc.addEventListener("input", handleInput, true);
            parentDoc.addEventListener("change", changeFrontMaterial, true);
            parentDoc.addEventListener("change", changeSheetProcessingRoute, true);
            parentDoc.addEventListener("click", protectOpenDisclosure, true);
            parentDoc.addEventListener("click", confirmWorkRoute, true);
            parentDoc.addEventListener("click", saveMaterialDraft, true);
            parentDoc.addEventListener("click", blockSaveNavigation, true);
            parentDoc.addEventListener("click", prepareApproveSnapshot, true);
            parentWindow.__costerlyReceiveMaterialEdit = receiveMaterialSave;
            parentDoc.addEventListener("focusout", handleBlur, true);
            parentDoc.addEventListener("click", confirmDiscard, true);
            parentWindow.__costerlyObjectDetailDraft = {
                snapshotEdits,
                pendingEdits: () => [...draft.values()],
                context: {runId: RUN_ID, estimateId: ESTIMATE_ID, objectId: OBJECT_ID},
            };

            // One bounded wait for this card's asynchronous Overhead block.
            // Reconcile edits made while company inputs were loading, then stop.
            const overheadReady = new parentWindow.MutationObserver(() => {
                const host = overheadHost(false);
                if (!host || host.dataset.overheadStatus === "loading") return;
                overheadReady.disconnect();
                if (overheadHost() && draft.size) { previewMaterials(); previewLabor(); }
            });

            parentWindow[HANDLER_KEY] = () => {
                sheetEditor.cleanup();additions.cleanup();
                overheadReady.disconnect();
                parentDoc.removeEventListener("focusin", handleFocus, true);
                parentDoc.removeEventListener("pointerdown", handleNumericPointerDown, true);
                parentDoc.removeEventListener("keydown", handleKeydown, true);
                parentDoc.removeEventListener("beforeinput", handleBeforeInput, true);
                parentDoc.removeEventListener("paste", handlePaste, true);
                parentDoc.removeEventListener("input", handleInput, true);
                parentDoc.removeEventListener("change", changeFrontMaterial, true);
                parentDoc.removeEventListener("change", changeSheetProcessingRoute, true);
                parentDoc.removeEventListener("click", protectOpenDisclosure, true);
                parentDoc.removeEventListener("click", confirmWorkRoute, true);
                parentDoc.removeEventListener("click", saveMaterialDraft, true);
                parentDoc.removeEventListener("click", blockSaveNavigation, true);
                parentDoc.removeEventListener("click", prepareApproveSnapshot, true);
                lockSaveNavigation(false);
                if (activeSave) parentWindow.clearTimeout(activeSave.timeout);
                if (parentWindow.__costerlyReceiveMaterialEdit === receiveMaterialSave) delete parentWindow.__costerlyReceiveMaterialEdit;
                parentDoc.removeEventListener("focusout", handleBlur, true);
                parentDoc.removeEventListener("click", confirmDiscard, true);
                discardModal?.remove();
                parentDoc.querySelector(".object-detail-material-changing")?.remove();
                delete parentWindow.__costerlyObjectDetailDraft;
                parentWindow[HANDLER_KEY] = null;
            };
            seedInputBaselines();
            seedRowBaselines();
            updateSaveControls();
            if (overheadHost() && draft.size) { previewMaterials(); previewLabor(); }
            else if (!overheadHost(false) || overheadHost(false).dataset.overheadStatus === "loading") {
                overheadReady.observe(parentDoc.body, {childList: true, subtree: true});
            }
        })();
        </script>
        """
        .replace("__RUN_ID__", run_id_json)
        .replace("__ESTIMATE_ID__", estimate_id_json)
        .replace("__OBJECT_ID__", object_id_json)
        .replace("__SUPABASE_URL__", supabase_url_json)
        .replace("__SUPABASE_ANON_KEY__", supabase_anon_key_json)
        .replace("__SUPABASE_ACCESS_TOKEN__", supabase_access_token_json)
        .replace("__SHEET_EDITOR__", Path(__file__).with_name("object_detail_sheet_editor.js").read_text())
        .replace("__ADDITIONS_EDITOR__", Path(__file__).with_name("object_detail_additions.js").read_text())
        .replace("__CONFIRMATION_DIALOG__", _CONFIRMATION_DIALOG_JS)
        .replace("__DISCLOSURE_JS__", _DISCLOSURE_JS)
        .replace("__MOVE_CARET_TO_END__", _MOVE_CARET_TO_END),
        height=0,
    )


def install_upload_interaction_guards(shell_html: str) -> None:
    """Install upload dragover and a non-blocking pending-upload shell.

    The browser may observe a native drop before Streamlit has accepted the
    file into its callback.  Keep that first visual acknowledgement local;
    only the real Processing marker is allowed to start the outer transition.
    """
    shell_html_json = json.dumps(shell_html)

    components.html(
        """
        <script>
        (() => {
            const parentWindow = window.parent;
            const parentDoc = parentWindow.document;
            const markerId = "COSTERLY_UPLOAD_INTERACTION_GUARDS_V1_1_23";
            const oldMarker = parentDoc.getElementById(markerId);

            if (oldMarker) {
                oldMarker.remove();
            }

            // V6.59's controller was a closure with no shutdown path. It can
            // retain its old 1.15%-per-second limiter after a deploy, so no
            // server-side progress repair reaches the visible bar. A one-time
            // idle refresh is the only safe way to remove that already-running
            // closure. It never runs while an upload or Processing is active.
            const legacyMarker = parentDoc.getElementById(
                "COSTERLY_UPLOAD_INTERACTION_GUARDS_V1_1_19"
            );
            const migrationKey = "costerly-upload-runtime-v1123-migrated";
            const legacyInstalled = Boolean(
                parentWindow.__costerlyUploadInteractionGuardsV1119Installed ||
                parentWindow.__costerlyUploadInteractionGuardsV1120Installed ||
                parentWindow.__costerlyUploadInteractionGuardsV1121Installed
            );
            const activeProcessing = Boolean(
                parentDoc.getElementById("costerly-processing-screen-active") ||
                parentDoc.getElementById("costerly-upload-processing-shell")
            );
            if ((legacyMarker || legacyInstalled) && !activeProcessing &&
                parentWindow.sessionStorage.getItem(migrationKey) !== "1") {
                parentWindow.sessionStorage.setItem(migrationKey, "1");
                parentWindow.location.reload();
                return;
            }

            const previousRuntime = parentWindow.__costerlyUploadInteractionRuntime;
            if (previousRuntime && previousRuntime.version === "v44") {
                return;
            }
            if (previousRuntime && typeof previousRuntime.dispose === "function") {
                previousRuntime.dispose();
            }

            const script = parentDoc.createElement("script");
            script.id = markerId;

            script.textContent = "(" + function () {
                const SHELL_HTML = __SHELL_HTML__;
                const DROPZONE_SELECTOR = 'section[data-testid="stFileUploaderDropzone"]';
                const FILE_INPUT_SELECTOR = 'input[type="file"]';
                const DRAG_CLASS = 'costerly-upload-dragover';
                const SHELL_ID = 'costerly-upload-processing-shell';
                const STYLE_ID = 'costerly-upload-processing-shell-style';
                const REAL_PROCESSING_MARKER_ID = 'costerly-processing-screen-active';
                const FILE_REVIEW_MARKER_ID = 'costerly-file-review-screen-active';
                const SHELL_ACTIVE_CLASS = 'costerly-upload-processing-shell-active';
                const SHELL_BOUND_ATTR = 'data-costerly-processing-shell-bound-v44';
                const GUARD_BOUND_ATTR = 'data-costerly-upload-interaction-bound-v44';
                const INSTALLED_FLAG = '__costerlyUploadInteractionGuardsV44Installed';
                const RUNTIME_KEY = '__costerlyUploadInteractionRuntime';
                const RUNTIME_VERSION = 'v44';
                const ELAPSED_STARTED_AT_KEY = '__costerlyProcessingElapsedStartedAtV5';
                const ELAPSED_TIMER_KEY = '__costerlyProcessingElapsedTimerV5';
                const LAST_ELAPSED_SECONDS_KEY = '__costerlyLastProcessingElapsedSecondsV5';
                const PROCESSING_STAGE_SEEN_KEY = '__costerlyRealProcessingStageSeenV5';
                const PROCESSING_TRANSITION_ID_KEY = '__costerlyUploadToProcessingTransitionIdV5';
                const PROCESSING_COMPLETE_TRANSITION_ID_KEY = '__costerlyProcessingToReviewTransitionIdV5';
                const PROCESSING_COMPLETE_STYLED_OBSERVER_KEY = '__costerlyProcessingToReviewStyledObserverV5';
                const PROCESSING_COMPLETE_EXPECTED_RUN_ID_KEY = '__costerlyProcessingToReviewRunIdV5';
                const RFQ_UPLOAD_CYCLE_ID_KEY = '__costerlyRfqUploadCycleIdV5';
                const UPLOAD_CALLBACK_GRACE_MS = 18000;
                const UNCONFIRMED_UPLOAD_DEADLINE_MS = 45000;
                const NATIVE_UPLOAD_DEADLINE_MS = 120000;
                const NATIVE_UPLOAD_FILE_SELECTOR =
                    DROPZONE_SELECTOR + ' [data-testid="stFileChip"]';
                let uploadSelectedAt = 0;
                let nativeUploadObserved = false;
                let disposed = false;
                let clearDragTimer = null;
                let watcher = null;
                let slowTimer = null;
                let uploadCallbackTimer = null;

                if (window[INSTALLED_FLAG]) {
                    return;
                }

                window[INSTALLED_FLAG] = true;

                function getDropzones() {
                    return Array.from(document.querySelectorAll(DROPZONE_SELECTOR));
                }

                function uploadScreenIsActive() {
                    return Boolean(document.querySelector('.upload-screen-active'));
                }

                function dragHasFiles(event) {
                    const dt = event.dataTransfer;
                    if (!dt) return true;

                    const types = Array.from(dt.types || []);
                    return types.includes('Files') || types.includes('application/x-moz-file');
                }

                function setDragover(dropzone, on) {
                    getDropzones().forEach((zone) => {
                        zone.classList.toggle(DRAG_CLASS, Boolean(on) && zone === dropzone);
                    });
                }

                function clearDragover() {
                    if (disposed) return;
                    window.clearTimeout(clearDragTimer);
                    setDragover(null, false);
                }

                function forceDragover(event) {
                    if (disposed) return;
                    if (!uploadScreenIsActive()) {
                        clearDragover();
                        return;
                    }
                    if (!dragHasFiles(event)) return;

                    const dropzone = event.target.closest(DROPZONE_SELECTOR);

                    if (!dropzone) {
                        clearDragover();
                        return;
                    }

                    event.preventDefault();
                    window.clearTimeout(clearDragTimer);
                    setDragover(dropzone, true);
                }

                function realProcessingIsActive() {
                    return Boolean(document.getElementById(REAL_PROCESSING_MARKER_ID));
                }

                function fileReviewIsActive() {
                    return Boolean(document.getElementById(FILE_REVIEW_MARKER_ID));
                }

                function processingErrorIsActive() {
                    return Boolean(document.querySelector('.file-review-processing-error-marker'));
                }

                function installStyle() {
                    if (document.getElementById(STYLE_ID)) return;

                    const style = document.createElement('style');
                    style.id = STYLE_ID;
                    style.textContent = `
                        html.${SHELL_ACTIVE_CLASS},
                        body.${SHELL_ACTIVE_CLASS} {
                            overflow: hidden !important;
                        }

                        #${SHELL_ID} {
                            position: fixed;
                            inset: 0;
                            z-index: 2147483000;
                            box-sizing: border-box;
                            overflow: hidden;
                            /* This is acknowledgement, not a modal. Native
                             * Streamlit file transfer must remain untouched
                             * until Python confirms it has received the file. */
                            pointer-events: none;
                        }

                        #${SHELL_ID} .review-recovery {
                            box-sizing: border-box; height: 100%; padding: 24px;
                            display: flex; flex-direction: column; align-items: center;
                            justify-content: center; background: white; color: #252231;
                            pointer-events: auto; text-align: center;
                        }
                        #${SHELL_ID} .review-recovery button {
                            padding: 10px 18px; border: 0; border-radius: 8px;
                            background: #6742d8; color: white; font: inherit; cursor: pointer;
                        }
                        #${SHELL_ID}[data-slow="true"] .post-upload-stage__slow {
                            display: block;
                        }
                    `;
                    document.head.appendChild(style);
                }

                function elapsedLabel(seconds) {
                    const minutes = Math.floor(seconds / 60);
                    const remainder = seconds % 60;
                    return String(minutes).padStart(2, '0') + ':' +
                        String(remainder).padStart(2, '0');
                }

                function activeProcessingStage() {
                    const marker = document.getElementById(REAL_PROCESSING_MARKER_ID);
                    if (marker) {
                        window[PROCESSING_STAGE_SEEN_KEY] = true;
                        return marker.closest('.post-upload-stage');
                    }
                    // Streamlit replaces the real stage subtree during a
                    // server phase update. Never fall back to the upload shell
                    // in that small DOM gap: that shell has no plan and used to
                    // write 4% over the already-advanced real bar.
                    if (window[PROCESSING_STAGE_SEEN_KEY]) return null;

                    const shell = document.getElementById(SHELL_ID);
                    return shell ? shell.querySelector('.post-upload-stage') : null;
                }

                function visibleProgressNode(stage) {
                    const shell = document.getElementById(SHELL_ID);
                    return shell?.querySelector('.custom-progress-fill') ||
                        stage?.querySelector('.custom-progress-fill') || null;
                }

                const STAGE_PROGRESS_STATE_KEY = '__costerlyStageAwareProgressV2';
                const PRE_UPLOAD_PROGRESS_STATE_KEY = '__costerlyPreUploadProgressV2';

                function browserElapsedSeconds() {
                    const startedAt = Number(window[ELAPSED_STARTED_AT_KEY] || 0);
                    return startedAt ? Math.max(0, (Date.now() - startedAt) / 1000) : 0;
                }

                function processingPlan(stage) {
                    if (!stage || !stage.dataset.processingPlan) return null;
                    try {
                        const value = JSON.parse(stage.dataset.processingPlan);
                        return Array.isArray(value.stages) ? value : null;
                    } catch (_) {
                        return null;
                    }
                }

                function progressState(stage) {
                    const runToken = stage?.dataset.processingRunToken || '';
                    // The instant upload shell is deliberately static at zero.
                    // A real screen owns the first moving pixel, so there is
                    // never a shell-to-screen progress reset.
                    if (!runToken) return null;
                    let state = window[STAGE_PROGRESS_STATE_KEY];
                    // beginUploadCycle resets this state. A remount in the
                    // current upload must keep its clock and stage anchors.
                    if (state && state.runToken !== runToken) {
                        state.runToken = runToken;
                        state.finalization = null;
                    }
                    if (!state) {
                        const preUpload = window[PRE_UPLOAD_PROGRESS_STATE_KEY];
                        state = {
                            runToken,
                            highestPercent: Math.max(
                                0, Number(preUpload?.highestPercent || 0)
                            ),
                            lastUpdatedAtMs: Date.now(),
                            observedStageId: '',
                            observedCompletedSeconds: 0,
                        };
                        window[STAGE_PROGRESS_STATE_KEY] = state;
                    }
                    return state;
                }

                let lastTabProgress = null;
                let lastTabCycle = null;
                function publishTabProgress(value, runId = "", cycleId = window[RFQ_UPLOAD_CYCLE_ID_KEY] || "") {
                    if (cycleId !== (window[RFQ_UPLOAD_CYCLE_ID_KEY] || '')) return;
                    if (lastTabCycle === cycleId && (value === lastTabProgress ||
                        lastTabProgress === 'failed' || (lastTabProgress === 'complete' && value !== 'failed'))) return;
                    lastTabCycle = cycleId;
                    lastTabProgress = value;
                    window.top.postMessage({type: 'costerly:detection-progress', value, cycleId, runId}, '*');
                }

                function writeProgress(percent) {
                    const progressNode = visibleProgressNode(null);
                    if (!progressNode) return;
                    const width = Math.max(0, Math.min(100, Number(percent || 0))).toFixed(2) + '%';
                    if (progressNode.style.width !== width) progressNode.style.width = width;
                    publishTabProgress(Math.max(0, Math.min(99, Math.floor(Number(percent) || 0))));
                }

                function advanceProgress(state, targetPercent) {
                    const now = Date.now();
                    const previous = Math.max(0, Number(state.highestPercent || 0));
                    const elapsed = Math.max(0, (now - state.lastUpdatedAtMs) / 1000);
                    state.lastUpdatedAtMs = now;
                    const target = Math.max(previous, Math.min(99.2, targetPercent));
                    // Catch up to a real receipt gradually, using the existing
                    // interval. A fixed speed limit can strand short files far
                    // behind; this follows both slow and fast file-shaped work.
                    state.highestPercent = previous + (target - previous) * (
                        1 - Math.exp(-elapsed / 0.45)
                    );
                    return state.highestPercent;
                }

                function finalizationState(stage) {
                    const state = progressState(stage);
                    if (!state) return null;
                    if (!state.finalization) {
                        const from = Math.max(0, Number(state.highestPercent || 0));
                        const target = 99.2;
                        state.finalization = {
                            from,
                            target,
                            startedAtMs: Date.now(),
                            // Keep the finished result covered while its File
                            // Review DOM streams in. A lower current value gets
                            // a longer, still bounded, finishing segment.
                            durationMs: Math.max(700, Math.min(
                                3500, Math.round((target - from) * 50)
                            )),
                        };
                    }
                    return state;
                }

                function advanceFinalization(state) {
                    const finalization = state?.finalization;
                    if (!finalization) return Number(state?.highestPercent || 0);
                    const elapsed = Math.max(0, Date.now() - finalization.startedAtMs);
                    const ratio = Math.min(1, elapsed / finalization.durationMs);
                    const next = finalization.from + (finalization.target - finalization.from) * ratio;
                    state.highestPercent = Math.max(Number(state.highestPercent || 0), next);
                    writeProgress(state.highestPercent);
                    return state.highestPercent;
                }

                function continueFinalization(state) {
                    if (!state?.finalization || window[STAGE_PROGRESS_STATE_KEY] !== state) return;
                    const progress = advanceFinalization(state);
                    if (progress < state.finalization.target) {
                        window.requestAnimationFrame(() => continueFinalization(state));
                    }
                }

                function finishFinalization() {
                    const state = window[STAGE_PROGRESS_STATE_KEY];
                    if (!state) return;
                    state.highestPercent = 100;
                    writeProgress(100);
                }

                function phaseProgress(stage) {
                    if (!stage) return window[STAGE_PROGRESS_STATE_KEY]?.highestPercent || 0;
                    const state = progressState(stage);
                    if (!state) {
                        // Upload has been accepted by the browser but has not
                        // reached Python yet. Give that real transfer a single,
                        // steady, zero-origin segment instead of a dead bar.
                        const elapsed = browserElapsedSeconds();
                        const preUpload = window[PRE_UPLOAD_PROGRESS_STATE_KEY] || {
                            highestPercent: 0,
                        };
                        const target = Math.max(window[STAGE_PROGRESS_STATE_KEY]?.highestPercent || 0, 12 * (1 - Math.exp(-elapsed / 24)));
                        preUpload.highestPercent = Math.max(
                            Number(preUpload.highestPercent || 0), target
                        );
                        window[PRE_UPLOAD_PROGRESS_STATE_KEY] = preUpload;
                        return preUpload.highestPercent;
                    }
                    if (stage.dataset.processingComplete === 'true') {
                        return state.finalization
                            ? advanceFinalization(state)
                            : state.highestPercent;
                    }
                    const plan = processingPlan(stage) || state.lastPlan;
                    if (plan) state.lastPlan = plan;
                    if (!plan) {
                        // Before Fusion the only known file fact is page count.
                        // Fusion has not told us the request shape yet. Give a
                        // small document a visible, bounded preparation range
                        // instead of pinning a one-page upload below 1%.
                        const startedAt = Number(
                            stage.dataset.processingStageStartedAtMs || Date.now()
                        );
                        state.preparationStart ??= startedAt;
                        const elapsed = Math.max(0, (Date.now() - state.preparationStart) / 1000);
                        const pageCount = Math.max(
                            1, Number(stage.dataset.processingPageCount || 1)
                        );
                        // A short document must visibly move from the first
                        // second. Its later plan will refine this range, but
                        // page count is already a deterministic signal here.
                        const preparationSpan = Math.min(24, 20 + pageCount * 2);
                        // Reserve the majority of even a small job for model work.
                        const expectedPreparationSeconds = Math.max(8, pageCount * 1.5);
                        // Fusion has not told us the request shape yet. Keep
                        // a page-shaped, zero-origin movement that approaches
                        // its preparation share without reaching a flat cap.
                        state.preparationOrigin ??= state.highestPercent;
                        const calculated = state.preparationOrigin + (preparationSpan - state.preparationOrigin) * (
                            1 - Math.exp(-elapsed / expectedPreparationSeconds)
                        );
                        return advanceProgress(state, calculated);
                    }

                    const activeStageId = stage.dataset.processingStageId || '';
                    const activeStageIndex = plan.stages.findIndex(
                        (item) => String(item.id || '') === activeStageId
                    );
                    const stageDurations = plan.stages.map((item) => Math.max(
                        0.1, Number(item.expected_seconds || 0.1)
                    ));
                    const totalDuration = stageDurations.reduce((sum, value) => sum + value, 0);
                    if (!totalDuration) return state.highestPercent;

                    // The forecast creates a continuous pace between observations.
                    // Exact stage receipts adjust velocity. They never reset position.
                    const fullLapElapsedSeconds = browserElapsedSeconds();
                    const gap = Math.max(0, fullLapElapsedSeconds - (state.lastTick ?? fullLapElapsedSeconds));
                    state.lastTick = fullLapElapsedSeconds;
                    const measured = plan.remaining?.[activeStageId];
                    // Extra work may not appear in the forecast. Give it a real
                    // place on the same clock and ignore stale earlier receipts.
                    const membership = plan.stages.findIndex(item => item.id === 'membership_review');
                    const saving = plan.stages.findIndex(item => item.id === 'saving');
                    const short = totalDuration <= 60;
                    const order = {
                        coverage: membership - .75, visual_check: membership - .5,
                        rereading: membership - .375, role_check: membership - .25, focus: saving - .75,
                        renders: saving - .5, registry_done: saving - .25
                    };
                    const index = order[activeStageId] ?? activeStageIndex;
                    if (activeStageId !== state.observedStageId &&
                        (index >= (state.lastIndex ?? 0) || !state.observedStageId)) {
                        state.observedStageId = activeStageId;
                        state.observedCompletedSeconds = fullLapElapsedSeconds;
                        state.lastIndex = Math.max(0, index);
                        const i = Math.ceil(state.lastIndex);
                        const after = stageDurations.slice(i+1).reduce((a,b) => a+b, 0);
                        const current = stageDurations[i] || 0;
                        const nextStageFloor = 100 * (1 - after / totalDuration);
                        const floor = Math.max(0, nextStageFloor - 100 * current / totalDuration);
                        const margin = activeStageId.startsWith('discovery_') ? current * .5 : 0;
                        // A registry forecast of a few seconds omits optional review,
                        // persistence and rendering. Estimate the remaining lap from
                        // observed elapsed time at each receipt. Adjust speed only.
                        const share = {
                            coverage: .30, visual_check: .33, rereading: .37, role_check: .40,
                            membership_review: .50, registry_assembly: .60,
                            focus: .68, renders: .76, registry_done: .85, saving: .90
                        }[activeStageId];
                        const elapsed = fullLapElapsedSeconds;
                        const estimate = share ? elapsed * (1 - share) / share : 0;
                        const late = share && (!short || elapsed > totalDuration * .7 || index >= saving - .75);
                        state.stageExpectedSeconds = late
                            ? Math.max(estimate, measured?.[0] ?? current + after)
                            : measured?.[0] ?? (current + after + margin);
                        state.reserve = late
                            ? Math.max(estimate * .55, measured?.[1] ?? 0)
                            : measured?.[1] ?? after;
                        // Only actual finalization may display 98 or 99.
                        state.stageCeiling = 97.95;
                        state.catchUp = short && activeStageId === 'membership_review' ? floor : 0;
                        if (short && activeStageId === 'saving') {
                            state.catchUp = Math.min(90, floor, (state.position ?? state.highestPercent) + 12);
                        }
                        state.origin = state.position ?? state.highestPercent;
                        state.speed ??= 100 / totalDuration;
                        state.position ??= state.highestPercent;
                    }
                    // A hidden browser may deliver one tick per minute. Integrate the
                    // elapsed interval in bounded steps, with just one DOM update.
                    const steps = Math.min(300, Math.max(1, Math.ceil(gap)));
                    const dt = gap / steps;
                    for (let step = steps - 1; step >= 0; step--) {
                        const age = Math.max(0, fullLapElapsedSeconds - step * dt - state.observedCompletedSeconds);
                        const remaining = Math.max(4, state.reserve, state.stageExpectedSeconds - age);
                        const headroom = (state.stageCeiling - state.position) *
                            (short && state.lastIndex < membership
                                ? Math.min(1, Math.max(.25, (70 - state.position) / 25)) : 1);
                        const desired = Math.max(0, headroom) / remaining;
                        state.speed += (desired - state.speed) * (1 - Math.exp(-dt / Math.min(3, remaining * .2)));
                        state.position = Math.min(state.stageCeiling,
                            Math.max(state.origin + (state.catchUp - state.origin) * Math.min(1, age), state.position) + state.speed * dt);
                    }
                    return advanceProgress(state, state.position);
                }

                function updateElapsed() {
                    if (disposed) return;
                    const startedAt = Number(window[ELAPSED_STARTED_AT_KEY] || 0);
                    if (!startedAt) return;

                    const seconds = Math.max(
                        0,
                        Math.floor((Date.now() - startedAt) / 1000)
                    );
                    const label = elapsedLabel(seconds);
                    document.querySelectorAll('[data-processing-elapsed-label]').forEach((node) => {
                        if (node.textContent !== label) {
                            node.textContent = label;
                        }
                    });

                    const stage = activeProcessingStage();
                    if (!stage) {
                        if (processingErrorIsActive()) {
                            publishTabProgress('failed');
                            finalizeElapsed(seconds);
                            removeShell();
                            return;
                        }
                        if (fileReviewIsActive()) finalizeElapsed(seconds);
                        return;
                    }
                    if (stage.dataset.processingFailed === 'true') {
                        publishTabProgress('failed');
                        finalizeElapsed(seconds);
                        removeShell();
                        return;
                    }
                    writeProgress(phaseProgress(stage));
                    if (fileReviewIsActive()) finalizeElapsed(seconds);
                }

                function applyFinalElapsed(seconds) {
                    if (!Number.isFinite(seconds)) return;
                    document.querySelectorAll('[data-costerly-total-lap]').forEach((node) => {
                        const label = Math.round(seconds) + 's';
                        if (node.textContent !== label) node.textContent = label;
                    });
                }

                function finalizeElapsed(seconds) {
                    const preciseSeconds = Math.max(
                        seconds,
                        (Date.now() - Number(window[ELAPSED_STARTED_AT_KEY] || Date.now())) / 1000
                    );
                    window[LAST_ELAPSED_SECONDS_KEY] = preciseSeconds;
                    applyFinalElapsed(preciseSeconds);
                    stopClock();
                    window[ELAPSED_STARTED_AT_KEY] = null;
                }

                function startElapsed(startedAt = Date.now()) {
                    if (!window[ELAPSED_STARTED_AT_KEY]) {
                        window[ELAPSED_STARTED_AT_KEY] = startedAt;
                    }
                    updateElapsed();
                    if (!window[ELAPSED_TIMER_KEY] && !backgroundClock) syncClock();
                }

                // One clock per active upload. Hidden tabs only need second-resolution
                // wakeups. The worker never sees document data or decides completion.
                let backgroundClock = null;
                function stopClock() {
                    window.clearInterval(window[ELAPSED_TIMER_KEY]);
                    window[ELAPSED_TIMER_KEY] = null;
                    backgroundClock?.terminate();
                    backgroundClock = null;
                }

                function syncClock() {
                    stopClock();
                    if (disposed || !window[ELAPSED_STARTED_AT_KEY]) return;
                    if (document.hidden) {
                        let url;
                        try {
                            url = URL.createObjectURL(new Blob(
                                ['setInterval(() => postMessage(0), 1000)'], {type: 'text/javascript'}
                            ));
                            const clock = new Worker(url);
                            backgroundClock = clock;
                            clock.onmessage = () => {
                                if (clock === backgroundClock) updateElapsed();
                            };
                            clock.onerror = () => {
                                if (clock !== backgroundClock) return;
                                stopClock();
                                window[ELAPSED_TIMER_KEY] = window.setInterval(updateElapsed, 1000);
                            };
                            return;
                        } catch (_) {
                            // Worker unavailable. Keep the elapsed-time correction.
                        } finally {
                            if (url) URL.revokeObjectURL(url);
                        }
                    }
                    window[ELAPSED_TIMER_KEY] = window.setInterval(updateElapsed, document.hidden ? 1000 : 200);
                }

                function removeShell() {
                    const shell = document.getElementById(SHELL_ID);
                    if (shell) shell.remove();

                    document.documentElement.classList.remove(SHELL_ACTIVE_CLASS);
                    document.body.classList.remove(SHELL_ACTIVE_CLASS);

                    if (slowTimer) {
                        window.clearTimeout(slowTimer);
                        slowTimer = null;
                    }
                    if (uploadCallbackTimer) {
                        window.clearTimeout(uploadCallbackTimer);
                        uploadCallbackTimer = null;
                    }
                }

                function releaseUnconfirmedUpload(allowNativeGrace = true) {
                    window.clearTimeout(uploadCallbackTimer);
                    uploadCallbackTimer = null;
                    if (disposed || realProcessingIsActive() || !uploadScreenIsActive()) return;
                    const shell = document.getElementById(SHELL_ID);
                    if (!shell) return;
                    const nativeFile = document.querySelector(
                        NATIVE_UPLOAD_FILE_SELECTOR + ':not([aria-invalid="true"])'
                    );
                    const nativeError = document.querySelector(
                        NATIVE_UPLOAD_FILE_SELECTOR + '[aria-invalid="true"]'
                    );
                    const deadline = nativeFile
                        ? NATIVE_UPLOAD_DEADLINE_MS : UNCONFIRMED_UPLOAD_DEADLINE_MS;
                    const remaining = deadline - (Date.now() - uploadSelectedAt);
                    if (allowNativeGrace && !nativeError && remaining > 0) {
                        shell.dataset.slow = 'true';
                        uploadCallbackTimer = window.setTimeout(releaseUnconfirmedUpload, remaining);
                        return;
                    }

                    // Do not leave a simulated Processing state over an
                    // upload that never reached Streamlit. The native uploader
                    // remains visible so the user can retry without a reload.
                    window.top.postMessage({
                        type: 'costerly:upload-callback-timeout',
                        source: shell.dataset.source || 'unknown',
                        cycleId: window[RFQ_UPLOAD_CYCLE_ID_KEY] || '',
                    }, '*');
                    finalizeElapsed(Math.max(0, Math.floor(browserElapsedSeconds())));
                    removeShell();
                }

                function startTransition(name, sourceScreen, targetScreen, key, cycleId = '') {
                    if (window[key]) return window[key];
                    const transitionId = crypto.randomUUID();
                    window[key] = transitionId;
                    window.top.postMessage({
                        type: 'costerly:transition-click',
                        transition: name,
                        transitionId,
                        sourceScreen,
                        targetScreen,
                        cycleId,
                    }, '*');
                    return transitionId;
                }

                // One passive sample on the existing processing marker. Never
                // forward a URL, request body, or upload/session identifier.
                function uploadTiming() {
                    try {
                        if (!uploadSelectedAt) return {};
                        const perf = window.performance;
                        const start = uploadSelectedAt - perf.timeOrigin;
                        const requests = perf.getEntriesByType('resource').filter(entry => {
                            if (entry.startTime < start - 1 || !entry.responseEnd) return false;
                            const url = new URL(entry.name);
                            return url.origin === window.location.origin &&
                                url.pathname.includes('/_stcore/upload_file/');
                        });
                        if (requests.length !== 1) return { upload_requests: requests.length };
                        const entry = requests[0];
                        return {
                            upload_requests: 1,
                            selectionToRequestMs: Math.max(0, Math.round(entry.startTime - start)),
                            transferAndServerMs: Math.round(entry.responseEnd - entry.startTime),
                            responseToProcessingMs: Math.max(0, Math.round(perf.now() - entry.responseEnd)),
                        };
                    } catch (_) { return {}; }
                }

                function reportProcessingVisible() {
                    if (uploadCallbackTimer) {
                        window.clearTimeout(uploadCallbackTimer);
                        uploadCallbackTimer = null;
                    }
                    const stage = activeProcessingStage();
                    if (!window[ELAPSED_STARTED_AT_KEY] &&
                        stage && stage.dataset.processingComplete !== 'true' &&
                        stage.dataset.processingFailed !== 'true') {
                        const serverStartedAt = Number(stage.dataset.processingRunToken);
                        const now = Date.now();
                        startElapsed(uploadSelectedAt || (
                            serverStartedAt > 0 ? Math.min(serverStartedAt, now) : now
                        ));
                    }
                    if (window[PROCESSING_TRANSITION_ID_KEY]) return;
                    const shell = document.getElementById(SHELL_ID);
                    if (shell) delete shell.dataset.slow;
                    const transitionId = startTransition(
                        'upload_to_processing',
                        'upload',
                        'processing',
                        PROCESSING_TRANSITION_ID_KEY,
                        window[RFQ_UPLOAD_CYCLE_ID_KEY] || '',
                    );
                    window.top.postMessage({
                        type: 'costerly:transition-stage',
                        transition: 'upload_to_processing',
                        uploadTiming: uploadTiming(),
                        transitionId,
                        screen: 'processing',
                        cycleId: window[RFQ_UPLOAD_CYCLE_ID_KEY] || '',
                    }, '*');
                }

                function beginUploadCycle() {
                    const completeObserver = window[PROCESSING_COMPLETE_STYLED_OBSERVER_KEY];
                    if (completeObserver && completeObserver.stop) completeObserver.stop();

                    stopClock();
                    uploadSelectedAt = Date.now();
                    nativeUploadObserved = false;
                    window[ELAPSED_STARTED_AT_KEY] = uploadSelectedAt;
                    window[LAST_ELAPSED_SECONDS_KEY] = null;
                    window[PROCESSING_TRANSITION_ID_KEY] = null;
                    window[PROCESSING_COMPLETE_TRANSITION_ID_KEY] = null;
                    window[PROCESSING_COMPLETE_STYLED_OBSERVER_KEY] = null;
                    window[PROCESSING_COMPLETE_EXPECTED_RUN_ID_KEY] = null;
                    window[PROCESSING_STAGE_SEEN_KEY] = false;
                    window[STAGE_PROGRESS_STATE_KEY] = null;
                    window[PRE_UPLOAD_PROGRESS_STATE_KEY] = { highestPercent: 0 };
                    window[RFQ_UPLOAD_CYCLE_ID_KEY] = crypto.randomUUID();
                    return window[RFQ_UPLOAD_CYCLE_ID_KEY];
                }

                function reportFileReviewStyled(transitionId, expectedRunId = '') {
                    const cycleId = window[RFQ_UPLOAD_CYCLE_ID_KEY] || '';
                    const existing = window[PROCESSING_COMPLETE_STYLED_OBSERVER_KEY];
                    if (existing && existing.transitionId === transitionId) return;
                    if (existing && existing.stop) existing.stop();

                    let observer = null;
                    let frameRequest = null;
                    let reported = false;
                    const existingExceptions = new Set(
                        document.querySelectorAll('[data-testid="stException"]')
                    );
                    const targetRenderFailed = () => Array.from(
                        document.querySelectorAll('[data-testid="stException"]')
                    ).some((element) => !existingExceptions.has(element));
                    const controlsReady = () => {
                        const controls = document.querySelector('[class*="st-key-costerly_header_controls"]');
                        return Boolean(controls && controls.querySelectorAll('button').length >= 2);
                    };
                    // Streamlit can replace the final stage before a background tab sees it.
                    // Correlate the rendered title and summary with this upload, even then.
                    const fileReviewReady = () => {
                        if (cycleId !== (window[RFQ_UPLOAD_CYCLE_ID_KEY] || '') || !controlsReady()) return false;
                        const token = window[STAGE_PROGRESS_STATE_KEY]?.runToken;
                        const titles = document.querySelectorAll('.file-review-detected-title');
                        const markers = document.querySelectorAll('.file-review-summary-card-marker');
                        const hasSummary = expectedRunId => Array.from(markers).some(
                            marker => marker.dataset.fileReviewRunId === expectedRunId
                        );
                        for (const title of Array.from(titles).reverse()) {
                            const id = title.dataset.reviewReady || expectedRunId;
                            if (!id || (expectedRunId && id !== expectedRunId)) continue;
                            if (!expectedRunId && (!token || title.dataset.processingRunToken !== token)) continue;
                            if (!hasSummary(id)) continue;
                            expectedRunId = id;
                            return true;
                        }
                        return false;
                    };
                    const stop = () => {
                        if (observer) observer.disconnect();
                        if (frameRequest !== null) window.cancelAnimationFrame(frameRequest);
                        if (window[PROCESSING_COMPLETE_STYLED_OBSERVER_KEY] &&
                            window[PROCESSING_COMPLETE_STYLED_OBSERVER_KEY].transitionId === transitionId) {
                            window[PROCESSING_COMPLETE_STYLED_OBSERVER_KEY] = null;
                        }
                    };
                    const accessRetry = () => document.querySelector('.st-key-retry_workflow_access button');
                    const releaseFailure = (reason) => {
                        if (reported || cycleId !== window[RFQ_UPLOAD_CYCLE_ID_KEY]) return;
                        reported = true;
                        stop();
                        window[PROCESSING_COMPLETE_STYLED_OBSERVER_KEY] = { transitionId, stop };
                        finalizeElapsed(Math.max(0, Math.floor(browserElapsedSeconds())));
                        publishTabProgress('failed', expectedRunId, cycleId);
                        window.top.postMessage({
                            type: 'costerly:transition-failed', transition: 'processing_to_file_review',
                            transitionId, reason,
                        }, '*');
                        if (reason !== 'review_timeout' || accessRetry()) {
                            removeShell();
                            return;
                        }
                        // Keep stale cards covered. A retry navigates only to the
                        // completed run, through the normal server ownership check.
                        const shell = document.getElementById(SHELL_ID);
                        if (!shell || !expectedRunId) return;
                        const panel = document.createElement('section');
                        panel.setAttribute('role', 'alert');
                        panel.className = 'review-recovery';
                        const message = document.createElement('p');
                        message.textContent = 'File Review is taking longer than expected.';
                        const retry = document.createElement('button');
                        retry.type = 'button';
                        retry.textContent = 'Reopen File Review';
                        retry.addEventListener('click', () => {
                            if (cycleId !== window[RFQ_UPLOAD_CYCLE_ID_KEY] ||
                                expectedRunId !== window[PROCESSING_COMPLETE_EXPECTED_RUN_ID_KEY]) return;
                            const url = new URL(window.location.href);
                            for (const key of ['route_token', 'object_id', 'estimate_id']) url.searchParams.delete(key);
                            url.searchParams.set('screen', 'file_review');
                            url.searchParams.set('run_id', expectedRunId);
                            window.location.replace(url.href);
                        });
                        panel.append(message, retry);
                        shell.replaceChildren(panel);
                        retry.focus();
                    };
                    const report = () => {
                        if (reported) return true;
                        if (cycleId !== (window[RFQ_UPLOAD_CYCLE_ID_KEY] || '')) {
                            stop();
                            return false;
                        }
                        if (targetRenderFailed() || accessRetry()) {
                            releaseFailure(accessRetry() ? 'access_retry' : 'target_render_exception');
                            return true;
                        }
                        if (!fileReviewReady()) {
                            if (frameRequest === null) {
                                frameRequest = window.requestAnimationFrame(() => {
                                    frameRequest = null;
                                    report();
                                });
                            }
                            return false;
                        }
                        reported = true;
                        // The review DOM is now proven to belong to the run
                        // that finished Processing, not a stale review still
                        // present during Streamlit's replacement.
                        finishFinalization();
                        if (expectedRunId) publishTabProgress('complete', expectedRunId, cycleId);
                        window.top.postMessage({
                            type: 'costerly:transition-styled',
                            transition: 'processing_to_file_review',
                            transitionId,
                        }, '*');
                        // The Processing shell has covered the old Streamlit
                        // tree for the whole lap. Release it only after the
                        // actual File Review card and header controls are in
                        // the DOM and have painted. Removing on the first
                        // File Review marker caused the one-frame composite
                        // of the old Upload shell and the new review screen.
                        window.setTimeout(() => {
                            window.requestAnimationFrame(() => {
                                window.requestAnimationFrame(() => {
                                    if (cycleId === window[RFQ_UPLOAD_CYCLE_ID_KEY]) removeShell();
                                });
                            });
                        }, 160);
                        stop();
                        return true;
                    };
                    window[PROCESSING_COMPLETE_STYLED_OBSERVER_KEY] = { transitionId, stop };
                    observer = new MutationObserver(report);
                    observer.observe(document.documentElement, { childList: true, subtree: true });
                    report();
                    window.setTimeout(() => {
                        if (reported || cycleId !== window[RFQ_UPLOAD_CYCLE_ID_KEY]) return;
                        if (fileReviewReady()) report();
                        else releaseFailure('review_timeout');
                    }, 15000);
                }

                function beginFileReviewTransition(stage) {
                    if (
                        !stage ||
                        stage.dataset.processingComplete !== 'true' ||
                        stage.dataset.processingFailed === 'true'
                    ) return;
                    const state = finalizationState(stage);
                    continueFinalization(state);
                    const expectedRunId = stage.dataset.processingResultRunId || '';
                    window[PROCESSING_COMPLETE_EXPECTED_RUN_ID_KEY] = expectedRunId;
                    const transitionId = startTransition(
                        'processing_to_file_review',
                        'processing',
                        'file_review',
                        PROCESSING_COMPLETE_TRANSITION_ID_KEY,
                        window[RFQ_UPLOAD_CYCLE_ID_KEY] || '',
                    );
                    reportFileReviewStyled(transitionId, expectedRunId);
                }

                function startWatcher() {
                    // The shell is the one visible progress bar for upload and
                    // Processing. It stays mounted while Streamlit replaces
                    // the hidden stage markup beneath it.
                }

                function showShell(source) {
                    if (disposed) return;
                    if (!uploadScreenIsActive()) return;
                    if (realProcessingIsActive()) return;

                    installStyle();

                    let shell = document.getElementById(SHELL_ID);
                    const shellAlreadyVisible = Boolean(shell);
                    if (!shell) {
                        shell = document.createElement('div');
                        shell.id = SHELL_ID;
                        shell.innerHTML = SHELL_HTML;
                        document.body.appendChild(shell);
                    }

                    shell.dataset.source = source || 'unknown';
                    const cycleId = shellAlreadyVisible
                        ? (window[RFQ_UPLOAD_CYCLE_ID_KEY] || '')
                        : beginUploadCycle();
                    if (!shellAlreadyVisible) {
                        window.top.postMessage({
                            type: 'costerly:rfq-upload-selected',
                            source: shell.dataset.source,
                            cycleId,
                        }, '*');
                    }
                    document.documentElement.classList.add(SHELL_ACTIVE_CLASS);
                    document.body.classList.add(SHELL_ACTIVE_CLASS);
                    startElapsed();
                    if (!shellAlreadyVisible) {
                        uploadCallbackTimer = window.setTimeout(
                            releaseUnconfirmedUpload,
                            UPLOAD_CALLBACK_GRACE_MS,
                        );
                    }

                    startWatcher();
                }

                function dropHasFiles(event) {
                    return Boolean(
                        event.dataTransfer &&
                        event.dataTransfer.files &&
                        event.dataTransfer.files.length > 0
                    );
                }

                function bindInputs() {
                    document.querySelectorAll(FILE_INPUT_SELECTOR).forEach((input) => {
                        if (input.getAttribute(SHELL_BOUND_ATTR) === 'true') return;
                        input.setAttribute(SHELL_BOUND_ATTR, 'true');

                        input.addEventListener('change', () => {
                            if (input.files && input.files.length > 0) {
                                showShell('input-change');
                            }
                        }, true);
                    });
                }

                function bindGlobalListeners() {
                    if (document.documentElement.getAttribute(GUARD_BOUND_ATTR) === 'true') return;
                    document.documentElement.setAttribute(GUARD_BOUND_ATTR, 'true');

                    document.addEventListener('dragenter', forceDragover, true);
                    document.addEventListener('dragover', forceDragover, true);
                    document.addEventListener('dragleave', () => {
                        window.clearTimeout(clearDragTimer);
                        clearDragTimer = window.setTimeout(clearDragover, 140);
                    }, true);
                    document.addEventListener('drop', (event) => {
                        const dropzone = event.target.closest(DROPZONE_SELECTOR);
                        clearDragover();
                        if (uploadScreenIsActive() && dropzone && dropHasFiles(event)) {
                            window.setTimeout(() => showShell('drop'), 0);
                        }
                    }, true);
                    document.addEventListener('dragend', clearDragover, true);
                    window.addEventListener('blur', clearDragover, true);

                    document.addEventListener('change', (event) => {
                        const target = event.target;
                        if (
                            target &&
                            target.matches &&
                            target.matches(FILE_INPUT_SELECTOR) &&
                            target.files &&
                            target.files.length > 0
                        ) {
                            showShell('document-change');
                        }
                    }, true);
                }

                const observer = new MutationObserver(() => {
                    if (disposed) return;
                    bindInputs();
                    if (!uploadScreenIsActive() && !realProcessingIsActive()) {
                        clearDragover();
                    }
                    const shellIsActive = Boolean(document.getElementById(SHELL_ID));
                    if (shellIsActive && uploadCallbackTimer && uploadScreenIsActive() && !realProcessingIsActive()) {
                        const nativeFile = document.querySelector(
                            NATIVE_UPLOAD_FILE_SELECTOR + ':not([aria-invalid="true"])'
                        );
                        if (nativeFile) {
                            nativeUploadObserved = true;
                        } else if (nativeUploadObserved && document.querySelector(
                            NATIVE_UPLOAD_FILE_SELECTOR + '[aria-invalid="true"]'
                        )) {
                            releaseUnconfirmedUpload(false);
                            return;
                        }
                    }
                    if (
                        window[ELAPSED_STARTED_AT_KEY] &&
                        (realProcessingIsActive() || shellIsActive || fileReviewIsActive())
                    ) {
                        updateElapsed();
                    }
                    if (fileReviewIsActive() && window[LAST_ELAPSED_SECONDS_KEY]) {
                        applyFinalElapsed(Number(window[LAST_ELAPSED_SECONDS_KEY]));
                    }
                    const recovery = document.querySelector('#' + SHELL_ID + ' .review-recovery');
                    if (recovery && document.querySelector('.st-key-retry_workflow_access button')) {
                        removeShell();
                        return;
                    }
                    if (processingErrorIsActive()) {
                        publishTabProgress('failed');
                        const startedAt = Number(window[ELAPSED_STARTED_AT_KEY] || 0);
                        if (startedAt) {
                            finalizeElapsed(Math.max(0, Math.floor((Date.now() - startedAt) / 1000)));
                        }
                        removeShell();
                        return;
                    }
                    beginFileReviewTransition(activeProcessingStage());
                    if (fileReviewIsActive() && (window[RFQ_UPLOAD_CYCLE_ID_KEY] ||
                        window[PROCESSING_COMPLETE_TRANSITION_ID_KEY]) &&
                        !window.__costerlyWorkflowTransition?.busy()) {
                        const transitionId = window[PROCESSING_COMPLETE_TRANSITION_ID_KEY]
                            || startTransition(
                                'processing_to_file_review',
                                'processing',
                                'file_review',
                                PROCESSING_COMPLETE_TRANSITION_ID_KEY,
                                window[RFQ_UPLOAD_CYCLE_ID_KEY] || '',
                            );
                        reportFileReviewStyled(
                            transitionId,
                            window[PROCESSING_COMPLETE_EXPECTED_RUN_ID_KEY] || '',
                        );
                    }
                    if (realProcessingIsActive()) {
                        reportProcessingVisible();
                    }
                });

                const observerRoot = document.body || document.documentElement;
                if (observerRoot) {
                    observer.observe(observerRoot, { childList: true, subtree: true });
                }

                bindGlobalListeners();
                bindInputs();
                startWatcher();
                document.addEventListener('visibilitychange', syncClock);
                window[RUNTIME_KEY] = {
                    stopClock,
                    version: RUNTIME_VERSION,
                    dispose: () => {
                        if (disposed) return;
                        disposed = true;
                        observer.disconnect();
                        document.removeEventListener('visibilitychange', syncClock);
                        stopClock();
                        window.clearTimeout(clearDragTimer);
                        window.clearTimeout(slowTimer);
                        window.clearTimeout(uploadCallbackTimer);
                        if (window[RUNTIME_KEY]?.version === RUNTIME_VERSION) {
                            delete window[RUNTIME_KEY];
                        }
                        window[INSTALLED_FLAG] = false;
                    },
                };
            }.toString() + ")();";

            parentDoc.head.appendChild(script);
        })();
        </script>
        """.replace("__SHELL_HTML__", shell_html_json),
        height=0,
        width=0,
    )


def install_upload_dragover_guard(*, file_previews: list[dict[str, str]] | None = None) -> None:
    """Add stable dragover classes to Streamlit's native file uploader.

    Called by the upload screen after the file uploader is rendered. The helper
    watches for Streamlit rerenders, finds the current dropzone, and toggles our
    own class names instead of relying on Streamlit's dynamic Emotion classes.
    """
    dragover_markup = """
        <script>
        (() => {
            const parentDoc = window.parent.document;
            const markerId = "COSTERLY_UPLOAD_DRAGOVER_GUARD_V1_0_1";
            const oldMarker = parentDoc.getElementById(markerId);

            if (oldMarker) {
                oldMarker.remove();
            }

            const script = parentDoc.createElement("script");
            script.id = markerId;

            script.textContent = `
            (() => {
                const DROPZONE_SELECTOR = 'section[data-testid="stFileUploaderDropzone"]';
                const DRAG_CLASS = 'costerly-upload-dragover';
                const INVALID_DRAG_CLASS = 'costerly-upload-invalid-dragover';
                let clearTimer = null;

                function getDropzones() {
                    return Array.from(document.querySelectorAll(DROPZONE_SELECTOR));
                }

                function hasFiles(event) {
                    const dt = event.dataTransfer;
                    if (!dt) return true;

                    const types = Array.from(dt.types || []);
                    return types.includes('Files') || types.includes('application/x-moz-file');
                }

                function setDragover(dropzone, on) {
                    getDropzones().forEach((zone) => {
                        zone.classList.toggle(DRAG_CLASS, Boolean(on) && zone === dropzone);
                        zone.classList.remove(INVALID_DRAG_CLASS);
                    });
                }

                function setInvalidDragover(dropzone) {
                    getDropzones().forEach((zone) => {
                        zone.classList.remove(DRAG_CLASS);
                        zone.classList.toggle(INVALID_DRAG_CLASS, zone === dropzone);
                    });
                }

                function clearDragover() {
                    window.clearTimeout(clearTimer);
                    setDragover(null, false);
                }

                function forceDragover(event) {
                    if (!hasFiles(event)) return;

                    const dropzone = event.target.closest(DROPZONE_SELECTOR);

                    if (!dropzone) {
                        clearDragover();
                        return;
                    }

                    event.preventDefault();
                    window.clearTimeout(clearTimer);
                    const uploader = dropzone.closest('[data-testid="stFileUploader"]');
                    if (uploader && uploader.classList.contains('costerly-file-count-6')) {
                        setInvalidDragover(dropzone);
                        event.stopImmediatePropagation();
                        return;
                    }
                    setDragover(dropzone, true);
                }

                document.addEventListener('dragenter', forceDragover, true);
                document.addEventListener('dragover', forceDragover, true);
                document.addEventListener('dragleave', (event) => {
                    window.clearTimeout(clearTimer);
                    if (!event.relatedTarget) {
                        clearDragover();
                        return;
                    }
                    clearTimer = window.setTimeout(clearDragover, 40);
                }, true);
                document.addEventListener('drop', clearDragover, true);
                document.addEventListener('dragend', clearDragover, true);
                document.addEventListener('dragexit', clearDragover, true);
                window.addEventListener('blur', clearDragover, true);
            })();
            `;

            parentDoc.head.appendChild(script);
        })();
        </script>
        """
    selection_markup = install_price_source_file_selection_guard(
        markup_only=True,
        file_previews=file_previews,
    )
    components.html(
        dragover_markup + selection_markup,
        height=0,
        width=0,
    )


def install_price_source_file_selection_guard(
    *,
    markup_only: bool = False,
    file_previews: list[dict[str, str]] | None = None,
) -> str | None:
    """Keep every supported batch entry, capped at six independent sources."""
    markup = r"""
        <script>
        (() => {
            const parentWindow = window.parent;
            const parentDoc = parentWindow.document;
            const CLEANUP_KEY = "__costerlyPriceSourceFileSelectionGuardCleanup";
            const WARNING_KEY = "__costerlyPriceSourceSelectionWarning";
            const UPLOADER_SELECTOR =
                ".st-key-price_source_add_body [data-testid='stFileUploader']";
            const MAX_FILES = 6;
            const WARNING_CLASS = "costerly-selection-warning";
            const WARNING_COPY =
                "A batch can contain no more than 6 files";
            const FILE_PREVIEWS = __FILE_PREVIEWS__;
            let emptyWarningTimer = null;

            if (parentWindow[CLEANUP_KEY]) parentWindow[CLEANUP_KEY]();

            function renderedFiles(uploader) {
                return Array.from(
                    uploader.querySelectorAll('[data-testid="stFileChipName"]')
                ).map((node) => ({name: String(node.textContent || "").trim()}));
            }

            function acceptedFiles(files) {
                return files.slice(0, MAX_FILES);
            }

            function acceptedIncomingFiles(uploader, files) {
                const existing = renderedFiles(uploader);
                if (!existing.length) return acceptedFiles(files);
                return files.slice(0, Math.max(0, MAX_FILES - existing.length));
            }

            function syncWarning() {
                const uploaders = Array.from(parentDoc.querySelectorAll(UPLOADER_SELECTOR));
                uploaders.forEach((uploader) => {
                    uploader.classList.toggle(
                        WARNING_CLASS,
                        Boolean(parentWindow[WARNING_KEY])
                    );
                    uploader.dataset.costerlySelectionWarning = WARNING_COPY;
                });
            }

            function setWarning(enabled) {
                parentWindow[WARNING_KEY] = enabled;
                syncWarning();
            }

            function clearTerminalResultOnSelection() {
                parentWindow.__costerlyClearPriceSourceTerminalResult?.();
            }

            function replaceFiles(input, files) {
                if (files.length === input.files.length) return;
                const transfer = new DataTransfer();
                files.forEach((file) => transfer.items.add(file));
                input.files = transfer.files;
            }

            function transferWith(files) {
                const transfer = new DataTransfer();
                files.forEach((file) => transfer.items.add(file));
                return transfer;
            }

            function syncMode(uploader, input) {
                const nativeFiles = Array.from(input && input.files || []);
                const files = nativeFiles.length ? nativeFiles : renderedFiles(uploader);
                uploader.classList.toggle(
                    "costerly-single-document-selection",
                    files.length === 1
                );
                for (let count = 1; count <= MAX_FILES; count += 1) {
                    uploader.classList.toggle(`costerly-file-count-${count}`, files.length === count);
                }
                let previewCount = 0;
                const chips = Array.from(uploader.querySelectorAll('[data-testid="stFileChip"]'));
                chips.forEach((chip, index) => {
                    // Streamlit truncates long chip names in the DOM, so the
                    // accepted-file order is the only stable preview identity.
                    const item = FILE_PREVIEWS[index] || {};
                    const dataUri = String(item.data_uri || "");
                    const icon = chip.querySelector(':scope > div:first-child');
                    let preview = icon && icon.querySelector(".costerly-file-preview");
                    if (dataUri && icon) {
                        previewCount += 1;
                        if (!preview) {
                            preview = parentDoc.createElement("img");
                            preview.className = "costerly-file-preview";
                            preview.alt = "File preview";
                            icon.appendChild(preview);
                        }
                        if (preview.src !== dataUri) preview.src = dataUri;
                    } else if (preview) {
                        preview.remove();
                    }
                });
                uploader.classList.toggle(
                    "costerly-has-file-previews",
                    files.length > 0 && previewCount > 0
                );
            }

            function syncAll() {
                let hasFiles = false;
                parentDoc.querySelectorAll(UPLOADER_SELECTOR).forEach((uploader) => {
                    const input = uploader.querySelector("input[type='file']");
                    const nativeFiles = Array.from(input && input.files || []);
                    const chips = renderedFiles(uploader);
                    if (nativeFiles.length || chips.length) hasFiles = true;
                    if (input) syncMode(uploader, input);
                });
                // Streamlit briefly removes both the native FileList and chips
                // while rebuilding the uploader. That transient empty DOM must
                // not erase the warning before the accepted chip is rendered.
                window.clearTimeout(emptyWarningTimer);
                if (!hasFiles && parentWindow[WARNING_KEY]) {
                    emptyWarningTimer = window.setTimeout(() => {
                        const stillHasFiles = Array.from(
                            parentDoc.querySelectorAll(UPLOADER_SELECTOR)
                        ).some((uploader) => {
                            const input = uploader.querySelector("input[type='file']");
                            return Array.from(input && input.files || []).length > 0 ||
                                renderedFiles(uploader).length > 0;
                        });
                        if (!stillHasFiles) setWarning(false);
                    }, 5000);
                }
                syncWarning();
            }

            function handleClick(event) {
                const target = event.target;
                if (!target || !target.closest) return;
                if (!target.closest('[data-testid="stFileChipDeleteBtn"]')) return;
                if (!target.closest(UPLOADER_SELECTOR)) return;
                setWarning(false);
            }

            function handleChange(event) {
                const input = event.target;
                if (!input || !input.matches || !input.matches("input[type='file']")) return;
                const uploader = input.closest(UPLOADER_SELECTOR);
                if (!uploader) return;
                const files = Array.from(input.files || []);
                if (files.length) clearTerminalResultOnSelection();
                const accepted = acceptedIncomingFiles(uploader, files);
                setWarning(files.length > 1 && accepted.length < files.length);
                if (files.length && !accepted.length) {
                    replaceFiles(input, []);
                    event.preventDefault();
                    event.stopImmediatePropagation();
                    syncMode(uploader, input);
                    return;
                }
                replaceFiles(input, accepted);
                syncMode(uploader, input);
            }

            function handleDrop(event) {
                if (event.__costerlyAcceptedPriceSourceDrop) return;
                const target = event.target;
                if (!target || !target.closest) return;
                const uploader = target.closest(UPLOADER_SELECTOR);
                if (!uploader || !event.dataTransfer) return;

                const files = Array.from(event.dataTransfer.files || []);
                if (files.length) clearTerminalResultOnSelection();
                const accepted = acceptedIncomingFiles(uploader, files);
                setWarning(files.length > 1 && accepted.length < files.length);
                if (accepted.length === files.length) return;

                event.preventDefault();
                event.stopImmediatePropagation();

                if (!accepted.length) {
                    syncMode(uploader, uploader.querySelector("input[type='file']"));
                    return;
                }

                const filteredDrop = new DragEvent("drop", {
                    bubbles: true,
                    cancelable: true,
                    dataTransfer: transferWith(accepted),
                });
                Object.defineProperty(filteredDrop, "__costerlyAcceptedPriceSourceDrop", {
                    value: true,
                });
                target.dispatchEvent(filteredDrop);
            }

            parentDoc.addEventListener("change", handleChange, true);
            parentDoc.addEventListener("drop", handleDrop, true);
            parentDoc.addEventListener("click", handleClick, true);
            const observer = new MutationObserver(syncAll);
            observer.observe(parentDoc.body, {childList: true, subtree: true});
            syncAll();

            parentWindow[CLEANUP_KEY] = () => {
                parentDoc.removeEventListener("change", handleChange, true);
                parentDoc.removeEventListener("drop", handleDrop, true);
                parentDoc.removeEventListener("click", handleClick, true);
                window.clearTimeout(emptyWarningTimer);
                observer.disconnect();
                delete parentWindow[CLEANUP_KEY];
            };
        })();
        </script>
        """
    # JSON is embedded in an HTML script, whose parser also recognizes a
    # closing script tag inside a JS string. Preserve the exact filename as
    # data while preventing it from terminating the surrounding script.
    preview_json = json.dumps(file_previews or []).replace("<", "\\u003c")
    markup = markup.replace("__FILE_PREVIEWS__", preview_json)
    if markup_only:
        return markup
    components.html(
        markup,
        height=0,
        width=0,
    )
    return None


def install_price_source_processing_guard() -> None:
    """Show immediate Extract progress while the fragment processes the source."""
    components.html(
        """
        <script>
        (() => {
            const parentWindow = window.parent;
            const parentDoc = parentWindow.document;
            const CLEANUP_KEY = "__costerlyPriceSourceProcessingGuardCleanup";
            const STARTING_KEY = "__costerlyPriceSourceStartPending";
            const STARTING_TIMER_KEY = "__costerlyPriceSourceStartTimer";
            const DEFERRED_TAB_KEY = "__costerlyDeferredPriceSourceTab";
            const REPLAYING_TAB_KEY = "__costerlyReplayingPriceSourceTab";
            const TERMINAL_RESULT_KEY = "__costerlyPriceSourceTerminalResult";

            if (parentWindow[CLEANUP_KEY]) parentWindow[CLEANUP_KEY]();

            function releaseDeferredProfileNavigation() {
                const tab = parentWindow[DEFERRED_TAB_KEY];
                delete parentWindow[DEFERRED_TAB_KEY];
                if (!tab || !tab.isConnected) return;
                parentWindow[REPLAYING_TAB_KEY] = true;
                tab.click();
                parentWindow[REPLAYING_TAB_KEY] = false;
            }

            function removeLiveProgress(card) {
                const progress = card.querySelector(".price-source-live-progress");
                if (progress) progress.remove();
                if (card._costerlyPriceSourceTimer) {
                    parentWindow.clearInterval(card._costerlyPriceSourceTimer);
                    delete card._costerlyPriceSourceTimer;
                }
            }

            function showLiveProgress(card, startedAtMs) {
                const labelText = arguments[2] || "Extracting prices";
                removeLiveProgress(card);
                const progress = parentDoc.createElement("div");
                progress.className = "price-source-live-progress";
                progress.dataset.priceSourceProgressLabel = labelText;
                progress.innerHTML =
                    '<span class="price-source-live-progress-label"></span>' +
                    '<span class="price-source-live-progress-time">0 s elapsed</span>' +
                    '<span class="price-source-live-progress-track"><span></span></span>';
                const buttonContainer = card.querySelector(".st-key-process_price_source");
                if (buttonContainer) {
                    buttonContainer.after(progress);
                } else {
                    card.appendChild(progress);
                }
                const elapsed = progress.querySelector(".price-source-live-progress-time");
                const label = progress.querySelector(".price-source-live-progress-label");
                if (label) label.textContent = labelText;
                const startedAt = Number(startedAtMs) || Date.now();
                const updateElapsed = () => {
                    if (elapsed) {
                        elapsed.textContent = `${Math.max(0, Math.floor((Date.now() - startedAt) / 1000))} s elapsed`;
                    }
                };
                updateElapsed();
                card._costerlyPriceSourceTimer = parentWindow.setInterval(() => {
                    updateElapsed();
                }, 1000);
            }

            function clearStartingTimers() {
                if (parentWindow[STARTING_TIMER_KEY]) {
                    parentWindow.clearTimeout(parentWindow[STARTING_TIMER_KEY]);
                    delete parentWindow[STARTING_TIMER_KEY];
                }
            }

            function clearTerminalResultForNewSelection(event) {
                const input = event.target;
                if (!(input instanceof parentWindow.HTMLInputElement)) return;
                const isFileSelection = input.type === "file"
                    && input.files && input.files.length > 0
                    && input.closest('[class*="st-key-price_source_upload_"]');
                const isUrlSelection = input.type !== "file"
                    && input.value.trim()
                    && input.closest('[class*="st-key-price_source_url_"]');
                if (!isFileSelection && !isUrlSelection) return;
                // File or URL selection, not the Extract click, begins the next user
                // cycle. The visible terminal dashboard must never describe a
                // source the user has already replaced.
                clearTerminalResult();
            }

            function clearTerminalResult() {
                // Streamlit owns the rendered terminal node. Removing it in
                // browser code races React reconciliation and can produce
                // NotFoundError/removeChild. The server selection callback
                // clears its state on the next render.
                parentWindow.sessionStorage.removeItem(TERMINAL_RESULT_KEY);
            }

            parentWindow.__costerlyClearPriceSourceTerminalResult = clearTerminalResult;

            function terminalResultCycle(result) {
                const cycle = Number(result.dataset.processingCycle || "0");
                return Number.isFinite(cycle) ? cycle : 0;
            }

            function currentSelectionCycle(card) {
                const marker = card.querySelector(".price-source-selection-marker");
                const cycle = Number(marker?.dataset.selectionCycle || "0");
                return Number.isFinite(cycle) ? cycle : 0;
            }

            function terminalResultSelectionCycle(result) {
                const cycle = Number(result.dataset.selectionCycle || "0");
                return Number.isFinite(cycle) ? cycle : 0;
            }

            function keepLatestTerminalResult(card) {
                const selectionCycle = currentSelectionCycle(card);
                const results = Array.from(card.querySelectorAll(
                    ".price-source-cycle-result.price-lists-toast-result"
                )).filter((result) => terminalResultSelectionCycle(result) === selectionCycle);
                if (!results.length) return null;
                const latest = results.reduce((newest, result) => (
                    terminalResultCycle(result) >= terminalResultCycle(newest)
                        ? result
                        : newest
                ));
                return latest;
            }

            function syncTerminalResult(card) {
                const visibleResult = keepLatestTerminalResult(card);
                if (visibleResult) {
                    parentWindow.sessionStorage.setItem(
                        TERMINAL_RESULT_KEY,
                        visibleResult.outerHTML
                    );
                    return;
                }
            }

            function resetCompletedState() {
                parentDoc.querySelectorAll(".st-key-price_source_add_card").forEach((card) => {
                    const completeMarker = card.querySelector(
                        ".price-source-processing-complete-marker"
                    );
                    const processingMarker = card.querySelector(
                        ".price-source-processing-marker"
                    );
                    const startRejectedMarker = card.querySelector(
                        ".price-source-start-rejected-marker"
                    );
                    if (startRejectedMarker) {
                        parentWindow[STARTING_KEY] = false;
                        clearStartingTimers();
                        releaseDeferredProfileNavigation();
                        return;
                    }
                    syncTerminalResult(card);
                    if (!completeMarker && processingMarker) {
                        parentWindow[STARTING_KEY] = false;
                        clearStartingTimers();
                        releaseDeferredProfileNavigation();
                        card.classList.add("costerly-price-source-processing");
                        // The observer watches child-list mutations. Creating
                        // or replacing progress on every observation would
                        // trigger itself indefinitely and freeze the browser.
                        // The server marker is stable for one cycle, so build
                        // the live bar once only.
                        const liveProgress = card.querySelector(
                            ".price-source-live-progress"
                        );
                        // Replace the immediate client-only acknowledgement
                        // once the server has accepted the worker.
                        if (
                            !liveProgress
                            || liveProgress.dataset.priceSourceProgressLabel
                                !== "Extracting prices"
                        ) {
                            showLiveProgress(
                                card,
                                processingMarker.dataset.startedAtMs,
                                "Extracting prices"
                            );
                        }
                        return;
                    }
                    if (card.classList.contains("costerly-price-source-processing")) {
                        const startedCycle = card.dataset.costerlyProcessingCycle || "";
                        const completedCycle = completeMarker
                            ? completeMarker.dataset.processingCycle || ""
                            : "";
                        if (!completeMarker || completedCycle === startedCycle) return;
                    }
                    card.classList.remove("costerly-price-source-processing");
                    parentWindow[STARTING_KEY] = false;
                    clearStartingTimers();
                    releaseDeferredProfileNavigation();
                    delete card.dataset.costerlyProcessingCycle;
                    removeLiveProgress(card);
                    const button = card.querySelector(".st-key-process_price_source button");
                    if (!button) return;
                    // Never toggle the native disabled property for this
                    // button. Streamlit owns its event delivery and can drop
                    // an already-dispatched click when the native control is
                    // disabled while its delegated handler is still running.
                    button.removeAttribute("aria-disabled");
                    const label = button.querySelector("p");
                    if (label && label.textContent === "Extracting prices") {
                        label.textContent = "Extract prices";
                    }
                });
            }

            function handleClick(event) {
                const button = event.target.closest(
                    ".st-key-process_price_source button"
                );
                if (!button || button.disabled) return;
                const card = button.closest(".st-key-price_source_add_card");
                if (!card) return;

                // Keep duplicate clicks from queuing a second extraction,
                // without mutating the native button state. This capture
                // listener must leave the first click entirely untouched so
                // Streamlit's delegated handler can submit the server job.
                if (
                    parentWindow[STARTING_KEY] ||
                    card.classList.contains("costerly-price-source-processing")
                ) {
                    event.preventDefault();
                    event.stopPropagation();
                    event.stopImmediatePropagation();
                    return;
                }

                card.querySelectorAll(".price-source-client-start-error").forEach((node) => node.remove());

                const completeMarker = card.querySelector(
                    ".price-source-processing-complete-marker"
                );
                card.dataset.costerlyProcessingCycle = completeMarker
                    ? completeMarker.dataset.processingCycle || ""
                    : "";
                card.classList.add("costerly-price-source-processing");
                // Do not let a Profile-tab click win the race before
                // Streamlit has run the Extract callback and queued its worker.
                // The server marker clears this immediately after submission.
                parentWindow[STARTING_KEY] = true;
                if (parentWindow[STARTING_TIMER_KEY]) {
                    parentWindow.clearTimeout(parentWindow[STARTING_TIMER_KEY]);
                }
                parentWindow[STARTING_TIMER_KEY] = parentWindow.setTimeout(() => {
                    delete parentWindow[STARTING_TIMER_KEY];
                    // A tab switch may wait for the callback handshake, but
                    // it must never be blocked indefinitely by a slow page
                    // rerender. The real worker state remains server-owned.
                    if (parentWindow[STARTING_KEY]) {
                        card.classList.add("costerly-price-source-starting");
                        parentWindow[STARTING_KEY] = false;
                        releaseDeferredProfileNavigation();
                    }
                }, 3000);
                // This listener runs in capture phase, ahead of Streamlit's
                // delegated click handler. Change only presentation after the
                // event turn, never the native disabled property, otherwise
                // Streamlit can discard this very click.
                parentWindow.setTimeout(() => {
                    if (!parentWindow[STARTING_KEY]) return;
                    const label = button.querySelector("p");
                    if (label) label.textContent = "Starting extraction";
                    // This is an honest client-side elapsed indicator, not a
                    // claim that the worker was accepted. Server markers
                    // replace its label when they arrive.
                    if (!card.querySelector(".price-source-live-progress")) {
                        showLiveProgress(card, Date.now(), "Starting extraction");
                    }
                }, 0);
            }

            function preventPrematureProfileNavigation(event) {
                if (parentWindow[REPLAYING_TAB_KEY]) return;
                if (!parentWindow[STARTING_KEY]) return;
                const tab = event.target.closest('[role="tab"]');
                if (!tab) return;
                event.preventDefault();
                event.stopPropagation();
                event.stopImmediatePropagation();
                parentWindow[DEFERRED_TAB_KEY] = tab;
            }

            parentDoc.addEventListener("click", handleClick, true);
            parentDoc.addEventListener("click", preventPrematureProfileNavigation, true);
            parentDoc.addEventListener("change", clearTerminalResultForNewSelection, true);
            parentDoc.addEventListener("input", clearTerminalResultForNewSelection, true);
            const observer = new MutationObserver(resetCompletedState);
            observer.observe(parentDoc.body, {childList: true, subtree: true});
            resetCompletedState();
            parentWindow[CLEANUP_KEY] = () => {
                parentDoc.removeEventListener("click", handleClick, true);
                parentDoc.removeEventListener("click", preventPrematureProfileNavigation, true);
                parentDoc.removeEventListener("change", clearTerminalResultForNewSelection, true);
                parentDoc.removeEventListener("input", clearTerminalResultForNewSelection, true);
                observer.disconnect();
                parentDoc.querySelectorAll(".st-key-price_source_add_card").forEach(removeLiveProgress);
                clearStartingTimers();
                delete parentWindow[STARTING_KEY];
                delete parentWindow[DEFERRED_TAB_KEY];
                delete parentWindow[REPLAYING_TAB_KEY];
                delete parentWindow.__costerlyClearPriceSourceTerminalResult;
                delete parentWindow[CLEANUP_KEY];
            };
        })();
        </script>
        """,
        height=0,
        width=0,
    )


def install_price_source_remove_guard() -> None:
    """Replace the fragile inline source confirmation with a real modal."""
    components.html(
        """
        <script>
        (() => {
            const parentWindow = window.parent;
            const parentDoc = parentWindow.document;
            const CLEANUP_KEY = "__costerlyPriceSourceRemoveGuardCleanup";
            if (parentWindow[CLEANUP_KEY]) parentWindow[CLEANUP_KEY]();

            function closeModal() {
                parentDoc.querySelector(".price-source-remove-modal")?.remove();
            }

            function showConfirmation(button) {
                closeModal();
                const modal = parentDoc.createElement("div");
                modal.className = "price-source-remove-modal";
                modal.innerHTML = (
                    '<div class="price-source-remove-dialog" role="dialog" aria-modal="true" '
                    + 'aria-labelledby="price-source-remove-title">'
                    + '<div id="price-source-remove-title" class="price-source-remove-title">Delete source?</div>'
                    + '<div class="price-source-remove-copy">This permanently deletes the source and all prices that exist only because of it. This cannot be undone.</div>'
                    + '<div class="price-source-remove-actions">'
                    + '<button type="button" class="price-source-remove-action" data-price-source-remove-cancel>Cancel</button>'
                    + '<button type="button" class="price-source-remove-action price-source-remove-action--confirm" data-price-source-remove-confirm>Delete source</button>'
                    + '</div></div>'
                );
                modal.querySelector("[data-price-source-remove-cancel]")
                    .addEventListener("click", closeModal);
                modal.querySelector("[data-price-source-remove-confirm]")
                    .addEventListener("click", () => {
                        closeModal();
                        // The source is already confirmed for deletion. Hide
                        // its row before the Streamlit callback or background
                        // database work begins, so consecutive deletes remain
                        // immediate and visually deterministic.
                        button.closest('[class*="st-key-price_source_row_"]')
                            ?.classList.add("costerly-price-source-pending-delete");
                        parentWindow.sessionStorage.setItem(
                            "costerly-price-source-delete-scroll-y",
                            String(parentWindow.scrollY),
                        );
                        button.dataset.priceSourceRemoveConfirmed = "true";
                        button.click();
                    });
                modal.addEventListener("click", (event) => {
                    if (event.target === modal) closeModal();
                });
                parentDoc.body.appendChild(modal);
                modal.querySelector("[data-price-source-remove-cancel]")?.focus();
            }

            function handleClick(event) {
                const button = event.target.closest('[class*="st-key-delete_price_source_"] button');
                if (!button || button.disabled) return;
                if (button.dataset.priceSourceRemoveConfirmed === "true") {
                    delete button.dataset.priceSourceRemoveConfirmed;
                    return;
                }
                event.preventDefault();
                event.stopPropagation();
                event.stopImmediatePropagation();
                showConfirmation(button);
            }

            parentDoc.addEventListener("click", handleClick, true);
            const savedScrollY = parentWindow.sessionStorage.getItem(
                "costerly-price-source-delete-scroll-y",
            );
            if (savedScrollY !== null) {
                parentWindow.sessionStorage.removeItem(
                    "costerly-price-source-delete-scroll-y",
                );
                parentWindow.requestAnimationFrame(() => {
                    parentWindow.scrollTo({ top: Number(savedScrollY), behavior: "auto" });
                });
            }
            parentWindow[CLEANUP_KEY] = () => {
                parentDoc.removeEventListener("click", handleClick, true);
                closeModal();
                delete parentWindow[CLEANUP_KEY];
            };
        })();
        </script>
        """,
        height=0,
        width=0,
    )


def install_price_source_notice_guard() -> None:
    """Dismiss and expire viewport-level Price Lists confirmations client-side."""
    components.html(
        """
        <script>
        (() => {
            const parentDoc = window.parent.document;
            parentDoc.querySelectorAll(".price-lists-toast:not([data-costerly-toast-bound])")
                .forEach((toast) => {
                    toast.dataset.costerlyToastBound = "true";
                    const dismiss = () => toast.classList.add("costerly-toast-hidden");
                    toast.querySelector("button")?.addEventListener("click", dismiss);
                    const duration = Number(toast.dataset.durationMs || 0);
                    if (duration > 0) window.setTimeout(dismiss, duration);
                });
        })();
        </script>
        """,
        height=0,
        width=0,
    )


def install_company_logo_picker_guard() -> None:
    """Let the full-width Change Logo action open the native logo picker."""
    with st.container(key="company_logo_picker_guard"):
        components.html(
            """
            <script>
            (() => {
                const parentWindow = window.parent;
                const parentDoc = parentWindow.document;
                const CLEANUP_KEY = "__costerlyCompanyLogoPickerGuardCleanup";

                if (parentWindow[CLEANUP_KEY]) parentWindow[CLEANUP_KEY]();

                function handleClick(event) {
                    const button = event.target.closest(
                        ".st-key-save_company_logo button"
                    );
                    if (!button || button.disabled) return;
                    if (!parentDoc.querySelector(".company-logo-change-mode")) return;
                    if (parentDoc.querySelector(".company-logo-pending")) return;

                    const input = parentDoc.querySelector(
                        ".st-key-company_logo_body " +
                        "[data-testid='stFileUploader'] input[type='file']"
                    );
                    if (!input) return;

                    event.preventDefault();
                    event.stopPropagation();
                    event.stopImmediatePropagation();
                    input.click();
                }

                parentDoc.addEventListener("click", handleClick, true);
                parentWindow[CLEANUP_KEY] = () => {
                    parentDoc.removeEventListener("click", handleClick, true);
                    delete parentWindow[CLEANUP_KEY];
                };
            })();
            </script>
            """,
            height=0,
            width=0,
        )
