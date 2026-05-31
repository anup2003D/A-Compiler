"""
Stage 1 (Lexer) output schema — Intent Extraction.

Parses raw user prompt into a structured intermediate representation
capturing entities, roles, features, business rules, and detected ambiguities.
"""

from pydantic import BaseModel, Field
from typing import Optional


class Entity(BaseModel):
    """A data entity identified from the user's description."""
    name: str = Field(description="Entity name in PascalCase, e.g. 'Contact', 'Invoice'")
    description: str = Field(description="What this entity represents")
    attributes: list[str] = Field(
        default_factory=list,
        description="Key attributes mentioned or implied, e.g. ['name', 'email', 'phone']"
    )


class Role(BaseModel):
    """A user role identified from the description."""
    name: str = Field(description="Role name in snake_case, e.g. 'admin', 'premium_user'")
    description: str = Field(description="What this role can do")
    is_default: bool = Field(
        default=False,
        description="Whether this is the default role for new users"
    )


class Feature(BaseModel):
    """A feature or capability requested by the user."""
    name: str = Field(description="Feature name, e.g. 'user_authentication', 'dashboard'")
    description: str = Field(description="What this feature does")
    priority: str = Field(
        default="must_have",
        description="Priority level: 'must_have', 'should_have', 'nice_to_have'"
    )
    related_entities: list[str] = Field(
        default_factory=list,
        description="Entity names this feature operates on"
    )


class BusinessRule(BaseModel):
    """A business rule or constraint extracted from the description."""
    rule: str = Field(description="The business rule in plain language")
    condition: str = Field(description="When/if this rule applies")
    action: str = Field(description="What happens when the condition is met")
    related_roles: list[str] = Field(
        default_factory=list,
        description="Roles this rule affects"
    )


class Ambiguity(BaseModel):
    """Something detected as underspecified in the user's prompt."""
    area: str = Field(description="What area is ambiguous")
    question: str = Field(description="What question would clarify this")
    impact: str = Field(
        default="medium",
        description="Impact level: 'low', 'medium', 'high'"
    )


class Assumption(BaseModel):
    """A reasonable assumption the system made for underspecified areas."""
    area: str = Field(description="What area this assumption covers")
    assumption: str = Field(description="The assumption made")
    reasoning: str = Field(description="Why this is a reasonable default")


class IntentGraph(BaseModel):
    """
    Stage 1 output: Complete structured representation of user intent.
    This is the 'token stream' of our compiler.
    """
    app_name: str = Field(description="A suitable name for the application")
    app_description: str = Field(description="One-paragraph description of what the app does")
    app_type: str = Field(description="Type of application: 'crm', 'ecommerce', 'saas', 'marketplace', 'social', 'productivity', 'analytics', 'other'")
    entities: list[Entity] = Field(description="All data entities identified")
    roles: list[Role] = Field(description="All user roles identified")
    features: list[Feature] = Field(description="All features requested or implied")
    business_rules: list[BusinessRule] = Field(description="Business rules and constraints")
    ambiguities: list[Ambiguity] = Field(
        default_factory=list,
        description="Detected ambiguities in the prompt"
    )
    assumptions: list[Assumption] = Field(
        default_factory=list,
        description="Assumptions made to fill gaps"
    )
    target_users: str = Field(
        default="general",
        description="Who the target users are"
    )
    complexity_estimate: str = Field(
        default="medium",
        description="Estimated complexity: 'simple', 'medium', 'complex'"
    )
