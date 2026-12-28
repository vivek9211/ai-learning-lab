from typing import Any, Callable, Dict, List, Optional


class FAQSkill:
    """Answers general support and product questions using the Knowledge Base tool."""

    name = "faq"

    # Generic vague queries that need clarification rather than guessing
    _AMBIGUOUS_QUERIES = {
        "help",
        "help me",
        "help me please",
        "support",
        "issue",
        "problem",
        "question",
        "hi",
        "hello",
    }

    def execute(
        self,
        query: str,
        tools: Dict[str, Callable[..., Any]],
        llm: Optional[Any] = None,
        system_prompt: str = "",
    ) -> Dict[str, Any]:
        cleaned_query = (query or "").strip()

        if not cleaned_query or cleaned_query.lower().rstrip("?.!") in self._AMBIGUOUS_QUERIES:
            return {
                "skill": self.name,
                "response": (
                    "Could you please share more details about what you need help with? "
                    "For example, are you asking about password resets, SSO setup, MFA, "
                    "billing/invoices, API rate limits, or a specific support ticket?"
                ),
                "tools_used": [],
                "tool_outputs": {},
                "citations": [],
                "confidence": 0.4,
                "escalated": False,
                "needs_clarification": True,
            }

        search_kb = tools.get("search_kb")
        if search_kb is None:
            return {
                "skill": self.name,
                "response": (
                    "I am unable to search the Knowledge Base right now because the search tool "
                    "is unavailable. I recommend escalating this request to a support specialist."
                ),
                "tools_used": [],
                "tool_outputs": {},
                "citations": [],
                "confidence": 0.1,
                "escalated": True,
                "needs_clarification": False,
            }

        try:
            kb_result = search_kb(cleaned_query)
        except Exception as exc:
            return {
                "skill": self.name,
                "response": (
                    f"I encountered an error while searching the Knowledge Base ({exc}). "
                    "Please escalate this inquiry to human support."
                ),
                "tools_used": ["search_kb"],
                "tool_outputs": {"search_kb": {"status": "error", "error": str(exc)}},
                "citations": [],
                "confidence": 0.1,
                "escalated": True,
                "needs_clarification": False,
            }

        results: List[Dict[str, Any]] = kb_result.get("results", []) if isinstance(kb_result, dict) else []

        if kb_result.get("status") != "ok" or not results:
            return {
                "skill": self.name,
                "response": (
                    "I could not find a matching Knowledge Base article for your request, and I "
                    "want to avoid guessing. Could you clarify your question, or would you like "
                    "me to escalate this to our human support team?"
                ),
                "tools_used": ["search_kb"],
                "tool_outputs": {"search_kb": kb_result},
                "citations": [],
                "confidence": 0.25,
                "escalated": True,
                "needs_clarification": True,
            }

        top_doc = results[0]
        citations = [f"[Source: {doc['id']} - {doc['title']}]" for doc in results]

        response_lines = [
            f"Based on our Knowledge Base ({citations[0]}):",
            f"{top_doc['content']}",
        ]
        if len(results) > 1 and results[1].get("score", 0) >= 0.4:
            second = results[1]
            response_lines.append(
                f"Related article ({citations[1]}): {second['content']}"
            )

        grounded_response = "\n".join(response_lines)

        if llm is not None and hasattr(llm, "generate"):
            llm_response = llm.generate(
                system_prompt=system_prompt,
                user_prompt=(
                    f"User Query: {cleaned_query}\n"
                    f"Retrieved Knowledge Base Context:\n{grounded_response}\n"
                    "Answer strictly using the retrieved context and preserve all citations."
                ),
                context={"skill": self.name, "kb_results": results, "default_response": grounded_response},
            )
            if isinstance(llm_response, str) and llm_response.strip():
                grounded_response = llm_response.strip()

        confidence = round(min(0.98, max(0.55, float(top_doc.get("score", 0.7)) + 0.25)), 2)

        return {
            "skill": self.name,
            "response": grounded_response,
            "tools_used": ["search_kb"],
            "tool_outputs": {"search_kb": kb_result},
            "citations": citations,
            "confidence": confidence,
            "escalated": False,
            "needs_clarification": False,
        }

