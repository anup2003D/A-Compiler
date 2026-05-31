"""
Stage 2: PARSER — System Design / Architecture Generation

Converts the IntentGraph (token stream) into an AppArchitecture (AST).
Defines pages, data models with fields, relationships, user flows, and access rules.
"""

import json
import logging
from typing import Any

from schemas.intent import IntentGraph
from schemas.architecture import AppArchitecture
from llm.client import GroqClient, LLMCallMetrics

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are the System Design stage of an AI application compiler.

You receive a structured IntentGraph and must produce a complete AppArchitecture.
Think of yourself as a parser: you build the AST (Abstract Syntax Tree) from tokens.

RULES:
1. Create a page for every major feature. At minimum: login, register, dashboard.
2. Define complete data entities with ALL fields (include id, created_at, updated_at for every entity).
3. Define relationships between entities using foreign keys.
4. For every entity referenced by the User entity, include a user_id foreign key.
5. Create user flows for the most important journeys.
6. Define access rules for every role-resource combination.
7. Every page must have at least one component.
8. Every data entity must have a unique table_name in snake_case.
9. Field types must be one of: 'string', 'integer', 'float', 'boolean', 'date', 'datetime', 'email', 'url', 'text', 'enum', 'json'.
10. Relationship types must be: 'one_to_one', 'one_to_many', 'many_to_many'.
11. Component types must be: 'form', 'table', 'card', 'chart', 'stat_card', 'list', 'modal', 'navbar', 'sidebar', 'hero', 'detail_view'.
12. The navigation_structure should list page names in the order they appear in the sidebar/navbar."""


def get_architecture_schema() -> dict[str, Any]:
    """Return the JSON Schema for AppArchitecture."""
    return {
        "type": "object",
        "properties": {
            "app_name": {"type": "string"},
            "app_description": {"type": "string"},
            "pages": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "title": {"type": "string"},
                        "route": {"type": "string"},
                        "description": {"type": "string"},
                        "components": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "component_type": {"type": "string"},
                                    "title": {"type": "string"},
                                    "data_source": {"type": "string"},
                                    "fields": {"type": "array", "items": {"type": "string"}},
                                    "actions": {"type": "array", "items": {"type": "string"}},
                                    "description": {"type": "string"}
                                },
                                "required": ["component_type", "title", "data_source", "fields", "actions", "description"]
                            }
                        },
                        "required_role": {"type": "string"},
                        "is_default": {"type": "boolean"}
                    },
                    "required": ["name", "title", "route", "description", "components", "required_role", "is_default"]
                }
            },
            "data_entities": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "table_name": {"type": "string"},
                        "description": {"type": "string"},
                        "fields": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "name": {"type": "string"},
                                    "field_type": {"type": "string"},
                                    "required": {"type": "boolean"},
                                    "unique": {"type": "boolean"},
                                    "default_value": {"type": ["string", "null"]},
                                    "enum_values": {"type": "array", "items": {"type": "string"}},
                                    "description": {"type": "string"}
                                },
                                "required": ["name", "field_type", "required", "unique", "description"]
                            }
                        },
                        "is_user_entity": {"type": "boolean"}
                    },
                    "required": ["name", "table_name", "description", "fields", "is_user_entity"]
                }
            },
            "relationships": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "from_entity": {"type": "string"},
                        "to_entity": {"type": "string"},
                        "relation_type": {"type": "string"},
                        "foreign_key_field": {"type": "string"},
                        "description": {"type": "string"}
                    },
                    "required": ["from_entity", "to_entity", "relation_type", "foreign_key_field", "description"]
                }
            },
            "user_flows": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "description": {"type": "string"},
                        "steps": {"type": "array", "items": {"type": "string"}},
                        "roles": {"type": "array", "items": {"type": "string"}}
                    },
                    "required": ["name", "description", "steps", "roles"]
                }
            },
            "access_rules": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "role": {"type": "string"},
                        "resource": {"type": "string"},
                        "actions": {"type": "array", "items": {"type": "string"}}
                    },
                    "required": ["role", "resource", "actions"]
                }
            },
            "navigation_structure": {
                "type": "array",
                "items": {"type": "string"}
            }
        },
        "required": [
            "app_name", "app_description", "pages", "data_entities",
            "relationships", "user_flows", "access_rules", "navigation_structure"
        ]
    }


def run_parser(
    client: GroqClient, intent: IntentGraph
) -> tuple[AppArchitecture, LLMCallMetrics]:
    """
    Stage 2: Convert IntentGraph → AppArchitecture.

    Args:
        client: Groq LLM client
        intent: Structured intent from Stage 1

    Returns:
        Tuple of (AppArchitecture, metrics)
    """
    logger.info("Stage 2 (Parser): Generating application architecture...")

    # Serialize intent for the prompt
    intent_json = intent.model_dump_json(indent=2)

    user_prompt = (
        f"Convert the following structured intent into a complete application architecture.\n\n"
        f"INTENT:\n```json\n{intent_json}\n```\n\n"
        f"Generate a complete architecture with pages, data entities (with full field definitions), "
        f"relationships, user flows, and access rules. "
        f"Every entity MUST have 'id' (integer, primary key), 'created_at' (datetime), and 'updated_at' (datetime) fields."
    )

    raw_output, metrics = client.generate_structured(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=user_prompt,
        json_schema=get_architecture_schema(),
        schema_name="app_architecture",
        max_tokens=8192,
    )


    # Pre-validation: Ensure all relationships have a valid foreign_key_field
    if "relationships" in raw_output and isinstance(raw_output["relationships"], list):
        for idx, rel in enumerate(raw_output["relationships"]):
            if rel.get("foreign_key_field") is None or not isinstance(rel.get("foreign_key_field"), str):
                logger.warning(f"Relationship {idx} missing or invalid foreign_key_field. Setting to empty string.")
                rel["foreign_key_field"] = ""  # or use a placeholder like 'unknown_fk'

    architecture = AppArchitecture(**raw_output)

    logger.info(
        f"Stage 2 complete: {len(architecture.pages)} pages, "
        f"{len(architecture.data_entities)} entities, "
        f"{len(architecture.relationships)} relationships"
    )
    return architecture, metrics
