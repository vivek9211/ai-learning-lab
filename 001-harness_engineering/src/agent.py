import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from llm import RuleBasedLLM
from skills.faq_skill import FAQSkill
from skills.escalation_skill import EscalationSkill
from skills.summarization_skill import SummarizationSkill

from tools.knowledge_base import search_kb
from tools.ticket_lookup import lookup_ticket

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


def _load_prompt(filename: str, fallback: str = "") -> str:
    path = PROMPTS_DIR / filename
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    return fallback


class SupportAgent:
    """
    Modular Support Operations AI Agent harness implementing:
    1. Intent classification (via router prompt + LLM)
    2. Skill selection (extensible skill registry)
    3. Tool selection & execution (extensible tool registry)
    4. Grounded response generation (via system prompt + LLM)
    5. Structured execution tracing
    """

    VALID_INTENTS = ("faq", "escalation", "summarization")

    def __init__(
        self,
        llm: Optional[Any] = None,
        skills: Optional[Dict[str, Any]] = None,
        tools: Optional[Dict[str, Callable[..., Any]]] = None,
        low_confidence_threshold: float = 0.5,
    ):
        self.llm = llm if llm is not None else RuleBasedLLM()
        self.low_confidence_threshold = low_confidence_threshold

        self.system_prompt = _load_prompt(
            "system_prompt.md",
            fallback="You are a Support Operations AI Agent. Do not hallucinate.",
        )
        self.router_prompt = _load_prompt(
            "router_prompt.md",
            fallback="Classify the request into faq, escalation, or summarization.",
        )

        self.skills: Dict[str, Any] = (
            dict(skills)
            if skills is not None
            else {
                "faq": FAQSkill(),
                "escalation": EscalationSkill(),
                "summarization": SummarizationSkill(),
            }
        )

        self.tools: Dict[str, Callable[..., Any]] = (
            dict(tools)
            if tools is not None
            else {
                "search_kb": search_kb,
                "lookup_ticket": lookup_ticket,
            }
        )

    def register_skill(self, name: str, skill: Any) -> None:
        """Register or override a skill dynamically for extensibility."""
        self.skills[name.strip().lower()] = skill

    def register_tool(self, name: str, tool_fn: Callable[..., Any]) -> None:
        """Register or override a tool dynamically for extensibility."""
        self.tools[name.strip()] = tool_fn

    def classify_intent(self, user_query: str) -> str:
        """Classify user intent using the configured LLM and router prompt."""
        raw_intent = ""
        if hasattr(self.llm, "classify_intent"):
            raw_intent = self.llm.classify_intent(self.router_prompt, user_query)
        elif callable(self.llm):
            raw_intent = self.llm(f"{self.router_prompt}\n\nUser: {user_query}")
        elif hasattr(self.llm, "generate"):
            raw_intent = self.llm.generate(
                system_prompt=self.router_prompt,
                user_prompt=user_query,
            )

        normalized = str(raw_intent or "").strip().lower().strip(".`'\"")
        if normalized in self.skills:
            return normalized

        # Handle verbose LLM outputs by scanning for a valid skill name
        for candidate in self.skills:
            if candidate in normalized:
                return candidate

        return "faq"

    def run(self, user_query: str) -> Dict[str, Any]:
        """
        Execute the full agent loop and return a structured result with trace data:
        1. Intent classification
        2. Skill selection
        3. Tool selection & execution (inside selected skill)
        4. Response generation & low-confidence guard
        5. Return structured trace data
        """
        start_time = time.perf_counter()
        trace: List[Dict[str, Any]] = []

        if not isinstance(user_query, str):
            user_query = "" if user_query is None else str(user_query)

        # Step 1: Intent classification
        step_start = time.perf_counter()
        intent = self.classify_intent(user_query)
        trace.append(
            {
                "step": "intent_classification",
                "intent": intent,
                "latency_ms": round((time.perf_counter() - step_start) * 1000, 3),
            }
        )

        # Step 2: Skill selection
        step_start = time.perf_counter()
        selected_skill_name = intent if intent in self.skills else "faq"
        skill = self.skills[selected_skill_name]
        trace.append(
            {
                "step": "skill_selection",
                "selected_skill": selected_skill_name,
                "skill_class": type(skill).__name__,
                "latency_ms": round((time.perf_counter() - step_start) * 1000, 3),
            }
        )

        # Step 3 & 4: Tool execution and grounded response generation via selected skill
        step_start = time.perf_counter()
        try:
            skill_result = skill.execute(
                user_query,
                self.tools,
                llm=self.llm,
                system_prompt=self.system_prompt,
            )
        except TypeError:
            # Backward compatibility with custom skills implementing execute(query, tools)
            skill_result = skill.execute(user_query, self.tools)

        trace.append(
            {
                "step": "skill_execution",
                "tools_used": skill_result.get("tools_used", []),
                "citations": skill_result.get("citations", []),
                "confidence": skill_result.get("confidence", 0.0),
                "latency_ms": round((time.perf_counter() - step_start) * 1000, 3),
            }
        )

        # Step 5: Confidence & escalation policy check
        confidence = float(skill_result.get("confidence", 0.0))
        escalated = bool(skill_result.get("escalated", False))
        needs_clarification = bool(skill_result.get("needs_clarification", False))

        if confidence < self.low_confidence_threshold and not needs_clarification:
            escalated = True

        total_latency_ms = round((time.perf_counter() - start_time) * 1000, 3)
        trace.append(
            {
                "step": "response_finalized",
                "escalated": escalated,
                "needs_clarification": needs_clarification,
                "total_latency_ms": total_latency_ms,
            }
        )

        return {
            "query": user_query,
            "intent": intent,
            "selected_skill": selected_skill_name,
            "tools_used": skill_result.get("tools_used", []),
            "tool_outputs": skill_result.get("tool_outputs", {}),
            "response": skill_result.get("response", ""),
            "citations": skill_result.get("citations", []),
            "confidence": confidence,
            "escalated": escalated,
            "needs_clarification": needs_clarification,
            "metadata": skill_result.get("metadata", {}),
            "trace": trace,
            "latency_ms": total_latency_ms,
        }

