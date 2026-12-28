import re
from typing import Any, Dict, Optional


class BaseLLM:
    """Base interface for LLM backends used by SupportAgent."""

    def classify_intent(self, router_prompt: str, user_query: str) -> str:
        raise NotImplementedError()

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> str:
        raise NotImplementedError()


class RuleBasedLLM(BaseLLM):
    """
    Deterministic, offline LLM implementation for reproducible execution,
    testing, and evaluation without external API dependencies.
    """

    _ESCALATION_PATTERNS = [
        r"\blegal\s+action\b",
        r"\blawsuit\b",
        r"\blawyer\b",
        r"\battorney\b",
        r"\bsue\b",
        r"\bsubpoena\b",
        r"\bdata\s+breach\b",
        r"\bbreach\b",
        r"\bhacked\b",
        r"\bunauthorized\s+access\b",
        r"\bdata\s+leak\b",
        r"\bcompromised\b",
        r"\bransomware\b",
        r"\bsecurity\s+incident\b",
        r"\bgdpr\b",
        r"\bhipaa\b",
        r"\bpii\b",
        r"\bcompliance\s+violation\b",
        r"\boutage\b",
        r"\bproduction\s+down\b",
        r"\bservice\s+down\b",
        r"\bdata\s+loss\b",
        r"\ball\s+users\s+locked\s+out\b",
        r"\bfraud\b",
        r"\bchargeback\b",
        r"\bescalat(?:e|ion)\b",
        r"\bspeak\s+to\s+(?:a\s+)?manager\b",
    ]

    _SUMMARIZATION_PATTERNS = [
        r"\bsummariz(?:e|ation)\b",
        r"\bsummary\b",
        r"\bticket\s*(?:id|number|no\.?)?\s*#?\d+\b",
        r"\bstatus\s+of\s+(?:my\s+)?ticket\b",
        r"\blook\s*up\s+(?:my\s+)?ticket\b",
        r"\bcheck\s+(?:my\s+)?ticket\b",
        r"\bticket\s+details\b",
        r"\bmy\s+ticket\b",
        r"\btkt[-_\s]*\d+\b",
    ]

    def classify_intent(self, router_prompt: str, user_query: str) -> str:
        text = (user_query or "").strip().lower()
        if not text:
            return "faq"

        # Priority 1: High-risk escalation always takes precedence
        for pattern in self._ESCALATION_PATTERNS:
            if re.search(pattern, text):
                return "escalation"

        # Priority 2: Ticket summarization / lookup
        for pattern in self._SUMMARIZATION_PATTERNS:
            if re.search(pattern, text):
                return "summarization"

        # Priority 3: General FAQ / support
        return "faq"

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> str:
        # Return the grounded default response prepared by the skill to guarantee
        # zero hallucination and citation preservation.
        if context and isinstance(context.get("default_response"), str):
            return context["default_response"]
        return user_prompt
