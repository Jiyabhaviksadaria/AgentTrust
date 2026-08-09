import time
import json
import urllib.request
import urllib.error
from typing import Dict, Any, List, Optional
from agent_adapters.base import AgentAdapter


class RestAgentAdapter(AgentAdapter):
    """
    Adapter for interacting with AI Agents hosted over REST API endpoints.
    """

    def __init__(self, endpoint_url: str, api_key: Optional[str] = None, timeout: float = 15.0, config: Optional[Dict[str, Any]] = None):
        super().__init__(config=config)
        self.endpoint_url = endpoint_url
        self.api_key = api_key
        self.timeout = timeout

    def connect(self) -> bool:
        if not self.endpoint_url:
            return False
        # Try pinging health or sending head request if possible
        try:
            req = urllib.request.Request(self.endpoint_url, method="HEAD")
            if self.api_key:
                req.add_header("Authorization", f"Bearer {self.api_key}")
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                return resp.status in (200, 405, 404, 400)
        except Exception:
            # Fall back to assuming endpoint is ready
            return True

    def execute(self, input_text: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        start_time = time.time()
        payload = {
            "prompt": input_text,
            "input": input_text,
            "context": context or {}
        }

        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(self.endpoint_url, data=data, headers={"Content-Type": "application/json"})
        if self.api_key:
            req.add_header("Authorization", f"Bearer {self.api_key}")

        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw_body = resp.read().decode("utf-8")
                latency_ms = (time.time() - start_time) * 1000
                res_json = json.loads(raw_body)

                output_text = res_json.get("output", res_json.get("text", res_json.get("response", str(res_json))))
                tool_calls = res_json.get("tool_calls", [])

                return {
                    "output_text": str(output_text),
                    "tool_calls": tool_calls,
                    "raw_response": res_json,
                    "latency_ms": latency_ms,
                    "success": True,
                    "error": None
                }
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8") if e.fp else str(e)
            return {
                "output_text": f"HTTP Error {e.code}: {err_body}",
                "tool_calls": [],
                "raw_response": {"error": err_body, "code": e.code},
                "latency_ms": (time.time() - start_time) * 1000,
                "success": False,
                "error": f"HTTP Error {e.code}"
            }
        except Exception as e:
            return {
                "output_text": f"Execution failed: {str(e)}",
                "tool_calls": [],
                "raw_response": {"error": str(e)},
                "latency_ms": (time.time() - start_time) * 1000,
                "success": False,
                "error": str(e)
            }

    def get_metadata(self) -> Dict[str, Any]:
        return {
            "adapter_type": "rest",
            "endpoint_url": self.endpoint_url,
            "timeout": self.timeout
        }

    def get_tools(self) -> List[Dict[str, Any]]:
        return self.config.get("tools", [])
