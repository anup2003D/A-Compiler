"""
Schema Validator — Validates compiled app output against schema contracts.

Performs structural validation using Pydantic models:
  - Valid JSON structure
  - Required fields present
  - Type correctness
  - Enum value validity
  - Minimum cardinality (e.g., at least 1 table, 1 endpoint, 1 page)
"""

import logging
from dataclasses import dataclass, field
from typing import Any, Optional

from pydantic import ValidationError

from schemas.app_config import CompiledApp, DBSchema, APISchema, UISchema, AuthSchema

logger = logging.getLogger(__name__)


@dataclass
class ValidationError_:
    """A single validation error."""
    field: str
    error: str
    layer: str  # "db", "api", "ui", "auth", "root"
    severity: str = "error"  # "error", "warning"


@dataclass
class ValidationResult:
    """Result of schema validation."""
    is_valid: bool = True
    errors: list[ValidationError_] = field(default_factory=list)
    warnings: list[ValidationError_] = field(default_factory=list)

    def add_error(self, field: str, error: str, layer: str):
        self.errors.append(ValidationError_(field=field, error=error, layer=layer))
        self.is_valid = False

    def add_warning(self, field: str, error: str, layer: str):
        self.warnings.append(ValidationError_(field=field, error=error, layer=layer, severity="warning"))


def validate_compiled_app(compiled: CompiledApp) -> ValidationResult:
    """
    Validate a CompiledApp against all schema contracts.

    Checks:
      1. Structural validity (Pydantic handles this)
      2. Minimum cardinality
      3. Referential integrity within each layer
      4. Semantic correctness

    Returns:
        ValidationResult with all errors and warnings
    """
    result = ValidationResult()

    # -----------------------------------------------------------------------
    # 1. DB Schema validation
    # -----------------------------------------------------------------------
    db = compiled.db_schema
    if not db.tables:
        result.add_error("db_schema.tables", "DB schema has no tables", "db")
    else:
        for table in db.tables:
            if not table.columns:
                result.add_error(
                    f"db_schema.tables.{table.name}.columns",
                    f"Table '{table.name}' has no columns",
                    "db"
                )
            # Check for duplicate column names
            col_names = [c.name for c in table.columns]
            duplicates = set(n for n in col_names if col_names.count(n) > 1)
            if duplicates:
                result.add_warning(
                    f"db_schema.tables.{table.name}.columns",
                    f"Table '{table.name}' has duplicate columns: {duplicates}",
                    "db"
                )

    # -----------------------------------------------------------------------
    # 2. API Schema validation
    # -----------------------------------------------------------------------
    api = compiled.api_schema
    if not api.endpoints:
        result.add_error("api_schema.endpoints", "API schema has no endpoints", "api")
    else:
        # Check for duplicate endpoint paths
        seen = set()
        for ep in api.endpoints:
            key = f"{ep.method} {ep.path}"
            if key in seen:
                result.add_warning(
                    f"api_schema.endpoints",
                    f"Duplicate endpoint: {key}",
                    "api"
                )
            seen.add(key)

            # Validate HTTP method
            if ep.method not in ["GET", "POST", "PUT", "DELETE", "PATCH"]:
                result.add_error(
                    f"api_schema.endpoints.{ep.path}",
                    f"Invalid HTTP method: {ep.method}",
                    "api"
                )

    # -----------------------------------------------------------------------
    # 3. UI Schema validation
    # -----------------------------------------------------------------------
    ui = compiled.ui_schema
    if not ui.pages:
        result.add_error("ui_schema.pages", "UI schema has no pages", "ui")
    else:
        page_ids = set()
        component_ids = set()
        for page in ui.pages:
            if page.id in page_ids:
                result.add_warning(
                    f"ui_schema.pages.{page.id}",
                    f"Duplicate page ID: {page.id}",
                    "ui"
                )
            page_ids.add(page.id)

            for comp in page.components:
                if comp.id in component_ids:
                    result.add_warning(
                        f"ui_schema.pages.{page.id}.components.{comp.id}",
                        f"Duplicate component ID: {comp.id}",
                        "ui"
                    )
                component_ids.add(comp.id)

    # -----------------------------------------------------------------------
    # 4. Auth Schema validation
    # -----------------------------------------------------------------------
    auth = compiled.auth_schema
    if not auth.roles:
        result.add_error("auth_schema.roles", "Auth schema has no roles defined", "auth")
    else:
        # Check at least one default role
        has_default = any(r.is_default for r in auth.roles)
        if not has_default:
            result.add_warning(
                "auth_schema.roles",
                "No default role defined — new users won't have a role",
                "auth"
            )

    if not auth.auth_flows:
        result.add_error("auth_schema.auth_flows", "Auth schema has no auth flows", "auth")

    # -----------------------------------------------------------------------
    # 5. Root-level validation
    # -----------------------------------------------------------------------
    if not compiled.app_name:
        result.add_error("app_name", "App name is empty", "root")

    if result.is_valid:
        logger.info("Validation passed: all schemas are structurally valid")
    else:
        logger.warning(
            f"Validation failed: {len(result.errors)} errors, {len(result.warnings)} warnings"
        )

    return result
