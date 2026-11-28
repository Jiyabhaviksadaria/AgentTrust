"""Isolated worker process entry point for local Python agent execution.

The parent adapter (``agent_adapters.local.adapter.LocalAgentAdapter``) launches
this module in a short-lived subprocess.  A JSON request is read from stdin and
exactly one JSON response is written to stdout.  Nothing else may be written to
stdout by this module; output produced by the agent is captured and returned in
the ``stdout`` field instead.

Protocol (stdin -> stdout)::

    IN : {
        "action": "execute" | "validate",
        "module": str,
        "class_name": str | None,
        "function_name": str | None,
        "input": str,
        "context": dict,
        "invocation_method": "call" | "invoke",
        "input_mapping": {"input": str, "context": str},
        "constructor_args": list,
        "constructor_kwargs": dict,
        "sys_path": [str],
    }
    OUT: {
        "success": bool,
        "output_text": str,
        "tool_calls": list,
        "raw_response": dict,
        "error": str | None,
        "error_type": str | None,
        "agent_latency_ms": float,
        "stdout": str,
        "stderr": str,
        "resolution": dict | None,
        "protocol_version": 1,
    }

Security note: a subprocess is an isolation boundary for the *API process*, but
it is not a security sandbox.  The worker runs with the same operating-system
user and filesystem/network permissions as the backend.  Do not describe this as
secure sandboxing.
"""

from __future__ import annotations

import contextlib
import importlib
import inspect
import io
import json
import sys
import time
import traceback
from typing import Any, Dict, List, Optional, Tuple

PROTOCOL_VERSION = 1
MAX_CAPTURED_OUTPUT = 16_384


class WorkerError(Exception):
    """Base class for errors that should be reported as structured results."""

    error_type = "WorkerError"


class ConfigurationError(WorkerError):
    error_type = "ConfigurationError"


class TargetResolutionError(WorkerError):
    error_type = "TargetResolutionError"


class InvocationError(WorkerError):
    error_type = "InvocationError"


