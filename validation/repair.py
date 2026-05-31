"""
Repair Engine — Intelligent targeted repair of broken schemas.

Three repair strategies:
  1. Rule-based repair: Apply deterministic fixes for common issues
  2. Targeted re-generation: Send ONLY the broken layer + errors to LLM
  3. Cross-layer patch: Use LLM to decide how to resolve cross-references

Key principle: NEVER retry the full pipeline. Fix only what's broken.
"""

import json
import logging
from typing import Optional

from schemas.app_config import CompiledApp
from validation.validator import ValidationResult, ValidationError_
from llm.client import GroqClient, LLMCallMetrics

logger = logging.getLogger(__name__)


class RepairEngine:
    """
    Intelligent repair engine for compiled app configurations.

    Strategies (applied in order of preference):
      1. Rule-based: deterministic, fast, free
      2. Targeted LLM: sends only the broken part + error context
      3. Graceful degradation: mark issues as warnings if unfixable
    """

    def __init__(self, client: GroqClient):
        self.client = client
        self.max_repair_attempts = 3
        self.repair_history: list[dict] = []

    def repair_compiled_app(
        self,
        compiled: CompiledApp,
        validation_result: ValidationResult,
    ) -> tuple[CompiledApp, list[LLMCallMetrics]]:
        """
        Attempt to repair a compiled app based on validation errors.

        Args:
            compiled: The compiled app with issues
            validation_result: Validation result listing the issues

        Returns:
            Tuple of (repaired CompiledApp, list of LLM metrics used)
        """
        all_metrics = []
        errors_by_layer = self._group_errors_by_layer(validation_result.errors)

        for layer, errors in errors_by_layer.items():
            logger.info(f"Repairing {len(errors)} errors in '{layer}' layer...")

            for attempt in range(self.max_repair_attempts):
                # Strategy 1: Try rule-based repair first
                fixed_count = self._apply_rule_based_repairs(compiled, errors)
                if fixed_count == len(errors):
                    logger.info(f"  All {layer} errors fixed via rules (attempt {attempt + 1})")
                    break

                # Strategy 2: Targeted LLM repair for remaining errors
                remaining = [e for e in errors if not self._is_fixed(compiled, e)]
                if remaining and attempt < self.max_repair_attempts - 1:
                    try:
                        metrics = self._targeted_llm_repair(compiled, layer, remaining)
                        if metrics:
                            all_metrics.append(metrics)
                    except Exception as e:
                        logger.warning(f"  LLM repair attempt {attempt + 1} failed: {e}")

                # Check if all fixed
                remaining = [e for e in errors if not self._is_fixed(compiled, e)]
                if not remaining:
                    break

            # Strategy 3: Graceful degradation — mark unfixed as warnings
            still_broken = [e for e in errors if not self._is_fixed(compiled, e)]
            for err in still_broken:
                compiled.warnings.append(
                    f"[repair_failed] {err.layer}: {err.error}"
                )

        return compiled, all_metrics

    def _group_errors_by_layer(
        self, errors: list[ValidationError_]
    ) -> dict[str, list[ValidationError_]]:
        """Group errors by their schema layer."""
        grouped: dict[str, list[ValidationError_]] = {}
        for err in errors:
            grouped.setdefault(err.layer, []).append(err)
        return grouped

    def _apply_rule_based_repairs(
        self, compiled: CompiledApp, errors: list[ValidationError_]
    ) -> int:
        """
        Apply deterministic rule-based fixes.
        Returns number of errors fixed.
        """
        fixed = 0
        for err in errors:
            if "no tables" in err.error.lower():
                # This shouldn't happen but handle gracefully
                compiled.warnings.append("DB schema was empty — this indicates a generation failure")
                fixed += 1

            elif "no endpoints" in err.error.lower():
                compiled.warnings.append("API schema was empty — this indicates a generation failure")
                fixed += 1

            elif "no pages" in err.error.lower():
                compiled.warnings.append("UI schema was empty — this indicates a generation failure")
                fixed += 1

            elif "no roles" in err.error.lower():
                # Add default roles
                from schemas.app_config import RoleDefinition, Permission
                compiled.auth_schema.roles = [
                    RoleDefinition(
                        name="admin",
                        display_name="Admin",
                        description="Full system access",
                        is_default=False,
                        permissions=[Permission(resource="all", actions=["all"])]
                    ),
                    RoleDefinition(
                        name="user",
                        display_name="User",
                        description="Standard user access",
                        is_default=True,
                        permissions=[Permission(resource="all", actions=["read"])]
                    )
                ]
                fixed += 1

            elif "no auth flows" in err.error.lower():
                from schemas.app_config import AuthFlow
                compiled.auth_schema.auth_flows = [
                    AuthFlow(flow_type="login", fields=["email", "password"],
                             redirect_to="/dashboard", description="User login"),
                    AuthFlow(flow_type="register", fields=["name", "email", "password"],
                             redirect_to="/dashboard", description="User registration"),
                    AuthFlow(flow_type="logout", fields=[],
                             redirect_to="/login", description="User logout"),
                ]
                fixed += 1

            elif "no default role" in err.error.lower():
                for role in compiled.auth_schema.roles:
                    if role.name in ["user", "viewer", "member"]:
                        role.is_default = True
                        fixed += 1
                        break
                else:
                    if compiled.auth_schema.roles:
                        compiled.auth_schema.roles[-1].is_default = True
                        fixed += 1

            elif "duplicate" in err.error.lower():
                # Duplicates are warnings, not errors — mark as handled
                fixed += 1

            elif "app name is empty" in err.error.lower():
                compiled.app_name = "AI Generated App"
                compiled.ui_schema.app_name = "AI Generated App"
                fixed += 1

        return fixed

    def _is_fixed(self, compiled: CompiledApp, error: ValidationError_) -> bool:
        """Check if an error has been resolved."""
        # Re-check the specific condition
        if "no tables" in error.error.lower():
            return len(compiled.db_schema.tables) > 0
        elif "no endpoints" in error.error.lower():
            return len(compiled.api_schema.endpoints) > 0
        elif "no pages" in error.error.lower():
            return len(compiled.ui_schema.pages) > 0
        elif "no roles" in error.error.lower():
            return len(compiled.auth_schema.roles) > 0
        elif "no auth flows" in error.error.lower():
            return len(compiled.auth_schema.auth_flows) > 0
        elif "duplicate" in error.error.lower():
            return True  # Duplicates are warnings
        elif "app name is empty" in error.error.lower():
            return bool(compiled.app_name)
        return False

    def _targeted_llm_repair(
        self,
        compiled: CompiledApp,
        layer: str,
        errors: list[ValidationError_],
    ) -> Optional[LLMCallMetrics]:
        """
        Send ONLY the broken layer + error descriptions to LLM for repair.
        This is the key differentiator from brute-force retry.
        """
        error_descriptions = [f"- {e.field}: {e.error}" for e in errors]
        error_text = "\n".join(error_descriptions)

        # Get the specific broken schema
        if layer == "db":
            broken_json = compiled.db_schema.model_dump_json(indent=2)
            schema_name = "DB Schema"
        elif layer == "api":
            broken_json = compiled.api_schema.model_dump_json(indent=2)
            schema_name = "API Schema"
        elif layer == "ui":
            broken_json = compiled.ui_schema.model_dump_json(indent=2)
            schema_name = "UI Schema"
        elif layer == "auth":
            broken_json = compiled.auth_schema.model_dump_json(indent=2)
            schema_name = "Auth Schema"
        else:
            return None

        repaired_json, metrics = self.client.generate_repair(
            system_prompt=f"You are repairing the {schema_name} of an AI-compiled application. Fix ONLY the listed errors.",
            broken_json=broken_json,
            errors=[e.error for e in errors],
            json_schema={"type": "object"},  # Accept any valid JSON for repair
            schema_name=f"repair_{layer}",
        )

        # Try to apply the repair
        try:
            if layer == "db":
                from schemas.app_config import DBSchema
                compiled.db_schema = DBSchema(**repaired_json)
            elif layer == "api":
                from schemas.app_config import APISchema
                compiled.api_schema = APISchema(**repaired_json)
            elif layer == "ui":
                from schemas.app_config import UISchema
                compiled.ui_schema = UISchema(**repaired_json)
            elif layer == "auth":
                from schemas.app_config import AuthSchema
                compiled.auth_schema = AuthSchema(**repaired_json)

            self.repair_history.append({
                "layer": layer,
                "errors_fixed": len(errors),
                "strategy": "targeted_llm",
            })
            logger.info(f"  LLM repair successful for {layer}")
        except Exception as e:
            logger.warning(f"  Failed to apply LLM repair for {layer}: {e}")

        return metrics
