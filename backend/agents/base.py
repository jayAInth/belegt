"""
Base agent class providing common functionality for all specialized agents.
Handles LLM interaction, error handling, and execution tracking.
"""

import asyncio
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional, Type, TypeVar
import structlog
from pydantic import BaseModel, Field
from tenacity import retry, stop_after_attempt, wait_exponential
import httpx

from config import settings
from models.workflow import (
    AgentRole,
    AgentTask,
    AgentResult,
    WorkflowState,
)


logger = structlog.get_logger(__name__)

T = TypeVar("T", bound=BaseModel)


class AgentConfig(BaseModel):
    """Configuration for an agent instance."""
    role: AgentRole
    name: str
    description: str
    system_prompt: str
    temperature: float = Field(ge=0.0, le=2.0, default=0.7)
    max_tokens: int = Field(ge=100, le=32000, default=4096)
    timeout_seconds: int = 300
    retry_attempts: int = 3
    tools: List[str] = Field(default_factory=list)


class LLMClient:
    """
    Unified LLM client supporting multiple providers.
    GDPR compliant with on-premise option.
    """

    def __init__(self):
        self.provider = settings.llm_provider
        self.client = httpx.AsyncClient(timeout=60.0)

    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()

    def _get_api_config(self) -> tuple[str, str, str]:
        """Get API configuration based on provider."""
        if settings.local_llm_enabled:
            return (
                settings.local_llm_url,
                settings.ollama_api_key or "",
                settings.local_llm_model,
            )
        if self.provider == "groq":
            return (
                settings.groq_base_url,
                settings.groq_api_key or "",
                settings.groq_model,
            )
        elif self.provider == "gemini":
            return (
                settings.gemini_base_url,
                settings.gemini_api_key or "",
                settings.gemini_model,
            )
        elif self.provider == "deepseek":
            return (
                settings.deepseek_base_url,
                settings.deepseek_api_key or "",
                settings.deepseek_model,
            )
        elif self.provider == "glm":
            return (
                settings.glm_base_url,
                settings.glm_api_key or "",
                settings.glm_model,
            )
        else:  # openai
            return (
                settings.openai_base_url,
                settings.openai_api_key or "",
                settings.openai_model,
            )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
    )
    async def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 4096,
        response_format: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """
        Generate a response from the LLM.

        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Sampling temperature
            max_tokens: Maximum tokens in response
            response_format: Optional JSON schema for structured output

        Returns:
            Dict containing the response and usage stats
        """
        base_url, api_key, model = self._get_api_config()

        headers = {
            "Content-Type": "application/json",
        }
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        if response_format:
            payload["response_format"] = response_format

        # Handle Ollama endpoint
        endpoint = f"{base_url}/chat/completions"
        if settings.local_llm_enabled:
            endpoint = f"{base_url}/api/chat"
            payload = {
                "model": model,
                "messages": messages,
                "options": {
                    "temperature": temperature,
                    "num_predict": max_tokens,
                },
                "stream": False,
            }

        try:
            response = await self.client.post(
                endpoint,
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            data = response.json()

            # Normalize response format
            if settings.local_llm_enabled:
                return {
                    "content": data.get("message", {}).get("content", ""),
                    "tokens_used": data.get("eval_count", 0) + data.get("prompt_eval_count", 0),
                    "model": model,
                }
            else:
                return {
                    "content": data["choices"][0]["message"]["content"],
                    "tokens_used": data.get("usage", {}).get("total_tokens", 0),
                    "model": model,
                }
        except httpx.HTTPError as e:
            logger.error("LLM API error", error=str(e), provider=self.provider)
            raise


class BaseAgent(ABC):
    """
    Abstract base class for all workflow agents.
    Provides common functionality for LLM interaction and task execution.
    """

    def __init__(self, config: AgentConfig):
        self.config = config
        self.llm_client = LLMClient()
        self.logger = structlog.get_logger(self.__class__.__name__)
        self._execution_start: Optional[datetime] = None
        self._tokens_used: int = 0

    @property
    def role(self) -> AgentRole:
        return self.config.role

    @property
    def name(self) -> str:
        return self.config.name

    @abstractmethod
    async def execute(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> AgentResult:
        """
        Execute the agent's primary task.

        Args:
            task: The task to execute
            state: Current workflow state

        Returns:
            AgentResult with task output
        """
        pass

    async def _generate_response(
        self,
        user_message: str,
        context: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        response_format: Optional[Dict] = None,
    ) -> str:
        """
        Generate a response from the LLM.

        Args:
            user_message: The user/task message
            context: Additional context to include
            temperature: Override default temperature
            max_tokens: Override default max tokens
            response_format: JSON schema for structured output

        Returns:
            The generated text response
        """
        messages = [
            {"role": "system", "content": self.config.system_prompt},
        ]

        if context:
            messages.append({
                "role": "system",
                "content": f"Context:\n{context}"
            })

        messages.append({"role": "user", "content": user_message})

        result = await self.llm_client.generate(
            messages=messages,
            temperature=temperature or self.config.temperature,
            max_tokens=max_tokens or self.config.max_tokens,
            response_format=response_format,
        )

        self._tokens_used += result.get("tokens_used", 0)
        return result["content"]

    async def _generate_structured(
        self,
        user_message: str,
        response_model: Type[T],
        context: Optional[str] = None,
    ) -> T:
        """
        Generate a structured response matching a Pydantic model.

        Args:
            user_message: The user/task message
            response_model: Pydantic model class for the response
            context: Additional context

        Returns:
            Instance of response_model
        """
        import json

        # Add JSON schema instruction
        schema_str = json.dumps(response_model.model_json_schema(), indent=2)
        enhanced_message = f"""{user_message}

Respond with a valid JSON object matching this schema:
{schema_str}

Return ONLY the JSON object, no other text."""

        response = await self._generate_response(
            user_message=enhanced_message,
            context=context,
            temperature=0.3,  # Lower temperature for structured output
        )

        # Parse and validate response
        try:
            # Extract JSON from response
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            if json_start >= 0 and json_end > json_start:
                json_str = response[json_start:json_end]
                data = json.loads(json_str)
                return response_model.model_validate(data)
            else:
                raise ValueError("No JSON object found in response")
        except Exception as e:
            self.logger.error("Failed to parse structured response", error=str(e))
            raise

    def _create_result(
        self,
        task: AgentTask,
        success: bool,
        output_data: Dict[str, Any],
        error_message: Optional[str] = None,
    ) -> AgentResult:
        """Create an AgentResult for task completion."""
        result = AgentResult(
            task_id=task.id,
            agent_role=self.config.role,
            success=success,
            output_data=output_data,
            error_message=error_message,
            tokens_used=self._tokens_used,
            started_at=self._execution_start or datetime.utcnow(),
        )
        result.mark_complete()
        return result

    async def _handle_task_error(
        self,
        task: AgentTask,
        error: Exception,
    ) -> AgentResult:
        """Handle task execution errors."""
        self.logger.error(
            "Task execution failed",
            task_id=task.id,
            error=str(error),
        )
        return self._create_result(
            task=task,
            success=False,
            output_data={},
            error_message=str(error),
        )

    async def start_execution(self):
        """Mark the start of task execution."""
        self._execution_start = datetime.utcnow()
        self._tokens_used = 0
        self.logger.info("Starting task execution", agent=self.name)

    async def close(self):
        """Clean up resources."""
        await self.llm_client.close()

    def get_german_prompt_suffix(self) -> str:
        """Get standard suffix for German language output."""
        return """

WICHTIG: Alle Ausgaben müssen auf Deutsch sein, mit korrekter Grammatik und
professionellem B2B-Sprachstil. Verwende die Sie-Form für formelle Ansprache.
Beachte deutsche Formatierungskonventionen (Datum: TT.MM.JJJJ, Zahlen: 1.000,00)."""
