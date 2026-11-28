"""Import hook that fixes Python's resolution of hyphenated package directories.

The repository stores adapter source in ``agent-adapters/`` (a hyphenated folder,
which is not a legal Python package name).  Without this patch, Python cannot
resolve submodules under ``agent_adapters`` because it looks for the underscore-
named directory first.

This module simply points the ``agent_adapters`` package ``__path__`` at the
real, hyphenated source directory so that all submodules (``base``, ``local``,
``rest``, ``python``, ``demo``, etc.) are resolved from the correct location.

It does not duplicate any code: it simply redirects package lookup.
"""

import os
import sys

# Resolve the real path to the hyphenated adapter source directory.
# The repository layout has both:
#   - agent_adapters/   (underscore, legal Python package name)
#   - agent-adapters/   (hyphenated, actual source directory)
#
# We locate the hyphenated directory relative to this module's location.
_hyphenated_package = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..",
    "agent-adapters",
)
_hyphenated_package = os.path.abspath(_hyphenated_package)

if os.path.isdir(_hyphenated_package):
    # Redirect the agent_adapters package path to the real hyphenated source.
    # This must be done before any other agent_adapters imports occur.
    import agent_adapters
    agent_adapters.__path__ = [_hyphenated_package]