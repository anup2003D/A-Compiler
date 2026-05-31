"""
Stage 1: LEXER — Intent Extraction

Parses raw natural language into a structured IntentGraph.
Like a compiler lexer that tokenizes source code, this stage
tokenizes the user's intent into discrete, typed elements.
"""

import json
import logging
from typing import Any

from schemas.intent import IntentGraph
from llm.client import GroqClient, LLMCallMetrics

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are the Intent Extraction stage of an AI application compiler.

Your job is to parse a natural language application description into a structured representation.
Think of yourself as a lexer: you break down the raw input into discrete, typed tokens.

RULES:
1. Extract ALL entities (data objects) mentioned or implied.
2. Identify ALL user roles. If none specified, assume at least 'admin' and 'user'.
3. List ALL features explicitly requested AND commonly implied ones.
4. Extract business rules — conditions and constraints on behavior.
5. Flag ambiguities — things that are unclear or underspecified.
6. Document assumptions — reasonable defaults you chose for gaps.
7. Be thorough: a CRM implies contacts, deals, activities even if not all mentioned.
8. Use snake_case for names, PascalCase for entity names.
9. Every application MUST have a User entity for authentication."""


def get_intent_schema() -> dict[str, Any]:
    """Return the JSON Schema for IntentGraph."""
    return {
        "type": "object",
        "properties": {
            "app_name": {"type": "string"},
            "app_description": {"type": "string"},
            "app_type": {
                "type": "string",
                "enum": ["crm", "ecommerce", "saas", "marketplace", "social", "productivity", "analytics", "other"]
            },
            "entities": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "description": {"type": "string"},
                        "attributes": {"type": "array", "items": {"type": "string"}}
                    },
                    "required": ["name", "description", "attributes"]
                }
            },
            "roles": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "description": {"type": "string"},
                        "is_default": {"type": "boolean"}
                    },
                    "required": ["name", "description", "is_default"]
                }
            },
            "features": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "description": {"type": "string"},
                        "priority": {"type": "string", "enum": ["must_have", "should_have", "nice_to_have"]},
                        "related_entities": {"type": "array", "items": {"type": "string"}}
                    },
                    "required": ["name", "description", "priority", "related_entities"]
                }
            },
            "business_rules": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "rule": {"type": "string"},
                        "condition": {"type": "string"},
                        "action": {"type": "string"},
                        "related_roles": {"type": "array", "items": {"type": "string"}}
                    },
                    "required": ["rule", "condition", "action", "related_roles"]
                }
            },
            "ambiguities": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "area": {"type": "string"},
                        "question": {"type": "string"},
                        "impact": {"type": "string", "enum": ["low", "medium", "high"]}
                    },
                    "required": ["area", "question", "impact"]
                }
            },
            "assumptions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "area": {"type": "string"},
                        "assumption": {"type": "string"},
                        "reasoning": {"type": "string"}
                    },
                    "required": ["area", "assumption", "reasoning"]
                }
            },
            "target_users": {"type": "string"},
            "complexity_estimate": {"type": "string", "enum": ["simple", "medium", "complex"]}
        },
        "required": [
            "app_name", "app_description", "app_type", "entities", "roles",
            "features", "business_rules", "ambiguities", "assumptions",
            "target_users", "complexity_estimate"
        ]
    }


def run_lexer(client: GroqClient, user_prompt: str) -> tuple[IntentGraph, LLMCallMetrics]:
    """
    Stage 1: Extract structured intent from raw user prompt.

    Args:
        client: Groq LLM client
        user_prompt: Raw natural language application description

    Returns:
        Tuple of (IntentGraph, metrics)
    """
    logger.info("Stage 1 (Lexer): Extracting intent from user prompt...")

    raw_output, metrics = client.generate_structured(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=f"Parse the following application description into structured intent:\n\n{user_prompt}",
        json_schema=get_intent_schema(),
        schema_name="intent_graph",
        max_tokens=4096,
    )

    # Validate with Pydantic
    intent = IntentGraph(**raw_output)

    # Post-processing: ensure we always have a User entity
    entity_names = [e.name for e in intent.entities]
    if "User" not in entity_names:
        from schemas.intent import Entity
        intent.entities.insert(0, Entity(
            name="User",
            description="Application user account",
            attributes=["email", "password", "name", "role", "created_at"]
        ))
        intent.assumptions.append(
            __import__("schemas.intent", fromlist=["Assumption"]).Assumption(
                area="authentication",
                assumption="Added User entity for authentication",
                reasoning="Every application needs user accounts for login"
            )
        )

    logger.info(
        f"Stage 1 complete: {len(intent.entities)} entities, "
        f"{len(intent.roles)} roles, {len(intent.features)} features"
    )
    return intent, metrics
