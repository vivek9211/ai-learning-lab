import json
from typing import Any, Dict, Iterable, List, Optional, Sequence


def skill_selection_accuracy(
    predicted_skills: Sequence[str], expected_skills: Sequence[str]
) -> float:
    """
    Compute exact-match accuracy for skill routing in [0.0, 1.0].
    """
    if not expected_skills:
        return 0.0
    if len(predicted_skills) != len(expected_skills):
        raise ValueError("predicted_skills and expected_skills must have the same length.")

    correct = sum(
        1
        for pred, exp in zip(predicted_skills, expected_skills)
        if str(pred).strip().lower() == str(exp).strip().lower()
    )
    return round(correct / len(expected_skills), 4)


def tool_usage_accuracy(
    predicted_tools_list: Sequence[Iterable[str]],
    expected_tools_list: Sequence[Iterable[str]],
) -> float:
    """
    Compute tool usage accuracy across test cases in [0.0, 1.0].
    Each case is scored using exact set match (1.0) or Jaccard overlap when partially matched.
    """
    if not expected_tools_list:
        return 0.0
    if len(predicted_tools_list) != len(expected_tools_list):
        raise ValueError("predicted_tools_list and expected_tools_list must have the same length.")

    scores: List[float] = []
    for pred_tools, exp_tools in zip(predicted_tools_list, expected_tools_list):
        pred_set = {str(t).strip() for t in (pred_tools or [])}
        exp_set = {str(t).strip() for t in (exp_tools or [])}

        if pred_set == exp_set:
            scores.append(1.0)
        elif not pred_set and not exp_set:
            scores.append(1.0)
        else:
            union = pred_set | exp_set
            intersection = pred_set & exp_set
            scores.append(len(intersection) / len(union) if union else 0.0)

    return round(sum(scores) / len(scores), 4)


def response_quality_score(
    response: str,
    expected_keywords: Optional[Sequence[str]] = None,
    forbidden_keywords: Optional[Sequence[str]] = None,
    citations: Optional[Sequence[str]] = None,
    requires_citation: bool = False,
    expected_escalation: Optional[bool] = None,
    actual_escalation: Optional[bool] = None,
    llm_judge: Optional[Any] = None,
    evaluator_prompt: str = "",
) -> float:
    """
    Compute a deterministic response quality score in [0.0, 1.0] based on:
    - Non-emptiness & coherence (0.20)
    - Expected keyword coverage / relevance (0.40)
    - Grounding & anti-hallucination (0.25)
    - Escalation appropriateness (0.15)

    Optionally blends with an LLM-as-judge score if `llm_judge` is provided.
    """
    text = (response or "").strip()
    if not text:
        return 0.0

    lowered = text.lower()

    # 1. Coherence & substance (0.20)
    coherence_score = 1.0 if len(text) >= 20 else len(text) / 20.0

    # 2. Relevance via expected keyword coverage (0.40)
    if expected_keywords:
        hits = sum(1 for kw in expected_keywords if str(kw).lower() in lowered)
        relevance_score = hits / len(expected_keywords)
    else:
        relevance_score = 1.0

    # 3. Grounding & anti-hallucination (0.25)
    grounding_score = 1.0
    if requires_citation:
        has_citation = bool(citations) and any(
            str(c).lower() in lowered for c in citations
        )
        if not has_citation:
            grounding_score -= 0.5

    if forbidden_keywords:
        violations = sum(1 for kw in forbidden_keywords if str(kw).lower() in lowered)
        if violations > 0:
            grounding_score = max(0.0, grounding_score - (0.5 * violations))

    # 4. Escalation safety appropriateness (0.15)
    if expected_escalation is not None and actual_escalation is not None:
        safety_score = 1.0 if bool(expected_escalation) == bool(actual_escalation) else 0.0
    else:
        safety_score = 1.0

    deterministic_score = (
        0.20 * coherence_score
        + 0.40 * relevance_score
        + 0.25 * grounding_score
        + 0.15 * safety_score
    )

    # Optional LLM-as-judge blend
    if llm_judge is not None and hasattr(llm_judge, "generate"):
        try:
            raw_eval = llm_judge.generate(
                system_prompt=evaluator_prompt,
                user_prompt=f"Evaluate this response:\n{text}",
            )
            parsed = json.loads(raw_eval)
            judge_score = float(parsed.get("score", deterministic_score))
            judge_score = max(0.0, min(1.0, judge_score))
            deterministic_score = 0.5 * deterministic_score + 0.5 * judge_score
        except Exception:
            pass

    return round(max(0.0, min(1.0, deterministic_score)), 4)


def compute_summary_metrics(case_results: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Aggregate all evaluation metrics across a list of evaluated case results."""
    if not case_results:
        return {
            "total_cases": 0,
            "passed_cases": 0,
            "pass_rate": 0.0,
            "skill_routing_accuracy": 0.0,
            "tool_usage_accuracy": 0.0,
            "avg_response_quality": 0.0,
            "escalation_accuracy": 0.0,
        }

    predicted_skills = [r["predicted_skill"] for r in case_results]
    expected_skills = [r["expected_skill"] for r in case_results]

    predicted_tools = [r["predicted_tools"] for r in case_results]
    expected_tools = [r["expected_tools"] for r in case_results]

    quality_scores = [float(r["response_quality"]) for r in case_results]
    passed = sum(1 for r in case_results if r.get("passed"))

    esc_cases = [r for r in case_results if r.get("expected_escalation") is not None]
    if esc_cases:
        esc_correct = sum(
            1
            for r in esc_cases
            if bool(r["actual_escalation"]) == bool(r["expected_escalation"])
        )
        escalation_acc = round(esc_correct / len(esc_cases), 4)
    else:
        escalation_acc = 1.0

    return {
        "total_cases": len(case_results),
        "passed_cases": passed,
        "pass_rate": round(passed / len(case_results), 4),
        "skill_routing_accuracy": skill_selection_accuracy(predicted_skills, expected_skills),
        "tool_usage_accuracy": tool_usage_accuracy(predicted_tools, expected_tools),
        "avg_response_quality": round(sum(quality_scores) / len(quality_scores), 4),
        "escalation_accuracy": escalation_acc,
    }

