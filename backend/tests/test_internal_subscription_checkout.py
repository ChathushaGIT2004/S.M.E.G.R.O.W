from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_internal_checkout_does_not_send_full_card_or_cvv_to_backend():
    src = (ROOT / "frontend 2/public/legacy/js/subscription.js").read_text()
    assert "card_last4:number.slice(-4)" in src
    complete_call = src[src.index('/complete'):src.index('/complete') + 500]
    assert "cvv" not in complete_call.lower()
    assert "card_number" not in complete_call.lower()


def test_success_screen_mentions_subscription_and_email():
    src = (ROOT / "frontend 2/public/legacy/js/subscription.js").read_text()
    assert "You're subscribed to ${esc(planName)}" in src
    assert "Confirmation email sent to" in src


def test_no_external_payment_callback_router_is_registered():
    main = (ROOT / "backend/app/main.py").read_text()
    assert "public_payhere_router" not in main
    assert "/public/payhere" not in main
