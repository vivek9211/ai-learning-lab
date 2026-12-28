import sys
from pathlib import Path
import pytest

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from agent import SupportAgent
from evals.evaluator import AssignmentEvaluator
from llm import RuleBasedLLM


@pytest.fixture
def llm():
    return RuleBasedLLM()


@pytest.fixture
def agent(llm):
    return SupportAgent(llm=llm)


@pytest.fixture
def evaluator(agent):
    return AssignmentEvaluator(agent=agent)
