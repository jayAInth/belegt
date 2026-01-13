"""
Multi-Agent Workflow Automator - Agent Definitions.

This package contains all specialized agents for the B2B market research workflow:
- CoordinatorAgent: Orchestrates the entire workflow
- ResearcherAgent: Gathers market research data
- AnalystAgent: Analyzes and synthesizes data
- WriterAgent: Creates report content
- EditorAgent: Reviews and polishes content
"""

from .base import BaseAgent, AgentConfig
from .coordinator import CoordinatorAgent
from .researcher import ResearcherAgent
from .analyst import AnalystAgent
from .writer import WriterAgent
from .editor import EditorAgent

__all__ = [
    "BaseAgent",
    "AgentConfig",
    "CoordinatorAgent",
    "ResearcherAgent",
    "AnalystAgent",
    "WriterAgent",
    "EditorAgent",
]
