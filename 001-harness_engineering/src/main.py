import argparse
import json
import sys
from pathlib import Path

# Ensure `src/` is on sys.path whether run from project root or `src/`
SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from agent import SupportAgent
from evals.evaluator import AssignmentEvaluator
from llm import RuleBasedLLM


def run_demo(agent: SupportAgent) -> None:
    sample_queries = [
        "How do I reset my password?",
        "Summarize ticket 123",
        "Customer is threatening legal action over a data breach on ticket 456",
        "Help me please",
    ]
    for query in sample_queries:
        result = agent.run(query)
        print("=" * 60)
        print(f"Query    : {query}")
        print(f"Skill    : {result['selected_skill']} | Tools: {result['tools_used']} | Escalated: {result['escalated']}")
        print(f"Response :\n{result['response']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Support Operations AI Agent Harness")
    parser.add_argument("--query", type=str, help="Run a single query through the agent.")
    parser.add_argument("--eval", action="store_true", help="Run the full evaluation harness.")
    parser.add_argument("--json", action="store_true", help="Output result as JSON.")
    args = parser.parse_args()

    agent = SupportAgent(llm=RuleBasedLLM())

    if args.eval:
        evaluator = AssignmentEvaluator(agent)
        report = evaluator.evaluate()
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print(evaluator.format_report(report))
        return

    if args.query:
        result = agent.run(args.query)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(f"Skill    : {result['selected_skill']}")
            print(f"Tools    : {result['tools_used']}")
            print(f"Escalated: {result['escalated']}")
            print(f"Response :\n{result['response']}")
        return

    run_demo(agent)


if __name__ == "__main__":
    main()

