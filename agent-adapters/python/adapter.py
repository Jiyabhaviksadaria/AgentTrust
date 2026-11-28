"""Adapter for explicitly configured Python agent entry points.

This is a thin specialization of :class:`LocalAgentAdapter` with a clearer name
for the API/frontend.  All execution still happens in the local worker
subprocess; target modules are never imported into the API process.
"""

from typing import Any, Dict, List, Optional

from agent_adapters.local.adapter import LocalAgentAdapter


class PythonAgentAdapter(LocalAgentAdapter):
    """Adapter for a Python module/class/function agent entry point.

    Required configuration:
        - ``module``: dotted import path of the module containing the agent.
        - ``class_name`` OR ``function_name``: the callable target in that module.

    Optional configuration:
        - ``input_mapping``: logical input/context keys mapped to parameter names.
        - ``invocation_method``: ``call`` (positional, default) or ``invoke``.
        - ``constructor_args`` / ``constructor_kwargs`` for class agents.
        - ``timeout`` (seconds), ``python_path``/``module_paths``,
          ``working_directory``.

    Execution is performed in the isolated worker subprocess.  A subprocess is
    not a complete security sandbox; it does not restrict filesystem or network
    access beyond normal OS user permissions.
    """

    def __init__(
        self,
        module: str,
        class_name: Optional[str] = None,
        function_name: Optional[str] = None,
        input_mapping: Optional[Dict[str, str]] = None,
        invocation_method: str = "call",
        timeout: float = 30.0,
        config: Optional[Dict[str, Any]] = None,
        tools: Optional[List] = None,
        constructor_args: Optional[List[Any]] = None,
        constructor_kwargs: Optional[Dict[str, Any]] = None,
        python_path: Optional[List[str]] = None,
        working_directory: Optional[str] = None,
    ):
        resolved_config = dict(config or {})
        resolved_config.update({
            "module": module,
            "class_name": class_name,
            "function_name": function_name,
            "input_mapping": input_mapping or {"input": "input", "context": "context"},
            "invocation_method": invocation_method,
        })
        if constructor_args is not None:
            resolved_config["constructor_args"] = constructor_args
        if constructor_kwargs is not None:
            resolved_config["constructor_kwargs"] = constructor_kwargs
        if python_path is not None:
            resolved_config["python_path"] = python_path
        if working_directory is not None:
            resolved_config["working_directory"] = working_directory
        super().__init__(agent_func=None, tools=tools, config=resolved_config, timeout=timeout)

    # ------------------------------------------------------------------
    # Safe validation (no target code is imported into this process)
    # ------------------------------------------------------------------
    def analyze_module(self) -> Dict[str, Any]:
        """Validates module/entry-point resolution inside the worker subprocess."""
        result: Dict[str, Any] = {
            "module_resolvable": False,
            "class_found": False,
            "function_found": False,
            "error": None,
        }
        if not self.module_name:
            result["error"] = "No module configured"
            return result
        try:
            response = self._run_worker(self._payload("validate"))
            resolution = response.get("resolution") or {}
            result["module_resolvable"] = bool(response.get("success"))
            result["module_file"] = resolution.get("module_file")
            result["class_found"] = resolution.get("target_kind") == "class"
            result["function_found"] = resolution.get("target_kind") == "function"
            result["constructor_checked"] = resolution.get("constructor_checked", False)
            if not response.get("success"):
                result["error"] = response.get("error")
            return result
        except Exception as exc:
            result["error"] = str(exc)
            return result

    # ------------------------------------------------------------------
    # Introspection
    # ------------------------------------------------------------------
    def get_metadata(self) -> Dict[str, Any]:
        meta = super().get_metadata()
        meta.update({
            "adapter_type": "python",
            "module": self.module_name,
            "class_name": self.class_name,
            "function_name": self.function_name,
        })
        return meta
