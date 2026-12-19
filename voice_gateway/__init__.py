"""Indonesian AI Voice-Agent & Call Summary Gateway.

Zero-dependency Python 3.10+ core for Bahasa Indonesia call screening,
intent routing, entity extraction, and WhatsApp-ready call summaries.
"""

from .screener import (
    ACTION_BLOCK,
    ACTION_ESCALATE_HUMAN,
    ACTION_SCREEN_AI,
    CALL_CATEGORIES,
    ScreeningResult,
    screen_call,
)
from .summarizer import (
    CallAnalysis,
    CallSummary,
    analyze_call,
    summarize_call,
)

__all__ = [
    "ACTION_BLOCK",
    "ACTION_ESCALATE_HUMAN",
    "ACTION_SCREEN_AI",
    "CALL_CATEGORIES",
    "CallAnalysis",
    "CallSummary",
    "ScreeningResult",
    "analyze_call",
    "screen_call",
    "summarize_call",
]

__version__ = "0.1.0"
