"""
Stage 5: OPTIMIZER — Refinement Pass

Final optimization stage that uses the consistency report to fix issues
and add missing defaults. Uses both rule-based fixes and targeted LLM
re-generation for complex issues.
"""

import json
import logging
from typing import Any

from schemas.app_config import (
    DBSchema, APISchema, UISchema, AuthSchema, CompiledApp,
    CompilationMetrics, Table, Column, Endpoint, RequestBody,
    ResponseBody, ResponseField, FieldValidation, AuthFlow
)
from compiler.stage4_linker import ConsistencyReport, ConsistencyIssue
from llm.client import GroqClient, LLMCallMetrics

logger = logging.getLogger(__name__)

OPTIMIZER_SYSTEM_PROMPT = """You are the Optimizer stage of an AI application compiler.

You receive schemas with consistency issues and must fix them.
Fix ONLY the specific issues listed. Do NOT change anything else.
Preserve all existing correct data."""


def _apply_rule_based_fixes(
    db_schema: DBSchema,
    api_schema: APISchema,
    ui_schema: UISchema,
    auth_schema: AuthSchema,
    report: ConsistencyReport,
) -> list[str]:
    """
    Apply automatic rule-based fixes for auto_fixable issues.
    Returns list of fix descriptions.
    """
    fixes_applied = []

    for issue in report.issues:
        if not issue.auto_fixable:
            continue

        if issue.issue_type == "missing_primary_key":
            # Add id column to tables missing primary keys
            for table in db_schema.tables:
                has_pk = any(c.primary_key for c in table.columns)
                if not has_pk:
                    table.columns.insert(0, Column(
                        name="id",
                        data_type="integer",
                        primary_key=True,
                        nullable=False,
                        unique=True,
                        description="Auto-generated primary key"
                    ))
                    fixes_applied.append(f"Added 'id' primary key to table '{table.name}'")

        elif issue.issue_type == "invalid_fk_column":
            # Fix FK to reference 'id' by default
            for table in db_schema.tables:
                for fk in table.foreign_keys:
                    if fk.references_table in {t.name for t in db_schema.tables}:
                        ref_cols = {c.name for c in next(
                            t for t in db_schema.tables if t.name == fk.references_table
                        ).columns}
                        if fk.references_column not in ref_cols:
                            fk.references_column = "id"
                            fixes_applied.append(
                                f"Fixed FK in '{table.name}.{fk.column}' to reference '{fk.references_table}.id'"
                            )

        elif issue.issue_type == "missing_users_table":
            # Add a users table
            users_table = Table(
                name="users",
                description="Application user accounts",
                columns=[
                    Column(name="id", data_type="integer", primary_key=True, nullable=False, unique=True, description="User ID"),
                    Column(name="email", data_type="varchar", nullable=False, unique=True, description="User email"),
                    Column(name="password_hash", data_type="varchar", nullable=False, description="Hashed password"),
                    Column(name="name", data_type="varchar", nullable=False, description="Full name"),
                    Column(name="role", data_type="varchar", nullable=False, default_value="user", description="User role"),
                    Column(name="is_active", data_type="boolean", nullable=False, default_value="true", description="Account active status"),
                    Column(name="created_at", data_type="datetime", nullable=False, description="Account creation timestamp"),
                    Column(name="updated_at", data_type="datetime", nullable=False, description="Last update timestamp"),
                ],
                foreign_keys=[],
                indexes=[]
            )
            db_schema.tables.insert(0, users_table)
            fixes_applied.append("Added 'users' table with standard auth columns")

        elif issue.issue_type == "missing_auth_flow":
            flow_type = issue.description.split("'")[1]  # Extract flow name
            if flow_type == "login":
                auth_schema.auth_flows.append(AuthFlow(
                    flow_type="login",
                    fields=["email", "password"],
                    redirect_to="/dashboard",
                    description="User login with email and password"
                ))
            elif flow_type == "register":
                auth_schema.auth_flows.append(AuthFlow(
                    flow_type="register",
                    fields=["name", "email", "password"],
                    redirect_to="/dashboard",
                    description="New user registration"
                ))
            fixes_applied.append(f"Added missing '{flow_type}' auth flow")

    return fixes_applied


