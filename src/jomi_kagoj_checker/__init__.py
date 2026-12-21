# SPDX-License-Identifier: MIT
"""Jomi Kagoj Checker — Bangladesh plot/flat document consistency audit."""
from .core import CaseReport, Finding, check_batch, check_case, render_text, summarize

__version__ = "0.1.0"
__all__ = ["CaseReport", "Finding", "check_batch", "check_case", "render_text", "summarize", "__version__"]
