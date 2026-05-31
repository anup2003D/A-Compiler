"""
Stage 2 (Parser) output schema — System Design / App Architecture.

Converts the IntentGraph into a concrete application architecture
defining pages, data models, user flows, and access control.
"""

from pydantic import BaseModel, Field, field_validator
from typing import Optional


class FieldSpec(BaseModel):
    """A field within a data entity."""
    name: str = Field(description="Field name in snake_case")
    field_type: str = Field(description="Data type: 'string', 'integer', 'float', 'boolean', 'date', 'datetime', 'email', 'url', 'text', 'enum', 'json'")
    required: bool = Field(default=True)
    unique: bool = Field(default=False)
    default_value: Optional[str] = Field(default=None, description="Default value as string, or null")
    enum_values: Optional[list[str]] = Field(default_factory=list, description="Possible values if field_type is 'enum'")
    description: str = Field(default="", description="What this field represents")

    @field_validator("enum_values", mode="before")
    @classmethod
    def fix_null_enum_values(cls, v):
        return v if v is not None else []


class Relationship(BaseModel):
    """A relationship between two data entities."""
    from_entity: str = Field(description="Source entity name")
    to_entity: str = Field(description="Target entity name")
    relation_type: str = Field(description="Relationship type: 'one_to_one', 'one_to_many', 'many_to_many'")
    foreign_key_field: str = Field(description="The FK field name on the 'many' side")
    description: str = Field(default="")


class DataEntity(BaseModel):
    """A fully specified data entity with fields and metadata."""
    name: str = Field(description="Entity name in PascalCase")
    table_name: str = Field(description="Database table name in snake_case")
    description: str = Field(default="")
    fields: list[FieldSpec] = Field(description="All fields for this entity")
    is_user_entity: bool = Field(default=False, description="Whether this represents a user/account")


class ComponentSpec(BaseModel):
    """A UI component on a page."""
    component_type: str = Field(description="Type: 'form', 'table', 'card', 'chart', 'stat_card', 'list', 'modal', 'navbar', 'sidebar', 'hero', 'detail_view'")
    title: str = Field(default="", description="Component title/heading")
    data_source: str = Field(default="", description="Which entity/API this component uses")
    fields: list[str] = Field(default_factory=list, description="Which fields to display")
    actions: list[str] = Field(default_factory=list, description="Available actions: 'create', 'edit', 'delete', 'view', 'export'")
    description: str = Field(default="")


class PageSpec(BaseModel):
    """A page in the application."""
    name: str = Field(description="Page name in snake_case, e.g. 'dashboard', 'contacts_list'")
    title: str = Field(description="Display title for the page")
    route: str = Field(description="URL route, e.g. '/dashboard', '/contacts'")
    description: str = Field(default="")
    components: list[ComponentSpec] = Field(description="Components on this page")
    required_role: Optional[str] = Field(default="any", description="Minimum role required: role name or 'any'")

    @field_validator("required_role", mode="before")
    @classmethod
    def fix_null_role(cls, v):
        return v if v is not None else "any"
    is_default: bool = Field(default=False, description="Whether this is the landing/default page after login")


class UserFlow(BaseModel):
    """A key user journey through the application."""
    name: str = Field(description="Flow name, e.g. 'user_registration', 'create_contact'")
    description: str = Field(description="What this flow accomplishes")
    steps: list[str] = Field(description="Ordered list of steps in this flow")
    roles: list[str] = Field(description="Which roles can perform this flow")


class AccessRule(BaseModel):
    """An access control rule mapping roles to resources."""
    role: str = Field(description="Role name")
    resource: str = Field(description="Resource (page name or entity name)")
    actions: list[str] = Field(description="Allowed actions: 'read', 'create', 'update', 'delete', 'all'")


class AppArchitecture(BaseModel):
    """
    Stage 2 output: Complete application architecture.
    This is the 'AST' of our compiler.
    """
    app_name: str = Field(description="Application name")
    app_description: str = Field(description="Brief description")
    pages: list[PageSpec] = Field(description="All pages in the application")
    data_entities: list[DataEntity] = Field(description="All data entities with full field specs")
    relationships: list[Relationship] = Field(description="Relationships between entities")
    user_flows: list[UserFlow] = Field(description="Key user journeys")
    access_rules: list[AccessRule] = Field(description="Role-based access control rules")
    navigation_structure: list[str] = Field(
        description="Ordered list of page names for main navigation"
    )
