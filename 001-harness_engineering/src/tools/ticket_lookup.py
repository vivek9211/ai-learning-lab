import re
from typing import Any, Dict, Optional

MOCK_TICKETS: Dict[str, Dict[str, Any]] = {
    "123": {
        "id": "123",
        "status": "open",
        "priority": "high",
        "summary": "User cannot access dashboard",
        "customer": "Acme Corp",
        "assignee": "Tier-2 Support",
        "created_at": "2026-12-20",
        "notes": "Login succeeds via SSO, but dashboard returns HTTP 403 after role migration.",
    },
    "124": {
        "id": "124",
        "status": "in_progress",
        "priority": "medium",
        "summary": "Invoice PDF download fails in Billing portal",
        "customer": "Globex Inc",
        "assignee": "Billing Ops",
        "created_at": "2026-12-22",
        "notes": "Engineering identified a timeout on PDF generation for multi-page invoices.",
    },
    "125": {
        "id": "125",
        "status": "resolved",
        "priority": "low",
        "summary": "Request to increase API rate limit for staging token",
        "customer": "Initech",
        "assignee": "Developer Support",
        "created_at": "2026-12-18",
        "notes": "Rate limit updated to 500 req/min and verified with customer.",
    },
    "456": {
        "id": "456",
        "status": "open",
        "priority": "critical",
        "summary": "Suspected unauthorized access to admin audit logs",
        "customer": "Umbrella Corp",
        "assignee": "Security Operations",
        "created_at": "2026-12-27",
        "notes": "Anomalous API tokens detected; session revocation in progress.",
    },
}


def _normalize_ticket_id(ticket_id: Any) -> Optional[str]:
    """Normalize inputs like 123, '123', '#123', 'ticket 123', or 'TKT-123' to '123'."""
    if ticket_id is None or isinstance(ticket_id, bool):
        return None
    if isinstance(ticket_id, int):
        return str(ticket_id) if ticket_id >= 0 else None
    if not isinstance(ticket_id, str):
        return None

    cleaned = ticket_id.strip()
    if not cleaned:
        return None

    if cleaned in MOCK_TICKETS:
        return cleaned

    match = re.search(r"(?:ticket\s*#?|tkt[-_\s]*|#)?(\d+)", cleaned, re.IGNORECASE)
    if match:
        return match.group(1)

    return cleaned


def lookup_ticket(
    ticket_id: Any, tickets: Optional[Dict[str, Dict[str, Any]]] = None
) -> Dict[str, Any]:
    """
    Look up a support ticket by ID.

    Returns a structured dictionary:
        {
            "status": "ok" | "not_found" | "error",
            "ticket_id": str | None,
            "ticket": dict | None,
            "error": str | None,
        }
    """
    normalized_id = _normalize_ticket_id(ticket_id)
    if not normalized_id:
        return {
            "status": "error",
            "ticket_id": None,
            "ticket": None,
            "error": "Invalid ticket_id. Please provide a non-empty ticket identifier.",
        }

    store = tickets if tickets is not None else MOCK_TICKETS
    ticket = store.get(normalized_id)

    if ticket is None:
        return {
            "status": "not_found",
            "ticket_id": normalized_id,
            "ticket": None,
            "error": f"Ticket #{normalized_id} was not found.",
        }

    ticket_copy = dict(ticket)
    ticket_copy.setdefault("id", normalized_id)

    return {
        "status": "ok",
        "ticket_id": normalized_id,
        "ticket": ticket_copy,
        "error": None,
    }

