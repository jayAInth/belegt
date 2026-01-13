"""
FastAPI API package for Multi-Agent Workflow Automator.
"""

from .main import app
from .routes import router

__all__ = ["app", "router"]