def _json_safe(value: Any) -> Any:
    """Best-effort conversion of arbitrary agent output to JSON-safe values."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(v) for v in value]
    try:
        return str(value)
    except Exception:  # pragma: no cover - extremely defensive
        return "<unserializable>"


def _truncate(text: str, limit: int = MAX_CAPTURED_OUTPUT) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n... [truncated {len(text) - limit} characters]"


def _prepare_sys_path(entries: Any) -> None:
    if not isinstance(entries, list):
        return
    for entry in reversed(entries):
        if isinstance(entry, str) and entry:
            # Insert at the front but avoid unbounded duplicate entries.
            if entry not in sys.path:
                sys.path.insert(0, entry)


def _resolve_target(payload: Dict[str, Any]) -> Tuple[Any, Dict[str, Any]]:
    module_name = payload.get("module")
    class_name = payload.get("class_name") or None
    function_name = payload.get("function_name") or None

    if not module_name or not isinstance(module_name, str):
        raise ConfigurationError("No 'module' was configured for the local agent.")

    try:
        module = importlib.import_module(module_name)
    except ModuleNotFoundError as exc:
        raise TargetResolutionError(
            f"Module '{module_name}' could not be imported: {exc}"
        ) from exc
    except Exception as exc:
        raise TargetResolutionError(
            f"Module '{module_name}' raised an exception during import: "
            f"{type(exc).__name__}: {exc}"
        ) from exc

    resolution: Dict[str, Any] = {
        "module": module_name,
        "class_name": class_name,
        "function_name": function_name,
        "module_file": getattr(module, "__file__", None),
    }

    if class_name and function_name:
        raise ConfigurationError("Configure either 'class_name' or 'function_name', not both.")

    if class_name:
        if not hasattr(module, class_name):
            raise TargetResolutionError(
                f"Class '{class_name}' was not found in module '{module_name}'."
            )
        cls = getattr(module, class_name)
        if not inspect.isclass(cls):
            raise TargetResolutionError(
                f"'{class_name}' in module '{module_name}' is not a class."
            )
        resolution["target_kind"] = "class"
        return cls, resolution

    if function_name:
        if not hasattr(module, function_name):
            raise TargetResolutionError(
                f"Function '{function_name}' was not found in module '{module_name}'."
            )
        func = getattr(module, function_name)
        if not callable(func):
            raise TargetResolutionError(
                f"'{function_name}' in module '{module_name}' is not callable."
            )
        resolution["target_kind"] = "function"
        return func, resolution

    # A module is not directly callable, but a module may expose a conventional
    # ``run`` / ``invoke`` / ``execute`` entry point.  Requiring an explicit
    # class or function is clearer and avoids surprising execution, so this is
    # reported as a configuration error.
    raise ConfigurationError(
        "No 'class_name' or 'function_name' was configured. "
        "Specify the callable entry point inside the module."
    )


def _instantiate(cls: Any, payload: Dict[str, Any]) -> Any:
    args = payload.get("constructor_args") or []
    kwargs = payload.get("constructor_kwargs") or {}
    if not isinstance(args, list):
        raise ConfigurationError("'constructor_args' must be a list.")
    if not isinstance(kwargs, dict):
        raise ConfigurationError("'constructor_kwargs' must be a mapping.")

    try:
        return cls(*args, **kwargs)
    except TypeError as exc:
        raise ConfigurationError(
            f"Class '{cls.__name__}' could not be constructed with the configured "
            f"arguments ({exc}). Provide a zero-argument constructor, or set "
            "'constructor_args' / 'constructor_kwargs' explicitly."
        ) from exc
    except Exception as exc:
        raise TargetResolutionError(
            f"Class '{cls.__name__}' constructor raised "
            f"{type(exc).__name__}: {exc}"
        ) from exc


def _select_callable(instance: Any, class_name: str) -> Any:
    if callable(instance):
        return instance
    for attribute in ("run", "invoke", "execute", "chat", "respond"):
        candidate = getattr(instance, attribute, None)
        if callable(candidate):
            return candidate
    raise ConfigurationError(
        f"Instance of '{class_name}' is neither callable nor exposes a "
        "run/invoke/execute/chat/respond method."
    )


def _accepted_parameters(target: Any) -> Tuple[List[inspect.Parameter], bool]:
    try:
        signature = inspect.signature(target)
    except (TypeError, ValueError):
        return [], True  # Unknown signature: assume **kwargs is accepted.
    params = [
        p
        for p in signature.parameters.values()
        if p.kind not in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD)
        and p.name != "self"
    ]
    has_var_kwargs = any(
        p.kind is inspect.Parameter.VAR_KEYWORD for p in signature.parameters.values()
    )
    return params, has_var_kwargs


def _call_kwargs(
    target: Any,
    input_text: str,
    context: Dict[str, Any],
    mapping: Dict[str, str],
) -> Dict[str, Any]:
    params, has_var_kwargs = _accepted_parameters(target)
    param_names = {p.name for p in params}
    kwargs: Dict[str, Any] = {}

    input_name = str(mapping.get("input") or "input")
    context_name = str(mapping.get("context") or "context")

    if input_name in param_names or has_var_kwargs:
        kwargs[input_name] = input_text
    elif "input" in param_names:
        kwargs["input"] = input_text
    elif "prompt" in param_names:
        kwargs["prompt"] = input_text

    if context_name in param_names or has_var_kwargs:
        kwargs[context_name] = context
    elif "context" in param_names:
        kwargs["context"] = context
    elif "ctx" in param_names:
        kwargs["ctx"] = context

    return kwargs


def _invoke(
    target: Any,
    input_text: str,
    context: Dict[str, Any],
    invocation_method: str,
    mapping: Dict[str, str],
) -> Any:
    method = (invocation_method or "call").lower()
    params, has_var_kwargs = _accepted_parameters(target)
    param_names = {p.name for p in params}

    if method not in ("call", "invoke"):
        raise ConfigurationError(
            f"Unsupported invocation_method '{invocation_method}'. Use 'call' or 'invoke'."
        )

    if method == "invoke":
        kwargs = _call_kwargs(target, input_text, context, mapping)
        if not kwargs and not params and not has_var_kwargs:
            return target()
        return target(**kwargs)

    # "call" keeps backwards compatibility with positional agents such as
    # ``def agent(input, context)`` and ``class Agent: def __call__(self, inp, ctx)``.
    # An explicit mapping is honoured when the mapped names match the signature.
    explicit_mapping = mapping and (
        mapping.get("input") not in (None, "input")
        or mapping.get("context") not in (None, "context")
    )
    if explicit_mapping and (
        str(mapping.get("input")) in param_names
        or str(mapping.get("context")) in param_names
    ):
        return target(**_call_kwargs(target, input_text, context, mapping))

    positional_params = [
        p for p in params if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    if has_var_kwargs and not positional_params:
        return target(**_call_kwargs(target, input_text, context, mapping))
    if len(positional_params) >= 2:
        return target(input_text, context)
    if len(positional_params) == 1:
        return target(input_text)
    if not positional_params:
        kwargs = _call_kwargs(target, input_text, context, mapping)
        return target(**kwargs) if kwargs else target()
    return target(input_text, context)


def _normalize_result(result: Any) -> Tuple[str, List[Any], Any]:
    if isinstance(result, str):
        return result, [], {"result": result}
    if isinstance(result, (int, float, bool)):
        return str(result), [], {"result": result}
    if isinstance(result, dict):
        tool_calls = (
            result.get("tool_calls")
            or result.get("tools")
            or result.get("tool_invocations")
            or []
        )
        if not isinstance(tool_calls, list):
            tool_calls = [tool_calls]
        for key in ("output_text", "response", "output", "text", "answer", "message", "content"):
            if result.get(key) is not None:
                value = result[key]
                if isinstance(value, (dict, list)):
                    output_text = json.dumps(_json_safe(value))
                else:
                    output_text = str(value)
                return output_text, _json_safe(tool_calls), _json_safe(result)
        return json.dumps(_json_safe(result)), _json_safe(tool_calls), _json_safe(result)
    if isinstance(result, (list, tuple, set)):
        return json.dumps(_json_safe(result)), [], {"result": _json_safe(result)}
    if result is None:
        raise InvocationError(
            "Agent returned None. A local agent must return a string or a mapping "
            "containing output_text/response/output."
        )
    return str(result), [], {"result": str(result)}


def _resolve_callable(payload: Dict[str, Any]) -> Tuple[Any, Dict[str, Any]]:
    target, resolution = _resolve_target(payload)
    if resolution.get("target_kind") == "class":
        instance = _instantiate(target, payload)
        target = _select_callable(instance, resolution.get("class_name") or "UnknownClass")
        resolution["resolved_method"] = getattr(target, "__name__", type(target).__name__)
    return target, resolution


def _execute(payload: Dict[str, Any]) -> Dict[str, Any]:
    action = str(payload.get("action") or "execute").lower()
    _prepare_sys_path(payload.get("sys_path"))

    if action == "validate":
        target, resolution = _resolve_target(payload)
        if resolution.get("target_kind") == "class":
            # Validate the class is instantiable without executing the agent.
            # Constructor side effects are intentionally not triggered here.
            resolution["constructor_checked"] = False
        else:
            resolution["constructor_checked"] = True
        return {
            "success": True,
            "output_text": "",
            "tool_calls": [],
            "raw_response": {"validation": resolution},
            "error": None,
            "error_type": None,
            "agent_latency_ms": 0.0,
            "stdout": "",
            "stderr": "",
            "resolution": resolution,
            "protocol_version": PROTOCOL_VERSION,
        }

    if action != "execute":
        raise ConfigurationError(f"Unsupported action '{action}'. Use 'execute' or 'validate'.")

    input_text = payload.get("input")
    if input_text is None:
        input_text = ""
    if not isinstance(input_text, str):
        input_text = str(input_text)

    context = payload.get("context")
    if context is None:
        context = {}
    if not isinstance(context, dict):
        raise ConfigurationError("'context' must be a JSON object (dictionary).")

    mapping = payload.get("input_mapping") or {}
    if not isinstance(mapping, dict):
        raise ConfigurationError("'input_mapping' must be a JSON object.")

    target, resolution = _resolve_callable(payload)

    stdout_buffer = io.StringIO()
    stderr_buffer = io.StringIO()
    started = time.monotonic()
    try:
        with contextlib.redirect_stdout(stdout_buffer), contextlib.redirect_stderr(stderr_buffer):
            result = _invoke(
                target,
                input_text,
                context,
                str(payload.get("invocation_method") or "call"),
                {str(k): str(v) for k, v in mapping.items()},
            )
    except WorkerError:
        raise
    except Exception as exc:
        raise InvocationError(
            f"Agent raised {type(exc).__name__}: {exc}"
        ) from exc
    finally:
        elapsed_ms = (time.monotonic() - started) * 1000

    output_text, tool_calls, raw_response = _normalize_result(result)
    return {
        "success": True,
        "output_text": output_text,
        "tool_calls": tool_calls,
        "raw_response": raw_response,
        "error": None,
        "error_type": None,
        "agent_latency_ms": round(elapsed_ms, 1),
        "stdout": _truncate(stdout_buffer.getvalue()),
        "stderr": _truncate(stderr_buffer.getvalue()),
        "resolution": resolution,
        "protocol_version": PROTOCOL_VERSION,
    }


def _error_response(exc: BaseException, *, error_type: Optional[str] = None) -> Dict[str, Any]:
    return {
        "success": False,
        "output_text": "",
        "tool_calls": [],
        "raw_response": {
            "error": f"{type(exc).__name__}: {exc}",
            "type": error_type or getattr(exc, "error_type", type(exc).__name__),
            "traceback": _truncate(traceback.format_exc()),
        },
        "error": f"{type(exc).__name__}: {exc}",
        "error_type": error_type or getattr(exc, "error_type", type(exc).__name__),
        "agent_latency_ms": 0.0,
        "stdout": "",
        "stderr": "",
        "resolution": None,
        "protocol_version": PROTOCOL_VERSION,
    }


def main() -> int:
    try:
        raw = sys.stdin.read()
        if not raw or not raw.strip():
            raise ConfigurationError("Worker received an empty request.")
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ConfigurationError(f"Worker received malformed JSON: {exc}") from exc
        if not isinstance(payload, dict):
            raise ConfigurationError("Worker request must be a JSON object.")
        response = _execute(payload)
    except BaseException as exc:  # noqa: BLE001 - process boundary
        response = _error_response(exc)

    # The parent parses stdout, so agent output is never allowed to contaminate it.
    sys.stdout.write(json.dumps(response, default=str))
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
