"""Compatibility package for the hyphenated ``evaluation-engine`` directory.

See ``agent_adapters/__init__.py`` for the rationale.  The real implementation
lives in ``evaluation-engine/``.
"""

import os

_real_package = os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "evaluation-engine")
)

if os.path.isdir(_real_package):
    __path__ = [_real_package]

__all__ = []
