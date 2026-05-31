"""
Stage 3: CODE GENERATOR — Schema Generation

Generates the four core schemas (DB, API, UI, Auth) from the AppArchitecture.
Like a compiler's code generation phase, this transforms the AST into target representations.

Each sub-schema is generated with a separate focused LLM call for better reliability.
"""

import json
import logging
from typing import Any

from schemas.architecture import AppArchitecture
from schemas.app_config import DBSchema, APISchema, UISchema, AuthSchema
from llm.client import GroqClient, LLMCallMetrics

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# DB Schema Generation
# ---------------------------------------------------------------------------

DB_SYSTEM_PROMPT = """You are a Database Schema Generator for an AI application compiler.

Given an application architecture, generate a complete relational database schema.

RULES:
1. Create a table for each data entity.
2. Every table MUST have: id (integer, primary_key), created_at (datetime), updated_at (datetime).
3. Add foreign key columns for all relationships.
4. Use appropriate SQL types: varchar, integer, boolean, text, float, date, datetime, json.
5. Add indexes on foreign keys and frequently queried columns.
6. The users table MUST have: email (unique), password_hash, role, is_active columns.
7. Use snake_case for all table and column names.
8. Set nullable=false for required fields, nullable=true for optional fields."""


def get_db_schema_json_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "tables": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "description": {"type": "string"},
                        "columns": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "name": {"type": "string"},
                                    "data_type": {"type": "string"},
                                    "primary_key": {"type": "boolean"},
                                    "nullable": {"type": "boolean"},
                                    "unique": {"type": "boolean"},
                                    "default_value": {"type": ["string", "null"]},
                                    "description": {"type": "string"}
                                },
                                "required": ["name", "data_type", "primary_key", "nullable", "unique", "description"]
                            }
                        },
                        "foreign_keys": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "column": {"type": "string"},
                                    "references_table": {"type": "string"},
                                    "references_column": {"type": "string"},
                                    "on_delete": {"type": "string"}
                                },
                                "required": ["column", "references_table", "references_column", "on_delete"]
                            }
                        },
                        "indexes": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "name": {"type": "string"},
                                    "columns": {"type": "array", "items": {"type": "string"}},
                                    "unique": {"type": "boolean"}
                                },
                                "required": ["name", "columns", "unique"]
                            }
                        }
                    },
                    "required": ["name", "description", "columns", "foreign_keys", "indexes"]
                }
            }
        },
        "required": ["tables"]
    }


# ---------------------------------------------------------------------------
# API Schema Generation
# ---------------------------------------------------------------------------

API_SYSTEM_PROMPT = """You are an API Schema Generator for an AI application compiler.

Given an application architecture and its database schema, generate a complete REST API.

RULES:
1. Create CRUD endpoints for every entity: GET (list), GET/:id (single), POST (create), PUT/:id (update), DELETE/:id (delete).
2. All paths start with /api/.
3. List endpoints MUST support pagination via query params: page, limit.
4. Auth endpoints: POST /api/auth/login, POST /api/auth/register, POST /api/auth/logout.
5. Set auth_required=true for all endpoints except login and register.
6. Set appropriate required_role for each endpoint based on access rules.
7. Request body fields must match the entity's database columns (exclude id, created_at, updated_at from request).
8. Response body fields should include all entity columns.
9. Use proper HTTP methods: GET for reads, POST for creates, PUT for updates, DELETE for deletes.
10. Field types in validation must be: 'string', 'integer', 'float', 'boolean', 'email', 'date', 'array', 'object'."""


def get_api_schema_json_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "base_url": {"type": "string"},
            "endpoints": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "method": {"type": "string", "enum": ["GET", "POST", "PUT", "DELETE", "PATCH"]},
                        "description": {"type": "string"},
                        "entity": {"type": "string"},
                        "action": {"type": "string"},
                        "auth_required": {"type": "boolean"},
                        "required_role": {"type": "string"},
                        "request_body": {
                            "type": ["object", "null"],
                            "properties": {
                                "content_type": {"type": "string"},
                                "fields": {
                                    "type": "array",
                                    "items": {
                                        "type": "object",
                                        "properties": {
                                            "field": {"type": "string"},
                                            "field_type": {"type": "string"},
                                            "required": {"type": "boolean"},
                                            "min_length": {"type": ["integer", "null"]},
                                            "max_length": {"type": ["integer", "null"]},
                                            "min_value": {"type": ["number", "null"]},
                                            "max_value": {"type": ["number", "null"]},
                                            "pattern": {"type": ["string", "null"]}
                                        },
                                        "required": ["field", "field_type", "required"]
                                    }
                                }
                            },
                            "required": ["content_type", "fields"]
                        },
                        "response_body": {
                            "type": ["object", "null"],
                            "properties": {
                                "content_type": {"type": "string"},
                                "fields": {
                                    "type": "array",
                                    "items": {
                                        "type": "object",
                                        "properties": {
                                            "field": {"type": "string"},
                                            "field_type": {"type": "string"},
                                            "description": {"type": "string"}
                                        },
                                        "required": ["field", "field_type", "description"]
                                    }
                                },
                                "is_array": {"type": "boolean"},
                                "is_paginated": {"type": "boolean"}
                            },
                            "required": ["content_type", "fields", "is_array", "is_paginated"]
                        },
                        "query_params": {"type": "array", "items": {"type": "string"}}
                    },
                    "required": ["path", "method", "description", "entity", "action", "auth_required", "required_role", "query_params"]
                }
            }
        },
        "required": ["base_url", "endpoints"]
    }


