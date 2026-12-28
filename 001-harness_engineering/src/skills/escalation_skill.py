import re
from typing import Any, Callable, Dict, List, Optional, Tuple


class EscalationSkill:
    """Identifies high-risk support situations and routes them to specialized human teams."""

    name = "escalation"

    _RISK_RULES: List[Tuple[str, str, str, List[str]]] = [
        (
            "security_breach",
            "critical",
            "Security Operations (SecOps)",
            [
                "data breach",
                "breach",
                "hacked",
                "unauthorized access",
                "data leak",
                "compromised",
                "ransomware",
                "security incident",
                "exploit",
            ],
        ),
        (
            "legal_threat",
            "critical",
            "Legal & Compliance",
            [
                "legal action",
                "lawsuit",
                "lawyer",
                "attorney",
                "sue",
                "subpoena",
                "court",
                "litigation",
            ],
        ),
        (
            "compliance_violation",
            "high",
            "Privacy & Compliance",
            [
                "gdpr",
                "hipaa",
                "pii",
                "compliance violation",
                "regulatory",
                "data protection",
            ],
        ),
        (
            "production_outage",
            "critical",
            "Incident Response (SRE)",
            [
                "outage",
                "production down",
                "service down",
                "data loss",
                "all users locked out",
                "critical failure",
                "system down",
            ],
        ),
        (
            "executive_or_billing_risk",
            "high",
            "Tier-2 Support & Account Management",
            [
                "fraud",
                "chargeback",
                "escalate",
                "speak to a manager",
                "speak to manager",
                "cancel enterprise",
                "unacceptable",
            ],
        ),
    ]

    _SEVERITY_RANK = {"low": 1, "medium": 2, "high": 3, "critical": 4}

    def assess_risk(self, query: str) -> Dict[str, Any]:
        """Detect risk categories, matched signals, overall severity, and target team."""
        lowered = (query or "").lower()
        detected_categories: List[str] = []
        matched_signals: List[str] = []
        highest_severity = "medium"
        assigned_team = "Tier-2 Support"

        for category, severity, team, keywords in self._RISK_RULES:
            hits = [kw for kw in keywords if kw in lowered]
            if hits:
                detected_categories.append(category)
                matched_signals.extend(hits)
                if self._SEVERITY_RANK[severity] > self._SEVERITY_RANK[highest_severity]:
                    highest_severity = severity
                    assigned_team = team

        return {
            "severity": highest_severity,
            "risk_categories": detected_categories or ["general_escalation"],
            "matched_signals": matched_signals,
            "assigned_team": assigned_team,
        }

    @staticmethod
    def _extract_ticket_id(query: str) -> Optional[str]:
        match = re.search(r"(?:ticket\s*#?|tkt[-_\s]*|#)(\d+)", query or "", re.IGNORECASE)
        return match.group(1) if match else None

    def execute(
        self,
        query: str,
        tools: Dict[str, Callable[..., Any]],
        llm: Optional[Any] = None,
        system_prompt: str = "",
    ) -> Dict[str, Any]:
        cleaned_query = (query or "").strip()
        risk = self.assess_risk(cleaned_query)

        tools_used: List[str] = []
        tool_outputs: Dict[str, Any] = {}
        citations: List[str] = []
        ticket_context_line = ""

        # If a ticket ID is referenced, attach ticket details for the escalation team
        ticket_id = self._extract_ticket_id(cleaned_query)
        lookup_ticket = tools.get("lookup_ticket")
        if ticket_id and lookup_ticket is not None:
            tools_used.append("lookup_ticket")
            try:
                ticket_res = lookup_ticket(ticket_id)
                tool_outputs["lookup_ticket"] = ticket_res
                if isinstance(ticket_res, dict) and ticket_res.get("status") == "ok":
                    ticket = ticket_res["ticket"]
                    citation = f"[Ticket #{ticket_res['ticket_id']}]"
                    citations.append(citation)
                    ticket_context_line = (
                        f"Referenced Ticket {citation}: Status={ticket.get('status')}, "
                        f"Priority={ticket.get('priority')}, Summary={ticket.get('summary')}."
                    )
            except Exception as exc:
                tool_outputs["lookup_ticket"] = {"status": "error", "error": str(exc)}

        sla = "15 minutes" if risk["severity"] == "critical" else "1 hour"
        categories_text = ", ".join(risk["risk_categories"])

        response_parts = [
            f"ESCALATION TRIGGERED — Severity: {risk['severity'].upper()}.",
            f"Assigned Team: {risk['assigned_team']} (Target Response SLA: {sla}).",
            f"Detected Risk Categories: {categories_text}.",
        ]
        if ticket_context_line:
            response_parts.append(ticket_context_line)
        response_parts.append(
            "Next Steps: A specialist from the assigned team has been alerted and will "
            "take over this case immediately. Please do not take unilateral remediation "
            "steps that could alter audit logs."
        )

        response = "\n".join(response_parts)

        if llm is not None and hasattr(llm, "generate"):
            llm_response = llm.generate(
                system_prompt=system_prompt,
                user_prompt=(
                    f"User Query: {cleaned_query}\n"
                    f"Escalation Details:\n{response}\n"
                    "Produce a calm, clear escalation notice preserving severity, team, and citations."
                ),
                context={"skill": self.name, "risk": risk, "default_response": response},
            )
            if isinstance(llm_response, str) and llm_response.strip():
                response = llm_response.strip()

        confidence = 0.95 if risk["matched_signals"] else 0.75

        return {
            "skill": self.name,
            "response": response,
            "tools_used": tools_used,
            "tool_outputs": tool_outputs,
            "citations": citations,
            "confidence": confidence,
            "escalated": True,
            "needs_clarification": False,
            "metadata": risk,
        }

