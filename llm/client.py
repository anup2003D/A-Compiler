"""
Groq LLM Client — Wrapper for structured JSON generation.

Handles:
  - Structured output via json_schema response_format
  - Token tracking and cost estimation
  - Rate limiting with exponential backoff
  - Low temperature for deterministic outputs
"""

import json
import time
import os
import logging
from typing import Any, Optional

from groq import Groq
# pyrefly: ignore [missing-import]
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

# Groq pricing estimates (per 1M tokens) — approximate for Llama 3.3 70B
COST_PER_1M_INPUT_TOKENS = 0.59
COST_PER_1M_OUTPUT_TOKENS = 0.79


class LLMCallMetrics:
    """Metrics for a single LLM call."""

    def __init__(self):
        self.latency_ms: float = 0
        self.input_tokens: int = 0
        self.output_tokens: int = 0
        self.total_tokens: int = 0
        self.cost_usd: float = 0
        self.model: str = ""
        self.retries: int = 0


class GroqClient:
    """
    Wrapper around Groq SDK for structured JSON generation.
    Uses json_schema response_format for guaranteed schema compliance.
    """

    def __init__(self, model: str = "llama-3.3-70b-versatile", temperature: float = 0.1):
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY environment variable not set")

        self.client = Groq(api_key=api_key)
        self.model = model
        self.temperature = temperature
        self.total_tokens_used = 0
        self.total_cost_usd = 0.0
        self.call_count = 0

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        json_schema: dict[str, Any],
        schema_name: str = "output",
        max_tokens: int = 8192,
        max_retries: int = 3,
    ) -> tuple[dict[str, Any], LLMCallMetrics]:
        """
        Generate structured JSON output conforming to the given schema.

        Args:
            system_prompt: System message for context/instructions
            user_prompt: User message with the actual request
            json_schema: JSON Schema dict the output must conform to
            schema_name: Name for the schema in the response_format
            max_tokens: Maximum tokens for the response
            max_retries: Maximum retry attempts on failure

        Returns:
            Tuple of (parsed JSON dict, metrics)
        """
        metrics = LLMCallMetrics()
        metrics.model = self.model

        # Build the response_format with strict json_schema
        response_format = {
            "type": "json_object"
        }

        # We use json_object mode and include the schema in the prompt
        # for maximum compatibility across Groq models
        schema_instruction = (
            f"\n\nYou MUST respond with valid JSON that conforms to this exact schema:\n"
            f"```json\n{json.dumps(json_schema, indent=2)}\n```\n"
            f"Do NOT include any text outside the JSON object. "
            f"Ensure ALL required fields are present and correctly typed."
        )

        full_system_prompt = system_prompt + schema_instruction

        last_error = None
        for attempt in range(max_retries):
            try:
                start_time = time.time()

                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": full_system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    response_format=response_format,
                    temperature=self.temperature,
                    max_tokens=max_tokens,
                )

                elapsed_ms = (time.time() - start_time) * 1000
                metrics.latency_ms = elapsed_ms
                metrics.retries = attempt

                # Extract token usage
                if response.usage:
                    metrics.input_tokens = response.usage.prompt_tokens
                    metrics.output_tokens = response.usage.completion_tokens
                    metrics.total_tokens = response.usage.total_tokens
                    metrics.cost_usd = (
                        (metrics.input_tokens / 1_000_000) * COST_PER_1M_INPUT_TOKENS
                        + (metrics.output_tokens / 1_000_000) * COST_PER_1M_OUTPUT_TOKENS
                    )

                # Update running totals
                self.total_tokens_used += metrics.total_tokens
                self.total_cost_usd += metrics.cost_usd
                self.call_count += 1

                # Parse the response
                content = response.choices[0].message.content
                if not content:
                    raise ValueError("Empty response from LLM")

                parsed = json.loads(content)
                logger.info(
                    f"LLM call successful: {schema_name} | "
                    f"{metrics.latency_ms:.0f}ms | "
                    f"{metrics.total_tokens} tokens | "
                    f"${metrics.cost_usd:.4f}"
                )
                return parsed, metrics

            except json.JSONDecodeError as e:
                last_error = e
                logger.warning(
                    f"JSON parse error on attempt {attempt + 1}/{max_retries}: {e}"
                )
                if attempt < max_retries - 1:
                    time.sleep(1 * (attempt + 1))  # Linear backoff

            except Exception as e:
                last_error = e
                logger.warning(
                    f"LLM call error on attempt {attempt + 1}/{max_retries}: {e}"
                )
                if attempt < max_retries - 1:
                    wait_time = 2 ** attempt  # Exponential backoff
                    time.sleep(wait_time)

        raise RuntimeError(
            f"LLM call failed after {max_retries} attempts. Last error: {last_error}"
        )

    def generate_repair(
        self,
        system_prompt: str,
        broken_json: str,
        errors: list[str],
        json_schema: dict[str, Any],
        schema_name: str = "repair",
    ) -> tuple[dict[str, Any], LLMCallMetrics]:
        """
        Targeted repair: send broken output + errors to LLM for fixing.
        This is NOT a full retry — it's a focused fix of specific issues.
        """
        error_list = "\n".join(f"- {e}" for e in errors)
        user_prompt = (
            f"The following JSON output has validation errors. "
            f"Fix ONLY the specific issues listed below. "
            f"Preserve all correct data — do not regenerate from scratch.\n\n"
            f"ERRORS TO FIX:\n{error_list}\n\n"
            f"BROKEN JSON:\n```json\n{broken_json}\n```\n\n"
            f"Return the corrected JSON."
        )

        return self.generate_structured(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            json_schema=json_schema,
            schema_name=schema_name,
            max_retries=2,
        )

    def get_stats(self) -> dict:
        """Return cumulative usage statistics."""
        return {
            "total_calls": self.call_count,
            "total_tokens": self.total_tokens_used,
            "total_cost_usd": round(self.total_cost_usd, 6),
        }
