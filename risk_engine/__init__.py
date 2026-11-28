"""Compatibility package for the hyphenated ``risk-engine`` directory."""

import os

_real_package = os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "risk-engine")
)

if os.path.isdir(_real_package):
    __path__ = [_real_package]

__all__ = []