# ---------------------------------------------------------------------------
# UI Schema Generation
# ---------------------------------------------------------------------------

UI_SYSTEM_PROMPT = """You are a UI Schema Generator for an AI application compiler.

Given an application architecture and its API schema, generate a complete UI specification.

RULES:
1. Create a page for each page in the architecture.
2. Every component MUST have a unique id (use format: page_name_component_type_index).
3. Data bindings must reference EXISTING API endpoints from the API schema.
4. Component types: 'form', 'data_table', 'stat_card', 'chart', 'list', 'detail_view', 'hero', 'card_grid', 'modal', 'sidebar_nav'.
5. Action types: 'navigate', 'submit', 'delete', 'modal', 'export', 'custom'.
6. The login and register pages should NOT show in navigation.
7. Dashboard should have stat_cards and charts for key metrics.
8. List pages should have data_table components with create/edit/delete actions.
9. Layout options: 'single_column', 'two_column', 'grid', 'dashboard'.
10. Set a nice primary_color hex value. Use a modern, professional palette.
11. Every data_table MUST have display_fields that match the API response fields."""


def get_ui_schema_json_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "app_name": {"type": "string"},
            "theme": {"type": "string", "enum": ["dark", "light"]},
            "primary_color": {"type": "string"},
            "navigation_type": {"type": "string", "enum": ["sidebar", "topbar", "both"]},
            "pages": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "title": {"type": "string"},
                        "route": {"type": "string"},
                        "icon": {"type": "string"},
                        "required_role": {"type": "string"},
                        "show_in_nav": {"type": "boolean"},
                        "is_default": {"type": "boolean"},
                        "layout": {"type": "string"},
                        "components": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "id": {"type": "string"},
                                    "component_type": {"type": "string"},
                                    "title": {"type": "string"},
                                    "description": {"type": "string"},
                                    "data_binding": {
                                        "type": ["object", "null"],
                                        "properties": {
                                            "source_endpoint": {"type": "string"},
                                            "source_method": {"type": "string"},
                                            "display_fields": {"type": "array", "items": {"type": "string"}},
                                            "editable_fields": {"type": "array", "items": {"type": "string"}}
                                        },
                                        "required": ["source_endpoint", "source_method", "display_fields", "editable_fields"]
                                    },
                                    "actions": {
                                        "type": "array",
                                        "items": {
                                            "type": "object",
                                            "properties": {
                                                "label": {"type": "string"},
                                                "action_type": {"type": "string"},
                                                "target": {"type": "string"},
                                                "confirm_required": {"type": "boolean"},
                                                "icon": {"type": "string"}
                                            },
                                            "required": ["label", "action_type", "target", "confirm_required", "icon"]
                                        }
                                    },
                                    "layout_width": {"type": "string"},
                                    "visible_to_roles": {"type": "array", "items": {"type": "string"}},
                                    "config": {"type": "object"}
                                },
                                "required": ["id", "component_type", "title", "description", "actions", "layout_width", "visible_to_roles", "config"]
                            }
                        }
                    },
                    "required": ["id", "title", "route", "icon", "required_role", "show_in_nav", "is_default", "layout", "components"]
                }
            }
        },
        "required": ["app_name", "theme", "primary_color", "navigation_type", "pages"]
    }


# ---------------------------------------------------------------------------
# Auth Schema Generation
# ---------------------------------------------------------------------------

AUTH_SYSTEM_PROMPT = """You are an Auth Schema Generator for an AI application compiler.

Given an application architecture, generate a complete authentication and authorization schema.

RULES:
1. Define ALL roles from the architecture with their permissions.
2. Permissions must reference EXISTING entities and pages from the architecture.
3. Auth flows MUST include at minimum: login, register, logout.
4. Login requires: email, password. Register requires: email, password, name.
5. Each role must have explicit permissions for every entity.
6. Admin role gets 'all' permissions on everything.
7. Default role (is_default=true) should be the most basic/restricted role.
8. Use descriptive display_name for roles (e.g., 'Admin' not 'admin')."""


def get_auth_schema_json_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "auth_method": {"type": "string", "enum": ["email_password", "oauth", "magic_link"]},
            "token_type": {"type": "string", "enum": ["jwt", "session"]},
            "session_duration_hours": {"type": "integer"},
            "roles": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "display_name": {"type": "string"},
                        "description": {"type": "string"},
                        "is_default": {"type": "boolean"},
                        "permissions": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "resource": {"type": "string"},
                                    "actions": {"type": "array", "items": {"type": "string"}}
                                },
                                "required": ["resource", "actions"]
                            }
                        }
                    },
                    "required": ["name", "display_name", "description", "is_default", "permissions"]
                }
            },
            "auth_flows": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "flow_type": {"type": "string"},
                        "fields": {"type": "array", "items": {"type": "string"}},
                        "redirect_to": {"type": "string"},
                        "description": {"type": "string"}
                    },
                    "required": ["flow_type", "fields", "redirect_to", "description"]
                }
            }
        },
        "required": ["auth_method", "token_type", "session_duration_hours", "roles", "auth_flows"]
    }


