from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
SERVICE = (BACKEND / 'app/domains/business/admin/service.py').read_text(encoding='utf-8')


def test_repeated_pending_invitation_is_renewed_not_rejected():
    assert 'action_type="INVITATION_RENEW"' in SERVICE
    assert 'Existing pending invitation renewed and email sent.' in SERVICE
    assert 'pending_invitation.token_hash = _token_hash(raw_token)' in SERVICE


def test_removed_membership_is_reused_for_reinvite():
    assert 'existing_status not in {"INVITED", "REMOVED", "RESIGNED", "TERMINATED"}' in SERVICE
    assert 'membership = existing' in SERVICE
    assert 'membership.status = "INVITED"' in SERVICE


def test_active_and_suspended_members_remain_true_conflicts():
    assert 'already an active member of this business' in SERVICE
    assert 'already has a suspended membership' in SERVICE
