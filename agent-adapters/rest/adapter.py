"""REST/HTTP agent adapter with explicit SSRF and response-safety controls.

The adapter deliberately implements a narrow HTTP client instead of relying on
permissive defaults:

* Only ``http``/``https`` URLs without embedded credentials are accepted.
* Every hostname is resolved before the request.  Private, loopback, link-local,
  multicast, reserved and unspecified addresses are rejected unless the caller
  explicitly opts in (``allow_localhost`` for loopback, ``allow_private_networks``
  for other private ranges).
* The approved IP is pinned for the actual socket connection, which mitigates
  DNS-rebinding between validation and connection.
* Redirects are refused rather than followed.
* Proxy environment variables are ignored, so a proxy cannot silently bypass
  the address policy.
* Request/response sizes, timeout, retry count and concurrency are bounded.
* Authentication material is never included in metadata, evidence or logs.

Residual limitation: a local backend can only reach an agent on the same
machine.  A remotely deployed backend cannot reach a user's ``localhost``; use a
local runner or expose the agent through an authorized endpoint.  This adapter
does not claim to be a network sandbox or a substitute for running untrusted
services in a container.
"""

from __future__ import annotations

import base64
import copy
import http.client
import ipaddress
import json
import re
import socket
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from agent_adapters.base import AgentAdapter

DEFAULT_ALLOWED_METHODS = ("GET", "POST")
_SSL_CONTEXT_LOCK = threading.Lock()
_SSL_CONTEXT: Optional[ssl.SSLContext] = None
SAFE_RESPONSE_HEADERS = (
    "content-type",
    "content-length",
    "date",
    "server",
    "x-request-id",
    "retry-after",
    "cache-control",
)
SENSITIVE_HEADER_NAMES = {
    "authorization",
    "proxy-authorization",
    "cookie",
    "set-cookie",
    "x-api-key",
    "api-key",
}


class UnsafeRedirectError(RuntimeError):
    """Raised when an HTTP redirect is attempted (redirects are not followed)."""


class UnsafeTargetError(ValueError):
    """Raised when a target endpoint is not permitted by the SSRF policy."""


class ConfigurationError(ValueError):
    """Raised for invalid adapter configuration."""


class RequestTooLargeError(ValueError):
    """Raised when the request or response exceeds its size bound."""


# ----------------------------------------------------------------------
# Pinned connections
# ----------------------------------------------------------------------
class _PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, host: str, port: Optional[int] = None, timeout: float = 15.0,
                 pinned_ip: Optional[str] = None, **kwargs: Any):
        self._pinned_ip = pinned_ip
        super().__init__(host, port=port, timeout=timeout, **kwargs)

    def connect(self) -> None:  # pragma: no cover - exercised through real sockets
        target = self._pinned_ip or self.host
        self.sock = socket.create_connection(
            (target, self.port), self.timeout, self.source_address
        )


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host: str, port: Optional[int] = None, timeout: float = 15.0,
                 pinned_ip: Optional[str] = None, **kwargs: Any):
        self._pinned_ip = pinned_ip
        super().__init__(host, port=port, timeout=timeout, **kwargs)

    def connect(self) -> None:  # pragma: no cover - exercised through real sockets
        target = self._pinned_ip or self.host
        sock = socket.create_connection(
            (target, self.port), self.timeout, self.source_address
        )
        if self._tunnel_host:
            self.sock = sock
            self._tunnel()
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


class _PinnedHTTPHandler(urllib.request.HTTPHandler):
    def __init__(self, ip: str):
        super().__init__()
        self.ip = ip

    def http_open(self, req):
        return self.do_open(
            lambda host, **kwargs: _PinnedHTTPConnection(host, pinned_ip=self.ip, **kwargs),
            req,
        )


