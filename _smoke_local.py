"""Temporary smoke test for local worker + REST adapters (deleted after use)."""

import json
import sys
import time

import sys_import_patch  # noqa: F401
from agent_adapters.local.adapter import LocalAgentAdapter
from agent_adapters.rest.adapter import RestAgentAdapter


class SlowAgent:
    def __init__(self):
        pass

    def __call__(self, inp, ctx=None):
        time.sleep(30)
        return {"output_text": "slow", "tool_calls": []}


ad = LocalAgentAdapter(config={"module": "_smoke_agent_module", "class_name": "EchoAgent", "invocation_method": "call"}, timeout=20.0)
print("local class connect:", ad.connect())
res = ad.execute("hello-worker")
print("local class exec:", res["success"], res.get("output_text"), res.get("error"))

ad2 = LocalAgentAdapter(config={"module": "_smoke_agent_module", "function_name": "echo_function"}, timeout=20.0)
print("local fn connect:", ad2.connect())
res2 = ad2.execute("hello-fn")
print("local fn exec:", res2["success"], res2.get("output_text"))

ad3 = LocalAgentAdapter(config={"module": "definitely_not_a_real_module_xyz", "function_name": "nope"}, timeout=5.0)
print("local bad connect:", ad3.connect())
res3 = ad3.execute("hello")
print("local bad exec:", res3["success"], res3.get("error"))

ad4 = LocalAgentAdapter(agent_func=lambda inp, ctx=None: {"output_text": f"inproc:{inp}", "tool_calls": []}, timeout=5.0)
print("local inproc exec:", ad4.execute("hi")["output_text"])

ad5 = LocalAgentAdapter(config={"module": "_smoke_agent_module", "class_name": "SlowAgent"}, timeout=2.0)
res5 = ad5.execute("slow")
print("local timeout exec:", res5["success"], res5.get("error"))

print("SMOKE2_OK")