# ---------------------------------------------------------------------------
# Main Code Generation Function
# ---------------------------------------------------------------------------

def run_codegen(
    client: GroqClient, architecture: AppArchitecture
) -> tuple[DBSchema, APISchema, UISchema, AuthSchema, list[LLMCallMetrics]]:
    """
    Stage 3: Generate all four schemas from the AppArchitecture.

    Generates DB first (API depends on it), then API (UI depends on it),
    then UI and Auth (which can reference API).

    Args:
        client: Groq LLM client
        architecture: App architecture from Stage 2

    Returns:
        Tuple of (DBSchema, APISchema, UISchema, AuthSchema, list of metrics)
    """

    import copy
    from math import floor
    all_metrics = []
    # Truncate architecture if too large for LLM (token limit ~12000, safe cap ~9000 chars)
    def get_arch_json_limited(arch, max_chars=7000):
        arch_copy = copy.deepcopy(arch)
        # Limit entities, relationships, pages if needed
        for field in ["data_entities", "relationships", "pages"]:
            items = getattr(arch_copy, field, None)
            if items and len(items) > 0:
                # Start with all, then reduce if too large
                while True:
                    arch_json = arch_copy.model_dump_json(indent=2)
                    if len(arch_json) <= max_chars or len(items) <= 1:
                        break
                    # Remove last item and try again
                    setattr(arch_copy, field, items[:-1])
                    items = getattr(arch_copy, field)
        return arch_copy.model_dump_json(indent=2)

    arch_json = get_arch_json_limited(architecture)

    # 1. Generate DB Schema first (others depend on it)
    logger.info("Stage 3a (CodeGen): Generating DB schema...")
    db_raw, db_metrics = client.generate_structured(
        system_prompt=DB_SYSTEM_PROMPT,
        user_prompt=f"Generate the database schema for this application:\n\n```json\n{arch_json}\n```",
        json_schema=get_db_schema_json_schema(),
        schema_name="db_schema",
        max_tokens=4096,
    )
    db_schema = DBSchema(**db_raw)
    all_metrics.append(db_metrics)
    logger.info(f"  DB schema: {len(db_schema.tables)} tables")

    # 2. Generate API Schema (depends on DB)
    logger.info("Stage 3b (CodeGen): Generating API schema...")
    db_json = db_schema.model_dump_json(indent=2)
    api_raw, api_metrics = client.generate_structured(
        system_prompt=API_SYSTEM_PROMPT,
        user_prompt=(
            f"Generate the REST API schema for this application.\n\n"
            f"ARCHITECTURE:\n```json\n{arch_json}\n```\n\n"
            f"DATABASE SCHEMA:\n```json\n{db_json}\n```"
        ),
        json_schema=get_api_schema_json_schema(),
        schema_name="api_schema",
        max_tokens=8192,
    )
    api_schema = APISchema(**api_raw)
    all_metrics.append(api_metrics)
    logger.info(f"  API schema: {len(api_schema.endpoints)} endpoints")

    # 3. Generate UI Schema (depends on API)
    logger.info("Stage 3c (CodeGen): Generating UI schema...")
    api_json = api_schema.model_dump_json(indent=2)
    ui_raw, ui_metrics = client.generate_structured(
        system_prompt=UI_SYSTEM_PROMPT,
        user_prompt=(
            f"Generate the UI schema for this application.\n\n"
            f"ARCHITECTURE:\n```json\n{arch_json}\n```\n\n"
            f"API SCHEMA:\n```json\n{api_json}\n```"
        ),
        json_schema=get_ui_schema_json_schema(),
        schema_name="ui_schema",
        max_tokens=8192,
    )
    ui_schema = UISchema(**ui_raw)
    all_metrics.append(ui_metrics)
    logger.info(f"  UI schema: {len(ui_schema.pages)} pages")

    # 4. Generate Auth Schema
    logger.info("Stage 3d (CodeGen): Generating Auth schema...")
    auth_raw, auth_metrics = client.generate_structured(
        system_prompt=AUTH_SYSTEM_PROMPT,
        user_prompt=(
            f"Generate the auth schema for this application.\n\n"
            f"ARCHITECTURE:\n```json\n{arch_json}\n```"
        ),
        json_schema=get_auth_schema_json_schema(),
        schema_name="auth_schema",
        max_tokens=4096,
    )
    auth_schema = AuthSchema(**auth_raw)
    all_metrics.append(auth_metrics)
    logger.info(f"  Auth schema: {len(auth_schema.roles)} roles, {len(auth_schema.auth_flows)} flows")

    return db_schema, api_schema, ui_schema, auth_schema, all_metrics
