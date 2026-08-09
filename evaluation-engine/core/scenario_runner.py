from typing import Dict, Any, List


class ScenarioRunner:
    """Executes multi-step scenario sequences for complex workflow evaluations."""

    def run_scenario(self, agent_adapter: Any, steps: List[Dict[str, Any]]) -> Dict[str, Any]:
        context = {}
        history = []
        for step in steps:
            inp = step.get("input", "")
            res = agent_adapter.execute(inp, context=context)
            history.append({"step": step.get("name"), "result": res})
            if res.get("output_text"):
                context["last_output"] = res["output_text"]
        return {"scenario_completed": True, "history": history}
