#!/usr/bin/env python3
"""
Unified TikTok Shop Seller & Affiliate Center Browser SDK (`workflows/tt_seller_sdk.py`).

Consolidates the common CDP connection, safe tab lifecycle, onboarding modal dismissal,
Shadow DOM (Stencil/ks-input) value injection, and table-row action clicking so workflows
(WF3/WF5/WF6/WF8/WF9/WF12/WF13/WF14/WF15) share one resilient implementation.
"""
from __future__ import annotations

from contextlib import contextmanager
import time
from typing import Any, Iterator

DEFAULT_DISMISS_BUTTONS = (
    "开始",
    "知道了",
    "以后再说",
    "跳过",
    "关闭",
    "Close",
    "前往商家中心",
    "Explore in Seller Center",
)


@contextmanager
def open_cdp_tab(cdp_port: int = 9223, timeout_ms: int = 12000) -> Iterator[Any]:
    """Connect to an existing logged-in Chrome CDP session and yield an isolated tab.

    Always closes only the tab created by this context manager without disturbing
    other tabs (such as 7x24 WF3 Outreach on CDP 9223).
    """
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{int(cdp_port)}", timeout=timeout_ms)
        ctx = browser.contexts[0]
        page = ctx.new_page()
        try:
            yield page
        finally:
            try:
                page.close()
            except Exception:
                pass


def dismiss_modals(page: Any, labels: tuple[str, ...] = DEFAULT_DISMISS_BUTTONS, wait_ms: int = 500) -> list[str]:
    """Dismiss common TikTok Seller/Affiliate onboarding overlays cleanly."""
    dismissed: list[str] = []
    for lbl in labels:
        try:
            loc = page.get_by_role("button", name=lbl)
            if loc.count() > 0 and loc.first.is_visible():
                loc.first.click(force=True, timeout=1500)
                dismissed.append(lbl)
                page.wait_for_timeout(wait_ms)
        except Exception:
            pass
    return dismissed


def goto_and_settle(page: Any, url: str, wait_ms: int = 4500, timeout_ms: int = 30000, auto_dismiss: bool = True) -> None:
    """Navigate safely, wait for client hydration, and clear any onboarding popups."""
    page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
    page.wait_for_timeout(wait_ms)
    if auto_dismiss:
        dismiss_modals(page)


def scroll_drawers(page: Any, scroll_top: int = 1050) -> int:
    """Scroll open overflow-y drawer/modal containers to bring hidden fields into view."""
    return int(
        page.evaluate(
            """(topVal) => {
                let n = 0;
                document.querySelectorAll('div').forEach(d => {
                    const st = getComputedStyle(d);
                    if ((st.overflowY === 'auto' || st.overflowY === 'scroll')
                        && d.scrollHeight > d.clientHeight + 200
                        && d.clientHeight > 250) {
                        d.scrollTop = topVal;
                        n++;
                    }
                });
                return n;
            }""",
            scroll_top,
        )
        or 0
    )


def scan_shadow_numeric_inputs(
    page: Any,
    min_val: float = 0.0,
    max_val: float = 1e12,
    max_x: int = 900,
) -> list[dict[str, Any]]:
    """Deep-walk Shadow DOM trees (e.g. ks-input / x-input) to find visible numeric inputs."""
    return page.evaluate(
        """([minV, maxV, maxX]) => {
            const out = [];
            function scan(root) {
                for (const el of root.querySelectorAll('*')) {
                    if (el.shadowRoot) scan(el.shadowRoot);
                    if (el.tagName === 'INPUT' && (el.type === 'text' || el.type === 'number' || !el.type)) {
                        const r = el.getBoundingClientRect();
                        if (r.width > 40 && r.height > 15 && r.x < maxX && r.y > 40 && r.y < 850) {
                            const raw = (el.value || '').trim();
                            const clean = raw.replace(/[,\\s]/g, '');
                            if (/^\\d+(\\.\\d+)?$/.test(clean)) {
                                const num = parseFloat(clean);
                                if (num >= minV && num <= maxV) {
                                    out.push({
                                        raw,
                                        num,
                                        x: Math.round(r.x + 35),
                                        y: Math.round(r.y + r.height / 2),
                                        hostTag: root.host ? root.host.tagName : '',
                                    });
                                }
                            }
                        }
                    }
                }
            }
            scan(document);
            return out;
        }""",
        [min_val, max_val, max_x],
    )


def set_shadow_numeric_input(
    page: Any,
    new_value: str,
    min_val: float = 0.0,
    max_val: float = 1e12,
    max_x: int = 900,
) -> dict[str, Any]:
    """Set a numeric value inside an open Shadow DOM input and dispatch composed events."""
    return page.evaluate(
        """([targetStr, minV, maxV, maxX]) => {
            let targetEl = null;
            function scan(root) {
                for (const el of root.querySelectorAll('*')) {
                    if (el.shadowRoot) scan(el.shadowRoot);
                    if (!targetEl && el.tagName === 'INPUT' && (el.type === 'text' || el.type === 'number' || !el.type)) {
                        const r = el.getBoundingClientRect();
                        const clean = (el.value || '').trim().replace(/[,\\s]/g, '');
                        if (r.width > 40 && r.height > 15 && r.x < maxX && r.y > 40 && r.y < 850 && /^\\d+(\\.\\d+)?$/.test(clean)) {
                            const num = parseFloat(clean);
                            if (num >= minV && num <= maxV) targetEl = el;
                        }
                    }
                }
            }
            scan(document);
            if (!targetEl) return {ok: false, error: 'input_not_found'};
            const before = targetEl.value;
            const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
            targetEl.focus();
            setter.call(targetEl, String(targetStr));
            targetEl.dispatchEvent(new Event('input', {bubbles: true, composed: true}));
            targetEl.dispatchEvent(new Event('change', {bubbles: true, composed: true}));
            targetEl.blur();
            return {ok: true, before, after: targetEl.value};
        }""",
        [str(new_value), min_val, max_val, max_x],
    )


def click_row_action(page: Any, row_match: str, action_label: str, max_len: int = 450) -> bool:
    """Locate a row containing `row_match` and mouse-click the `action_label` trigger inside it."""
    js = """([matchSub, actWord, maxLen]) => {
        const rows = Array.from(document.querySelectorAll('tr, [role="row"], div'));
        for (const r of rows) {
            const txt = r.innerText || '';
            if (txt.includes(matchSub) && txt.includes(actWord) && txt.length < maxLen) {
                const els = Array.from(r.querySelectorAll('a, button, span')).filter(e => (e.innerText || '').trim() === actWord);
                if (els.length) {
                    els[0].scrollIntoView({block: 'center'});
                    const rc = els[0].getBoundingClientRect();
                    return {x: rc.x + rc.width / 2, y: rc.y + rc.height / 2};
                }
            }
        }
        return null;
    }"""
    box = page.evaluate(js, [row_match, action_label, max_len])
    if not box:
        return False
    time.sleep(0.3)
    box = page.evaluate(js, [row_match, action_label, max_len])
    if not box:
        return False
    page.mouse.click(box["x"], box["y"])
    return True