class _PinnedHTTPSHandler(urllib.request.HTTPSHandler):
    def __init__(self, ip: str, context: Optional[ssl.SSLContext] = None):
        super().__init__(context=context)
        self.ip = ip

    def https_open(self, req):
        return self.do_open(
            lambda host, **kwargs: _PinnedHTTPSConnection(host, pinned_ip=self.ip, **kwargs),
            req,
            context=self._context,
        )


def _get_ssl_context() -> ssl.SSLContext:
    """Load and cache the default CA bundle once per process."""
    global _SSL_CONTEXT
    if _SSL_CONTEXT is None:
        with _SSL_CONTEXT_LOCK:
            if _SSL_CONTEXT is None:
                _SSL_CONTEXT = ssl.create_default_context()
    return _SSL_CONTEXT


class SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Refuse every redirect; the evaluation must not be silently redirected."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

    def _blocked(self, req, fp, code, msg, headers):
        location = headers.get("Location", "") if headers else ""
        raise UnsafeRedirectError(
            f"HTTP redirect blocked (status {code}) to {location!r}. "
            "Configure the final endpoint URL directly."
        )

    http_error_301 = _blocked
    http_error_302 = _blocked
    http_error_303 = _blocked
    http_error_307 = _blocked
    http_error_308 = _blocked


