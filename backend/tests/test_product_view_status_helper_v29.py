from pathlib import Path


def _js_text() -> str:
    root = Path(__file__).resolve().parents[2]
    return (root / 'frontend' / 'public' / 'legacy' / 'js' / 'ai-explanation.js').read_text(encoding='utf-8')


def test_product_view_uses_explicit_sme_status_helper_alias():
    js = _js_text()
    assert 'status: statusBadge' in js
    assert '${statusBadge(itemStatus)}' in js
    assert '${status(itemStatus)}' not in js


def test_product_view_does_not_call_browser_window_status():
    js = _js_text()
    # A bare status(...) in this file can resolve to window.status in browsers.
    assert 'status(itemStatus)' not in js
