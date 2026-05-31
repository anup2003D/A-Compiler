"""
Stage 4: LINKER — Cross-Layer Consistency Checker

Performs programmatic (non-LLM) validation across all four schemas to ensure
they reference each other correctly. Like a linker resolving symbols across
object files, this stage resolves references across schema layers.

Checks:
  - API endpoints reference valid DB tables/columns
  - UI components bind to valid API endpoints
  - Auth roles match across all layers
  - Foreign keys reference existing tables
  - No orphaned entities
"""

import logging
from dataclasses import dataclass, field

from schemas.app_config import DBSchema, APISchema, UISchema, AuthSchema

logger = logging.getLogger(__name__)


@dataclass
class ConsistencyIssue:
    """A single consistency issue found across layers."""
    severity: str  # "error", "warning", "info"
    layer: str  # "db", "api", "ui", "auth", "cross"
    issue_type: str  # Categorized type for repair routing
    description: str
    fix_suggestion: str
    auto_fixable: bool = False


@dataclass
class ConsistencyReport:
    """Report from the cross-layer consistency check."""
    issues: list[ConsistencyIssue] = field(default_factory=list)
    checks_performed: int = 0
    errors_found: int = 0
    warnings_found: int = 0

    @property
    def is_consistent(self) -> bool:
        return self.errors_found == 0

    def add_issue(self, issue: ConsistencyIssue):
        self.issues.append(issue)
        if issue.severity == "error":
            self.errors_found += 1
        elif issue.severity == "warning":
            self.warnings_found += 1