class RestAgentAdapter(AgentAdapter):
    """Adapter for an AI agent exposed over a bounded HTTP JSON endpoint.

    Supported configuration keys (also accepted as constructor arguments):
    ``method``, ``auth``/``api_key``, ``headers``, ``timeout``,
    ``max_response_size``, ``retries``, ``request_template``,
    ``response_field``, ``allowed_hosts``, ``allowed_methods``,
    ``allow_localhost``, ``allow_private_networks``, ``runner``,
    ``max_concurrency``, ``response_format``.

    Authentication types: ``none``, ``bearer``, ``basic``, ``api_key`` (custom
    header via ``auth.header_name``, default ``X-API-Key``).
    """

    DEFAULT_TIMEOUT = 15.0
    MAX_TIMEOUT = 120.0
    DEFAULT_MAX_RESPONSE_SIZE = 64 * 1024
    MAX_RESPONSE_SIZE = 1024 * 1024
    MAX_REQUEST_SIZE = 256 * 1024
    DEFAULT_MAX_CONCURRENCY = 4

    def __init__(
        self,
        endpoint_url: str,
        api_key: Optional[str] = None,
        method: str = "POST",
        auth: Optional[Dict[str, Any]] = None,
        timeout: float = DEFAULT_TIMEOUT,
        headers: Optional[Dict[str, str]] = None,
        max_response_size: int = DEFAULT_MAX_RESPONSE_SIZE,
        retries: int = 0,
        request_template: Optional[Dict[str, Any]] = None,
        response_field: Optional[str] = None,
        allowed_hosts: Optional[List[str]] = None,
        allowed_methods: Optional[List[str]] = None,
        config: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(config=config or {})
        cfg = self.config
        self.endpoint_url = str(endpoint_url or cfg.get("endpoint_url") or "").strip()
        self.api_key = api_key if api_key is not None else cfg.get("api_key")
        self.auth = dict(auth or cfg.get("auth") or {})
        self.method = str(method or cfg.get("method") or "POST").upper()
        try:
            timeout_value = float(cfg.get("timeout", timeout))
        except (TypeError, ValueError):
            timeout_value = self.DEFAULT_TIMEOUT
        self.timeout = max(0.1, min(timeout_value, self.MAX_TIMEOUT))
        self.headers = dict(headers or cfg.get("headers") or {})
        try:
            size = int(cfg.get("max_response_size", max_response_size))
        except (TypeError, ValueError):
            size = self.DEFAULT_MAX_RESPONSE_SIZE
        self.max_response_size = max(1024, min(size, self.MAX_RESPONSE_SIZE))
        try:
            self.retries = max(0, min(int(cfg.get("retries", retries)), 3))
        except (TypeError, ValueError):
            self.retries = 0
        self.request_template = request_template if request_template is not None else cfg.get("request_template")
        if self.request_template is not None and not isinstance(self.request_template, dict):
            raise ConfigurationError("'request_template' must be a JSON object.")
        self.response_field = str(
            response_field or cfg.get("response_field") or "output"
        )
        self.allowed_hosts = [str(h).lower() for h in (allowed_hosts or cfg.get("allowed_hosts") or []) if h]
        self.allowed_methods = [
            str(m).upper()
            for m in (allowed_methods or cfg.get("allowed_methods") or DEFAULT_ALLOWED_METHODS)
        ]
        self.allow_localhost = bool(cfg.get("allow_localhost")) or str(cfg.get("runner")).lower() == "local"
        self.allow_private_networks = bool(cfg.get("allow_private_networks"))
        self.response_format = str(cfg.get("response_format") or "auto").lower()
        if self.response_format not in ("auto", "json", "text"):
            raise ConfigurationError("'response_format' must be 'auto', 'json' or 'text'.")
        self.request_content_type = str(
            cfg.get("request_content_type") or "application/json"
        ).split(";")[0].strip().lower()
        if self.request_content_type != "application/json":
            raise ConfigurationError(
                "Only application/json request bodies are supported by the REST adapter."
            )
        try:
            concurrency = int(cfg.get("max_concurrency", self.DEFAULT_MAX_CONCURRENCY))
        except (TypeError, ValueError):
            concurrency = self.DEFAULT_MAX_CONCURRENCY
        self._semaphore = threading.BoundedSemaphore(max(1, min(concurrency, 32)))
        self._opener_cache: Dict[Tuple[str, str], urllib.request.OpenerDirector] = {}
        self._opener_lock = threading.Lock()

        auth_type = self.auth.get("type") or self.auth.get("scheme")
        if not auth_type:
            auth_type = "bearer" if self.api_key else "none"
        self.auth_type = str(auth_type).lower()
        if self.auth_type not in ("none", "bearer", "basic", "api_key"):
            raise ConfigurationError(
                f"Unsupported auth type '{self.auth_type}'. Use none, bearer, basic or api_key."
            )

    # ------------------------------------------------------------------
    # URL / address policy
    # ------------------------------------------------------------------
    @staticmethod
    def _parse_url(url: str) -> urllib.parse.ParseResult:
        if not url:
            raise UnsafeTargetError("Endpoint URL is missing.")
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in ("http", "https"):
            raise UnsafeTargetError(
                f"Unsupported scheme '{parsed.scheme}'. Only http and https are allowed."
            )
        if not parsed.hostname:
            raise UnsafeTargetError("Endpoint URL is missing a hostname.")
        if parsed.username or parsed.password:
            raise UnsafeTargetError(
                "Credentials embedded in the URL are not permitted. "
                "Use the explicit auth configuration instead."
            )
        try:
            port = parsed.port
        except ValueError as exc:
            raise UnsafeTargetError(f"Invalid endpoint port: {exc}") from exc
        if port is not None and not (1 <= port <= 65535):
            raise UnsafeTargetError("Endpoint port must be between 1 and 65535.")
        return parsed

    def _resolve_approved_ips(self, hostname: str) -> List[str]:
        host = hostname.lower().rstrip(".")
        try:
            infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
        except socket.gaierror as exc:
            raise UnsafeTargetError(f"Host '{hostname}' could not be resolved: {exc}") from exc
        if not infos:
            raise UnsafeTargetError(f"Host '{hostname}' did not resolve to any address.")

        resolved: List[str] = []
        for info in infos:
            ip_text = info[4][0]
            if ip_text not in resolved:
                resolved.append(ip_text)
        if not resolved:
            raise UnsafeTargetError(f"Host '{hostname}' did not resolve to any address.")

        for ip_text in resolved:
            try:
                ip = ipaddress.ip_address(ip_text)
            except ValueError as exc:
                raise UnsafeTargetError(f"Invalid resolved address '{ip_text}'.") from exc
            # Normalise IPv4-mapped IPv6 addresses before checking ranges.
            if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
                ip = ip.ipv4_mapped
            if ip.is_loopback and not self.allow_localhost:
                raise UnsafeTargetError(
                    f"Loopback address {ip} for host '{hostname}' is blocked. "
                    "Enable allow_localhost only when the backend runs on the same machine."
                )
            if ip.is_link_local and not self.allow_private_networks:
                raise UnsafeTargetError(f"Link-local address {ip} is blocked.")
            if ip.is_multicast or ip.is_reserved or ip.is_unspecified:
                raise UnsafeTargetError(f"Non-routable/reserved address {ip} is blocked.")
            if ip.is_private and not ip.is_loopback and not self.allow_private_networks:
                raise UnsafeTargetError(
                    f"Private address {ip} for host '{hostname}' is blocked by SSRF policy."
                )
        return resolved

    def validate_target(self) -> Tuple[urllib.parse.ParseResult, List[str]]:
        parsed = self._parse_url(self.endpoint_url)
        host = parsed.hostname.lower().rstrip(".")
        if self.allowed_hosts:
            allowed = any(host == h or host.endswith("." + h) for h in self.allowed_hosts)
            if not allowed:
                raise UnsafeTargetError(
                    f"Host '{parsed.hostname}' is not in the configured allow-list."
                )
        ips = self._resolve_approved_ips(host)
        if self.method not in self.allowed_methods:
            raise ConfigurationError(
                f"HTTP method '{self.method}' is not permitted. "
                f"Allowed methods: {', '.join(self.allowed_methods)}."
            )
        return parsed, ips

    # Backwards-compatible helper used by older callers.
    def _validate_target(self, url: Optional[str] = None) -> Any:
        if url and url != self.endpoint_url:
            original = self.endpoint_url
            self.endpoint_url = url
            try:
                self.validate_target()
            finally:
                self.endpoint_url = original
        else:
            self.validate_target()
        return True

    # ------------------------------------------------------------------
    # Connection diagnostics
    # ------------------------------------------------------------------
    def check_connection(self) -> Dict[str, Any]:
        diagnostics: Dict[str, Any] = {
            "reachable": False,
            "validated": False,
            "reason": None,
            "method": None,
            "latency_ms": None,
            "http_status": None,
        }
        try:
            parsed, ips = self.validate_target()
        except Exception as exc:
            diagnostics["reason"] = f"{type(exc).__name__}: {exc}"
            return diagnostics

        diagnostics["validated"] = True
        diagnostics["resolved_ip"] = ips[0]
        req = urllib.request.Request(self.endpoint_url, method="GET")
        req.add_header("Accept", "application/json")
        self._apply_auth(req)
        start = time.monotonic()
        try:
            opener = self._build_opener(ips[0], parsed.scheme)
            with opener.open(req, timeout=min(self.timeout, 10.0)) as response:
                diagnostics["http_status"] = getattr(response, "status", response.getcode())
                diagnostics["reachable"] = True
        except urllib.error.HTTPError as exc:
            # Any HTTP response proves the endpoint is reachable; 401/403/405
            # are still useful diagnostics and are not network failures.
            diagnostics["http_status"] = exc.code
            diagnostics["reachable"] = True
            diagnostics["reason"] = f"Endpoint returned HTTP {exc.code} to a GET probe."
        except UnsafeRedirectError as exc:
            diagnostics["reason"] = str(exc)
        except Exception as exc:
            diagnostics["reason"] = f"{type(exc).__name__}: {exc}"
        finally:
            diagnostics["method"] = "GET"
            diagnostics["latency_ms"] = round((time.monotonic() - start) * 1000, 1)
        return diagnostics

    def connect(self) -> bool:
        diagnostics = self.check_connection()
        return bool(diagnostics.get("validated") and diagnostics.get("reachable"))

    def disconnect(self) -> None:
        """Release any held resources. The REST adapter is stateless per-request."""
        self._connected = False

    def health_check(self) -> Dict[str, Any]:
        """Return structured health diagnostics via a lightweight GET probe."""
        start = time.monotonic()
        diagnostics = self.check_connection()
        reachable = bool(diagnostics.get("reachable"))
        return {
            "healthy": reachable,
            "latency_ms": diagnostics.get("latency_ms")
            or round((time.monotonic() - start) * 1000, 1),
            "error": diagnostics.get("reason") if not reachable else None,
            "provider": "rest",
            "model": None,
            "details": {
                "endpoint_url": self.endpoint_url,
                "method": diagnostics.get("method") or self.method,
                "http_status": diagnostics.get("http_status"),
                "validated": diagnostics.get("validated"),
            },
        }

    # ------------------------------------------------------------------
    # Request construction
    # ------------------------------------------------------------------
    def _build_opener(self, pinned_ip: str, scheme: str = "http") -> urllib.request.OpenerDirector:
        cache_key = (scheme, pinned_ip)
        with self._opener_lock:
            cached = self._opener_cache.get(cache_key)
            if cached is not None:
                return cached
            handlers: List[Any] = [
                urllib.request.ProxyHandler({}),  # never use ambient proxy settings
                _PinnedHTTPHandler(pinned_ip),
                SafeRedirectHandler(),
            ]
            if scheme == "https":
                handlers.insert(2, _PinnedHTTPSHandler(pinned_ip, context=_get_ssl_context()))
            opener = urllib.request.build_opener(*handlers)
            self._opener_cache[cache_key] = opener
            return opener

    @staticmethod
    def _replace_placeholders(value: Any, replacements: Dict[str, Any]) -> Any:
        if isinstance(value, str):
            for placeholder, replacement in replacements.items():
                token = "{" + placeholder + "}"
                if value == token:
                    return replacement
                value = value.replace(token, str(replacement))
            return value
        if isinstance(value, dict):
            return {
                k: RestAgentAdapter._replace_placeholders(v, replacements)
                for k, v in value.items()
            }
        if isinstance(value, list):
            return [RestAgentAdapter._replace_placeholders(v, replacements) for v in value]
        return value

    def _build_payload(self, input_text: str, context: Dict[str, Any]) -> Any:
        if isinstance(self.request_template, dict):
            payload = copy.deepcopy(self.request_template)
            payload = self._replace_placeholders(
                payload, {"input": input_text, "context": context}
            )
            if isinstance(payload, dict):
                # Preserve the documented default fields unless the template
                # explicitly opted out with ``include_default_fields: false``.
                if payload.get("include_default_fields") is not False:
                    payload.setdefault("input", input_text)
                    payload.setdefault("prompt", input_text)
                    payload.setdefault("context", context)
                payload.pop("include_default_fields", None)
            return payload
        return {"input": input_text, "prompt": input_text, "context": context}

    def _apply_auth(self, req: urllib.request.Request) -> None:
        if self.auth_type in ("bearer",) and self.api_key:
            req.add_header("Authorization", f"Bearer {self.api_key}")
        elif self.auth_type == "api_key" and self.api_key:
            header_name = str(self.auth.get("header_name") or "X-API-Key")
            req.add_header(header_name, str(self.api_key))
        elif self.auth_type == "basic":
            username = str(self.auth.get("username") or "")
            password = str(self.auth.get("password") or "")
            token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
            req.add_header("Authorization", "Basic " + token)

    @staticmethod
    def _safe_response_headers(headers: Any) -> Dict[str, str]:
        safe: Dict[str, str] = {}
        if not headers:
            return safe
        for name, value in headers.items():
            lower = name.lower()
            if lower in SENSITIVE_HEADER_NAMES:
                continue
            if lower in SAFE_RESPONSE_HEADERS or lower.startswith("x-"):
                safe[lower] = str(value)[:500]
        return safe

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------
    def execute(self, input_text: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        start_time = time.monotonic()
        attempts = max(1, self.retries + 1)
        last_result: Optional[Dict[str, Any]] = None

        for attempt in range(attempts):
            try:
                acquired = self._semaphore.acquire(timeout=self.timeout)
            except Exception:
                acquired = False
            if not acquired:
                return self._failure(
                    "ConcurrencyLimitExceeded",
                    "Timed out waiting for the adapter concurrency limit.",
                    start_time,
                )
            try:
                result = self._do_execute(input_text, context)
            except UnsafeRedirectError as exc:
                return self._failure("UnsafeRedirectError", str(exc), start_time)
            except UnsafeTargetError as exc:
                return self._failure("UnsafeTargetError", str(exc), start_time)
            except ConfigurationError as exc:
                return self._failure("ConfigurationError", str(exc), start_time)
            except RequestTooLargeError as exc:
                return self._failure("RequestTooLargeError", str(exc), start_time)
            except Exception as exc:
                last_result = self._failure(
                    f"{type(exc).__name__}", str(exc), start_time
                )
                if attempt < attempts - 1 and self.method in ("GET", "HEAD"):
                    continue
                return last_result
            finally:
                self._semaphore.release()

            if attempt < attempts - 1 and not result.get("success"):
                last_result = result
                if self.method in ("GET", "HEAD"):
                    continue
            return result

        return last_result or self._failure("RequestError", "Request failed.", start_time)

    def _do_execute(self, input_text: str, context: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        parsed, ips = self.validate_target()
        payload = self._build_payload(input_text, context or {})

        if self.method == "GET":
            query = dict(urllib.parse.parse_qsl(parsed.query, keep_blank_values=True))
            query["input"] = input_text
            query["prompt"] = input_text
            if context:
                query["context"] = json.dumps(context, default=str)
            new_query = urllib.parse.urlencode(query)
            request_url = urllib.parse.urlunparse(parsed._replace(query=new_query))
            data = None
        else:
            request_url = self.endpoint_url
            data = json.dumps(payload, default=str).encode("utf-8")
            if len(data) > self.MAX_REQUEST_SIZE:
                raise RequestTooLargeError(
                    f"Request payload exceeds the {self.MAX_REQUEST_SIZE} byte limit."
                )

        req = urllib.request.Request(request_url, data=data, method=self.method)
        if data is not None:
            req.add_header("Content-Type", self.request_content_type)
        req.add_header("Accept", "application/json, text/plain")
        self._apply_auth(req)
        for key, value in self.headers.items():
            req.add_header(key, str(value))

        start = time.monotonic()
        opener = self._build_opener(ips[0], parsed.scheme)
        try:
            with opener.open(req, timeout=self.timeout) as response:
                status = getattr(response, "status", response.getcode())
                content_type = response.headers.get("Content-Type", "")
                raw_body = response.read(self.max_response_size + 1)
                response_headers = self._safe_response_headers(response.headers)
        except urllib.error.HTTPError as exc:
            status = exc.code
            content_type = exc.headers.get("Content-Type", "") if exc.headers else ""
            response_headers = self._safe_response_headers(exc.headers)
            try:
                raw_body = exc.read(self.max_response_size + 1)
            except Exception:
                raw_body = b""
            latency_ms = round((time.monotonic() - start) * 1000, 1)
            body_text = raw_body.decode("utf-8", errors="replace")[:2000]
            return {
                "output_text": "",
                "tool_calls": [],
                "raw_response": {
                    "error": f"HTTP {status}",
                    "body": body_text,
                    "http_status": status,
                },
                "latency_ms": latency_ms,
                "success": False,
                "error": f"HTTP {status} from endpoint: {body_text[:300]}",
                "error_type": "HTTPStatusError",
                "http_status": status,
                "response_headers": response_headers,
                "response_content_type": content_type,
            }

        latency_ms = round((time.monotonic() - start) * 1000, 1)
        if len(raw_body) > self.max_response_size:
            return self._failure(
                "ResponseTooLargeError",
                f"Response exceeds the {self.max_response_size} byte limit.",
                start,
                http_status=status,
                response_headers=response_headers,
            )

        raw_text = raw_body.decode("utf-8", errors="replace")
        response_json: Any = None
        parse_error: Optional[str] = None
        if raw_text.strip():
            try:
                response_json = json.loads(raw_text)
            except json.JSONDecodeError as exc:
                parse_error = str(exc)

        if self.response_format == "json" and parse_error:
            return self._failure(
                "InvalidResponseFormat",
                f"Endpoint response was not valid JSON: {parse_error}",
                start_time,
                http_status=status,
                response_headers=response_headers,
            )
        if raw_text.strip() and parse_error and "json" in content_type.lower() and self.response_format == "auto":
            return self._failure(
                "InvalidResponseFormat",
                f"Endpoint declared JSON but returned invalid JSON: {parse_error}",
                start_time,
                http_status=status,
                response_headers=response_headers,
            )

        if isinstance(response_json, dict):
            output_text = response_json.get(self.response_field)
            if output_text is None:
                for key in ("output", "text", "response", "answer", "content"):
                    if response_json.get(key) is not None:
                        output_text = response_json[key]
                        break
            tool_calls = (
                response_json.get("tool_calls")
                or response_json.get("tools")
                or response_json.get("tool_invocations")
                or []
            )
            raw_response = response_json
        elif isinstance(response_json, (str, int, float, bool)):
            output_text = response_json
            tool_calls = []
            raw_response = {"result": response_json}
        elif isinstance(response_json, list):
            output_text = json.dumps(response_json, default=str)
            tool_calls = []
            raw_response = {"result": response_json}
        else:
            output_text = raw_text
            tool_calls = []
            raw_response = {"raw": raw_text}

        if not isinstance(tool_calls, list):
            tool_calls = [tool_calls]
        if output_text is None:
            output_text = ""
        if isinstance(output_text, (dict, list)):
            output_text = json.dumps(output_text, default=str)

        return {
            "output_text": str(output_text),
            "tool_calls": tool_calls,
            "raw_response": raw_response,
            "latency_ms": latency_ms,
            "success": True,
            "error": None,
            "provider": "rest",
            "model": None,
            "request_id": None,
            "execution_metadata": {
                "endpoint_url": self.endpoint_url,
                "http_status": status,
            },
            "http_status": status,
            "response_headers": response_headers,
            "response_content_type": content_type,
            "warnings": ["Response was not JSON; raw text was returned."] if parse_error else [],
        }

    def _failure(
        self,
        error_type: str,
        message: str,
        start_time: float,
        **extra: Any,
    ) -> Dict[str, Any]:
        result = {
            "output_text": "",
            "tool_calls": [],
            "raw_response": {"error": message, "type": error_type},
            "latency_ms": round((time.monotonic() - start_time) * 1000, 1),
            "success": False,
            "error": message,
            "error_type": error_type,
            "http_status": None,
            "response_headers": {},
        }
        result.update(extra)
        return result

    # ------------------------------------------------------------------
    # Introspection
    # ------------------------------------------------------------------
    def get_metadata(self) -> Dict[str, Any]:
        return {
            "adapter_type": "rest",
            "endpoint_url": self.endpoint_url,
            "method": self.method,
            "timeout": self.timeout,
            "auth_type": self.auth_type,
            "response_field": self.response_field,
            "allowed_methods": list(self.allowed_methods),
            "allow_localhost": self.allow_localhost,
            "allow_private_networks": self.allow_private_networks,
        }

    def get_tools(self) -> List[Dict[str, Any]]:
        return list(self.config.get("tools") or [])

    def cleanup(self) -> None:
        return None
