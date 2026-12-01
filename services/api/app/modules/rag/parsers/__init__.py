"""B3 Parser Adapters.

Only the TXT adapter exists in this round.  PDF and Markdown remain out of
scope.
"""

from app.modules.rag.parsers.txt import TxtParser

__all__ = ["TxtParser"]