def run_linker(
    db_schema: DBSchema,
    api_schema: APISchema,
    ui_schema: UISchema,
    auth_schema: AuthSchema,
) -> ConsistencyReport:
    """
    Stage 4: Check cross-layer consistency across all schemas.

    This is entirely programmatic — no LLM calls needed.

    Returns:
        ConsistencyReport with all issues found.
    """
    logger.info("Stage 4 (Linker): Checking cross-layer consistency...")
    report = ConsistencyReport()

    # Build lookup indexes
    db_tables = {t.name: t for t in db_schema.tables}
    db_table_columns = {}
    for table in db_schema.tables:
        db_table_columns[table.name] = {c.name for c in table.columns}

    api_endpoints = {}
    for ep in api_schema.endpoints:
        key = f"{ep.method} {ep.path}"
        api_endpoints[key] = ep

    api_paths = {ep.path for ep in api_schema.endpoints}
    api_entities = {ep.entity for ep in api_schema.endpoints if ep.entity}

    ui_pages = {p.id: p for p in ui_schema.pages}
    auth_roles = {r.name for r in auth_schema.roles}

    # -----------------------------------------------------------------------
    # Check 1: DB internal consistency
    # -----------------------------------------------------------------------
    report.checks_performed += 1
    for table in db_schema.tables:
        # Check foreign keys reference existing tables
        for fk in table.foreign_keys:
            if fk.references_table not in db_tables:
                report.add_issue(ConsistencyIssue(
                    severity="error",
                    layer="db",
                    issue_type="invalid_foreign_key",
                    description=f"Table '{table.name}' FK '{fk.column}' references non-existent table '{fk.references_table}'",
                    fix_suggestion=f"Either create table '{fk.references_table}' or remove the FK",
                    auto_fixable=False,
                ))
            elif fk.references_column not in db_table_columns.get(fk.references_table, set()):
                report.add_issue(ConsistencyIssue(
                    severity="error",
                    layer="db",
                    issue_type="invalid_fk_column",
                    description=f"Table '{table.name}' FK references column '{fk.references_column}' which doesn't exist in '{fk.references_table}'",
                    fix_suggestion=f"Change references_column to 'id' or an existing column",
                    auto_fixable=True,
                ))

        # Check for primary key
        has_pk = any(c.primary_key for c in table.columns)
        if not has_pk:
            report.add_issue(ConsistencyIssue(
                severity="error",
                layer="db",
                issue_type="missing_primary_key",
                description=f"Table '{table.name}' has no primary key column",
                fix_suggestion="Add an 'id' column with primary_key=true",
                auto_fixable=True,
            ))

    # -----------------------------------------------------------------------
    # Check 2: API ↔ DB consistency
    # -----------------------------------------------------------------------
    report.checks_performed += 1
    for ep in api_schema.endpoints:
        # Skip auth endpoints
        if ep.entity and ep.entity.lower() not in ["auth", "authentication", ""]:
            # Check entity has a matching DB table
            table_name = ep.entity.lower() + "s"  # Simple pluralization
            entity_lower = ep.entity.lower()
            matching_table = None
            for tname in db_tables:
                if tname == table_name or tname == entity_lower or tname == ep.entity:
                    matching_table = tname
                    break

            if matching_table is None and ep.entity not in db_tables:
                report.add_issue(ConsistencyIssue(
                    severity="warning",
                    layer="cross",
                    issue_type="api_no_db_table",
                    description=f"API endpoint '{ep.method} {ep.path}' references entity '{ep.entity}' but no matching DB table found",
                    fix_suggestion=f"Add table for entity '{ep.entity}' or fix entity reference",
                    auto_fixable=False,
                ))

    # -----------------------------------------------------------------------
    # Check 3: UI ↔ API consistency
    # -----------------------------------------------------------------------
    report.checks_performed += 1
    for page in ui_schema.pages:
        for component in page.components:
            if component.data_binding:
                bound_path = component.data_binding.source_endpoint
                # Check the endpoint exists in API
                if bound_path and not any(
                    bound_path == ep.path or bound_path.rstrip("/") == ep.path.rstrip("/")
                    for ep in api_schema.endpoints
                ):
                    report.add_issue(ConsistencyIssue(
                        severity="warning",
                        layer="cross",
                        issue_type="ui_invalid_binding",
                        description=f"UI component '{component.id}' on page '{page.id}' binds to endpoint '{bound_path}' which doesn't exist in API schema",
                        fix_suggestion=f"Update binding to match an existing API endpoint",
                        auto_fixable=False,
                    ))

    # -----------------------------------------------------------------------
    # Check 4: Auth roles referenced consistently
    # -----------------------------------------------------------------------
    report.checks_performed += 1

    # Check roles in API endpoints
    for ep in api_schema.endpoints:
        if ep.required_role and ep.required_role not in ["any", "authenticated", ""]:
            if ep.required_role not in auth_roles:
                report.add_issue(ConsistencyIssue(
                    severity="warning",
                    layer="cross",
                    issue_type="api_unknown_role",
                    description=f"API endpoint '{ep.method} {ep.path}' requires role '{ep.required_role}' which is not defined in auth schema",
                    fix_suggestion=f"Add role '{ep.required_role}' to auth schema or change to an existing role",
                    auto_fixable=False,
                ))

    # Check roles in UI pages
    for page in ui_schema.pages:
        if page.required_role and page.required_role not in ["any", "authenticated", ""]:
            if page.required_role not in auth_roles:
                report.add_issue(ConsistencyIssue(
                    severity="warning",
                    layer="cross",
                    issue_type="ui_unknown_role",
                    description=f"UI page '{page.id}' requires role '{page.required_role}' which is not defined in auth schema",
                    fix_suggestion=f"Add role '{page.required_role}' to auth schema or change to an existing role",
                    auto_fixable=False,
                ))

    # -----------------------------------------------------------------------
    # Check 5: Orphaned entities (DB table with no API endpoints)
    # -----------------------------------------------------------------------
    report.checks_performed += 1
    for table_name in db_tables:
        has_api = False
        for ep in api_schema.endpoints:
            if ep.entity and (
                ep.entity.lower() == table_name.lower()
                or ep.entity.lower() + "s" == table_name.lower()
                or ep.entity.lower() == table_name.lower().rstrip("s")
            ):
                has_api = True
                break
        if not has_api:
            report.add_issue(ConsistencyIssue(
                severity="info",
                layer="cross",
                issue_type="orphaned_table",
                description=f"DB table '{table_name}' has no corresponding API endpoints",
                fix_suggestion=f"Add CRUD endpoints for '{table_name}' or verify this table is only used internally",
                auto_fixable=False,
            ))

    # -----------------------------------------------------------------------
    # Check 6: Users table exists
    # -----------------------------------------------------------------------
    report.checks_performed += 1
    user_table_found = any(
        t.name in ["users", "user", "accounts", "account"]
        for t in db_schema.tables
    )
    if not user_table_found:
        report.add_issue(ConsistencyIssue(
            severity="error",
            layer="db",
            issue_type="missing_users_table",
            description="No users/accounts table found in DB schema — authentication will not work",
            fix_suggestion="Add a 'users' table with email, password_hash, role, is_active columns",
            auto_fixable=True,
        ))

    # -----------------------------------------------------------------------
    # Check 7: Auth flows exist
    # -----------------------------------------------------------------------
    report.checks_performed += 1
    flow_types = {f.flow_type for f in auth_schema.auth_flows}
    for required_flow in ["login", "register"]:
        if required_flow not in flow_types:
            report.add_issue(ConsistencyIssue(
                severity="error",
                layer="auth",
                issue_type="missing_auth_flow",
                description=f"Required auth flow '{required_flow}' is missing",
                fix_suggestion=f"Add '{required_flow}' auth flow",
                auto_fixable=True,
            ))

    logger.info(
        f"Stage 4 complete: {report.checks_performed} checks, "
        f"{report.errors_found} errors, {report.warnings_found} warnings"
    )
    return report
