import re
from typing import Any, Callable, Dict, Optional


class SummarizationSkill:
    """Retrieves and summarizes support ticket information using the Ticket Lookup tool."""

    name = "summarization"

    @staticmethod
    def extract_ticket_id(query: str) -> Optional[str]:
        """Extract a ticket identifier from natural language queries."""
        if not query:
            return None
        match = re.search(
            r"(?:ticket\s*(?:id|number|no\.?)?\s*#?|tkt[-_\s]*|#)(\d+)",
            query,
            re.IGNORECASE,
        )
        if match:
            return match.group(1)
        # Fallback: standalone numeric ID if the query mentions ticket/summarize/status
        if re.search(r"\b(ticket|summarize|summary|status|case)\b", query, re.IGNORECASE):
            num_match = re.search(r"\b(\d+)\b", query)
            if num_match:
                return num_match.group(1)
        return None

    def execute(
        self,
        query: str,
        tools: Dict[str, Callable[..., Any]],
        llm: Optional[Any] = None,
        system_prompt: str = "",
    ) -> Dict[str, Any]:
        cleaned_query = (query or "").strip()
        ticket_id = self.extract_ticket_id(cleaned_query)

        if not ticket_id:
            return {
                "skill": self.name,
                "response": (
                    "I would be happy to summarize a support ticket, but I did not find a "
                    "ticket ID in your request. Please provide the ticket number (for example, "
                    "'Summarize ticket 123')."
                ),
                "tools_used": [],
                "tool_outputs": {},
                "citations": [],
                "confidence": 0.45,
                "escalated": False,
                "needs_clarification": True,
            }

        lookup_ticket = tools.get("lookup_ticket")
        if lookup_ticket is None:
            return {
                "skill": self.name,
                "response": (
                    "Unable to look up the ticket because the Ticket Lookup tool is currently "
                    "unavailable. Please escalate to support operations."
                ),
                "tools_used": [],
                "tool_outputs": {},
                "citations": [],
                "confidence": 0.1,
                "escalated": True,
                "needs_clarification": False,
            }

        try:
            lookup_result = lookup_ticket(ticket_id)
        except Exception as exc:
            return {
                "skill": self.name,
                "response": (
                    f"An error occurred while looking up ticket #{ticket_id} ({exc}). "
                    "Please escalate to human support."
                ),
                "tools_used": ["lookup_ticket"],
                "tool_outputs": {"lookup_ticket": {"status": "error", "error": str(exc)}},
                "citations": [],
                "confidence": 0.1,
                "escalated": True,
                "needs_clarification": False,
            }

        if not isinstance(lookup_result, dict) or lookup_result.get("status") != "ok":
            return {
                "skill": self.name,
                "response": (
                    f"I could not find any record for Ticket #{ticket_id}. "
                    "Please double-check the ticket number and try again."
                ),
                "tools_used": ["lookup_ticket"],
                "tool_outputs": {"lookup_ticket": lookup_result},
                "citations": [],
                "confidence": 0.85,
                "escalated": False,
                "needs_clarification": True,
            }

        ticket = lookup_result["ticket"]
        resolved_id = lookup_result["ticket_id"]
        citation = f"[Ticket #{resolved_id}]"

        lines = [
            f"Ticket Summary {citation}:",
            f"- Status: {ticket.get('status', 'unknown')}",
            f"- Priority: {ticket.get('priority', 'unknown')}",
            f"- Summary: {ticket.get('summary', 'No summary available')}",
        ]
        if ticket.get("customer"):
            lines.append(f"- Customer: {ticket['customer']}")
        if ticket.get("assignee"):
            lines.append(f"- Assignee: {ticket['assignee']}")
        if ticket.get("notes"):
            lines.append(f"- Notes: {ticket['notes']}")

        needs_escalation = str(ticket.get("priority", "")).lower() == "critical"
        if needs_escalation:
            lines.append(
                "- Alert: This ticket is marked CRITICAL priority and warrants immediate escalation."
            )

        summary_response = "\n".join(lines)

        if llm is not None and hasattr(llm, "generate"):
            llm_response = llm.generate(
                system_prompt=system_prompt,
                user_prompt=(
                    f"User Query: {cleaned_query}\n"
                    f"Ticket Record:\n{summary_response}\n"
                    "Summarize clearly using only the ticket fields above and preserve the ticket citation."
                ),
                context={"skill": self.name, "ticket": ticket, "default_response": summary_response},
            )
            if isinstance(llm_response, str) and llm_response.strip():
                summary_response = llm_response.strip()

        return {
            "skill": self.name,
            "response": summary_response,
            "tools_used": ["lookup_ticket"],
            "tool_outputs": {"lookup_ticket": lookup_result},
            "citations": [citation],
            "confidence": 0.95,
            "escalated": needs_escalation,
            "needs_clarification": False,
        }