def run_optimizer(
    client: GroqClient,
    db_schema: DBSchema,
    api_schema: APISchema,
    ui_schema: UISchema,
    auth_schema: AuthSchema,
    report: ConsistencyReport,
    intent_assumptions: list[str],
) -> tuple[CompiledApp, list[LLMCallMetrics]]:
    """
    Stage 5: Optimize and finalize the compiled app config.

    1. Apply rule-based fixes for auto_fixable issues
    2. Use LLM for complex unfixable issues (if any critical ones remain)
    3. Assemble final CompiledApp

    Args:
        client: Groq LLM client
        db_schema: DB schema from Stage 3
        api_schema: API schema from Stage 3
        ui_schema: UI schema from Stage 3
        auth_schema: Auth schema from Stage 3
        report: Consistency report from Stage 4
        intent_assumptions: Assumptions from Stage 1

    Returns:
        Tuple of (CompiledApp, list of metrics)
    """
    logger.info("Stage 5 (Optimizer): Refining and finalizing...")
    all_metrics = []
    warnings = []

    # 1. Apply rule-based fixes
    fixes = _apply_rule_based_fixes(db_schema, api_schema, ui_schema, auth_schema, report)
    for fix in fixes:
        logger.info(f"  Auto-fix applied: {fix}")

    # 2. Collect remaining non-auto-fixable errors
    remaining_errors = [
        i for i in report.issues
        if i.severity == "error" and not i.auto_fixable
    ]

    remaining_warnings = [
        i for i in report.issues
        if i.severity == "warning"
    ]

    # Add warnings to output
    for w in remaining_warnings:
        warnings.append(f"[{w.layer}] {w.description}")

    # 3. If there are remaining critical errors, attempt LLM-based repair
    if remaining_errors:
        logger.info(f"  Attempting LLM repair for {len(remaining_errors)} critical issues...")
        error_descriptions = [
            f"[{e.layer}] {e.description} — Suggestion: {e.fix_suggestion}"
            for e in remaining_errors
        ]

        # We'll send the specific broken schemas for repair
        repair_prompt = (
            f"Fix these consistency issues in the schemas:\n\n"
            + "\n".join(f"- {e}" for e in error_descriptions)
            + f"\n\nDB Schema:\n```json\n{db_schema.model_dump_json(indent=2)}\n```"
            + f"\n\nAPI Schema:\n```json\n{api_schema.model_dump_json(indent=2)}\n```"
        )

        try:
            repaired, metrics = client.generate_structured(
                system_prompt=OPTIMIZER_SYSTEM_PROMPT,
                user_prompt=repair_prompt,
                json_schema={
                    "type": "object",
                    "properties": {
                        "db_tables_fixed": {"type": "array", "items": {"type": "string"}},
                        "api_endpoints_fixed": {"type": "array", "items": {"type": "string"}},
                        "fixes_summary": {"type": "array", "items": {"type": "string"}}
                    },
                    "required": ["fixes_summary"]
                },
                schema_name="optimizer_repair",
                max_tokens=2048,
            )
            all_metrics.append(metrics)

            if "fixes_summary" in repaired:
                for fix in repaired["fixes_summary"]:
                    warnings.append(f"[optimizer] {fix}")
        except Exception as e:
            logger.warning(f"  LLM repair failed: {e}. Proceeding with remaining issues as warnings.")
            for err in remaining_errors:
                warnings.append(f"[unresolved] {err.description}")

    # 4. Assemble the final CompiledApp
    compiled = CompiledApp(
        app_name=ui_schema.app_name,
        app_description=f"AI-compiled application: {ui_schema.app_name}",
        db_schema=db_schema,
        api_schema=api_schema,
        ui_schema=ui_schema,
        auth_schema=auth_schema,
        assumptions=intent_assumptions,
        warnings=warnings,
    )

    logger.info(f"Stage 5 complete: {len(fixes)} auto-fixes, {len(warnings)} warnings")
    return compiled, all_metrics
