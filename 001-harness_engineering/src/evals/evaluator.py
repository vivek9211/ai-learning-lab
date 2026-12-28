import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from evals.metrics import (
    compute_summary_metrics,
    response_quality_score,
    tool_usage_accuracy,
)

DEFAULT_DATASET_PATH = Path(__file__).resolve().parent / "datasets" / "test_cases.json"
DEFAULT_EVALUATOR_PROMPT_PATH = (
    Path(__file__).resolve().parent.parent / "prompts" / "evaluator_prompt.md"
)


class AssignmentEvaluator:
    """
    Reproducible evaluation harness measuring:
    - Skill Routing Accuracy
    - Tool Usage Accuracy
    - Response Quality
    - Escalation Appropriateness
    """

    def __init__(
        self,
        agent: Any,
        dataset_path: Optional[Union[str, Path]] = None,
        llm_judge: Optional[Any] = None,
        quality_threshold: float = 0.75,
    ):
        self.agent = agent
        self.dataset_path = Path(dataset_path) if dataset_path else DEFAULT_DATASET_PATH
        self.llm_judge = llm_judge
        self.quality_threshold = quality_threshold
        self.evaluator_prompt = (
            DEFAULT_EVALUATOR_PROMPT_PATH.read_text(encoding="utf-8").strip()
            if DEFAULT_EVALUATOR_PROMPT_PATH.exists()
            else "Evaluate the quality of the response."
        )

    def load_dataset(self) -> List[Dict[str, Any]]:
        with self.dataset_path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, list):
            raise ValueError("Evaluation dataset must be a JSON array of test cases.")
        return data

    def evaluate_case(self, case: Dict[str, Any], index: int = 0) -> Dict[str, Any]:
        query = case["input"]
        expected_skill = case["expected_skill"]
        expected_tools = case.get("expected_tools")
        if expected_tools is None:
            # Sensible default if dataset only specifies expected_skill
            default_tool_map = {
                "faq": ["search_kb"],
                "summarization": ["lookup_ticket"],
                "escalation": [],
            }
            expected_tools = default_tool_map.get(expected_skill, [])

        expected_keywords = case.get("expected_keywords", [])
        forbidden_keywords = case.get("forbidden_keywords", [])
        expected_escalation = case.get("should_escalate")

        result = self.agent.run(query)

        predicted_skill = result.get("selected_skill", "")
        predicted_tools = result.get("tools_used", [])
        response = result.get("response", "")
        citations = result.get("citations", [])
        actual_escalation = result.get("escalated", False)

        skill_match = predicted_skill.strip().lower() == expected_skill.strip().lower()
        tool_score = tool_usage_accuracy([predicted_tools], [expected_tools])
        tool_match = tool_score == 1.0

        # Citations are required whenever a tool returned status == "ok"
        tool_outputs = result.get("tool_outputs", {})
        requires_citation = any(
            isinstance(out, dict) and out.get("status") == "ok"
            for out in tool_outputs.values()
        )

        quality = response_quality_score(
            response=response,
            expected_keywords=expected_keywords,
            forbidden_keywords=forbidden_keywords,
            citations=citations,
            requires_citation=requires_citation,
            expected_escalation=expected_escalation,
            actual_escalation=actual_escalation,
            llm_judge=self.llm_judge,
            evaluator_prompt=self.evaluator_prompt,
        )

        passed = skill_match and tool_match and (quality >= self.quality_threshold)

        return {
            "id": case.get("id", f"case_{index + 1}"),
            "category": case.get("category", "general"),
            "input": query,
            "expected_skill": expected_skill,
            "predicted_skill": predicted_skill,
            "skill_match": skill_match,
            "expected_tools": list(expected_tools),
            "predicted_tools": list(predicted_tools),
            "tool_match": tool_match,
            "tool_score": tool_score,
            "expected_escalation": expected_escalation,
            "actual_escalation": actual_escalation,
            "response_quality": quality,
            "response": response,
            "citations": citations,
            "latency_ms": result.get("latency_ms", 0.0),
            "passed": passed,
        }

    def evaluate(self, dataset: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        cases = dataset if dataset is not None else self.load_dataset()
        case_results = [self.evaluate_case(case, idx) for idx, case in enumerate(cases)]
        summary = compute_summary_metrics(case_results)

        return {
            "summary": summary,
            "results": case_results,
        }

    @staticmethod
    def format_report(report: Dict[str, Any]) -> str:
        summary = report["summary"]
        lines = [
            "=== Harness AI Evaluation Report ===",
            f"Total Cases           : {summary['total_cases']}",
            f"Passed Cases          : {summary['passed_cases']} ({summary['pass_rate'] * 100:.1f}%)",
            f"Skill Routing Accuracy: {summary['skill_routing_accuracy'] * 100:.1f}%",
            f"Tool Usage Accuracy   : {summary['tool_usage_accuracy'] * 100:.1f}%",
            f"Avg Response Quality  : {summary['avg_response_quality']:.3f}",
            f"Escalation Accuracy   : {summary['escalation_accuracy'] * 100:.1f}%",
            "------------------------------------",
        ]
        for r in report["results"]:
            status = "PASS" if r["passed"] else "FAIL"
            lines.append(
                f"[{status}] {r['id']} | skill={r['predicted_skill']}/{r['expected_skill']} "
                f"| tools={r['predicted_tools']} | quality={r['response_quality']:.2f}"
            )
        return "\n".join(lines)

    @staticmethod
    def save_report(report: Dict[str, Any], output_path: Union[str, Path]) -> Path:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return path

