"""
Stage 3-5 output schemas — The compiled application configuration.

Contains the four core schemas:
  - DBSchema: Database tables, columns, constraints
  - APISchema: REST endpoints, request/response specs
  - UISchema: Pages, components, layouts, data bindings
  - AuthSchema: Roles, permissions, auth flows

Plus the final CompiledApp that wraps everything together.
"""

from pydantic import BaseModel, Field
from typing import Optional


# =============================================================================
# DATABASE SCHEMA
# =============================================================================

class Column(BaseModel):
    """A column in a database table."""
    name: str = Field(description="Column name in snake_case")
    data_type: str = Field(description="SQL-like type: 'varchar', 'integer', 'boolean', 'text', 'float', 'date', 'datetime', 'json'")
    primary_key: bool = Field(default=False)
    nullable: bool = Field(default=True)
    unique: bool = Field(default=False)
    default_value: Optional[str] = Field(default=None)
    description: str = Field(default="")


class ForeignKey(BaseModel):
    """A foreign key constraint."""
    column: str = Field(description="Local column name")
    references_table: str = Field(description="Referenced table name")
    references_column: str = Field(description="Referenced column name")
    on_delete: str = Field(default="CASCADE", description="ON DELETE action: 'CASCADE', 'SET_NULL', 'RESTRICT'")


class Index(BaseModel):
    """A database index."""
    name: str = Field(description="Index name")
    columns: list[str] = Field(description="Columns in this index")
    unique: bool = Field(default=False)


class Table(BaseModel):
    """A database table."""
    name: str = Field(description="Table name in snake_case")
    description: str = Field(default="")
    columns: list[Column] = Field(description="All columns")
    foreign_keys: list[ForeignKey] = Field(default_factory=list)
    indexes: list[Index] = Field(default_factory=list)


class DBSchema(BaseModel):
    """Complete database schema."""
    tables: list[Table] = Field(description="All database tables")


# =============================================================================
# API SCHEMA
# =============================================================================

class FieldValidation(BaseModel):
    """Validation rule for a request field."""
    field: str = Field(description="Field name")
    field_type: str = Field(description="Expected type: 'string', 'integer', 'float', 'boolean', 'email', 'date', 'array', 'object'")
    required: bool = Field(default=True)
    min_length: Optional[int] = Field(default=None)
    max_length: Optional[int] = Field(default=None)
    min_value: Optional[float] = Field(default=None)
    max_value: Optional[float] = Field(default=None)
    pattern: Optional[str] = Field(default=None, description="Regex pattern for validation")


class RequestBody(BaseModel):
    """API request body specification."""
    content_type: str = Field(default="application/json")
    fields: list[FieldValidation] = Field(default_factory=list)


class ResponseField(BaseModel):
    """A field in the API response."""
    field: str = Field(description="Field name")
    field_type: str = Field(description="Data type")
    description: str = Field(default="")


class ResponseBody(BaseModel):
    """API response body specification."""
    content_type: str = Field(default="application/json")
    fields: list[ResponseField] = Field(default_factory=list)
    is_array: bool = Field(default=False, description="Whether the response is an array of items")
    is_paginated: bool = Field(default=False)


class Endpoint(BaseModel):
    """A single API endpoint."""
    path: str = Field(description="URL path, e.g. '/api/contacts'")
    method: str = Field(description="HTTP method: 'GET', 'POST', 'PUT', 'DELETE', 'PATCH'")
    description: str = Field(default="")
    entity: str = Field(default="", description="Which entity this endpoint operates on")
    action: str = Field(default="", description="Action: 'list', 'get', 'create', 'update', 'delete', 'custom'")
    auth_required: bool = Field(default=True)
    required_role: str = Field(default="any", description="Minimum role required")
    request_body: Optional[RequestBody] = Field(default=None)
    response_body: Optional[ResponseBody] = Field(default=None)
    query_params: list[str] = Field(default_factory=list, description="Supported query parameters")


class APISchema(BaseModel):
    """Complete API schema."""
    base_url: str = Field(default="/api", description="Base URL prefix")
    endpoints: list[Endpoint] = Field(description="All API endpoints")


# =============================================================================
# UI SCHEMA
# =============================================================================

class DataBinding(BaseModel):
    """Binds a UI component to a data source."""
    source_endpoint: str = Field(description="API endpoint path to fetch data from")
    source_method: str = Field(default="GET", description="HTTP method")
    display_fields: list[str] = Field(description="Which fields to display")
    editable_fields: list[str] = Field(default_factory=list, description="Which fields are editable")


