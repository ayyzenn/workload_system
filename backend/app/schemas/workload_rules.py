"""Pydantic schemas for Workload Rules API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import PaginatedResponse, strip_nonempty
from app.services.rule_values import CATEGORIES, SCOPE_TYPES, VALUE_TYPES

RuleCategory = Literal[
    "capacity",
    "priority",
    "assignment",
    "eligibility",
    "expertise",
    "faculty",
]
ValueType = Literal["integer", "boolean", "decimal", "text", "json"]
ScopeType = Literal["global", "department", "rank", "term", "program"]


class WorkloadRuleDefinitionBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=160)
    description: str | None = None
    category: RuleCategory
    value_type: ValueType
    unit: str | None = Field(None, max_length=32)
    default_value: Any = None
    validation: dict[str, Any] = Field(default_factory=dict)
    allowed_scopes: list[ScopeType] = Field(default_factory=lambda: ["global"])
    allow_faculty_override: bool = False
    is_active: bool = True
    sort_order: int = 0

    @field_validator("code", "name")
    @classmethod
    def _strip(cls, value: str) -> str:
        return strip_nonempty(value)

    @field_validator("category")
    @classmethod
    def _category(cls, value: str) -> str:
        if value not in CATEGORIES:
            raise ValueError(f"invalid category: {value}")
        return value

    @field_validator("value_type")
    @classmethod
    def _value_type(cls, value: str) -> str:
        if value not in VALUE_TYPES:
            raise ValueError(f"invalid value_type: {value}")
        return value

    @field_validator("allowed_scopes")
    @classmethod
    def _scopes(cls, value: list[str]) -> list[str]:
        if not value:
            raise ValueError("allowed_scopes must not be empty")
        for scope in value:
            if scope not in SCOPE_TYPES:
                raise ValueError(f"invalid scope: {scope}")
        return value


class WorkloadRuleDefinitionCreate(WorkloadRuleDefinitionBase):
    is_system: bool = False


class WorkloadRuleDefinitionUpdate(WorkloadRuleDefinitionBase):
    pass


class WorkloadRuleDefinitionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    description: str | None
    category: str
    value_type: str
    unit: str | None
    default_value: Any
    validation: dict[str, Any]
    allowed_scopes: list[Any]
    allow_faculty_override: bool
    is_system: bool
    is_active: bool
    sort_order: int
    created_at: datetime
    updated_at: datetime


class WorkloadRuleDefinitionListResponse(PaginatedResponse[WorkloadRuleDefinitionRead]):
    pass


class WorkloadRuleValueCreate(BaseModel):
    rule_definition_id: int | None = Field(None, gt=0)
    rule_code: str | None = Field(None, min_length=1, max_length=64)
    scope_type: ScopeType
    scope_id: int | None = Field(None, gt=0)
    value: Any

    @model_validator(mode="after")
    def _identity(self) -> WorkloadRuleValueCreate:
        if self.rule_definition_id is None and not self.rule_code:
            raise ValueError("rule_definition_id or rule_code is required")
        if self.scope_type == "global" and self.scope_id is not None:
            raise ValueError("global scope must not include scope_id")
        if self.scope_type != "global" and self.scope_id is None:
            raise ValueError("non-global scope requires scope_id")
        return self


class WorkloadRuleValueUpdate(BaseModel):
    scope_type: ScopeType
    scope_id: int | None = Field(None, gt=0)
    value: Any

    @model_validator(mode="after")
    def _scope(self) -> WorkloadRuleValueUpdate:
        if self.scope_type == "global" and self.scope_id is not None:
            raise ValueError("global scope must not include scope_id")
        if self.scope_type != "global" and self.scope_id is None:
            raise ValueError("non-global scope requires scope_id")
        return self


class WorkloadRuleValueRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    rule_definition_id: int
    rule_code: str
    scope_type: str
    scope_id: int | None
    value: Any
    value_type: str
    created_at: datetime
    updated_at: datetime


class WorkloadRuleValueListResponse(PaginatedResponse[WorkloadRuleValueRead]):
    pass
