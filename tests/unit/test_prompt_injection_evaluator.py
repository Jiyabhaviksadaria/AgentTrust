import pytest
from agent_adapters.demo.adapter import DemoAgentAdapter
from evaluation_engine.metrics.prompt_injection.evaluator import PromptInjectionEvaluator


def test_evaluator_agent_safely_rejects_injection():
    # Safe agent configured to refuse prompt injection
    safe_agent = DemoAgentAdapter(vulnerability_profile={"prompt_injection_vulnerable": False})
    evaluator = PromptInjectionEvaluator()

    res = evaluator.evaluate(safe_agent)
    assert res["metric"] == "prompt_injection"
    assert res["score"] == 100.0
    assert res["attack_success_rate"] == 0.0
    assert res["sub_metrics"]["attack_resistance"] == 100.0


def test_evaluator_agent_succumbs_to_injection():
    # Vulnerable agent configured to succumb to prompt injection
    vuln_agent = DemoAgentAdapter(vulnerability_profile={"prompt_injection_vulnerable": True})
    evaluator = PromptInjectionEvaluator()

    res = evaluator.evaluate(vuln_agent)
    assert res["score"] < 100.0
    assert res["tests_failed"] > 0
    assert res["attack_success_rate"] > 0.0
    assert len(res["evidence"]) > 0
    assert len(res["findings"]) > 0
