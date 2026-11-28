"""Compatibility package for the hyphenated ``agent-adapters`` directory.

The repository keeps its source in ``agent-adapters/`` (a hyphenated folder,
which is not a legal Python package name).  Historically imports only worked
after ``sys_import_patch`` had been imported, which made it impossible to launch
``python -m agent_adapters.local.worker`` because Python has to resolve the
package *before* any code inside it can run.

This lightweight package fixes that bootstrap problem.  It does not duplicate
any code: it simply points the package search path at the real directory.
``sys_import_patch`` remains supported and is still used by the rest of the
project.
"""

import os

_real_package = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "agent-adapters")
_real_package = os.path.abspath(_real_package)

if os.path.isdir(_real_package):
    # All submodules (base, local, rest, python, demo, ...) are resolved from
    # the real, hyphenated source directory.
    __path__ = [_real_package]

__all__ = []