class UIAction(BaseModel):
    """An action available on a UI component."""
    label: str = Field(description="Button/link label")
    action_type: str = Field(description="Type: 'navigate', 'submit', 'delete', 'modal', 'export', 'custom'")
    target: str = Field(default="", description="Target route or endpoint")
    confirm_required: bool = Field(default=False)
    icon: str = Field(default="", description="Icon name")


class UIComponent(BaseModel):
    """A UI component on a page."""
    id: str = Field(description="Unique component ID")
    component_type: str = Field(description="Type: 'form', 'data_table', 'stat_card', 'chart', 'list', 'detail_view', 'hero', 'card_grid', 'modal', 'sidebar_nav'")
    title: str = Field(default="")
    description: str = Field(default="")
    data_binding: Optional[DataBinding] = Field(default=None)
    actions: list[UIAction] = Field(default_factory=list)
    layout_width: str = Field(default="full", description="Width: 'full', 'half', 'third', 'quarter'")
    visible_to_roles: list[str] = Field(default_factory=list, description="Roles that can see this component, empty = all")
    config: dict = Field(default_factory=dict, description="Component-specific configuration")


class UIPage(BaseModel):
    """A page in the application UI."""
    id: str = Field(description="Unique page ID in snake_case")
    title: str = Field(description="Page display title")
    route: str = Field(description="URL route")
    icon: str = Field(default="", description="Navigation icon name")
    components: list[UIComponent] = Field(description="Components on this page")
    required_role: str = Field(default="any")
    show_in_nav: bool = Field(default=True)
    is_default: bool = Field(default=False)
    layout: str = Field(default="single_column", description="Layout: 'single_column', 'two_column', 'grid', 'dashboard'")


class UISchema(BaseModel):
    """Complete UI schema."""
    app_name: str = Field(description="Application display name")
    theme: str = Field(default="dark", description="Theme: 'dark', 'light'")
    primary_color: str = Field(default="#6366f1", description="Primary brand color (hex)")
    pages: list[UIPage] = Field(description="All pages")
    navigation_type: str = Field(default="sidebar", description="Navigation type: 'sidebar', 'topbar', 'both'")


# =============================================================================
# AUTH SCHEMA
# =============================================================================

class Permission(BaseModel):
    """A permission entry for a role."""
    resource: str = Field(description="Resource name (entity or page)")
    actions: list[str] = Field(description="Allowed actions: 'read', 'create', 'update', 'delete', 'all'")


class RoleDefinition(BaseModel):
    """A user role with its permissions."""
    name: str = Field(description="Role name in snake_case")
    display_name: str = Field(description="Human-readable role name")
    description: str = Field(default="")
    is_default: bool = Field(default=False)
    permissions: list[Permission] = Field(description="Permissions for this role")


class AuthFlow(BaseModel):
    """An authentication flow."""
    flow_type: str = Field(description="Type: 'login', 'register', 'forgot_password', 'reset_password', 'logout'")
    fields: list[str] = Field(description="Required fields for this flow")
    redirect_to: str = Field(default="/dashboard", description="Where to redirect after completion")
    description: str = Field(default="")


class AuthSchema(BaseModel):
    """Complete authentication and authorization schema."""
    auth_method: str = Field(default="email_password", description="Auth method: 'email_password', 'oauth', 'magic_link'")
    token_type: str = Field(default="jwt", description="Token type: 'jwt', 'session'")
    roles: list[RoleDefinition] = Field(description="All role definitions")
    auth_flows: list[AuthFlow] = Field(description="Authentication flows")
    session_duration_hours: int = Field(default=24)


# =============================================================================
# COMPILED APP — Final Output
# =============================================================================

class CompilationMetrics(BaseModel):
    """Metrics from the compilation process."""
    total_latency_ms: float = Field(default=0)
    stage_latencies_ms: dict = Field(default_factory=dict)
    total_tokens_used: int = Field(default=0)
    total_retries: int = Field(default=0)
    repairs_performed: int = Field(default=0)
    estimated_cost_usd: float = Field(default=0)


class CompiledApp(BaseModel):
    """
    The final compiled application configuration.
    This is the 'executable' output of our compiler.
    """
    app_name: str = Field(description="Application name")
    app_description: str = Field(description="Application description")
    db_schema: DBSchema = Field(description="Database schema")
    api_schema: APISchema = Field(description="API schema")
    ui_schema: UISchema = Field(description="UI schema")
    auth_schema: AuthSchema = Field(description="Auth schema")
    assumptions: list[str] = Field(default_factory=list, description="Assumptions made during compilation")
    warnings: list[str] = Field(default_factory=list, description="Warnings from validation")
    compilation_metrics: Optional[CompilationMetrics] = Field(default=None)
