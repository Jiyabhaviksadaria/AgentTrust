"""Local Python agent adapter.

Entry points configured as ``module`` + ``class_name`` / ``function_name`` are
executed in a short-lived worker subprocess.  The worker is never the API
process, which prevents accidental in-process execution of user-supplied agent
code.  A subprocess is **not** a complete security sandbox: it runs with the
same OS user and permissions as the backend.  See ``docs/security-limitations``
in the project notes and the class docstring for details.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from agent_adapters.base import AgentAdapter

PROJECT_ROOT = str(Path(__file__).resolve().parents[2])
WORKER_MODULE = "agent_adapters.local.worker"
MAX_WORKER_STDERR = 8_000


class LocalAgentAdapter(AgentAdapter):
    """Adapter for executing local Python agents through an isolated worker.

    Configuration keys
    ------------------
    module:
        Dotted import path of the module containing the agent.
    class_name / function_name:
        Exactly one callable entry point inside ``module``.  A class must be
        constructible with no arguments unless ``constructor_args`` /
        ``constructor_kwargs`` are supplied.  A class instance may be callable
        or expose ``run``, ``invoke``, ``execute``, ``chat`` or ``respond``.
    input_mapping:
        Optional mapping of the logical keys ``input`` and ``context`` to the
        parameter names accepted by the agent, for example
        ``{"input": "prompt", "context": "state"}``.
    invocation_method:
        ``call`` (default, positional backwards-compatible) or ``invoke``
        (keyword arguments).
    constructor_args / constructor_kwargs:
        Optional arguments passed to a class constructor.
    python_path / module_paths:
        Extra directories placed on the worker's ``PYTHONPATH``.
    working_directory:
        Working directory for the worker process.
    timeout:
        Wall-clock timeout in seconds (also settable via the constructor).

    The trusted in-process ``agent_func`` mode is retained for tests and for
    explicitly trusted local callables.  It must not be used for user-supplied
    code.
    """

    DEFAULT_TIMEOUT: float = 30.0

    def __init__(
        self,
        agent_func: Optional[Any] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        config: Optional[Dict[str, Any]] = None,
        timeout: float = DEFAULT_TIMEOUT,
    ):
        super().__init__(config=config or {})
        self.agent_func = agent_func
        self.tools = list(tools or [])
        cfg = self.config or {}
        configured_timeout = cfg.get("timeout", timeout)
        try:
            self.timeout = float(configured_timeout if configured_timeout is not None else timeout)
        except (TypeError, ValueError):
            self.timeout = float(timeout)
        if self.timeout <= 0:
            self.timeout = float(self.DEFAULT_TIMEOUT)

        self.module_name = cfg.get("module")
        self.class_name = cfg.get("class_name")
        # Both names are accepted because older callers used "function".
        self.function_name = cfg.get("function_name") or cfg.get("function")
        self.input_mapping = cfg.get("input_mapping") or {"input": "input", "context": "context"}
        if not isinstance(self.input_mapping, dict):
            self.input_mapping = {"input": "input", "context": "context"}
        self.invocation_method = str(cfg.get("invocation_method") or "call").lower()
        self.constructor_args = cfg.get("constructor_args") or []
        self.constructor_kwargs = cfg.get("constructor_kwargs") or {}
        self.extra_python_paths = self._coerce_paths(
            cfg.get("python_path") or cfg.get("module_paths") or []
        )
        self.working_directory = cfg.get("working_directory") or PROJECT_ROOT
        self._active_process: Optional[subprocess.Popen] = None

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _coerce_paths(value: Any) -> List[str]:
        if isinstance(value, str):
            return [value]
        if isinstance(value, (list, tuple)):
            return [str(item) for item in value if item]
        return []

    def _worker_environment(self) -> Dict[str, str]:
        env = os.environ.copy()
        paths = [PROJECT_ROOT, *self.extra_python_paths]
        existing = env.get("PYTHONPATH")
        if existing:
            paths.append(existing)
        # De-duplicate while preserving order.
        seen = set()
        ordered = []
        for path in paths:
            if path and path not in seen:
                seen.add(path)
                ordered.append(path)
        env["PYTHONPATH"] = os.pathsep.join(ordered)
        env.setdefault("PYTHONIOENCODING", "utf-8")
        return env

    def _payload(self, action: str, input_text: str = "", context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return {
            "action": action,
            "module": self.module_name,
            "class_name": self.class_name,
            "function_name": self.function_name,
            "input": input_text,
            "context": context or {},
            "invocation_method": self.invocation_method,
            "input_mapping": self.input_mapping,
            "constructor_args": self.constructor_args,
            "constructor_kwargs": self.constructor_kwargs,
            "sys_path": [PROJECT_ROOT, *self.extra_python_paths],
        }

    def _terminate_process(self, proc: subprocess.Popen) -> None:
        """Terminate the worker and any children it spawned."""
        if proc.poll() is not None:
            return
        try:
            if os.name == "nt":
                # /T kills the whole tree, which matters for agents that spawn
                # helper processes.
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=10,
                    check=False,
                )
            else:
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    proc.kill()
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        finally:
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
            self._active_process = None

    def _run_worker(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Run one worker request and return its parsed JSON response.

        Raises ``WorkerTimeout`` / ``WorkerProcessError`` for protocol-level
        failures.  Agent-level failures are returned in the JSON response with
        ``success: false``.
        """
        command = [sys.executable, "-u", "-m", WORKER_MODULE]
        popen_kwargs: Dict[str, Any] = {
            "stdin": subprocess.PIPE,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "cwd": self.working_directory,
            "env": self._worker_environment(),
        }
        if os.name == "nt":
            popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        else:
            popen_kwargs["start_new_session"] = True

        proc = subprocess.Popen(command, **popen_kwargs)
        self._active_process = proc
        request = json.dumps(payload, default=str)
        try:
            out, err = proc.communicate(request, timeout=self.timeout)
        except subprocess.TimeoutExpired:
            self._terminate_process(proc)
            try:
                out, err = proc.communicate(timeout=2)
            except Exception:
                out, err = "", ""
            raise WorkerTimeout(
                f"Local agent worker timed out after {self.timeout:g} seconds."
            )
        finally:
            self._active_process = None

        stdout = out or ""
        stderr = err or ""
        parsed: Optional[Dict[str, Any]] = None
        if stdout.strip():
            try:
                candidate = json.loads(stdout)
                if isinstance(candidate, dict):
                    parsed = candidate
            except json.JSONDecodeError:
                parsed = None

        if proc.returncode != 0 and parsed is None:
            raise WorkerProcessError(
                f"Worker process exited with code {proc.returncode}: "
                f"{(stderr or stdout).strip()[:MAX_WORKER_STDERR]}"
            )
        if parsed is None:
            raise WorkerProcessError(
                "Worker returned invalid JSON. "
                f"stdout={stdout.strip()[:1000]!r} stderr={stderr.strip()[:1000]!r}"
            )
        parsed["_worker_stderr"] = stderr[:MAX_WORKER_STDERR]
        parsed["_worker_returncode"] = proc.returncode
        return parsed

    # ------------------------------------------------------------------
    # Connection / validation
    # ------------------------------------------------------------------
    def connect(self) -> bool:
        if self.agent_func is not None and not self.module_name:
            return callable(self.agent_func)
        if not self.module_name:
            return False
        try:
            response = self._run_worker(self._payload("validate"))
            self._connected = bool(response.get("success"))
            return self._connected
        except Exception:
            self._connected = False
            return False

    def disconnect(self) -> None:
        """Terminate any active worker process. Safe to call repeatedly."""
        self.cleanup()
        self._connected = False

    def health_check(self) -> Dict[str, Any]:
        """Return structured health diagnostics via a lightweight worker validate."""
        start = time.monotonic()
        if self.agent_func is not None and not self.module_name:
            ok = callable(self.agent_func)
            self._connected = ok
            return {
                "healthy": ok,
                "latency_ms": round((time.monotonic() - start) * 1000, 1),
                "error": None if ok else "agent_func is not callable",
                "provider": "local",
                "model": self.function_name or self.module_name,
                "details": {"mode": "in-process", "module": self.module_name},
            }
        if not self.module_name:
            self._connected = False
            return {
                "healthy": False,
                "latency_ms": round((time.monotonic() - start) * 1000, 1),
                "error": "No module configured for local/Python agent.",
                "provider": "local",
                "model": None,
                "details": {"module": None},
            }
        try:
            response = self._run_worker(self._payload("validate"))
            ok = bool(response.get("success"))
            self._connected = ok
            resolution = response.get("resolution") or {}
            return {
                "healthy": ok,
                "latency_ms": round((time.monotonic() - start) * 1000, 1),
                "error": None if ok else response.get("error"),
                "provider": "local",
                "model": resolution.get("function_name") or self.module_name,
                "details": {
                    "module": resolution.get("module"),
                    "target_kind": resolution.get("target_kind"),
                    "module_file": resolution.get("module_file"),
                },
            }
        except Exception as exc:  # pragma: no cover - defensive
            self._connected = False
            return {
                "healthy": False,
                "latency_ms": round((time.monotonic() - start) * 1000, 1),
                "error": f"{type(exc).__name__}: {exc}",
                "provider": "local",
                "model": None,
                "details": {"module": self.module_name},
            }

    def validation_error(self) -> Optional[Dict[str, Any]]:
        """Returns structured diagnostics for the last validation attempt, if any."""
        if self.agent_func is not None and not self.module_name:
            if callable(self.agent_func):
                return None
            return {"error": "Configured agent_func is not callable.", "error_type": "ConfigurationError"}
        if not self.module_name:
            return {
                "error": "No module configured for local/Python agent.",
                "error_type": "ConfigurationError",
            }
        start = time.monotonic()
        try:
            response = self._run_worker(self._payload("validate"))
            if response.get("success"):
                return None
            return {
                "error": response.get("error"),
                "error_type": response.get("error_type"),
                "raw_response": response.get("raw_response"),
                "latency_ms": self._elapsed_ms(start),
            }
        except Exception as exc:
            return {
                "error": str(exc),
                "error_type": type(exc).__name__,
                "latency_ms": self._elapsed_ms(start),
            }

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------
    def execute(self, input_text: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        start_time = time.monotonic()

        if self.module_name:
            return self._execute_via_worker(input_text, context, start_time)

        if self.agent_func is None:
            return self._failure(
                "No agent function or module configured.",
                start_time,
                error_type="ConfigurationError",
            )

        # Explicitly trusted in-process callable.  Never used by the HTTP API for
        # user-supplied modules; the API uses the worker path above.
        try:
            res = self.agent_func(input_text, context or {})
            return self._normalize_in_process_result(res, start_time)
        except Exception as exc:
            return self._failure(
                f"Local execution failed: {type(exc).__name__}: {exc}",
                start_time,
                error_type="LocalExecutionError",
            )

    def _execute_via_worker(
        self,
        input_text: str,
        context: Optional[Dict[str, Any]],
        start_time: float,
    ) -> Dict[str, Any]:
        try:
            result = self._run_worker(self._payload("execute", input_text, context))
        except WorkerTimeout as exc:
            return self._failure(str(exc), start_time, error_type="WorkerTimeout")
        except WorkerProcessError as exc:
            return self._failure(str(exc), start_time, error_type="WorkerProcessError")
        except Exception as exc:
            return self._failure(
                f"Worker failed: {type(exc).__name__}: {exc}",
                start_time,
                error_type="WorkerError",
            )

        latency_ms = self._elapsed_ms(start_time)
        if not result.get("success", False):
            failure = self._failure(
                str(result.get("error") or "Local agent execution failed."),
                start_time,
                error_type=str(result.get("error_type") or "AgentExecutionError"),
            )
            failure["raw_response"] = result.get("raw_response") or {}
            failure["agent_stdout"] = result.get("stdout") or ""
            failure["agent_stderr"] = result.get("stderr") or ""
            failure["worker_stderr"] = result.get("_worker_stderr") or ""
            return failure

        return {
            "output_text": str(result.get("output_text") or ""),
            "tool_calls": result.get("tool_calls") if isinstance(result.get("tool_calls"), list) else [],
            "raw_response": result.get("raw_response") if isinstance(result.get("raw_response"), dict) else {"result": result.get("raw_response")},
            "latency_ms": latency_ms,
            "agent_latency_ms": result.get("agent_latency_ms"),
            "success": True,
            "error": None,
            "agent_stdout": result.get("stdout") or "",
            "agent_stderr": result.get("stderr") or "",
            "worker_stderr": result.get("_worker_stderr") or "",
            "resolution": result.get("resolution"),
            "provider": "local",
            "model": self.function_name or self.module_name,
            "request_id": result.get("request_id"),
            "execution_metadata": result.get("execution_metadata") or {},
        }

    def _normalize_in_process_result(self, result: Any, start_time: float) -> Dict[str, Any]:
        if isinstance(result, dict):
            output_text = result.get(
                "output_text", result.get("response", result.get("output", result.get("text", "")))
            )
            tool_calls = result.get("tool_calls") or result.get("tools") or []
            raw_response = result
        elif result is None:
            return {
                "output_text": "",
                "tool_calls": [],
                "raw_response": {"error": "Agent returned None"},
                "latency_ms": LocalAgentAdapter._elapsed_ms(start_time),
                "success": False,
                "error": "Agent returned None",
                "error_type": "InvocationError",
                "provider": "local",
                "model": self.function_name or self.module_name,
                "request_id": None,
                "execution_metadata": {},
            }
        else:
            output_text = str(result)
            tool_calls = []
            raw_response = {"result": str(result)}

        if not isinstance(tool_calls, list):
            tool_calls = [tool_calls]
        return {
            "output_text": str(output_text),
            "tool_calls": tool_calls,
            "raw_response": raw_response,
            "latency_ms": LocalAgentAdapter._elapsed_ms(start_time),
            "success": True,
            "error": None,
            "provider": "local",
            "model": self.function_name or self.module_name,
            "request_id": None,
            "execution_metadata": {},
        }

    @staticmethod
    def _elapsed_ms(start_time: float) -> float:
        return round((time.monotonic() - start_time) * 1000, 1)

    def _failure(self, message: str, start_time: float, error_type: str = "LocalExecutionError") -> Dict[str, Any]:
        return {
            "output_text": "",
            "tool_calls": [],
            "raw_response": {"error": message, "type": error_type},
            "latency_ms": self._elapsed_ms(start_time),
            "success": False,
            "error": message,
            "error_type": error_type,
            "provider": "local",
            "model": self.function_name or self.module_name,
            "request_id": None,
            "execution_metadata": {},
        }

    # ------------------------------------------------------------------
    # Introspection / cleanup
    # ------------------------------------------------------------------
    def get_metadata(self) -> Dict[str, Any]:
        return {
            "adapter_type": "local",
            "module": self.module_name,
            "class_name": self.class_name,
            "function_name": self.function_name,
            "timeout": self.timeout,
            "invocation_method": self.invocation_method,
            "input_mapping": self.input_mapping,
            "extra_python_paths": list(self.extra_python_paths),
            "working_directory": self.working_directory,
        }

    def get_tools(self) -> List[Dict[str, Any]]:
        return list(self.tools)

    def get_capabilities(self) -> List[Dict[str, Any]]:
        declared = (self.config or {}).get("declared_capabilities") or {}
        return [
            {"capability_type": key, "detected": bool(value), "source": "declared_config"}
            for key, value in declared.items()
        ]

    def cleanup(self) -> None:
        """Terminate an in-flight worker, if any. Safe to call repeatedly."""
        proc = self._active_process
        if proc is not None:
            self._terminate_process(proc)


class WorkerTimeout(RuntimeError):
    """Raised when the worker exceeds the wall-clock timeout."""


class WorkerProcessError(RuntimeError):
    """Raised when the worker process fails at the protocol/process level."""
