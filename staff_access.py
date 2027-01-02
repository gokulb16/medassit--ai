"""Fail-closed authorization for the single-clinic connected deployment."""
from dataclasses import dataclass
from uuid import UUID

EVENTS = frozenset({
    "staff_login", "queue_access", "visit_access", "vitals_write_requested",
    "brief_translation_requested", "urgent_acknowledgement_requested",
    "release_requested", "slip_list_access", "slip_access",
})

def allowed_ids(value):
    values = value.split(",") if isinstance(value, str) else value
    try:
        if not isinstance(values, (list, tuple)):
            return frozenset()
        return frozenset(str(UUID(str(v).strip())) for v in values if str(v).strip())
    except (ValueError, TypeError, AttributeError):
        return frozenset()

def canonical_id(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None

@dataclass(frozen=True)
class StaffSession:
    actor_id: str
    access_token: str

def login(auth, email, password, allowed):
    if not allowed or not isinstance(email, str) or not email.strip() or not password:
        return None
    try:
        response = auth.sign_in_with_password({"email": email.strip(), "password": password})
        token = response.session.access_token
        actor = canonical_id(response.user.id)
        if not isinstance(token, str) or not token or actor not in allowed:
            return None
        candidate = StaffSession(actor, token)
        return candidate if verify(auth, candidate, allowed) else None
    except Exception:
        return None

def verify(auth, session, allowed):
    """Verify against the Auth service; never trust locally decoded token claims."""
    if not isinstance(session, StaffSession) or session.actor_id not in allowed:
        return False
    try:
        user = auth.get_user(session.access_token).user
        return (canonical_id(user.id) == session.actor_id and
                not getattr(user, "deleted_at", None) and
                not getattr(user, "banned_until", None))
    except Exception:
        return False

def audit(db, actor, event, consultation_id=None):
    """Require a recorded *request* before a privileged operation, not a claim of success."""
    if canonical_id(actor) is None or event not in EVENTS:
        return False
    try:
        response = db.table("medica_audit_events").insert({
            "actor_id": canonical_id(actor), "event_type": event,
            "consultation_id": str(consultation_id) if consultation_id is not None else None,
        }).execute()
        return isinstance(response.data, list) and len(response.data) == 1
    except Exception:
        return False
