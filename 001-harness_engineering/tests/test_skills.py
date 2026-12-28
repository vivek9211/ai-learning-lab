from skills.escalation_skill import EscalationSkill
from skills.faq_skill import FAQSkill
from skills.summarization_skill import SummarizationSkill
from tools.knowledge_base import search_kb
from tools.ticket_lookup import lookup_ticket


TOOLS = {
    "search_kb": search_kb,
    "lookup_ticket": lookup_ticket,
}


class TestFAQSkill:
    def test_faq_grounded_response_with_citation(self):
        skill = FAQSkill()
        result = skill.execute("How do I reset my password?", TOOLS)

        assert result["skill"] == "faq"
        assert result["tools_used"] == ["search_kb"]
        assert result["escalated"] is False
        assert result["confidence"] >= 0.6
        assert any("doc_1" in c for c in result["citations"])
        assert "Settings" in result["response"]
        assert "[Source: doc_1 - Password Reset]" in result["response"]

    def test_faq_handles_ambiguous_query(self):
        skill = FAQSkill()
        result = skill.execute("Help me please", TOOLS)

        assert result["tools_used"] == []
        assert result["needs_clarification"] is True
        assert result["escalated"] is False
        assert "more details" in result["response"].lower()

    def test_faq_no_hallucination_when_kb_misses(self):
        skill = FAQSkill()
        result = skill.execute("What is the secret CEO discount code?", TOOLS)

        assert result["tools_used"] == ["search_kb"]
        assert result["citations"] == []
        assert result["escalated"] is True
        assert "could not find" in result["response"].lower()

    def test_faq_handles_missing_tool_gracefully(self):
        skill = FAQSkill()
        result = skill.execute("How do I reset my password?", {})

        assert result["escalated"] is True
        assert result["confidence"] < 0.5
        assert "unavailable" in result["response"].lower()

    def test_faq_handles_tool_exception_gracefully(self):
        def broken_kb(_query):
            raise RuntimeError("KB backend offline")

        skill = FAQSkill()
        result = skill.execute("How do I reset my password?", {"search_kb": broken_kb})

        assert result["tools_used"] == ["search_kb"]
        assert result["escalated"] is True
        assert "error" in result["response"].lower()


class TestEscalationSkill:
    def test_escalation_legal_threat(self):
        skill = EscalationSkill()
        result = skill.execute("Customer is threatening legal action", TOOLS)

        assert result["skill"] == "escalation"
        assert result["escalated"] is True
        assert result["metadata"]["severity"] == "critical"
        assert "legal_threat" in result["metadata"]["risk_categories"]
        assert "Legal" in result["metadata"]["assigned_team"]
        assert result["tools_used"] == []

    def test_escalation_security_breach_with_ticket_context(self):
        skill = EscalationSkill()
        result = skill.execute(
            "Possible data breach and unauthorized access on ticket 456", TOOLS
        )

        assert result["escalated"] is True
        assert result["metadata"]["severity"] == "critical"
        assert "security_breach" in result["metadata"]["risk_categories"]
        assert result["tools_used"] == ["lookup_ticket"]
        assert "[Ticket #456]" in result["citations"]
        assert "456" in result["response"]

    def test_escalation_production_outage(self):
        skill = EscalationSkill()
        result = skill.execute("Production down and all users locked out", TOOLS)

        assert result["escalated"] is True
        assert result["metadata"]["severity"] == "critical"
        assert "production_outage" in result["metadata"]["risk_categories"]
        assert "Incident Response" in result["metadata"]["assigned_team"]


class TestSummarizationSkill:
    def test_summarization_existing_ticket(self):
        skill = SummarizationSkill()
        result = skill.execute("Summarize ticket 123", TOOLS)

        assert result["skill"] == "summarization"
        assert result["tools_used"] == ["lookup_ticket"]
        assert result["citations"] == ["[Ticket #123]"]
        assert "open" in result["response"].lower()
        assert "high" in result["response"].lower()
        assert "dashboard" in result["response"].lower()
        assert result["escalated"] is False

    def test_summarization_critical_ticket_flags_escalation(self):
        skill = SummarizationSkill()
        result = skill.execute("Summarize ticket #456", TOOLS)

        assert result["tools_used"] == ["lookup_ticket"]
        assert result["escalated"] is True
        assert "critical" in result["response"].lower()

    def test_summarization_missing_ticket_id_asks_clarification(self):
        skill = SummarizationSkill()
        result = skill.execute("Summarize my ticket please", TOOLS)

        assert result["tools_used"] == []
        assert result["needs_clarification"] is True
        assert "ticket" in result["response"].lower()

    def test_summarization_not_found_ticket(self):
        skill = SummarizationSkill()
        result = skill.execute("Summarize ticket 999", TOOLS)

        assert result["tools_used"] == ["lookup_ticket"]
        assert result["citations"] == []
        assert "could not find" in result["response"].lower()
        assert "999" in result["response"]

    def test_summarization_handles_missing_tool(self):
        skill = SummarizationSkill()
        result = skill.execute("Summarize ticket 123", {})

        assert result["escalated"] is True
        assert "unavailable" in result["response"].lower()
