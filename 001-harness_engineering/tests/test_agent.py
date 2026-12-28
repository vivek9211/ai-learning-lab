from agent import SupportAgent
from evals.metrics import (
    response_quality_score,
    skill_selection_accuracy,
    tool_usage_accuracy,
)


def test_faq_routing(agent):
    result = agent.run("How do I reset my password?")
    assert result["intent"] == "faq"
    assert result["selected_skill"] == "faq"
    assert "search_kb" in result["tools_used"]
    assert "Settings" in result["response"]
    assert result["escalated"] is False


def test_escalation_routing(agent):
    result = agent.run("Customer is threatening legal action")
    assert result["intent"] == "escalation"
    assert result["selected_skill"] == "escalation"
    assert result["escalated"] is True
    assert "CRITICAL" in result["response"]


def test_summarization_routing(agent):
    result = agent.run("Summarize ticket 123")
    assert result["intent"] == "summarization"
    assert result["selected_skill"] == "summarization"
    assert result["tools_used"] == ["lookup_ticket"]
    assert "dashboard" in result["response"].lower()


def test_escalation_takes_priority_over_ticket_mention(agent):
    result = agent.run("We detected a data breach and unauthorized access on ticket 456")
    assert result["selected_skill"] == "escalation"
    assert result["escalated"] is True
    assert "lookup_ticket" in result["tools_used"]
    assert "[Ticket #456]" in result["citations"]


def test_agent_returns_complete_trace(agent):
    result = agent.run("How do I configure SSO?")
    expected_steps = {
        "intent_classification",
        "skill_selection",
        "skill_execution",
        "response_finalized",
    }
    actual_steps = {entry["step"] for entry in result["trace"]}
    assert expected_steps == actual_steps
    assert result["latency_ms"] >= 0.0
    assert result["query"] == "How do I configure SSO?"


def test_agent_loads_prompts(agent):
    assert "Support Operations AI Agent" in agent.system_prompt
    assert "escalation" in agent.router_prompt.lower()
    assert "summarization" in agent.router_prompt.lower()
    assert "faq" in agent.router_prompt.lower()


def test_agent_extensibility_custom_skill_and_tool():
    class CustomBillingSkill:
        def execute(self, query, tools):
            data = tools["custom_ping"](query)
            return {
                "skill": "billing_custom",
                "response": f"Custom response: {data}",
                "tools_used": ["custom_ping"],
                "tool_outputs": {"custom_ping": data},
                "citations": [],
                "confidence": 0.9,
                "escalated": False,
            }

    agent = SupportAgent(llm=lambda _prompt: "billing_custom")
    agent.register_tool("custom_ping", lambda q: f"pong:{q}")
    agent.register_skill("billing_custom", CustomBillingSkill())

    result = agent.run("check custom billing")
    assert result["selected_skill"] == "billing_custom"
    assert result["tools_used"] == ["custom_ping"]
    assert "pong:check custom billing" in result["response"]


def test_metrics_unit_calculations():
    assert skill_selection_accuracy(["faq", "escalation"], ["faq", "escalation"]) == 1.0
    assert skill_selection_accuracy(["faq", "faq"], ["faq", "escalation"]) == 0.5

    assert tool_usage_accuracy([["search_kb"], []], [["search_kb"], []]) == 1.0
    assert tool_usage_accuracy([["search_kb"]], [["lookup_ticket"]]) == 0.0

    high_score = response_quality_score(
        response="Reset your password in Settings [Source: doc_1 - Password Reset].",
        expected_keywords=["Settings", "password"],
        citations=["[Source: doc_1 - Password Reset]"],
        requires_citation=True,
        expected_escalation=False,
        actual_escalation=False,
    )
    assert high_score == 1.0

    empty_score = response_quality_score("")
    assert empty_score == 0.0


def test_full_evaluation_harness(evaluator):
    report = evaluator.evaluate()
    summary = report["summary"]

    assert summary["total_cases"] >= 15
    assert summary["skill_routing_accuracy"] >= 0.95
    assert summary["tool_usage_accuracy"] >= 0.95
    assert summary["avg_response_quality"] >= 0.90
    assert summary["escalation_accuracy"] >= 0.95
    assert summary["pass_rate"] >= 0.95

    formatted = evaluator.format_report(report)
    assert "Harness AI Evaluation Report" in formatted
    assert "Skill Routing Accuracy" in formatted

