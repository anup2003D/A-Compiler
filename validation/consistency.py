"""
Consistency Checker — Cross-layer validation.

Re-exported from stage4_linker for clean import paths.
The actual implementation lives in compiler/stage4_linker.py.
"""

from compiler.stage4_linker import run_linker, ConsistencyReport, ConsistencyIssue

__all__ = ["run_linker", "ConsistencyReport", "ConsistencyIssue"]
